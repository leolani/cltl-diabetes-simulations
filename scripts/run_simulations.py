"""Run the diabetes simulations: conversations between the coach and a simulated user.

The coach (cltl-custom-diabetes) and the simulated user (cltl-custom-simulated-user) run
inside this script and talk to each other directly. Every combination of persona, memory
type and conversation frequency in ``PARAMETERS_FILE`` is one simulation: a series of
conversations, one per date of the frequency. The knowledge graph (KG) is reset before
each simulation and kept between its conversations, so each conversation starts with the
earlier ones in memory

Requirements:
    - The two repositories above, cloned next to this one. Their source code is used
      directly; their environments are not needed::

          <parent folder>/
              cltl-custom-diabetes/
              cltl-custom-simulated-user/
              cltl-diabetes-simulations/   (this repository)

    - GraphDB, running with the repository of ``KG_ADDRESS``.
    - llama-server, running at ``USER_LLM_ADDRESS`` for the simulated user.

Configuration, in the global variables below the imports:
    - ``KG_ADDRESS``: the GraphDB repository of the simulations. Use a dedicated one: its
      whole content is replaced with ``KG_FILE`` before each simulation.
    - ``USER_LLM_ADDRESS``: the llama-server of the simulated user.
    - ``COACH_LLM_MODEL``: the coach's LLM, for its event extraction as well as its
      questions and replies. ``local`` uses the local llama-server, and ``gpt-5.1`` uses
      OpenAI's API, with the key in the ``OPENAI_API_KEY`` environment variable. With
      OpenAI, the extractor uses a forced tool call, no extra rules and no temperature.
    - ``LAST_TIME``: the start of the ``cumulative`` memory; see "Parameters". Set it before
      the first events of the personas (9 February 2015) to include them all.
    - ``COACH_LLM_TIMEOUT``, ``COACH_MAX_WORDS``, ``COACH_FALLBACK_DAYS``: the coach's other
      settings, as in the ``default.config`` of cltl-custom-diabetes.
    - ``MAX_TURNS``: the number of answers the simulated user gives in each conversation.
    - ``LOCATION``: where every conversation takes place.

Usage, from the repository root:
    .venv/bin/python scripts/run_simulations.py

Parameters, in ``data/simulation_parameters.json``:
    - ``personas``: the ``name`` and the ``file`` (in ``PERSONAS_DIR``) of each persona.
    - ``memory``: the memory types, which decide the persona events that the simulated
      user can talk about. ``cumulative``: all events after ``LAST_TIME``, up to and
      including the conversation date. ``daily``: only the most recent day with events, up
      to the conversation date.
    - ``frequencies``: the conversation dates (``YYYY-MM-DD``) of each frequency.

Output, in ``data/simulations/runs/<memory>/<frequency>/<persona file name>/<start-time>``:
    - ``<date>/``: the coach's logs of the conversation on that date.
    - ``kg_result.trig``: the content of the KG after the last conversation. Only a
      completed simulation has this file; a folder without it holds partial logs.

Resuming:
    Simulations completed in an earlier run are skipped. An interrupted or failed simulation
    starts over in a new ``<start-time>`` folder, and its partial logs are kept. A failed
    simulation does not stop the others; look for ``FAILED`` in the log.
"""
import os
import sys
import json
import uuid
import logging
import requests
from pathlib import Path
from datetime import date, datetime

SIMULATIONS_DIR = Path(__file__).resolve().parents[1]
DIABETES_DIR = SIMULATIONS_DIR.parent / "cltl-custom-diabetes"
SIMULATED_USER_DIR = SIMULATIONS_DIR.parent / "cltl-custom-simulated-user"

# Make the cltl packages of both repositories importable. Has to come before the cltl imports.
for repository in (DIABETES_DIR, SIMULATED_USER_DIR):
    if not (repository / "src" / "cltl").is_dir():
        raise SystemExit(f"{repository} not found: clone it next to {SIMULATIONS_DIR.name}")
    sys.path.insert(0, str(repository / "src"))

from cltl.diabetes.catchup import CatchUpConversationFactory, connect_ltm
from cltl.kg_chat import chat_sessions, llm_backend
from cltl.persona import load_persona, Persona
from cltl.simulated_user.llama_cpp import SimulatedUserImpl

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOGGER = logging.getLogger(__name__)

# Input files, and the output folder
PARAMETERS_FILE = SIMULATIONS_DIR / "data" / "simulation_parameters.json"
PERSONAS_DIR = SIMULATIONS_DIR / "data" / "diabetes_personas"
KG_FILE = SIMULATIONS_DIR / "data" / "kg_memory.trig"
OUT_DIR = SIMULATIONS_DIR / "data" / "simulations" / "runs"

# GraphDB repository. Its content is replaced with "data/kg_memory.trig" before each simulation
KG_ADDRESS = "http://localhost:7200/repositories/diabetes-simulation-experiments"

# The llama-server of the simulated user
USER_LLM_ADDRESS = "http://localhost:8080"

# The config for the coach's LLM: "local" or "gpt-5.1"
COACH_LLM_MODEL = "local"  # "gpt-5.1"
if COACH_LLM_MODEL == "gpt-5.1":
    COACH_LLM_ADDRESS = "https://api.openai.com/v1"
    COACH_LLM_BACKEND = llm_backend.OPENAI
else:
    COACH_LLM_ADDRESS = "http://localhost:8080/v1"
    COACH_LLM_BACKEND = llm_backend.LOCAL

# Format of the persona files, as defined in cltl-custom-simulated-user
PERSONA_TYPE = "diabetes"

# The "cumulative" memory has the events after this date
LAST_TIME = date(2015, 2, 2)

# The coach's other settings, as in the default.config of cltl-custom-diabetes
COACH_LLM_TIMEOUT = 120
COACH_MAX_WORDS = 35
COACH_FALLBACK_DAYS = 7

# Number of answers the simulated user gives in each conversation
MAX_TURNS = 30

# Where every conversation takes place, stored in the KG with the conversation date
LOCATION = {"city": "Amsterdam", "region": "North Holland", "country": "NL"}


def reset_kg(path: Path, address: str) -> None:
    """Replace the whole content of a KG repository with the content of a file.

    Parameters
    ----------
    path : Path
        The TriG file to load.
    address : str
        The address of the GraphDB repository.
    """
    LOGGER.info(f"RESETTING KG: replacing the content of {address} with {path.name}")
    with open(path, "rb") as f:
        # PUT replaces the existing statements
        requests.put(f"{address}/statements", data=f,
                     headers={"Content-Type": "application/x-trig"}).raise_for_status()


def export_kg(path: Path, address: str) -> None:
    """Save the whole content of a KG repository to a file, without inferred statements.

    Parameters
    ----------
    path : Path
        The TriG file to write. Its folder is created if it does not exist.
    address : str
        The address of the GraphDB repository.
    """
    response = requests.get(f"{address}/statements", params={"infer": "false"},
                            headers={"Accept": "application/x-trig"})
    response.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)


def run_conversation(persona: Persona, current_date: date, last_time: date | None,
                     conversation_dir: Path) -> None:
    """Run one conversation between the coach and the simulated user, and save its logs.

    The coach opens the conversation, which ends with its reply to the ``MAX_TURNS``-th
    answer of the simulated user. The coach adds what it learns to the KG, where its
    later conversations can find it. The simulated user starts without a history: it
    only knows its persona.

    Parameters
    ----------
    persona : Persona
        The persona that the simulated user plays.
    current_date : date
        The simulated date of the conversation, for both the coach and the simulated user.
    last_time : date or None
        The date after which the simulated user can talk about its persona's events, or
        None for only the most recent day with events; see "Parameters" in the module docstring.
    conversation_dir : Path
        The folder for the coach's logs of this conversation.
    """
    scenario_id = str(uuid.uuid4())

    # The coach takes this as today's date, instead of the real one
    chat_sessions.CURRENT_DATE = str(current_date)

    # Store the date and place of this conversation in the KG
    ltm = connect_ltm(KG_ADDRESS, str(conversation_dir))
    ltm.capsule_context({"context_id": scenario_id, "date": current_date,
                         "place": "", "place_id": str(uuid.uuid4()), **LOCATION})

    diabetes_coach = CatchUpConversationFactory(kg_address=KG_ADDRESS, intents_dir=str(DIABETES_DIR / "intents"),
                                                log_dir=str(conversation_dir), fallback_gap_days=COACH_FALLBACK_DAYS,
                                                max_answer_words=COACH_MAX_WORDS).create(scenario_id,
                                                                                         persona.name, ltm)

    sim_user = SimulatedUserImpl(host=USER_LLM_ADDRESS, name=persona.name, persona=persona,
                                 today=current_date, last_time=last_time)

    try:
        # The coach opens the conversation, and has the last word after MAX_TURNS answers
        utterance = diabetes_coach.open()
        LOGGER.debug(f"Turn 0/{MAX_TURNS} - Coach: {utterance}")
        for turn in range(1, MAX_TURNS + 1):
            # The simulated user records the coach's last utterance, and responds to it
            sim_user.remember(utterance)
            sim_user_response = sim_user.respond()
            LOGGER.debug(f"Turn {turn}/{MAX_TURNS} - {persona.name}: {sim_user_response}")

            # The coach extracts knowledge from the user's response, and responds back
            utterance = diabetes_coach.respond(sim_user_response).text
            LOGGER.debug(f"Turn {turn}/{MAX_TURNS} - Coach: {utterance}")
    finally:
        # Save the coach's logs, even if the conversation fails partway
        diabetes_coach.close()


def run_simulation(persona: Persona, persona_id: str, memory: str, frequency: str, dates: list[str]) -> None:
    """Run the conversations of one simulation, and export the resulting KG.

    A simulation completed in an earlier run is skipped; see "Resuming" in the module
    docstring.

    Parameters
    ----------
    persona : Persona
        The persona that the simulated user plays.
    persona_id : str
        The persona's file name without its extension, used as folder name.
    memory : str
        The memory type, ``cumulative`` or ``daily``.
    frequency : str
        The name of the conversation frequency (e.g. ``once-a-week``).
    dates : list of str
        The conversation dates (``YYYY-MM-DD``) of the frequency, in chronological order.
    """
    simulation_dir = OUT_DIR / memory / frequency / persona_id

    # Skip the simulations completed in an earlier run: only those have a kg_result.trig
    if any(simulation_dir.glob("*/kg_result.trig")):
        LOGGER.info(f"SKIPPED: {persona.name} {frequency} {memory} already completed.")
        return

    # Every attempt gets its own folder, so the partial logs of an interrupted one are kept
    run_dir = simulation_dir / datetime.now().strftime("%Y%m%d-%H%M%S")

    # Without a last_time, the simulated user only has the most recent day with events
    last_time = LAST_TIME if memory == "cumulative" else None

    # The KG is reset once per simulation, so it builds up over the conversations
    reset_kg(KG_FILE, KG_ADDRESS)
    for day in map(date.fromisoformat, dates):
        LOGGER.info(f"PROCESSING: {memory} {frequency} {persona.name} {day}")
        run_conversation(persona, day, last_time, run_dir / str(day))

    # Exported last, as this file marks the simulation as completed
    export_kg(run_dir / "kg_result.trig", KG_ADDRESS)
    LOGGER.info(f"COMPLETED: {memory} {frequency} {persona.name}, saved to {run_dir}")


def main() -> None:
    """Run every simulation that is not completed yet, and export the resulting KG of each."""
    # The coach looks for its own source folders from the working directory
    os.chdir(DIABETES_DIR)
    llm_backend.configure(backend=COACH_LLM_BACKEND, base_url=COACH_LLM_ADDRESS,
                          model=COACH_LLM_MODEL, timeout=COACH_LLM_TIMEOUT)

    parameters = json.loads(PARAMETERS_FILE.read_text())

    # For each memory type: cumulative vs daily events
    for memory in parameters["memory"]:

        # For each frequency: once-a-week, thrice-a-week, once-a-day
        for frequency, dates in parameters["frequencies"].items():

            # For each persona
            for sim_user in parameters["personas"]:

                name = sim_user["name"]
                persona_id = Path(sim_user["file"]).stem
                persona = load_persona(path=str(PERSONAS_DIR / sim_user["file"]), type=PERSONA_TYPE, name=name)

                try:
                    run_simulation(persona, persona_id, memory, frequency, dates)
                except Exception as e:
                    LOGGER.exception(f"FAILED: {memory} {frequency} {name}\nError: {e}")


if __name__ == "__main__":
    main()
