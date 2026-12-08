# Prototypes, Usability Evaluation, and Task Observation

When designing an application, developers may build an interface that satisfies every technical specification yet still leaves users unable to complete their work. A "Confirm" button's effect may be unclear; filters may be tucked where nobody looks; the system may save data successfully without telling the user. These issues arise at the intersection between how humans think and act and how software responds.

A **prototype** lets teams test ideas while changes are still inexpensive. **Usability evaluation** determines whether users can achieve their goals effectively, efficiently, and with an appropriate experience. **Task observation** supplies evidence of the steps users actually take, where obstacles appear, and what may cause them.

This lesson belongs to the **Human-Computer Interaction** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Its concepts tie directly to computer science foundations: UI state representation, interaction flow design, input handling, asynchronous feedback, data management, testing, and evidence-based system improvement.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish prototypes from finished products and choose a fidelity level matched to the question being tested.
- Translate a user goal into a task flow, test scenario, and observable criteria.
- Plan a usability evaluation session with participants while avoiding leading questions and protecting participant privacy.
- Consistently record task outcomes, timings, interaction errors, actions, spoken comments, and observation context.
- Separate direct observations from causal hypotheses; synthesize findings into actionable improvement proposals.
- Explain how usability evaluation complements functional testing, accessibility testing, and other evaluation methods.

## 2. What Is Usability and Why Observe?

An interface is **usable** when target users can achieve specified goals in a defined context of use. Three dimensions are commonly examined:

| Dimension | Core Question | Example |
| --- | --- | --- |
| **Effectiveness** | Do users reach the exact intended goal? | Did they enroll in the right class and schedule? |
| **Efficiency** | How much time, steps, or effort does it cost? | Did they have to reopen the page three times to find a filter? |
| **Satisfaction** | Does the experience feel understandable, trustworthy, and suitable? | Did users feel anxious wondering whether registration was saved? |

Usability is not a fixed property of a screen. A page can be easy for returning users yet confusing for newcomers, or smooth on a desktop with a keyboard yet frustrating on a phone or with a screen reader. Therefore, **users, tasks, and context** must always be defined together.

### 2.1. "Runs Correctly" and "Usable" Are Different Questions

Suppose a course registration feature implements the rule: clicking "Enroll" inserts the learner into the database if seats remain. Functional tests confirm the rule works. Usability evaluation may still uncover that:

- Learners cannot find the "Enroll" button because it sits beneath an overly long description.
- Learners confuse "Save choice" with "Official enrollment".
- The button still appears clickable while processing, causing repeated clicks.
- Registration succeeds with no confirmation notice, making learners think it failed.
- Keyboard-only users cannot move focus to filters or error messages.

These defects can exist even when every unit test on enrollment logic passes. Conversely, user testing does not replace logic, data integrity, or security testing.

### 2.2. Where Observing Behavior Beats Simply Asking Opinions

When asked "Did you find the interface easy to use?", someone may answer "yes" despite taking a long time or needing help. They might want to be polite, forget friction details, or not realize their outcome was wrong. Observing task execution reveals:

- Where users **start**, which controls they pick, and whether they backtrack.
- Which information, terms, errors, and status signals they **notice or overlook**.
- When they **hesitate**, retry, or ask for clarification.
- Whether the final outcome **actually meets requirements** rather than merely looking successful.

Spoken remarks, facial cues, and actions are all valuable, provided you track which kind of evidence each represents. For example, "the participant paused 12 seconds before the Continue button" is an observation; "they were afraid of the button" is a hypothesis needing further verification.

## 3. Prototypes: Testing Ideas Before Building the Full System

A **prototype** is an intentional representation of a design created to explore, communicate, or validate selected product characteristics. It can be paper sketches, wireframes, clickable linked screens, or a test build backed by mock data.

The goal is not polished visuals upfront, but answering concrete design questions at reasonable cost.

### 3.1. Prototype Fidelity Levels

| Prototype Type | Works Well for Testing | Limitations to Remember |
| --- | --- | --- |
| Paper sketches | Screen structure, info placement, step sequence | Does not replicate speed, dynamic states, or real device input |
| Low-fidelity wireframes | Layout, navigation, content hierarchy | Unfinished visuals and copy may affect comprehension |
| Clickable prototypes | Multi-screen flows, button labels, primary paths | Hardcoded links can mask behavior on invalid data |
| High-fidelity interactive prototypes | Instant feedback, state changes, micro-interactions, near-real layout | Higher effort; teams may become reluctant to discard flawed ideas |
| Test build with safe mock data | Real form behavior, filters, loading states, partial logic | May lack production performance, real data, security, and infrastructure |

Higher fidelity does not automatically make a prototype better. A sheet of paper can suffice to test whether users understand menu items; a clickable prototype fits better when checking whether they can navigate from a class list to confirmation.

### 3.2. Fidelity Varies Across Dimensions

"Fidelity" can differ along distinct axes:

- **Visuals:** do colors, spacing, typography, and icons resemble the intended product?
- **Content:** do labels, hints, and messages use real user language?
- **Interaction:** do taps, typing, scrolling, back navigation, and confirmation respond realistically?
- **Data and logic:** do filters compute accurate results, and do full-class or network-error states exist?
- **Context:** does testing match target screen sizes, devices, conditions, and user skills?

A prototype can look polished while simulating only the "happy path"; during usability testing, explicitly note unimplemented states so nobody assumes the product already handles them.

### 3.3. Throwaway vs. Evolutionary Prototypes

**Throwaway prototypes** explore a problem or compare alternatives and are then discarded. **Evolutionary prototypes** are refined iteratively and may evolve into part of the real system.

Never assume a quick prototype is production-ready. Prototype code typically omits error handling, tests, authorization, accessibility, and robust state management. If evolving a prototype into production, those gaps must be systematically evaluated and completed.

## 4. From User Needs to a Testable Prototype

Consider an online class registration app. Users want to **find an evening class with open seats and enroll in the right schedule**.

### 4.1. Define Users, Goals, and Context

Before drawing screens, document:

- **Users:** new learners who may not know exact class codes or course titles.
- **Goal:** enroll in a schedule-fitting class with open seats and receive confirmation.
- **Context:** browsing on a mobile phone during a break; possibly slow connectivity.
- **Constraints:** a learner cannot double-enroll, and full classes cannot accept new enrollments.
- **Unknowns:** do learners search by course title or filter by time? Do they understand the difference between "Select class" and "Enroll"?

User assumptions should come from prior research or be explicitly flagged as initial hypotheses, never presented as verified facts. This lesson uses a hypothetical scenario for illustration.

### 4.2. Design Flow and States

A primary flow might look like:

```mermaid
flowchart TD
    A[Class listing page] --> B[Enter keyword or select filters]
    B --> C[Matching class list]
    C --> D[Class details]
    D --> E{Seats available?}
    E -->|No| F[Show full notice and alternatives]
    E -->|Yes| G[Confirm enrollment]
    G --> H{Server response?}
    H -->|Success| I[Display enrollment code and schedule]
    H -->|Error| J[Show error message and retry option]
```

This diagram highlights what the prototype must include: filters, seat availability info, confirmation screen, loading indicator, and success/error feedback. Drawing only three pretty screens without the "full" or "error" branches leaves the team blind to how users handle those situations.

A simple text wireframe:

```text
+--------------------------------------------------+
| CLASS REGISTRATION                               |
| [Search course name.........................]    |
| [Session: Evening v] [Open seats: Yes v] [Filter]|
|--------------------------------------------------|
| Intro to Programming - Tue, 19:00 - 12 seats left|
| [View details]                                   |
|--------------------------------------------------|
| Data Structures - Thu, 19:00 - Full              |
| [View details]                                   |
+--------------------------------------------------+
```

This wireframe helps the team discuss filter placement and status labels. It does not yet verify whether labels are intuitive or touch targets meet accessibility sizing.

### 4.3. Choose the Right Questions to Test

Before evaluating, write observable test hypotheses:

| Hypothesis to Test | Observable Signals |
| --- | --- |
| Learners find evening classes without guidance | Users apply filters on their own and locate the right schedule |
| "Full" status is clear enough | Users do not attempt to enroll in full classes and switch options |
| Confirmation step prevents accidental enrollment | Users verify class name, date, and time before confirming |
| Post-action feedback is clear | Users correctly identify whether enrollment succeeded or failed |

Keep hypotheses separate from test moderation: never reveal button locations or hint at the behavior designers hope to see.

## 5. Usability Evaluation: Who, What, and Under What Conditions?

A **task-based usability test** asks participants to perform meaningful tasks on a prototype or system while researchers observe. Sessions can be moderated live or conducted remotely/unmoderated.

### 5.1. Define Research Questions

Good questions focus on usability risks, such as:

- Can new learners find and enroll in a suitable class without hints?
- Do they distinguish the time filter from the seat-availability filter?
- Do they understand the status while an enrollment request is submitting?
- Where do they pause, backtrack, or retry?

Avoid vague goals like "prove the interface is good". A test is valuable even when it uncovers many problems, because findings reduce product risk.

### 5.2. Select Appropriate Participants

Recruit people representing defined **user traits and goals**; consider newcomers, frequent users, devices, tech familiarity, and accessibility needs. If the product serves distinct user groups with different behaviors, plan to observe each key group.

No fixed participant number guarantees catching every problem. A small round helps spot major issues early and iterate rapidly, yet should not be generalized statistically to the entire user population. When the goal is estimating reliable success rates or statistically comparing two designs, design dedicated sampling and sample sizes.

### 5.3. Write Goal-Oriented Tasks, Avoid Step-by-Step Instructions

Example of a **leading** task:

> "Click the Session filter, choose Evening, click Filter, open Intro to Programming, and click Enroll."

This accidentally tests following instructions rather than interface discoverability. A **neutral** task works much better:

> "You want to take an introductory programming class in the evening next week. Find a class with open seats, complete enrollment, and state the final schedule."

Participants should know the **goal and context**, never the button sequence—unless the study specifically tests following written instructions.

### 5.4. Define Completion and Failure Before Testing

For the task above, a team might define:

- **Independent completion:** picks a valid evening class with open seats and receives confirmation, without operational hints from the facilitator.
- **Assisted completion:** reaches the goal after the facilitator gives an operational hint; log the type of help given.
- **Failed / incomplete:** enrolls in the wrong class, abandons, or fails within a preset time limit.
- **Not evaluable:** prototype lacked a required feature or suffered a technical failure blocking the task; classify separately.

Do not equate "clicked Enroll" with "enrollment succeeded". Pass conditions must reflect task outcomes, and help rules must stay consistent across participants.

## 6. Preparing a Responsible Observation Session

### 6.1. Minimum Plan

| Component | What to Prepare |
| --- | --- |
| Research goals | Design decisions needing evidence from observation |
| Participants | Recruitment criteria and usage context |
| Tasks | Short, natural scenarios that do not give away the path |
| Prototype | Main flows plus error states to test |
| Devices and data | Screens, browsers, safe environment, test accounts |
| Criteria | Completion, assistance, timing, errors, and confusion cues |
| Facilitator / observer | Roles, neutral prompts, and note-taking format |
| Privacy | Consent process, recording rules, data storage and deletion |

Run a **pilot session** with a suitable person before formal testing: check task wording, links, mock data, timers, note templates, and session duration. A pilot catches flaws in the test setup itself rather than UI defects.

### 6.2. Ethics and Voluntary Participation

Explain the evaluation purpose, what data will be recorded, who can access results, how it is stored, and when it will be deleted. **Obtain explicit consent before audio, video, or screen recording.** Allow participants to decline recording or stop at any time per stated policy; never pressure participants into exposing personal data or real login credentials.

Use mock data and test accounts; if identifiable data is unavoidable, collect the minimum necessary under applicable rules. In reports, use participant codes like `P01` instead of real names. Never record passwords or payment details.

Researchers must also prevent participants from feeling personally tested. The message should be: **"We are evaluating the design; any difficulty you run into helps improve the product."**

### 6.3. Dividing Roles

In a live moderated session:

- **Facilitator** reads tasks, stays neutral, asks clarifying questions when needed, and protects participant well-being.
- **Observer/note-taker** logs timestamps, action sequences, quotes, and key events without interfering unprompted.
- **Technical support** (if present) resolves prototype glitches without teaching how to use the UI.

One person can wear multiple hats under tight resources, though conversing smoothly while logging every action accurately is difficult.

## 7. Moderating and Observing Task Execution

### 7.1. Flow of a Moderated Session

1. **Brief introduction:** explain purpose, participant rights, recording method; stress that the interface is what is being tested.
2. **Warm-up:** ask a few context questions about how they normally register for classes; avoid leading questions hinting at expected outcomes.
3. **Present task:** share scenario and goal; verify comprehension without revealing how to execute.
4. **Observe:** let them act independently, noting timestamps, steps, and signs of friction.
5. **Measured probing:** use open questions after a step or at suitable moments without spoiling independent completion.
6. **Wrap-up task:** log outcome per criteria; ask briefly about impressions and confusing spots.
7. **Debrief:** thank participant, answer questions, and follow data-handling commitments.

### 7.2. Think-Aloud Technique

You can ask participants to voice what they are trying to do, expect, and observe—for instance, "I think this section will show the class schedule." This reveals thought processes in real time, though talking can slow or alter how they execute tasks.

If someone falls silent, a neutral prompt is "What are you thinking right now?". Avoid prompts like "Did you notice the filter in the top right?" since that reveals the solution. Do not force constant narration when talking disrupts concentration-heavy tasks; when natural timing matters, observe silently and interview afterward.

### 7.3. What to Record

A useful note template separates **facts** from **interpretations**:

| Timestamp | Direct Observation | Participant Quote | Tentative Interpretation |
| --- | --- | --- | --- |
| 00:18 | P01 opened "Categories" menu then closed it | "Not sure where evening classes are" | Time filter may be hard to discover |
| 00:42 | P01 scrolled past two full classes | "Thought all listed classes were open" | Seat availability cue may lack prominence |
| 01:11 | P01 clicked "Confirm" twice | "Don't know if it went through" | Missing feedback while waiting for server |
| 01:25 | P01 saw success banner and re-read schedule | "Oh, it's done" | Final notice helped confirm outcome |

This is **illustrative data**, not real user research results. Timestamps should measure relative elapsed time from task start using the same rule across sessions.

### 7.4. Handling Stuck Participants

Facilitators should not rush to rescue struggling participants, since friction points are valuable evidence. Still, set sensible limits to avoid undue frustration or wasted time.

Suggested protocol: let users explore for a predefined period; if they ask for help, log timestamp and question; ask neutrally, "What would you expect the system to do here?"; when stepping in becomes necessary, mark the task as assisted. Pause or move on if the participant wants to stop, appears distressed, or hits a study blocker.

**Never treat silence as proof of confusion.** Silence can mean reading, thinking, distraction, or careful checking. Combine actions, context, and follow-up questions before drawing conclusions.

## 8. Measuring Usability From Observational Data

Measurement is meaningful when units, conditions, and formulas are defined before testing. Common metrics:

| Metric | How It Is Defined | Things to Watch |
| --- | --- | --- |
| Independent completion rate | Unassisted completions / valid evaluated sessions | Must define success; separate prototype bugs blocking execution |
| Completion time | From start cue to reaching end criterion | Keep failed and timed-out attempts separate |
| Interaction errors | Predefined error events: wrong class, duplicate submit, unhandled input errors | Not every click-back or exploration is an error |
| Assistance count | Hints influencing the solution path | Standardize what counts as "assistance" across facilitators |
| Self-reported ease | E.g., 1–7 scale on one post-task question | Report exact wording, scale anchors, and aggregation clearly |
| Qualitative findings | Friction points, detours, misread labels, comments | Back with evidence and context; avoid forcing into arbitrary numbers |

Formula for independent completion rate:

\[
\text{Independent completion rate}
= \frac{\text{Unassisted completions}}{\text{Valid evaluated participants}}\times 100\%.
\]

### 8.1. Calculation Example With Hypothetical Data

Six testers perform the same task under comparable conditions with a 180-second cap:

| ID | Outcome | Observed Time (sec) | Notes |
| --- | --- | ---: | --- |
| P01 | Independent completion | 64 | Found directly via keyword search |
| P02 | Independent completion | 78 | Used time filter |
| P03 | Independent completion | 90 | Returned to class details once |
| P04 | Independent completion | 110 | Read confirmation step carefully |
| P05 | Assisted completion | 145 | Facilitator pointed out filter location |
| P06 | Incomplete | 180 (cap) | Picked a full class, could not find another |

From this illustrative dataset:

- **Independent** completion rate = `4 / 6 × 100% ≈ 66.7%`.
- Completion rate **including assistance** = `5 / 6 × 100% ≈ 83.3%`, which must never be presented as unassisted completion.
- Median time **for the four independent completions** = `(78 + 90) / 2 = 84 seconds`.
- P06's 180 seconds is a timeout cap, **not a completion time**.

These numbers describe only six hypothetical sessions; they do not prove 66.7% of real users can finish the task. With small samples, shifting one participant swings percentages sharply. Avoid averaging times across completed and failed runs as if they represent the same quantity.

### 8.2. Do Not Rely on Numbers Alone

Two people finishing in 80 seconds can have vastly different experiences: one acts confidently; the other stumbles through detours, lands on the right screen by luck, and remains unsure of the result. Thus, **behavioral metrics and qualitative notes complement one another**.

For standardized questionnaires like the System Usability Scale (SUS), use the full instrument and official scoring only if genuinely applying it. Never pass off a single satisfaction rating as a SUS score, and avoid claiming statistical precision without adequate sample size.

## 9. From Notes to Findings and Design Decisions

### 9.1. Separate Four Layers of Reasoning

Document each layer explicitly:

1. **Evidence:** "P01, P03, P05 opened the 'Categories' menu before finding the time filter."
2. **Behavioral pattern:** "Several participants in the initial test round checked another menu before the filter."
3. **Root-cause hypothesis:** "The time filter's placement or label is not clear enough."
4. **Recommendation:** "Move the filter beside the search bar, rename it 'Class schedule', and re-test."

Three participants hitting the same snag is a strong signal in that round, though insufficient to estimate exact population prevalence. What matters is concrete evidence, task impact, and a plan to re-verify after fixing.

### 9.2. Prioritize Issues by Impact

You do not always fix the most frequent complaint first. Weigh together:

- **Severity / impact:** does it block completion, corrupt data, or cause serious harm?
- **Observed frequency:** how many participants or attempts encountered it, and under what conditions?
- **Recoverability:** can users recover on their own, or must they call support?
- **Confidence of evidence:** direct observation, user comment, or pure hypothesis?
- **Cost and risk of change:** might the fix break logic, copy, or accessibility elsewhere?

For example, a defect causing users to enroll in the wrong class outweighs inconsistent button colors, even if the color inconsistency appears on more screens.

Hypothetical summary table:

| Finding | Evidence | Verification Proposal | Expected Priority |
| --- | --- | --- | --- |
| Users struggle to locate time filter | Detoured through other menu; asked for help | Relocate and relabel filter, re-test task | High |
| Submit may be double-clicked while loading | Clicked confirm twice due to missing feedback | Show progress, lock duplicate clicks, verify server idempotency | High |
| Final message omits schedule verification | Users navigated back to details | Display class name, time, status inside confirmation | Medium/High |
| Uneven spacing between two class cards | Visual layout inconsistency observed | Align spacing tokens, re-check across devices | Low if non-blocking |

These priorities illustrate the method and should be replaced with team judgment grounded in real data.

### 9.3. Actionable Findings Reports

A finding can follow this structure:

```text
ID: U-03
Task: Find and enroll in an evening class
Observation: P01, P03, P05 opened the "Categories" menu before finding the right filter.
Impact: Extra detour steps; one participant needed guidance to finish.
Hypothesis: Filter label/placement does not match how users search for time slots.
Proposal: Place a "Time slot" filter right beside the search bar.
Verification: Build updated prototype and re-test the same goal with target users.
Limitation: Results from a small observation round; not generalized to overall user rates.
```

Never write merely "Filter is hard to use." Effective reports tell the team **what happened, who it affected, what the evidence is, and how the fix will be verified**.

## 10. Iterate: Design → Test → Improve

The improvement loop can be drawn as:

```mermaid
flowchart LR
    A[Identify tasks and risks] --> B[Build prototype]
    B --> C[Observe users]
    C --> D[Analyze evidence]
    D --> E[Prioritize issues]
    E --> F[Revise design]
    F --> B
```

After revising, check whether old issues dropped and whether new ones appeared. When comparing before and after, watch differences in participants, tasks, familiarity, devices, and prototype versions. Testing two versions with the same participant introduces learning effects that can make the second version look faster even without real improvement.

**An evaluation session is not a contest to crown a winning design.** It is a way to reduce uncertainty about usability and guide next decisions with evidence.

## 11. Distinguishing Other Evaluation Methods

| Method | How It Works | Questions It Answers Best |
| --- | --- | --- |
| Task-based usability testing | Participants use a prototype; log outcomes and behavior | Can real users get the job done, and where do they struggle? |
| Heuristic evaluation | Experts inspect UI against established usability principles | Which predictable design flaws should we catch early? |
| Cognitive walkthrough | Evaluators step through as first-time learners | At each step, will newcomers know what to do and recognize results? |
| Interviews | Ask about goals, context, and past experiences | How do users describe needs, expectations, and workflows? |
| Behavioral log analysis | Examine events from a live system | Which paths do real users follow, and where do they drop off? |
| A/B testing | Randomly assign variants in a controlled experiment | Does a change produce a measurable impact on a specific metric? |
| Accessibility evaluation | Combine technical audits, standards, and assistive-tech users | Can people with diverse accessibility needs operate the system? |

These methods support one another. Heuristic reviews catch obvious defects before user sessions; user observation uncovers unexpected behaviors; logs reveal live production patterns; A/B tests require suitable conditions and sample sizes for causal inference.

### 11.1. Accessibility Is Part of Usability

An interface easy to use with a mouse may fail completely with a keyboard or screen reader. When building interactive prototypes, check:

- Focus order and **keyboard-only** operation.
- Labels and input instructions readable by assistive technologies.
- Error messages perceivable without relying solely on color.
- Contrast, touch-target sizing, and text zoom.
- Avoiding unnecessary time limits or losing entered data.

Paper prototypes cannot verify these properties thoroughly. Interactive builds or live systems must be checked with tools and appropriate users under realistic conditions.

## 12. Connections to Computer Science and System Design

### 12.1. An Interface Is a Stateful System

From a programming perspective, a registration flow can have these states:

```text
IDLE -> FILTERING -> READY -> SUBMITTING -> SUCCESS
                                  |           |
                                  |           +-> ERROR -> READY
                                  +-> DISABLED (if class is full)
```

For every state, know:

- What signals does the user see?
- Which actions are allowed?
- What triggers state transitions?
- Which errors can occur?
- What data must survive when going back?

For example, moving from `READY` to `SUBMITTING` requires displaying progress and preventing accidental duplicate requests. However, **disabling a UI button alone cannot protect data integrity**: the server must still validate conditions and handle duplicate requests properly.

### 12.2. Network Latency Shapes User Perception

A database-correct feature with slow responses, missing progress cues, or vague error messages can drive users to click repeatedly or abandon. Observation should therefore cover waiting states, lost connections, seats filling between selection and confirmation, and how the system supports recovery.

Here computer science and HCI converge: **state, consistency, networking, error handling, and UI feedback** jointly determine the same user experience.

### 12.3. Algorithmic Complexity Does Not Capture Total Interaction Cost

A filter query running in milliseconds does not mean users find a class quickly. Task time also depends on navigation structure, wording, choice overload, memory burden, and status visibility.

When optimizing products, evaluate both computational cost and human cognitive/operational cost together.

## 13. Common Pitfalls

| Pitfall | Consequence | Adjustment |
| --- | --- | --- |
| Asking only "Do you like this interface?" | Yields vague opinions with little insight into error causes | Assign goal-driven tasks and observe behavior before asking impressions |
| Dictating every button to click | Hides whether users can discover paths themselves | Frame tasks around desired outcomes |
| Testing only the happy path | Misses bugs in loading, full-class, or invalid-data states | Build and test critical edge states |
| Facilitator rescuing too early | Loses evidence on friction points and self-recovery | Set clear intervention rules and log all assistance |
| Mixing assisted and unassisted completions | Inflates reported success rates | Report each outcome category separately |
| Seeing two errors and claiming "everyone fails here" | Overgeneralizes beyond observed data | State sample, context, and limitations clearly |
| Tweaking colors after observing domain logic confusion | Fails to address root cause | Tie findings back to goals and task flows |
| Using only team members as testers | Insiders already know terminology and flows | Recruit people matching target users |
| Recording real accounts or sensitive data | Creates privacy risks | Use mock accounts, obtain consent, minimize data collection |
| Changing many things without re-testing | Unclear whether revisions helped | Run a follow-up test round with matching criteria |

## 14. Hands-On Exercise: Evaluating a Class Registration Prototype

**Prompt:** Your team has a class registration prototype. Verify whether newcomers can find and enroll in an evening class with open seats.

### Step 1. Define Questions

Write two questions answerable via observation, such as:

- Can newcomers locate the time filter on their own?
- After clicking enroll, do they recognize the final status?

### Step 2. Build the Prototype

Create sketches or a clickable prototype covering at least: class list, class details, confirmation, success, and error/full-class screens. If part of the system is unsimulated, document its scope before testing.

### Step 3. Write a Neutral Scenario

Use the task:

> "You want to study programming in the evening. Find a class with open seats, complete registration, and tell us the schedule you just picked."

Do not tell participants filter names, button locations, or step sequences.

### Step 4. Observe and Log Data

Use this sheet per session:

| Field | What to Record |
| --- | --- |
| Participant ID | P01, P02...; never store real names in analysis logs |
| Device and context | Phone/desktop; notable conditions |
| Outcome | Independent / Assisted / Failed / Not evaluable |
| Time | Consistent start/end timing rule |
| Friction points | Timestamp, action, screen, and quote |
| Assistance count | Exact hint provided |
| Post-task impression | Answer to a defined open question or rating scale |

Follow voluntary consent principles and mock data rules. If target participants are unavailable, practice moderating with fellow learners while explicitly reporting sample limitations.

### Step 5. Extract Two Evidence-Backed Findings

For each finding, record: observation, task impact, causal hypothesis, proposed change, and re-verification plan. Propose edits only after separating observation from speculation.

### Step 6. Revise and Re-Test

Build an updated prototype and re-test the task with suitable users. When comparing rounds, document differences in participants, devices, and interface familiarity. Do not treat small numeric shifts as proof of impact if test conditions were not comparable.

**Deliverable:** a prototype with documented scope, neutral task script, session log sheet, at least two evidence-backed findings, and an updated version with a re-testing plan.

## 15. Knowledge Self-Check

**Q1.** Why can usability be evaluated before a product is finished?

*Hint:* prototypes test layout, wording, and flow hypotheses early; research questions dictate the fidelity needed.

**Q2.** A participant enrolls only after the facilitator points out the filter location. Should this count as "independent completion"?

*Hint:* no; record "assisted completion" along with timestamp and help details so reports do not hide friction.

**Q3.** Why should a conclusion like "users don't understand the button" be stated cautiously?

*Hint:* it is an interpretation. Log exact actions, quotes, and context, then frame a causal hypothesis to test.

**Q4.** Can paper prototypes fully test keyboard navigation and screen reader error announcements?

*Hint:* no; those behaviors require an interactive prototype or built system with real structure and semantics.

**Q5.** If 4 out of 6 testers complete a task, can you conclude the overall product success rate is 66.7%?

*Hint:* no; that is a descriptive statistic of the observed sample, heavily shaped by recruitment, context, and sample size.

**Q6.** Why re-test after modifying a prototype?

*Hint:* design changes are hypotheses; re-testing confirms old issues decreased without introducing new obstacles.

## 16. Key Takeaways

Prototypes put ideas into a testable form; usability evaluation turns "does this design work?" into concrete tasks and observable criteria; observing task execution reveals real user behavior instead of relying on guesswork. Results carry value when you **separate observation from interpretation**, report sample limits honestly, protect participants, and let evidence guide the next design cycle. In software development, functional tests guard program correctness; task observation checks whether real people actually achieve their goals with that program.
