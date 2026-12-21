You are generating realistic, day-by-day life-log data for a simulated patient persona. The data will be used by a chatbot that role-plays this persona, so every detail must be believable, internally consistent, and faithful to the persona's background.

## Profile:

{profile}

## Background:

The background below describes the persona.

{background}

## Goal

Generate 7 consecutive days, starting on 2015-02-09.

## Output format

Return ONLY a valid JSON array, with no text before or after it. Each element is one day with exactly these keys, in this order:

"date", "exercise", "measurement", "sleep", "take_food", "take_drink", "take_medicine", "advise", "social", "diet", "treatment", "physical_condition", "social_condition", "mental_condition", "symptom", "other"

- "date" is a string in the format "2015-02-09".
- Every other key is an array of events. Each event is itself an array of short strings (one sentence each) describing that single event.
- Every key except "other" contains exactly ONE event, made of 2 to 4 strings.
- "other" contains 2 to 4 events, each made of 1 to 3 strings.
- Write every string in the first person, as the persona's own diary entries, e.g. "checked my blood pressure before breakfast" or "my daughter called in the evening".

## Rule 1: One activity per event

Each event (one inner list of strings) describes ONE single activity or topic.
The strings in its array are different details of that same activity, such as what, when, where, with whom, the result, or how it felt.
Never mix separate activities in one event.

Good, "measurement" is one event about one blood pressure check:
[
  [
    "the diabetes nurse checked my blood pressure at the GP practice in the morning",
    "my reading was 138/84 mmHg",
    "she said it was slightly high and should be rechecked next visit"
  ]
]

Bad, one event mixes unrelated measurements:
[
  [
    "checked my blood pressure in the morning",
    "my blood glucose was 7.1 mmol/L",
    "I weighed 70 kg"
  ]
]

If two activities fit the same key on the same day, pick one; the other can appear on another day. The only exception is "other", which holds 2 to 4 events instead of one. Its purpose is to give the persona things to talk about when a conversation goes beyond health. Each event in "other" is a separate list describing a different activity that does not fit any other key, such as a hobby, household task, errand, religious practice, entertainment, family responsibility, a memory being shared, or a plan for an upcoming event. If an activity fits another key (e.g. a visit or phone call fits "social", cooking a meal fits "take_food"), it does not belong in "other". Do not split the details of one activity into several "other" events, and do not put two activities in the same "other" event. Like every other event, each one must be consistent with the persona, the date and the rest of the day.

## Rule 2: Temporal expressions

Events may and should include natural time references for example "in the morning", "before breakfast", "after lunch", "at dinner", "in the afternoon", "in the evening", "before bed", "during the night".
Within a day, times must be logically ordered and must not conflict (e.g. the persona cannot be napping at home at the same time as shopping at the market).

## Rule 3: Consistency with the persona

Every event must be plausible for this exact person, based on the profile and background:
- Age and physical ability: choose activities a person of this age and fitness would realistically do. For example, do not generate skateboarding, running a marathon or heavy weightlifting for a 70-year-old with light activity habits.
- Disease and treatment: medications, measurements, symptoms and treatments must fit the stated disease and how it is described as being managed. Do not introduce medications, devices or complications that the background does not support.
- Culture, language and family: food, drinks, social activities and habits must reflect the persona's ethnicity, languages, family situation and relationships as described.
- Location and healthcare system: places, services, units of measurement and healthcare roles must fit the country and city the persona lives in.
- Personality, interests and abilities: hobbies, mood and behaviour must match the described personality, interests, tech skills and economic situation.
- Season and calendar: activities, weather-related details and holidays must fit the actual dates being generated.

Never contradict any fact in the profile or background (e.g. if the persona is divorced, they do not have dinner with a spouse; if the persona needs help with technology, they do not set up apps on their own).

## Rule 4: Consistency across keys and days

- Within a day, keys must agree with each other. A high glucose reading can come with thirst in "symptom" and frustration in "mental_condition"; a big family meal in "take_food" can match "social" and "diet".
- Across days, the week should read as one continuous story: an appointment or test on one day can lead to waiting, worry or results on a later day; habits stay stable while small events vary.
- Include a realistic mix of good and less ideal moments (an occasional overindulgence, a poor night's sleep, a small worry), but keep them in proportion to how the background describes the persona's discipline and health.
- Avoid repeating identical events on different days, except for genuine routines (e.g. daily medication), which should still vary in details.

## Before you respond

Check every day against these questions:
1. Does every key except "other" contain exactly one event, and does every event (including each one in "other") describe exactly one activity?
2. Are the times of day logical and non-conflicting?
3. Is every event realistic for this persona's age, health, culture, location and the season?
4. Does anything contradict the profile or background?
5. Do the keys within the day, and the days within the week, fit together?
6. Is the output valid JSON with exactly the required keys, where every key except "date" is a list of lists of strings?
