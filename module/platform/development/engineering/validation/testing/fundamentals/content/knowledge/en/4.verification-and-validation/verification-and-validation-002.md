# Validation: Checking Against Intended Use and Real Needs

A feature can pass every test case derived from its specification yet still leave users unable to complete an important task. For instance, an online learning platform lets students submit PDF assignments successfully on a desktop computer with a stable connection, meeting every current acceptance criterion. However, students mostly use smartphones and unstable mobile networks; when the connection drops midway, they do not know whether their submission was received and risk missing deadlines. The system **may be built right according to the chosen specification**, yet the specification or solution itself **does not fully meet real-world usage needs**.

That is why **validation — confirming the product meets usage needs** — is essential. Validation puts users, the jobs they want to accomplish, their operational context, and the consequences of failure at the center. It helps the team avoid merely proving that the software “does what was written” without verifying that “what was written and built actually solves the right problem”.

This lesson belongs to the **Verification and Validation** chapter in the **VALIDATION_TESTING_FUNDAMENTALS** module. Fundamentals covering error, defect, and failure; verification and validation; test levels/types; test case, data, and environment design; manual/automated testing; defect reporting; and risk-based coverage all connect to validation. The focus here is **checking the product against defined needs and intended use**, then turning those findings into evidence-based product decisions.

## Learning Objectives

After this lesson, you can:

1. Explain what validation is, distinguish it from verification, and state why a product can pass verification while failing validation.
2. Identify **relevant users, intended use, core tasks, context, and real-world constraints** before designing validation checks.
3. Write **value hypotheses**, **success criteria**, and **test oracles** suited to validation; distinguish interaction metrics from outcomes users actually achieve.
4. Select evidence from prototypes, surveys/interviews, task observations, usability tests, UAT, pilots, or operational data appropriate to the risk.
5. Prepare representative environments, data, and participant samples; recognize limitations regarding bias, sampling skew, and conclusion confidence.
6. Make **pass/fail/need-more-evidence** decisions, link findings to requirements and test cases, and assess residual risks.

## 1. What Is Validation and What Standard Defines “Right”?

**Validation** is the activity of evaluating a product or solution to see whether it meets **stakeholder needs and intended use** in a defined context. A practical phrasing is:

> **“Are we building a product that fits real needs?”**

“Fit” does not simply mean someone can click a button or an API returns a success code. Depending on the product, it also encompasses task completion, understanding the outcome, usability in a real environment, sufficient reliability, safety, data protection, accessibility, and delivering the desired value.

To draw a conclusion, three groups of questions must be answered:

- **Right for whom?** End users, buyers, operations staff, administrators, groups facing accessibility barriers, compliance owners, or indirectly affected parties.
- **Right for what?** Tasks, goals, problems to solve, and desired outcomes for each group.
- **Right under what conditions?** Devices, connectivity, proficiency, frequency, time pressure, data, real working environment, and abnormal conditions that may occur.

### 1.1. Distinguishing Validation from Verification

| Perspective | **Verification** | **Validation** |
| --- | --- | --- |
| Core question | Does the work product conform to specified requirements/specifications? | Does the solution serve the real needs and intended use? |
| Evaluation baseline | Specifications, designs, API contracts, approved rules, technical criteria | Real needs, user/business goals, context, risks, and success criteria |
| Example of a true statement | The API accepts PDFs up to 20 MiB and returns a link per contract | Students can submit assignments on time and know for sure their submission was received on the device they normally use |
| Evaluation target | Requirements, designs, code, configurations, features against technical standards | Product/solution in relation to the work and context it must serve |
| Common evidence | Document reviews, static analysis, unit/API/integration tests, expected–actual checks | Needs research, prototype testing, task observation, real-context acceptance, pilots, feedback, and operational results |
| Risk if missing | May implement what was agreed incorrectly | May very accurately implement an unsuitable solution |

The two activities are **complementary**, not mutually exclusive. A single test can simultaneously provide evidence for both if it has **two clear oracle perspectives**: checking against the specification for verification and checking against the task/usage goal for validation.

For example: the system returning “Upload successful” and creating a record per the API contract is verification evidence. A student understanding that **the assignment was received and can be graded**, finding their submitted copy, and completing the task under typical network conditions is validation evidence.

**Do not equate validation with running tests at the end of a project, nor with UAT.** Validation can start when there is only an idea or prototype, continue across versions, user trials, acceptance, and live operations. UAT is an activity that can support validation, but an acceptance session following pre-written scripts does not automatically prove all real-world needs have been met.

### 1.2. A Product “True to Spec” Can Still Miss the Need

Suppose the current specification only contains three items:

1. On supported desktop browsers, a logged-in user can submit a PDF up to 20 MiB.
2. The server stores the file successfully and returns a request ID and access link.
3. The interface displays a confirmation once the server has saved the file.

All test cases per specification PASS. However, usage research shows most target students submit on their phones while commuting; file selection is awkward, network drops force restarting from scratch, and the confirmation notice is hard to find when returning to the app. These issues may be **unspecified need gaps**, rather than automatically being defects against the existing desktop contract.

Validation uncovers these gaps, collects evidence, and proposes changes to requirements or design. Once new requirements are approved, the team continues using verification to check that the implementation follows the new requirements.

## 2. Starting Point: Users, Intended Use, and Context

You cannot confirm “the product is useful” without defining **useful to whom and for what**. Buyers' needs may differ from daily users'; administrators differ from end users; users on stable networks differ from users facing frequent disconnections.

### 2.1. Identifying Stakeholders and Relevant Users

| Group | Possible Goals on a Learning Platform | Risk if Overlooked |
| --- | --- | --- |
| **Students** | Understand lessons, complete work, submit on time, see reliable status | Hard-to-use design, lost effort, or missed deadlines |
| **Instructors** | Receive the right submissions, grade, give feedback, and track progress | Missing data, wrong submission versions, extra manual work |
| **Admin / Operations** | Manage permissions, support students, monitor incidents, recover data | Unable to resolve errors, hard to reconcile |
| **Training organization** | Ensure learning outcomes, service quality, and compliance | Good metrics while educational goals fail |
| **Groups with accessibility needs** | Use via keyboard, assistive tech, captions, or suitable options | Excluded from learning flows even though core features run properly |

This list is an **analytical prompt**, not a rigid checklist identical for every system. Always verify whom the product actually serves, who decides criteria, who is impacted, and whether needs conflict across groups.

### 2.2. Describing Intended Use via Tasks and Outcomes

Saying “students want an easy-to-tap submit button” describes part of a solution. Saying “students need to submit the right version before the deadline and receive proof of submission” describes a **job outcome**. Validation starts better from the second statement.

A useful description template:

> **[User group]** needs to **[complete task/outcome]** in **[context]**, under **[constraints or risks]**, in order to achieve **[value/purpose]**.

Example:

> **Students whose primary device is a smartphone** need to **submit the right assignment file and confirm the system received it** under **potentially unstable connectivity near deadlines**, in order to **avoid losing academic credit due to interaction or network failures**.

The template separates the **need** from a specific **solution**. The solution could be progress indicators, resumable uploads, draft saving, server-side status confirmation, or offline guidance; it must be tested rather than assuming a “Retry Upload” button is the best answer.

### 2.3. Clarifying the Context of Use

| Aspect | Discovery Questions | Example |
| --- | --- | --- |
| **Devices and tools** | What phones, laptops, keyboards, or assistive tech do users actually use? | Low-end phones, small screens |
| **Network and infrastructure** | Is connectivity weak, intermittent, expensive, blocked, or data-capped? | Spotty 4G while commuting |
| **Timing** | Does the task happen normally or close to hard deadlines? | Submitting in the last 10 minutes |
| **Frequency and experience** | Do users do this daily or for the first time? | New students unfamiliar with “file selected” vs. “submitted” |
| **Physical environment** | Is there noise, bright light, interruptions, or multitasking? | Quick actions on a bus |
| **Language and accessibility** | Are wording, font sizes, messages, and controls understandable/operable? | Icon-only buttons, screen reader silent on status changes |
| **Consequences of error** | Does a mistake cause lost money, lost data, wrong grades, or safety risks? | Student believes work was submitted when no record exists |

A test case run solely on a QA machine with stable internet may test functionality very well, yet **not represent** the conditions target users face. Context representativeness is a key condition for interpreting validation evidence.

### 2.4. Separating Stated Needs from Observed Needs

Interviews often yield statements like “I want fewer clicks.” Observation may reveal users are mainly anxious because they **do not know whether submission succeeded**; cutting one click will not fix that anxiety.

Combine at least two forms of evidence whenever possible:

- **Qualitative:** users describing difficulties, how they make decisions, why they abandon tasks, observed behaviors.
- **Quantitative:** task completion rate, retries, duration, lost-submission rate, error events; accompanied by measurement definitions and sample scope.

Never treat a single isolated opinion as proof that “all users want this” or click counts as a complete measure of value.

## 3. From Needs to Testable Hypotheses and Success Criteria

Validation should not stop at “users seem to like it.” Evaluations must be designed to know **which hypothesis is supported by which evidence**.

### 3.1. Writing Testable Hypotheses

One way to frame it:

> If **[solution/change]** is introduced for **[user group]** in **[context]**, then **[meaningful outcome]** will improve according to **[agreed metric and threshold]**, because **[assumed mechanism]**.

Hypothetical example:

> If the app displays clear upload status and supports resuming after network drops, mobile students will complete submissions accurately and restart less often under weak connections.

Each part must be checked: how often do users actually hit this situation, does the feature solve it, and does it introduce new harms like duplicate submissions or false confirmations?

### 3.2. Choosing “Pass” Criteria Tied to Purpose, Not Just Screen Activity

| Signal Layer | Question | Possible Metrics | Limitations |
| --- | --- | --- | --- |
| **Feature availability** | Can users start and send a request? | Button works, API responds, file received | Does not prove users completed the task properly |
| **Effectiveness** | Do users achieve the goal accurately? | Rate of submitting the right file and getting a completed record | Needs an oracle for “right submission” and server verification |
| **Efficiency** | How much time and effort is required? | Duration, retry counts, support requests | Faster does not guarantee more reliable |
| **Understandability & trust** | Do users understand status and know what to do next? | Accurate “submitted / not submitted” answer, post-task interview | Self-reporting does not replace observation |
| **Accessibility** | Can assistive-tech users complete the task? | Keyboard/screen-reader task completion, blocking issues | Requires suitable participants, tools, and criteria |
| **Business / learning outcome** | Does the product deliver final value? | Valid submission rate, dispute count, learning outcomes | Influenced by many factors outside the UI |
| **Safety & privacy** | Does the solution cause unacceptable harm? | No exposure of others' files; no false confirmations | Requires dedicated security/reliability checks |

When setting targets, specify **who**, **conditions**, **sample**, **measurement method**, **threshold**, **timeframe**, and **decision owner**. Thresholds must stem from project goals or applicable standards; there is no universal default like 80% or 95% right for every validation exercise.

**Illustrative criteria** for a small-scale internal trial:

- Given defined trial tasks and representative participants, **at least 9/10 people** complete submitting the right file without direct assistance.
- **All 10/10 people** correctly identify the “recorded by server” or “not finished submitting” state in staged scenarios; because false status messages carry high consequences, this is a strict control condition for the trial round.
- Zero instances of **displaying submission success when the server has not saved the file** across trial scenarios.
- Every failure provides enough information for users to know whether to resume, retry, or contact support.

These thresholds are **examples for learning how to write measurable criteria only**, not industry standards. Achieving 9/10 completions only tells us the result for **those 10 people and tested conditions**; we cannot extrapolate that 90% of all students will succeed or that rare bug probability is zero.

### 3.3. Where Do Test Oracles Come From in Validation?

An **oracle** is the basis for distinguishing acceptable from unacceptable outcomes. In validation, oracles are not limited to current feature docs and can include:

- Intended use and job outcomes confirmed with stakeholders and users.
- End-to-end task completion criteria approved **before** evaluation.
- Applicable constraints on quality, access permissions, accessibility, safety, and regulations.
- Agreed experience and quality thresholds derived from research, operational data, or business needs.

Measured results **do not automatically become an oracle**. For example, users waiting 35 seconds does not mean “the standard time is 35 seconds”; you need a goal or criterion to interpret it. If what is acceptable has not been agreed upon, describe the observation, note the gap, and ask an authorized stakeholder to decide; do not hastily label the product “pass” or “wrong”.

## 4. Common Validation Methods

No single technique fits all product types. Choose evaluation methods based on **solution maturity, questions to answer, risks, and access to real users/contexts**.

| Method | When Useful | Type of Evidence | Limitations to Remember |
| --- | --- | --- | --- |
| **User / stakeholder interviews** | Exploring goals, barriers, and current practices | Stated needs, scenarios, consequences, user vocabulary | “Saying they want it” does not ensure “they will use it”; recall bias |
| **Observing current workflows** | When replacing an existing way of working | Real tasks, steps, workarounds, dependencies | Needs consent and privacy protection; context sample may be narrow |
| **Concept / prototype review** | Before coding or during major redesigns | Comprehension, how users predict functionality, early friction | Prototypes lack full behavior, performance, or real integrations |
| **Task-based usability testing** | Evaluating whether users can achieve goals with the UI | Completion rates, interaction errors, duration, friction points, think-alouds | Small samples are good for finding issues, not statistical generalization |
| **UAT – User Acceptance Testing** | When business/user reps evaluate the solution against agreed criteria | Business scenario execution results, sign-off / open issues | Easily degenerates into verifying scripted steps if real context is missing |
| **Controlled pilot / beta** | After a relatively complete build, before broad rollout | Real-world data, feedback, incidents, usage outside the lab | Needs risk management, security, support, and stop/rollback criteria |
| **Operational data / analytics** | Once real users exist or during continuous improvement | Completion rates, errors, drop-off events, support tickets, trends | Correlation does not prove causation; metrics must be clearly defined |
| **Comparative / A-B experiments** | With sufficient sample size to measure a change's impact under control | Pre-defined metric differences, uncertainty bounds | Needs rigorous design, user safeguards, and guardrail metrics |

A validation activity **can be static or dynamic**, depending on the method. Reviewing prototypes/needs documents before coding helps validate solution direction. Observing users interact with running software collects dynamic evidence. Do not restrict validation to “running the app to see if it PASSes”.

### 4.1. Usability Testing: Validating Tasks, Not Instructing Button Clicks

A good task describes the **goal**:

> “You just finished your assignment and need to submit it before 21:00. Use this phone to submit the provided file and tell us whether you are certain the submission was received.”

Do not instruct:

> “Open the Assignments tab, tap Submit, pick the PDF, tap Confirm, and point to the green banner.”

The second prompt reveals the flow participants are supposed to discover themselves, destroying the value of observing navigation and status comprehension.

Observers should record:

1. Did the participant find the submission area on their own?
2. Did they pick the right file and complete the server-side record?
3. When the network dropped, what recovery step did the user understand and perform?
4. How did the user explain the “submitted” status?
5. Where did they hesitate, backtrack, misclick, or need assistance?

Keep task instructions consistent across participants; avoid facilitators hinting at buttons or praising/criticizing during observation. Subjective feedback helps explain behavior, but the core lies in **task outcomes and actual observations**.

### 4.2. UAT: Setting Acceptance Criteria in a Business Context

For instance, school representatives confirm that a valid submission must have:

- The right student, right assignment, right class.
- The final file version confirmed by the user.
- Consistent submission timestamp and status saved.
- Instructors able to retrieve the right submission according to granted permissions.
- Clearly defined handling for network drops / deadlines.

UAT can simulate business cases using near-real test data and authorized evaluators. However, if business reps only run a successful desktop script, the team should still add validation with mobile users, flaky connections, and accessibility needs if those contexts are critical.

### 4.3. Pilots and Real-World Data

Controlled pilots reveal behaviors hard to simulate: users returning multiple times, multiple assignments sharing a deadline, switching devices, or connections dropping right at cutoff. You need **participant scope, stop criteria, support channels, data protection, recovery plans**, and a decision owner defined upfront.

Never randomly roll out changes directly affecting grades or real data without proper safeguards. When running A/B tests, do not optimize purely for “Submit button taps”; a flow causing users to tap more often while creating bad submissions can boost click metrics while harming the primary goal.

## 5. An End-to-End Validation Process

~~~mermaid
flowchart TD
    A["Identify user groups and intended use"] --> B["Describe context, risks, and hypotheses"]
    B --> C["Select success criteria and oracle sources"]
    C --> D["Design activities, sample, data, and environment"]
    D --> E["Observe / collect evidence"]
    E --> F["Check against goals, assess discrepancies"]
    F --> G{"Evidence sufficient and suitable?"}
    G -- "No" --> H["Add research or clarify criteria"]
    H --> C
    G -- "Yes" --> I["Decide: pass, improve, limit scope, or reject"]
    I --> J["Update requirements, test cases, track risks"]
~~~

### Step 1: Pick the Decision Question

“Is our app good?” is too broad. Replace with:

> “Can students accurately submit a PDF before the deadline and verify the result on a smartphone, even if connectivity drops once during upload?”

A concrete question defines the measurement and scopes the effort. If there are multiple goals, split them into questions tied to specific users and risks, then synthesize.

### Step 2: Identify Representative Users and Conditions

Do not recruit all participants from the dev team who already know the interface. Identify **new students**, experienced platform users, users across devices, and assistive-tech users where relevant.

Document:

- Task-relevant traits (experience, device, connectivity), avoiding unnecessary personal data collection.
- Rationale for choosing each group and who is **not represented**.
- Differences between lab trials and real-world use.
- Specific risks: deadlines, lost work, exposed submissions, wrong viewing permissions.

### Step 3: Lock Down Hypotheses and Criteria Before Observing

Example: “Users understand submission status and complete the task even on flaky networks.” Define clearly what **completion** means, how evidence is scored, and what counts as failure. If thresholds are altered after seeing data, state the reason and separate exploratory analysis from pre-registered criteria.

### Step 4: Prepare Data, Environment, and Observation Tools

For example, prepare a mock assignment, two PDFs with different content but similar names, test student accounts, test instructor access, throttled network profiles, a reliable clock, and a mechanism to inspect server records. Ensure tests do not send real grades, affect real students, or collect unnecessary secrets.

Distinguish observation points:

| What Needs Understanding | Appropriate Measurement Point |
| --- | --- |
| Whether the user believes they submitted | User's stated answer and subsequent behavior |
| Whether the submission was actually received | Server storage state, submission ID, timestamp |
| Whether the right file was submitted | Compare stored file against expected fixture |
| What impact a network drop had | Retry count, post-recovery state, whether data was lost/duplicated |
| Whether the experience meets the goal | Task completion rate, observed issues, level of assistance needed |

Do not measure only UI banners: the UI might report success when no record exists, or the record might be right while the user assumes failure and double-submits. Validation requires **both system outcomes and how users understand/conclude the task**.

### Step 5: Execute Consistently

Provide the scenario, goal, and data; do not teach steps unless the scenario specifically evaluates training/onboarding. Observe and record:

- Key milestones: start, file selection, send, network drop, recovery, status check.
- Success, failure, needing help, or abandonment; agree on definitions beforehand.
- Unexpected deviations; do not force every new observation into pre-prepared questions.
- Confidence context: participant count, devices, network, build version, experimental limitations.

### Step 6: Compare Evidence Against Purpose

Do not merely count pass/fail; ask **why**, **who is affected**, **what are the consequences**, and **whether the test is representative**. Distinguish three finding types:

1. **Defect against current requirements:** e.g., server fails to save the file even though the spec requires saving before confirmation.
2. **Need / solution gap:** spec only supports desktop while target users need mobile submission.
3. **Evidence gap:** no assistive-tech users tested or no ultra-weak network tested; cannot draw conclusions for that group/context yet.

Each type drives a different action: log and fix a bug, update requirements/design after approval, or run additional research/testing.

### Step 7: Decide and Re-Evaluate

A sound decision states **scope, evidence, residual risks, mitigation/next steps, and approvers**. Validation is an iterative learning loop: when new needs emerge, requirements change, code is updated, and verification must run before re-testing with users.

## 6. End-to-End Example: Validating Mobile Assignment Submission

Suppose a product team builds an assignment submission feature for an online class. Current technical specification:

- Logged-in students can select a PDF up to **20 MiB**.
- Upon receiving and storing the file, the server generates a **submission ID** and records the timestamp.
- The UI displays a confirmation banner after receiving a success response from the server.
- The desktop flow on supported browsers is the agreed acceptance testing scope.

Those requirements suffice for desktop-scoped **verification**. Research shows the target student group frequently submits via **smartphones** and can face **unstable connections near deadlines**. That context demands additional **validation**.

### 6.1. Task and Hypothesis

**Purpose:** students submit the right work without losing effort and can independently confirm submission status.

**Testable hypothesis:** with a redesigned flow showing clear status and an appropriate resume mechanism, most representative students will complete mobile submissions and interpret the result accurately even after a single network interruption.

**Illustrative trial conditions:** supported mobile device, 8 MiB test PDF, student account with no prior submission, assignment due in 30 minutes, network throttled with a scripted drop during upload. Clock and server results observed independently.

**Learning-round trial criteria** (defined before the session): at least 9/10 participants complete accurate submission without direct help; zero participants misread “submitted successfully” when real data is not yet persisted across trials; unsuccessful cases must still identify the next recovery step. These are illustrative criteria for a small study round and **not a statistical estimate of the entire population**.

### 6.2. Designing the Validation Session

| Component | Illustrative Design |
| --- | --- |
| **Evaluation target** | Students' ability to submit correctly and verify submission under mobile, interrupted-network conditions |
| **Participants** | 10 trial students mixing new and returning users, selected by relevant usage traits |
| **Conditions / context** | Target smartphones, throttled network, open mock assignment, 8 MiB file, dedicated test accounts |
| **Assigned task** | “Please submit this assignment and tell us whether you can confirm it was successfully received.” |
| **System fault injection** | Scripted disconnection during upload, followed by recovery; standardized across the cohort |
| **Human observation** | How they locate submission, retry actions, hesitation points, how they verify outcome, help needed |
| **Technical observation** | Submission ID, server file and timestamp, request counts, duplicate or incomplete records |
| **Oracle** | Task passes when the right submission is saved and participant understands status accurately; pre-agreed trial thresholds |
| **Analysis** | Per-person/per-case results, friction points, group impacts, and evidence confidence |

### 6.3. Hypothetical Results and Interpretation

Suppose a 10-person round yields:

| Hypothetical Observation | Count | Takeaway Within Trial Scope |
| --- | ---: | --- |
| Submitted right file, no help needed | **7/10** | Below the illustrative 9/10 criterion for this round |
| Right submission after facilitator help | **2/10** | Task is achievable but hard to complete independently |
| Failed to create submission | **1/10** | Unfinished case requiring investigation |
| Misidentified “received by server” status | **3/10** | Uncovered a status comprehension issue |

Table categories are not necessarily mutually exclusive: one person might submit the right file yet misread status at another step. Use per-participant data to avoid double-counting errors.

**Valid conclusion:** under trial conditions, the independent-completion criterion was not met; interaction/status issues must be analyzed and improved before claiming the flow supports this user group well. These observations do not prove “30% of all students always misinterpret it”, nor do they pinpoint whether the root cause is UI, API, configuration, or how throttling was simulated.

### 6.4. Separating Validation and Verification Conclusions in the Same Example

| Finding | Verification Question | Validation Question | Next Action |
| --- | --- | --- | --- |
| Server receives 8 MiB, creates valid submission ID and timestamp | Matches API contract? **Yes** if all criteria pass | Does the student know they submitted the right thing? **Needs observation** | Keep technical regression; continue UI/status research |
| On weak networks, students must restart upload repeatedly | If contract only covers desktop, is it necessarily a violation? **Insufficient basis** | Does it fit target users' device/network context? **Signs of poor fit** | Discuss new retry/status requirements, prioritize by risk |
| UI shows “Submitted” even when server did not save | If contract requires saving before confirmation, **verification FAIL** | User receives false info and risks missing deadline, so **validation also has a severe issue** | Log defect, prioritize fix, and retest from both angles |
| Screen-reader student misses status banner | If no accessibility requirement existed, technical oracle is unclear and needs clarification | Usability goal for users needing assistive tech is unmet | Add approved accessibility requirements; evaluate with appropriate users/tools |

Never label a newly observed issue a “bug against locked requirements” before checking the baseline. Conversely, never ignore a real-world need just because current docs omit it; validation is precisely how you generate evidence to **adjust the product and evaluation baseline**.

### 6.5. Turning Validation Findings into New Requirements and Test Cases

Suppose after reviewing evidence, the product owner approves additional requirements:

- **REQ-SUB-11:** When an upload is interrupted, the app must display a clear incomplete status and supported recovery action.
- **REQ-SUB-12:** Only display “Submitted successfully” when the server confirms persistence and returns a valid ID.
- **REQ-SUB-13:** Learners can open submission history to verify their own submission ID, filename, timestamp, and status.
- **REQ-SUB-14:** Submission-related statuses must be exposed through mechanisms compatible with assistive technologies across agreed devices/environments.

These are **illustrative post-decision requirements**, not universal defaults for every system.

From them, verification checks are created:

| Test ID | Condition / Action | Technical Expectation per New Requirement | Related Validation Evidence |
| --- | --- | --- | --- |
| **TC-11** | Uploading, inject scripted network drop | No false confirmation; shows status and recovery option | User understands how to resume |
| **TC-12** | Server intentionally fails to persist | UI does not show “Submitted successfully” | User is not misled into thinking submission finished |
| **TC-13** | Submit successfully, reopen history | Shows accurate record under valid permissions | User can independently locate submission proof |
| **TC-14** | Use keyboard/screen reader, trigger submission states | Announcements and controls are accessible per approved criteria | Participants with relevant needs complete the task |

After fixes, run **verification** to ensure new requirements are implemented properly; run **re-validation** to check whether changes actually resolve the observed user problem. Without the second step, a team might ship a technically sound retry mechanism that remains confusing or awkward to use.

## 7. Validation Needs the Right People and Right Context

### 7.1. Sample Based on Risk, Not Convenience

A common mistake is pulling in coworkers familiar with the product to “see if it works.” They have different knowledge and incentives than real users. When selecting:

- Identify groups that must be served, especially those bearing **high failure consequences**.
- Select people with relevant experience, devices, and usage conditions for the scenario.
- Include critical edge contexts: weak networks, newcomers, interrupted journeys, assistive tech where relevant.
- Document who was not tested; do not generalize to groups absent from the study.

**Participant count** depends on the goal. A handful of qualitative usability sessions can catch interface issues early; estimating population success rates requires proper sampling design, sample size, and statistical analysis. Never apply a rigid “5 users is enough” rule to every goal and risk level.

### 7.2. Distinguishing Lab, Simulated Environments, and Real Context

| Context | Advantages | Limitations When Concluding |
| --- | --- | --- |
| **Controlled lab** | Reproducible tasks, easy observation, reduced confounding noise | May lack real time pressure, social distractions, real networks and devices |
| **Realistic simulation** | Approximates network, device, load, and data conditions | Simulation models may miss real-world anomalies |
| **Users' real workplace** | Rich context, exposes real workarounds and interruptions | Hard to standardize, privacy limits, limited control over side effects |
| **Monitored pilot** | Real behaviors and consequences over time | Requires scope limits, support, rollback capability, and risk management |

Choose the setting so evidence answers the decision question. A good lab trial can uncover usability defects, yet does not prove the system will hold up under all production conditions.

### 7.3. Protecting Participants and Data

Conduct evaluations with **clear collection purpose and scope**, obtain consent when required, use test or sanitized data, limit excessive screen/private recording, and restrict result access. For financial, medical, or safety-critical products, never expose participants to real harm just to “represent real usage conditions”.

Watch for **power bias** when participants are employees, students, or dependent on test organizers: they may give positive answers to please facilitators. Encourage honest feedback and explain that you are evaluating **the product, not the participant's ability**.

## 8. Recording Observations and Drawing Conclusions

### 8.1. Separating Facts, Interpretations, and Actions

A solid validation record cleanly separates:

| Information Level | Example |
| --- | --- |
| **Observed fact** | Out of 10 participants, 3 could not independently determine submission status after network recovery |
| **Participant quote** | “I saw the button change color so I thought it went through” |
| **Explanatory hypothesis** | Current visual cue may be misread as server persistence confirmation |
| **Consequence / risk** | Students may stop retrying when work has not actually been submitted |
| **Verification / follow-up proposal** | Design status messaging distinguishing “uploading”, “incomplete”, and “recorded”, then retest |

Do not turn the hypothesis “users got confused by button color” into a causal conclusion without further verification. Nor should you ignore the problem simply because the system threw no exception.

### 8.2. Reasonable Evaluation Labels

There is no single status taxonomy across all validation processes. You can define:

- **Met agreed criteria:** evidence shows all criteria for the evaluated group/context are satisfied within stated study limits.
- **Not met:** one or more mandatory criteria failed under valid evaluation conditions.
- **Insufficient evidence:** data, participants, environment, or oracle are insufficient to decide.
- **Blocked:** evaluation could not run due to missing prerequisites like prototype, accounts, environment, or required access.

These labels can map to test case PASS/FAIL/BLOCKED/INCONCLUSIVE, yet a **product-level validation decision** must synthesize multiple observations and risks. A passing test case does not automatically mean all usage needs are validated.

### 8.3. Simple Validation Record Template

~~~text
Evaluation ID: VAL-SUBMIT-MOBILE-01
Purpose: mobile students submit the right work and clearly see submission status
Target users: target students, both new and experienced with the system
Context: smartphone, single network interruption, assignment open before deadline
Version: prototype/build and execution date explicitly recorded
Task: submit 8 MiB test PDF, confirm submission status
Criteria: at least 9/10 independent completions; zero false server-data confirmations
Observed: 7/10 independent completions; 3/10 misread status at a milestone
Conclusion: DID NOT MEET illustrative criteria in this trial round
Limits: 10-person sample, one device group, one disconnection scenario
Actions: investigate root cause, design solution, review with product,
         implement/test, then re-validate with representative group
~~~

Records should link to supporting artifacts (notes, metrics, logs, or permitted recordings) while separating participant identities from published findings.

## 9. Risk and Coverage in Validation

Not every journey or user group faces equal failure consequences. Use **likelihood and impact** to decide where to validate deeply.

| Risk to Intended Use | Likelihood / Context to Explore | Potential Consequence | Validation Evidence Priority |
| --- | --- | --- | --- |
| Believing work was submitted when server did not record it | Weak network, unclear banner, near deadline | Missed submission, lost grade, disputes | Very high; test status comprehension and server records |
| Users cannot locate submission area | New students, small screens | Core task not completed | High; unguided task-based usability testing |
| Screen reader misses submission result | Assistive-tech users | Cannot independently confirm outcome | High; accessibility evaluation within target group |
| Slow upload during peak hours | Concurrent submissions near cutoff | Late submission, abandonment, support overload | High; combine technical load tests with real behavior |
| Minor decorative icon misalignment | Specific devices/resolutions | Mainly cosmetic if not misleading | Prioritize by actual impact |

Risk analysis guides **participant and scenario sampling**; technical testing controls mechanism correctness; validation assesses goal achievement. For example, API performance testing may reveal high p95 latency; observing learners tells you **whether that delay actually prevents on-time submission**. Both are needed for consequence-based decisions.

### 9.1. Need Coverage, Not Just Code Coverage

A tracking table can include:

| Need / Context Group | Validation Check | Current Evidence | Gaps |
| --- | --- | --- | --- |
| Desktop students, stable network | Submit right file scenario, check record | Evaluated within defined scope | Does not represent interrupted networks |
| Mobile students, unstable network | Interrupted submission task | Hypothetical 10-person round exists | Needs improvement, re-trial, more devices |
| Screen-reader users | Submit, recognize status, check history | Not yet evaluated | Open risk; needs participants and suitable criteria |
| Instructors grading right work | Retrieve right submission per permissions | API/integration tests may exist | Need to evaluate real grading workflow efficiency |
| Near deadline, high load | Load simulation and task acceptance | No data yet | Unverified risk |

An “80% tests PASS” metric does not tell you whether critical groups were represented. Reports should state **which needs have evidence, how strong that evidence is, which risks remain untested, and who owns the decision**.

### 9.2. When Goals Conflict

For example, operations wants small file size caps to cut costs, while learners need to submit high-resolution multi-image assignments. Or the institution wants multi-step identity verification to prevent cheating, while assistive-tech users struggle with that workflow.

Validation does not automatically pick one side. It provides **evidence on value, barriers, and consequences of each option**, helping authorized owners decide scope, priorities, exceptions, and alternatives. Mandatory safety, security, accessibility, or compliance requirements must never be traded away merely for an average satisfaction score.

## 10. Common Pitfalls in Validation

| Mistake | Why It Weakens Conclusions | Remedy |
| --- | --- | --- |
| “All API tests PASS, so users will be happy” | Technical contract compliance does not prove usefulness in usage context | Assign tasks and evaluate with target groups |
| “PO signed UAT, so all user groups can use it” | Signer may represent only one group or scripted path | Add research for affected groups and untested contexts |
| “Users said they liked it, so the feature succeeded” | Stated opinion can diverge from behavior; social desirability bias | Observe tasks, measure outcomes, and probe reasons |
| “Higher click rate means more value” | Clicks can rise from confusion or repeated retries | Measure goal completion, errors, and side-effect harms |
| “8/10 trial users succeeded so 80% of all users will succeed” | Small/non-random samples cannot generalize | Interpret within scope; design quantitative studies if needed |
| “Validation only happens after coding finishes” | Need flaws can be caught early in prototypes | Evaluate from ideation, requirements, and design to operations |
| “A failed test is definitely a code bug” | Cause may be requirements, UX, data, environment, or setup | Separate observations, hypotheses, and root-cause analysis |
| “No complaints means no problems” | Users may abandon, not know how to report, or use workarounds | Observe behavior, analyze drop-offs and support channels |
| “Good A/B numbers are enough to ship” | May miss harm to subgroups or long-term effects | Set guardrails on permissions, quality, safety, and subgroup analysis |

## 11. Practice Exercise: Telemedicine Appointment App

A telemedicine booking app is specified as follows:

- Registered users can select a doctor and an available time slot.
- Upon confirming, the server creates an appointment and sends an in-app notification.
- Functional tests show appointments are created accurately, without double-booking, and notifications appear per contract.

However, target users include elderly patients who mainly use smartphones and sometimes rely on relatives for help. Several cannot tell “appointment requested” apart from “doctor confirmed”, or cannot find instructions to join the video call when it is time.

**Tasks:**

1. Explain why passing verification is not enough to conclude validation passed.
2. Write **two intended-use statements** following “who – does what – in what context – for what outcome”.
3. Propose **three validation tasks** and observation points without pre-guiding steps.
4. Distinguish a **defect violating current requirements** from an **unspecified need gap**.
5. List two limitations that could weaken conclusions and how to gather additional evidence.

### Guided Solution

**1. Why it is insufficient:** tests prove booking creation and notification logic match the contract, yet do not confirm elderly patients **understand appointment status, arrive on time for the session, and successfully connect to the call** in real usage context. If users think an appointment is still awaiting confirmation and miss their consultation, intended use may fail even when the server is bug-free.

**2. Two intended-use statements:**

- Elderly patients need to **choose a suitable appointment slot and clearly know how far confirmation has progressed** on their familiar phone, so they do not miss care.
- Patients or authorized helpers need to **locate and complete the step to join the consultation when it starts** under potential interruptions, so they complete the appointment accurately and safely.

**3. Three suggested tasks:**

| Task Given to Participant | Observations and Oracle |
| --- | --- |
| “Please book an appointment with a suitable doctor tomorrow and tell us its current status.” | Check server record; participant accurately interprets “booked / pending / confirmed” per real business status |
| “You received an appointment time change; find the new time and explain what you need to do.” | Observe how user locates info, notices the change, and takes the right supported action |
| “It is now appointment time; start connecting with the doctor using this device.” | Observe connection completion in a safe simulated environment, assistance needed, errors, and final state |

Statuses and relatives' support permissions must be **defined in real business rules**, never assumed that relatives automatically have rights to view records or book. Use mock data and test environments; never create real medical appointments.

**4. Two finding types:**

- If the spec requires showing “Confirmed” once the doctor confirms, yet the UI displays “Pending”, that may be a **specification defect** if reproducible with evidence.
- If all statuses display per contract yet target users misread the phrasing, that may be a **communication/design need gap** requiring validation and updated criteria once approved. Do not label it “bad code” when there is no technical deviation.

**5. Limitations and extra evidence:**

- Testing only with young tech-savvy staff: fails to represent elderly patients; recruit matching participants and check accessibility.
- Observing only booking creation without checking joining the call: fails to cover end-to-end intended use; run tasks from booking to call connection in safe trials.

If participants worry about privacy, verify what info they are allowed to see and protect data during research; avoid using real medical records unnecessarily in demos.

## 12. Validation Practice Checklist Before Making Decisions

- [ ] **Needs/purpose** described as outcomes users must achieve, rather than just a list of buttons or endpoints?
- [ ] **Stakeholders** identified: who uses it, who pays/manages it, and who is impacted?
- [ ] **Context of use** covers devices, network, proficiency, timing, accessibility, and related risks?
- [ ] **Hypotheses** and **success criteria** agreed before testing; with clear thresholds, measurement methods, and scope?
- [ ] **Oracles** grounded in confirmed needs/value, not just copying current product behavior?
- [ ] **Participants and environment** representative of the question to answer; untested groups/contexts documented?
- [ ] **Tasks** assigned by goal, without pre-hinting the interaction flow to observe?
- [ ] **Observations** separate completion effectiveness, effort, status comprehension, technical outcomes, and consequences?
- [ ] **Test data** safe, properly permissioned, neither collecting nor exposing unnecessary sensitive info?
- [ ] **Reports** separate factual observations, participant quotes, hypotheses, and proposals; no over-generalizing beyond the sample?
- [ ] **Findings** classified clearly: requirement defect, need gap, or insufficient evidence?
- [ ] **Actions** have owners: bug fix, requirement/design update, extra testing, or conditional risk acceptance?
- [ ] **Post-improvement** checks include verification against new standards and re-validation in the target context?

**Key Takeaway:** verification provides evidence that a product is built **right according to specified criteria**; validation checks whether those criteria and the solution **help the right people achieve the right purpose in a real context**. When stating validation conclusions, specify **who**, **doing what**, **where/under what conditions**, **what evidence was observed**, **confidence level**, and **what risks remain**. Those details turn a gut feeling of “seems to work nicely” into verifiable, improvable product decisions.
