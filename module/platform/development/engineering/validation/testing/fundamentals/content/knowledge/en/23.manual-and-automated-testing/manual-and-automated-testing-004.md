# The Role of Humans in Exploration, Learning, and Experience Evaluation

**Chapter:** Manual and Automated  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain why human judgment, curiosity, and learning remain essential in software testing.
2. Distinguish purposeful exploratory testing from random clicking or strictly following a checklist.
3. Create a charter, defining scope, timebox, and questions to explore for a test session.
4. Observe behavior, form hypotheses, experiment, and adjust testing direction based on new evidence.
5. Evaluate user experience using realistic tasks, observation, and user feedback.
6. Recognize tester biases and mitigate their impact on conclusions.
7. Document evidence clearly enough to reproduce, discuss, and convert into test cases or defect reports.
8. Choose suitable work for manual testing, automation, or a combination of both.
9. Collaborate with users, Product Owners, developers, designers, and domain experts during evaluation.
10. Protect privacy, consent, and accessibility when observing or researching user experience.

## 1. Why Do Humans Still Play a Crucial Role?

Automation can re-run a scenario thousands of times, compare results against expected outcomes, verify data, and alert when a known behavior changes. Yet software is used in richer contexts than a set of assertions can predefine. Users have different goals, habits, knowledge levels, devices, and expectations. A feature can satisfy every technical requirement yet still cause confusion, add unnecessary steps, or leave users unsure what to do next.

For example, a course registration screen might:

- Return HTTP 200.
- Save a registration record matching the schema.
- Send a confirmation email.
- Transition status to CONFIRMED.

All automated checks PASS. However, learners may still not realize they registered successfully because the notice flashes briefly, the course code is hard to find, and the email arrives minutes later without a clear pending status. This is a user experience issue that must be observed in the context of use.

Humans contribute vital capabilities:

- **Discovery:** noticing behaviors, situations, or risks not previously described.
- **Interpretation:** understanding what is meaningful to users in a specific context.
- **Questioning:** uncovering ambiguities, assumptions, and contradictions in requirements.
- **Adaptation:** changing testing direction upon discovering new information.
- **Evaluation:** weighing usefulness, understandability, suitability, and impact.
- **Empathy:** viewing problems from the perspective of different user groups.
- **Synthesizing evidence:** combining feedback, behavior, data, and rules to reach grounded conclusions.

The human role does not diminish automation's value. The two approaches complement each other: humans discover what needs to be known and determine what matters; automation reliably verifies well-understood rules that need repetition.

## 2. Manual, Exploratory, and Automated Testing

These terms are related but not synonymous.

| Approach | Characteristics | Example |
|---|---|---|
| Scripted manual testing | Tester follows predefined steps and compares against expected | Running an account creation checklist |
| Exploratory testing | Learning about the product, designing, and executing experiments concurrently | Trying different ways to search, select, and cancel a course |
| Experience evaluation (UX/usability evaluation) | Observing users perform tasks and assessing understandability and effectiveness | Observing new learners registering for a course |
| Automated testing | Tools execute steps and assertions programmatically | API test verifying enrollment status |
| Hybrid testing | Humans explore, then automate suitable repetitive checks | Finding a fee bug and writing a regression test |

### 2.1. Manual Does Not Equal Exploratory

Someone can execute a scripted manual test without changing steps or investigating further. Conversely, exploratory testing is purposeful: the tester has questions, uses skill to explore, observes outcomes, and adjusts the next step.

### 2.2. Exploration Does Not Mean Random Clicking

Clicking every button without a goal generates plenty of activity but little evidence. A good exploratory session has a scope, hypotheses, risks, notes, and a defined timebox. Testers can pivot flexibly while still knowing what they are learning.

### 2.3. Automation Does Not Replace Experience Evaluation

Automation can check that a message appears, contains a translation key, focus lands on an element, and actions complete within a time limit. Yet whether users understand the message, find the next action, or feel the flow makes sense generally requires human evaluation and representative users.

## 3. Exploratory Mindset: Learning and Testing Simultaneously

In scripted testing, the tester usually knows steps and expected results beforehand. In exploratory testing, part of the understanding of the product forms right during experimentation.

The process is typically iterative:

1. Define a goal or question.
2. Observe the product, requirements, and current behavior.
3. Form a hypothesis about how the system works or where risk lies.
4. Design a small experiment to test the hypothesis.
5. Execute and collect evidence.
6. Interpret results and record what was learned.
7. Choose the next question or update test cases.

~~~mermaid
flowchart TD
    A["Goal / question"] --> B["Observe product and context"]
    B --> C["Form hypothesis"]
    C --> D["Design experiment"]
    D --> E["Execute and collect evidence"]
    E --> F["Interpret and record"]
    F --> G{"More to explore?"}
    G -->|Yes| C
    G -->|No| H["Summarize, test cases, or defects"]
~~~

### 3.1. Stay Curious Yet Disciplined

Testers should ask:

- What happens if users deviate from the main flow?
- Are there unverified assumptions?
- Do first-time users understand labels or instructions?
- What intermediate states might appear while the system processes?
- Are there unconsidered data sets or roles?
- If the network is slow or the user leaves the page, can they resume?

Each question should tie to a risk or goal. There is no need to test every imaginable possibility if the impact is negligible and out of scope.

### 3.2. Distinguish Facts, Hypotheses, and Conclusions

- **Fact:** the participant paused on the schedule selection screen for 40 seconds.
- **Hypothesis:** the "Continue" label does not indicate the next step.
- **Experiment:** ask new users to complete the task without guidance.
- **Result:** three participants looked for another button before selecting "Continue".
- **Bounded conclusion:** the button label and placement may cause confusion among the observed participants; further testing is needed before generalizing.

Do not turn a hypothesis into fact just because it fits the team's initial assumptions.

## 4. Creating a Charter for an Exploratory Testing Session

A charter is a brief description of the goal, scope, and exploration direction. It gives testers freedom to experiment within clear boundaries.

### 4.1. Charter Components

- **Goal:** what to learn or what risk to assess.
- **Target:** feature, flow, role, or component.
- **Scope:** areas tested and out-of-scope parts.
- **Perspective:** new user, frequent user, administrator, or specific group.
- **Exploration direction:** tasks, variations, data, or conditions.
- **Evidence:** what to record.
- **Timebox:** time allocated to the session.
- **Stop criteria:** when goal is met, time expires, or a severe risk requires escalation.

### 4.2. Example Charter

~~~text
Charter: Explore first-time course registration experience

Goal:
  Find friction points or confusion blocking new learners from completing registration.

Target:
  Search courses, view details, select schedule, and confirm registration.

Perspective:
  A learner who has never used the platform before.

Exploration areas:
  Search courses with different keywords.
  Compare schedules.
  Try navigating back and editing selections.
  Observe state when confirmation is slow.

Evidence:
  Steps where participants hesitate, misclicks, questions, and system states.

Timebox:
  45 minutes.

Stop criteria:
  Task completed, time expired, or severe issue encountered.
~~~

### 4.3. A Timebox Is Not a Hard Limit Blocking Critical Findings

Timeboxes prevent endless sessions and make sessions comparable. If a severe risk surfaces, the tester can stop to preserve evidence and report to the right owner. Document the reason for changing the plan.

### 4.4. A Charter Is Not a Test Script

A charter defines where to explore and what to learn, without enforcing a fixed sequence of actions. Testers can change direction when they observe a valuable new situation.

## 5. Directed Exploration Techniques

Several techniques help testers broaden their perspective without random guessing.

### 5.1. User Journey Tour

Follow a task from start to finish:

- Find information.
- Start the action.
- Enter or select data.
- Confirm.
- Track status.
- Handle edits, cancellations, or resumption.

At each step, observe what information users need, system feedback, and the ability to go back.

### 5.2. Role Tour

Try the same feature across different roles:

- New user.
- Frequent user.
- Read-only user.
- Administrator.
- Support staff.
- User from another tenant.

The goal is finding differences in permissions, context, and expectations. Avoid using real accounts or production data unnecessarily.

### 5.3. Data Tour

Vary data to observe behavior:

- Empty, missing, long, or Unicode values.
- Minimum/maximum values.
- Duplicate data.
- Expired data.
- Rare states or unusual relationships.

This technique complements equivalence partitioning and boundary value analysis.

### 5.4. State Tour

Observe behavior when an entity is in different states:

- DRAFT, PENDING, CONFIRMED, CANCELLED.
- Active, locked, expired.
- Paid, reconciling, refunded.

Ask: do users see only permitted actions? Does the system block invalid state transitions? Are intermediate states understandable?

### 5.5. Error and Interruption Tour

Test in a safe environment:

- Slow network or connection loss.
- Page reload or navigating back.
- Session expiration.
- Duplicate requests.
- Dependency errors.
- User closing the tab mid-task.

Observe recoverability, data loss, and state consistency.

### 5.6. Heuristics and Guiding Checklists

Heuristics are prompts for asking questions, not automated conclusion rules:

- **Visibility:** do users know what the system is processing?
- **Feedback:** after an action, is feedback clear enough?
- **Consistency:** do identical behaviors share terminology and feedback?
- **Error recovery:** do users understand how to fix errors and proceed?
- **Control:** can users go back, cancel, or edit when appropriate?
- **Accessibility:** can users with diverse abilities complete the task?
- **Trust:** are status, fees, permissions, and consequences presented transparently?

## 6. What Do Humans Learn from Observation?

Observation exposes gaps between how the design team thinks users will act and how they actually act.

### 6.1. Observe Behavior Rather Than Just Listening to Opinions

Participants might say "easy to use" out of politeness while still taking a long time, misclicking, or needing help. Conversely, someone might say "hard" yet finish fast due to familiarity with the product.

Record:

- Where participants start.
- What they look at or search for.
- Which actions they choose or skip.
- Where they pause, go back, or retry.
- What they ask and how they interpret information.
- Whether the task succeeds.
- Whether facilitator assistance is needed.

### 6.2. Do Not Guess Thoughts from a Single Action

A user pausing for 10 seconds does not necessarily mean the UI is confusing. They might be reading, interrupted, or thinking. Ask neutral follow-up questions after the task or combine observation with interviews.

### 6.3. Separate Observed Behavior from Interpretation

| Observation | Interpretation needing verification |
|---|---|
| User clicked the Back button twice | Maybe they do not know how to edit their choice |
| User skipped the fee section | Maybe fee info is hard to notice |
| User re-entered email three times | Maybe validation or message is unclear |
| User left the page while spinner ran | Maybe they thought the system hung |

Record both columns separately to avoid confusing judgments with facts.

## 7. Evaluating Usability With Realistic Tasks

Usability testing evaluates whether users can achieve goals under specific usage conditions, not merely asking if they like the UI.

### 7.1. Write Neutral Tasks

Tasks should describe the goal without instructing which exact button to press.

Poor example:

> Click the "Register now" button in the bottom right corner, then select Monday's schedule.

Better example:

> You want to join the introductory course and need an evening schedule. Register for a schedule you can attend.

The second task allows observing how users search and decide.

### 7.2. Quantitative Metrics That Can Be Collected

| Metric | Meaning | Caveats |
|---|---|---|
| Task success | Task completion rate | Define clearly: independent completion vs. with assistance |
| Time on task | Completion duration | Affected by context, familiarity, and interruptions |
| Error rate | Errors or wrong actions | Needs a clear counting unit |
| Assistance rate | Level of facilitator help needed | Record type and timing of assistance |
| Abandonment | Drop-off rate | Investigate causes, don't just count |
| Satisfaction | Self-reported satisfaction | Does not replace effectiveness observation |

A single number does not explain the cause. Combine metrics with observations and feedback.

### 7.3. Task Recording Template

~~~text
Participant: P-03
Task: Register for evening course
Result: Completed with assistance
Time: 3 minutes 20 seconds
Observed:
  - Opened schedule filter twice.
  - Did not recognize the "Flexible schedule" label.
  - Asked whether a chosen schedule can be changed later.
Assistance:
  - Facilitator explained the schedule change policy.
Interpretation:
  - Label and info on schedule-change eligibility may be unclear.
Follow-up:
  - Check help text and schedule presentation.
~~~

Participant IDs are pseudonymous research identifiers; avoid unnecessary names or personal information.

### 7.4. Sample Size and Representativeness

A few usability sessions can reveal obvious issues, yet cannot confirm prevalence across the entire user base. Recruit participants matching target groups, experience levels, devices, and accessibility needs. Document sample size, recruitment method, and sample limitations.

## 8. User Interviews and Feedback

Interviews help uncover context and reasons behind behavior. How questions are asked heavily impacts information quality.

### 8.1. Use Open and Neutral Questions

Instead of asking:

- "You found this button hard to find, right?"
- "Do you like the new design?"
- "Would you like us to add feature X?"

Ask:

- "How did you look for the next action?"
- "What did you expect to happen after selecting this item?"
- "When was the last time you encountered a similar situation?"
- "How do you usually accomplish this task?"

### 8.2. Avoid Leading Participants

Do not explain a label's meaning beforehand if the goal is evaluating how users understand it themselves. Neither praise nor criticize an action during the test. Use neutral prompts like "What are you thinking?" when needed, without constantly interrupting the task.

### 8.3. Separate Needs from Proposed Solutions

A user saying "Need a resend email button" may actually want to recover a lost verification link. Find the root need before concluding a specific button must be added.

### 8.4. Capture Conflicting Opinions

One person wants fewer steps; another wants extra confirmation to avoid mistakes. These may represent needs of two distinct groups. Do not treat the majority opinion as the sole rule if a smaller group has accessibility needs or special risks.

## 9. Tester and Observer Biases

Humans can inadvertently look for evidence supporting initial beliefs or interpret behavior through their own experience.

| Bias | Manifestation | Mitigation |
|---|---|---|
| Confirmation bias | Only seeking cases confirming a hypothesis | Actively seek counter-evidence |
| Anchoring | Clinging to the first impression | Record multiple hypotheses before concluding |
| Availability bias | Overweighting recently seen bugs | Prioritize using data and impact |
| Observer effect | Participants alter behavior because they are watched | Explain goal, foster comfort, avoid intervening |
| Leading question | Questions prompting a desired answer | Use open, neutral questions |
| Expert blind spot | Product insiders assume actions are obvious | Observe beginners and real target groups |
| Sampling bias | Selecting only easily accessible participants | Recruit across relevant segments |
| Recency bias | Remembering only the most recent event | Take notes during the session and synthesize systematically |

### 9.1. Actively Seek Disconfirming Evidence

If the hypothesis is "users cannot find the confirm button," check:

- Did users see the button but not understand the consequence?
- Was the button disabled due to unmet conditions?
- Did prior information make them reluctant to proceed?
- Was there a network issue causing the action not to respond?

A strong conclusion considers alternative explanations.

### 9.2. Distinguish Confidence Levels

Record:

- Directly observed items.
- Self-reported participant items.
- Items inferred from system data.
- Unverified hypotheses.
- Items corroborated across multiple sources.

Do not use one individual comment to claim the entire user base faces the same issue.

## 10. Accessibility and User Diversity

Experience varies across people. A flow easy for mouse and large-screen users may be hard for keyboard-only, screen-reader, or mobile users.

### 10.1. Perspectives to Consider

- Beginners vs. frequent users.
- Mobile, tablet, and desktop users.
- Keyboard-only users.
- Screen reader or screen magnification users.
- Slow network connection users.
- Varying levels of technical familiarity.
- Different locales, languages, or timezones.

### 10.2. Do Not Superficially Simulate Disabilities

A blindfolded test or using one hand for a few minutes cannot replace research with users who have actual accessibility needs. Automated tools and heuristics can catch initial issues, while users with relevant lived experience should be consulted when assessing impact.

### 10.3. Observe Without Imposing

Do not assume users must prefer a specific interaction style. Ask what task they need to complete, what barriers arise, and what solutions give them better control.

## 11. Recording Evidence During Exploration Sessions

Exploration is only valuable when what was learned is recorded clearly enough for the team to act on.

### 11.1. Session Log

Record:

- Date, build, environment, and device.
- Charter and timebox.
- Tester or appropriate participant ID.
- Areas explored.
- Key conditions and data.
- Actions attempted.
- Observed results.
- New questions and hypotheses.
- Defects, risks, or test ideas generated.
- What was not checked.

### 11.2. Distinguish Note, Finding, and Defect

- **Note:** record of what happened during the session.
- **Finding:** meaningful insight drawn from one or more pieces of evidence.
- **Test idea:** question or scenario to test next.
- **Defect:** actual behavior failing to meet a confirmed test basis.
- **Usability issue:** friction or difficulty in experience needing evaluation, possibly not yet a technical defect.

Do not turn everything a user dislikes into a defect without an approved requirement or criterion. Nor ignore an issue just because no prior test case existed; log a finding for the team to decide.

### 11.3. Evidence Must Be Sufficient to Reproduce

A finding may require:

- Steps and conditions to reproduce.
- Role and data state.
- Timestamp, locale, and device.
- Authorized screenshots or video.
- Masked request/response or correlation IDs.
- Expected result if a basis exists.
- Actual result.
- Observed frequency and impact.

### 11.4. Avoid Over-Collecting Sensitive Data

Record enough evidence while avoiding collecting passwords, payment details, private content, or unnecessary identifying data. Use test accounts and synthetic data whenever possible.

## 12. From Exploration to Test Cases and Automation

An exploratory session often generates new understanding. Not every discovery needs immediate automation.

### 12.1. Classifying Post-Session Outcomes

| Outcome | Next action |
|---|---|
| Reproducible defect | Create defect report with evidence |
| Unclear rule | Create clarification question for owner |
| Important, repetitive scenario | Write test case with clear expected result |
| Stable, frequently repeated check | Evaluate for automation |
| Experience issue needing deeper insight | Organize research or usability session |
| Untestable risk | Log gap and required conditions |

### 12.2. Criteria Suitable for Automation

Consider automating when:

- Rules and expected results are clear.
- Data and environments are reproducible.
- Behavior needs frequent re-execution.
- Outcomes can be observed with reliable assertions.
- Maintenance cost is lower than repetition benefits.

For example, after exploration establishes the rule "orders must not transition to PAID when the gateway returns DECLINED," the team can write an API/integration test to run on every change.

### 12.3. Keep Humans in the Evaluation Loop

Some activities continue to need human evaluation:

- Content clarity.
- Journey coherence.
- Sense of trust and transparency.
- Findability and navigation clarity.
- Fit with diverse user groups' needs.

Supporting signals like timing, focus, accessibility errors, or UI states can be automated, but those signals should not be mistaken for the whole experience.

### 12.4. Do Not Automate an Ambiguous Rule

If the team has not agreed on what "clear message" means, an assertion checking a fixed string may lock in unreviewed wording. Clarify criteria, consult users or domain specialists, and then select what can be checked automatically.

## 13. Collaboration in Exploratory Sessions

Exploration can be done solo or in groups. Multiple perspectives expose assumptions a single person might overlook.

### 13.1. Pair Testing

Two people explore together:

- One drives the product.
- One observes, takes notes, and asks questions.

Roles can swap so both understand the product. Pair testing helps when workflows are complex, high-risk, or benefit from continuous discussion.

### 13.2. Mob Testing

A group focuses together on an exploration goal. A facilitator keeps scope and time; members take turns proposing hypotheses or driving. Avoid letting the loudest voice dominate all conclusions.

### 13.3. Three Perspectives: Business, Development, and Testing

Product Owner/Business Analyst explains goals and rules; developer clarifies design and technical constraints; tester asks questions, seeks edge cases, and defines evidence. Designers or customer support can add experience perspectives.

### 13.4. Post-Session Debrief

At session end, the group should:

1. Summarize achieved goals and unexplored areas.
2. Share evidence-backed findings.
3. Distinguish defects, open questions, and usability issues.
4. Pick risks to address first.
5. Identify follow-up test cases or research activities.
6. Assign owners and due dates for actions.

## 14. Prioritizing Findings

Not every issue has the same impact. Prioritize by:

- Obstruction of core task completion.
- Number of affected user groups.
- Frequency of occurrence.
- Severity of consequences.
- Users' ability to recover on their own.
- Financial, security, privacy, or compliance risk.
- Likelihood in real-world conditions.

Example:

| Finding | Impact | Priority direction |
|---|---|---|
| Users cannot complete registration | Blocks core task | High |
| Fee notice appears only after confirmation | May erode trust or cause disputes | High |
| Sub-label is confusing but workaround exists to continue | Causes delay and confusion | Medium |
| Spacing between two icons is slightly misaligned | Minor aesthetic impact | Lower |

These are illustrative examples. Accessibility, safety, or privacy issues can carry high priority even when affecting a small group.

## 15. Protecting Participants and Research Data

When observing or interviewing users, the team has a duty to respect their rights and comfort.

### 15.1. Consent and Purpose

- Explain the purpose of the test session.
- State clearly which activities are audio- or video-recorded.
- Obtain proper consent before recording.
- Allow participants to stop or skip questions.
- Do not pressure them to continue.

### 15.2. Data Minimization

- Collect only data needed for the objective.
- Use participant IDs instead of names when possible.
- Mask sensitive info on screenshots and logs.
- Restrict access to recordings.
- Define retention periods and deletion procedures.
- Do not include research data in public reports without permission.

### 15.3. Respect Participants

Evaluate the product, not personal ability. If a participant fails to complete a task, that is evidence about the interaction between user, context, and design. Never mock, blame, or guide too early just to make results look good.

## 16. Common Mistakes in Human-Led Testing

| Poor practice | Consequence | Improvement |
|---|---|---|
| Random actions with no charter | Much activity, few conclusions | Set goal, scope, and timebox |
| Following scripts only | Misses unexpected behavior | Allocate structured exploratory sessions |
| Only asking if users like it | Collects vague opinions without behavioral proof | Use realistic tasks and observation |
| Leading questions | Participants confirm team assumptions | Ask neutral, open questions |
| Tester explains beforehand | Hides issues users encounter alone | Observe first, ask later |
| Testing only with expert accounts | Misses beginner difficulties | Select representative user groups |
| Generalizing from one person | Unfounded conclusions | Note sample limits and gather more evidence |
| Recording interpretations as facts | Hard to verify findings | Separate observation, hypothesis, and conclusion |
| Omitting build or data details | Cannot reproduce issues | Record environment and conditions |
| Automating everything just explored | Brittle tests, high maintenance cost | Automate only stable rules with clear expected results |
| Skipping debrief | Knowledge doesn't turn into action | Summarize and assign follow-ups |
| Recording without consent | Privacy violation | Request consent and minimize data |

## 17. Template for Organizing an Exploratory Session

### 17.1. Before the Session

- Review existing goals and requirements.
- Pick unanswered risks or questions.
- Prepare environment, accounts, and test data.
- Write charter and timebox.
- Identify collectible evidence.
- Check recording consent/permissions if applicable.

### 17.2. During the Session

- Record build, device, locale, and environment conditions.
- Execute tasks per charter.
- Observe and record behavior.
- Test hypotheses with small, controlled changes.
- Log defects, findings, and open questions.
- Preserve reproducible evidence.
- Pivot direction when new information emerges.

### 17.3. After the Session

- Synthesize what was learned.
- Re-verify key findings.
- File defect reports where warranted.
- Convert stable rules into test cases.
- Assess what can be automated.
- Record risks and untested areas.
- Share outcomes with the right owners.

### 17.4. Debrief Template

~~~text
Session: EXP-COURSE-REG-01
Build: test-build-2026.12
Charter: First-time course registration
Timebox: 45 minutes

Explored:
  - Searching courses and selecting schedules.
  - Editing selection before confirmation.
  - Tracking status during slow responses.

Findings:
  - Participants did not notice the pending status.
  - One case clicking confirm twice sent two requests.

Defect candidate:
  - Check idempotency of registration requests.

Question:
  - Are learners allowed to change schedules after confirmation?

Follow-up:
  - Verify schedule-change rules with Product Owner.
  - Create regression test for duplicate requests if defect is confirmed.

Limitations:
  - Observed only new learners on desktop.
~~~

## 18. Practice Exercises

### Exercise 1 — Writing an Exploratory Charter

**Scenario:** A banking app just changed its money transfer flow. Write a 30-minute charter to explore users' understanding of fees, recipients, and transaction status.

**Suggested answer:**

- Goal: find points of confusion or risks of confirming the wrong transaction.
- Scope: entering recipient, amount, viewing fees, confirming, and tracking status.
- Perspective: new and frequent users.
- Direction: new/existing recipients, varying amounts, slow network after confirmation, returning to history.
- Evidence: accurate understanding of recipient, fee, status; misclicks; lookup capability.
- Timebox: 30 minutes.
- Do not use real transactions; use sandbox and test accounts.

### Exercise 2 — Separating Observation and Interpretation

**Scenario:** A participant stares at the payment screen for 15 seconds, scrolls up and down, then asks "Will I be charged immediately?".

Write one observation, one hypothesis, and one follow-up question.

**Suggested answer:**

- Observation: participant paused for 15 seconds, scrolled twice, and asked about charge timing.
- Hypothesis: information about payment timing is unclear.
- Neutral question: "What do you understand will happen after confirming?"
- Do not jump to concluding the user did not read or the UI is definitely confusing.

### Exercise 3 — Selecting What to Automate

**Scenario:** During an exploratory session, the team discovers:

1. Fee formula is wrong for remote addresses.
2. The "Continue" button label makes new users hesitate.
3. Duplicate registration requests create two records.

Classify the follow-up actions.

**Suggested answer:**

- Fee formula: clarify rule, create test cases, and automate unit/API regression.
- Button label: re-evaluate wording with users; localization keys and rendering can be checked automatically, while usability still needs humans.
- Duplicate requests: confirm defect, write integration/API idempotency tests, and optionally add an E2E smoke test.

### Exercise 4 — Reducing Bias

**Scenario:** A tester believes users dislike multi-step workflows. During the test session, the tester repeatedly asks "Do you find this process too long?".

Identify the bias and how to fix it.

**Suggested answer:**

This involves confirmation bias and leading questions. Assign neutral tasks, observe where users pause or drop off, ask "What are your thoughts at this step?", and also look for evidence showing multi-step flows may help them understand or maintain better control.

## 19. Self-Check Questions

**Question 1.** How does exploratory testing differ from random clicking?  
**Answer:** It has a goal, hypotheses, scope, timebox, observation, and recording; the tester learns and adjusts direction purposefully.

**Question 2.** Why does a user completing a task not mean the experience is good?  
**Answer:** They might have needed assistance, taken too long, made wrong actions, or misunderstood status; multiple pieces of evidence must be examined.

**Question 3.** Is a charter a test script?  
**Answer:** No. A charter guides what to explore, while the tester may adjust steps based on what is learned.

**Question 4.** Why separate observation from interpretation?  
**Answer:** To avoid treating hypotheses as facts and allow others to re-evaluate conclusions.

**Question 5.** When should findings from an exploratory session be automated?  
**Answer:** When rules and expected results are clear, data/environments are reproducible, and repeated execution has value.

**Question 6.** Are a few participants enough to claim all users encounter an issue?  
**Answer:** No. Note sample limitations and gather additional appropriate evidence before generalizing.

**Question 7.** Why obtain consent before recording a usability session?  
**Answer:** To respect privacy, keep the purpose transparent, and give participants the right to choose.

## Key Takeaways

Humans bring the ability to explore, learn, interpret context, and evaluate experiences in ways fixed scripts struggle to cover. Purposeful exploratory testing helps testers form hypotheses, experiment, observe, and adapt within a clear charter. Usability evaluation requires realistic tasks, suitable participants, and behavioral observation rather than merely asking whether users like the product.

Separate facts from interpretations, actively seek counter-evidence, document sample limitations, and protect privacy. After each session, turn what was learned into defect reports, clarification questions, test cases, or automation opportunities. Automation fits stable, repetitive rules; humans remain essential for evaluating understandability, suitability, trust, and usefulness in real-world contexts.
