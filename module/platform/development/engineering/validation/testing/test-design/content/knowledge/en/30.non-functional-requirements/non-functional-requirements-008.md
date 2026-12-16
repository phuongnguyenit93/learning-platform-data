# User Tasks and Usability Criteria

Usability describes how effectively, efficiently, and satisfactorily target users can accomplish tasks with a product in a defined context of use. When designing tests, do not merely verify whether a button is clickable or a screen renders accurately. Describe what goal users want to achieve, what steps they must perform, what conditions count as completion, and whether the experience meets agreed quality criteria.

A requirement like "the screen must be easy to use" is insufficient for designing evaluable tests. It must be translated into realistic tasks and observable criteria, for example: new users can locate last month's invoice, download the right file, and complete the task within the target duration without assistance; if an invalid filter is entered, the system explains how to fix it without wiping already-entered input.

This lesson explains how to turn user tasks into test scenarios and measurable usability criteria. Topics include identifying user groups and contexts, writing non-leading task scenarios, defining success, measuring effectiveness/efficiency/satisfaction, recording errors and assistance, checking accessibility, selecting acceptance thresholds, and tracing results.

After this lesson, learners can:

- Distinguish user tasks, user goals, workflows, usability requirements, and test cases.
- Identify user groups, devices, environments, and usage conditions.
- Write realistic tasks with clear goals that do not give away interaction steps.
- Define completion, partial completion, critical errors, and assistance levels.
- Select appropriate effectiveness, efficiency, and satisfaction metrics.
- Design tests for learnability, memorability, error prevention, and recovery.
- Set acceptance thresholds grounded in risk and baselines.
- Combine usability testing with functional and accessibility testing.
- Collect evidence, analyze findings, and trace back to non-functional requirements.

## 1. What Is a User Task?

A user task is a goal-oriented activity a user performs with a product to achieve a meaningful outcome. Tasks are described in terms of user goals and context rather than a list of buttons or screens provided by the system.

Examples:

- "Find and download the invoice for your most recent order."
- "Change the shipping address before the order is confirmed."
- "Schedule an appointment in an open slot and send invites to attendees."
- "Recover account access after forgetting your password."
- "Check whether a payment has been recorded."

These descriptions express outcomes the user needs to accomplish. A test case can specify initial conditions, data, environment, and what counts as completion.

### 1.1. Distinguishing Goal, Task, and Interaction

| Concept | Meaning | Example |
|---|---|---|
| User goal | Broader outcome the user wants to achieve | Manage personal expenses |
| User task | Concrete activity advancing toward the goal | Locate last month's invoice and download it |
| Workflow | Sequence of related tasks or business steps | Log in → filter invoices → open detail → download file |
| Interaction | Single interface action | Select month filter, click Download |
| Usability criterion | Condition evaluating ease/accuracy of completion | At least 90% of participants complete unassisted |

A test focused excessively on interactions can miss whether the user achieved the goal. Conversely, checking only final outcomes without observing errors, durations, and assistance can miss usability defects.

### 1.2. Tasks Should Reflect Real Work

Meaningful tasks typically originate from:

- Frequent user activities.
- Infrequent yet critical tasks, such as account recovery.
- High-risk tasks, such as confirming payments or deleting data.
- New tasks introduced after product changes.
- Tasks with high abandonment, support tickets, or complaints.
- Tasks performed under special constraints like small screens, slow networks, or assistive technologies.

Do not pick tasks simply because a screen was recently built. Choose by user goals and product risk.

## 2. Usability Criteria

A usability criterion must state what is measured, with whom, under what conditions, and what level is acceptable.

### 2.1. Three Common Dimensions

| Dimension | Question | Metric Examples |
|---|---|---|
| Effectiveness – goal achievement | Did the user complete the task accurately? | Completion rate, accuracy, critical error count |
| Efficiency – effort/time spent | How much time or effort did it require? | Time on task, step count, backtracking, assistance level |
| Satisfaction – perceived experience | How pleasant and suitable did the experience feel? | Post-task rating, standardized scales, qualitative feedback |

All three dimensions complement one another. A user may complete a task yet take far too long; or finish fast while making errors that corrupt outcomes. Never use a single metric to represent overall usability.

### 2.2. Criteria Must Tie to User Groups and Context

For instance, the same task "schedule an appointment" differs between:

- New users vs. trained users.
- Internal staff vs. external customers.
- Large desktop monitors vs. mobile phones.
- Mouse, keyboard, or screen reader users.
- Stable networks vs. high-latency connections.

A time threshold is meaningless without specifying the user group and test conditions. Record target audience, experience, devices, data, and environment before comparing results.

### 2.3. Writing Verifiable Criteria

Vague requirement:

> Users can easily find invoices.

Verifiable requirement:

> In minimally guided testing, at least 9 out of 10 new accounting staff users can find and download the specified invoice within 90 seconds, without moderator assistance and without downloading the wrong invoice.

Numbers in examples are purely illustrative. Actual thresholds must reflect risk, baselines, product expectations, and sampling design.

## 3. Identifying Target Users and Context

Usability is not an abstract property of the UI. It depends on users, goals, devices, and context.

### 3.1. Describing User Groups

For each group, capture task-relevant traits:

- Roles and permissions.
- Familiarity with the product or domain.
- Frequency of performing the task.
- Domain knowledge or specialized terminology.
- Language and localization needs.
- Motor, visual, hearing, or cognitive traits affecting interaction.
- Assistive technologies or input methods commonly used.

Do not stereotype all members of a group solely by age, job title, or a persona label. Base participant recruitment criteria on task ability and study goals.

### 3.2. Describing Context of Use

Specify:

- Device, screen size, and operating system.
- Browser, app version, or configuration.
- Network and connectivity conditions.
- Quiet vs. interrupt-prone environment.
- Time pressure and workload stress.
- Available data and initial state.
- Availability of documentation, help, or support staff.

### 3.3. Selecting an Appropriate Participant Sample

Participants should represent the target user group addressed by the requirement. Small groups are useful for surfacing qualitative issues yet do not automatically prove population-wide completion rates.

Distinguish:

- **Qualitative usability study:** uncovers issues, behaviors, and causes; typically small samples with deep observation.
- **Quantitative usability benchmark:** estimates completion rates, times, or scores; requires appropriate sample sizes, criteria, and statistical analysis.
- **Acceptance test:** verifies agreed criteria under defined test conditions.

Never use a handful of observational sessions to assert confidently that "95% of users will succeed." Reports must state sample sizes, participant profiles, and inference limits.

## 4. Turning Requirements into Test Tasks

A good task scenario gives participants the necessary goal and context without spelling out UI steps.

### 4.1. Task Scenario Structure

A scenario can include:

1. **Context:** the situation the user is facing.
2. **Goal:** the outcome they need to achieve.
3. **Input data:** information needed to execute.
4. **Initial state:** account, state, or permissions.
5. **Completion condition:** evidence showing the task is done.
6. **Constraints:** deadlines or business rules if any.

### 4.2. Example of a Good Task

> You need to resend last month's delivered order invoice to procurement. Locate the correct invoice using the provided order reference number and save the file to attach to an internal email.

This scenario states the goal, context, and lookup data without saying "open the Invoices menu, select last month, click Download." Participants follow whatever path feels natural.

### 4.3. Example of a Leading Task

> Click the Invoices menu on the left sidebar, choose last month's filter, enter the order ID, and click the blue Download button.

This scenario tests ability to follow instructions, not whether users can discover how to complete the task themselves. It fits testing tutorials or training procedures, not interface discoverability.

### 4.4. Avoiding Ambiguity and Giving Away Answers

Tasks should avoid:

- Lacking data needed for participants to identify the right resource.
- Using internal jargon unfamiliar to target users.
- Naming button locations or click sequences when evaluating discoverability.
- Bundling unrelated goals into one task.
- Requiring actions beyond available permissions or seeded data.

If multiple valid paths reach the goal, completion criteria must accept every valid path rather than scoring only one canonical path.

## 5. Defining Completion and Partial Completion

"Completion" must rest on accurate business outcomes, not merely clicking the final button.

### 5.1. Outcome Levels

| Outcome | Definition | Example |
|---|---|---|
| Success | Achieves goal accurately and meets mandatory conditions | Downloads the exact target invoice |
| Completed with error | Achieves goal after recoverable mistakes or missteps | Downloads wrong file first, then retrieves correct file |
| Partial completion | Achieves part of goal while missing mandatory output | Finds right invoice but fails to download file |
| Failure | Fails to achieve goal or produces wrong result | Downloads another order's invoice |
| Abandoned | Participant quits before finishing | Stops because next step is unclear |
| Assisted | Completed only after moderator hint or intervention | Moderator points out filter location |

Rules for counting assisted or partial runs toward success rates must be defined beforehand. Never alter scoring rules after seeing results.

### 5.2. Completion Criteria Must Be Observable

Example task "change shipping address":

- New address is saved to the right order.
- New address persists after reload or reopening details.
- Participant did not edit a different order by mistake.
- If the order is locked from editing, the system explains clearly without mutating data.

Do not score completion solely because a "Saved" toast appeared if actual data failed to persist.

### 5.3. Critical vs. Minor Errors

Classify errors by impact:

- **Critical error:** causes severe wrong outcomes, data loss, incorrect financial actions, or permission breaches.
- **Major error:** prevents completion or forces the user to seek help.
- **Minor error:** causes delays or confusion that the user self-corrects without corrupting results.
- **Slip/recoverable error:** accidental misclick that the UI helps recognize and recover from safely.

Severity definitions must be set upfront with consistent criteria. Infrequent errors carrying severe consequences may still demand top priority.

## 6. Measuring Effectiveness — Goal Achievement

Effectiveness measures whether users accomplish goals accurately.

### 6.1. Task Completion Rate

A straightforward calculation:

\[
\text{Completion Rate} =
\frac{\text{Completed runs per definition}}{\text{Total valid runs}} \times 100\%
\]

Example: 18 out of 20 participants complete the task accurately without assistance, yielding a 90% completion rate under strict success.

Report assisted or partial runs separately rather than folding them silently into success. State which runs were excluded from the denominator and why.

### 6.2. Accuracy

Accuracy can be measured via:

- Rate of selecting the right resource.
- Rate of entering accurate data.
- Rate of actions without unintended mutations.
- Critical/major errors per run.
- Share of final outcomes meeting all business conditions.

### 6.3. Error Detection and Recovery

Do not merely count errors. Observe:

- Did the user notice the error?
- Did the message clarify cause and remediation?
- Could the user go back without losing entered data?
- Did the flow trigger irreversible actions before confirmation?
- Did users accidentally repeat actions creating duplicate transactions?

An interface may incur minor errors while offering smooth recovery; or incur rare errors where one mistake proves catastrophic. Analyze both frequency and impact.

## 7. Measuring Efficiency — Time and Effort

Efficiency examines resources required to complete a task, typically time, step counts, backtracking, re-entries, and assistance levels.

### 7.1. Time on Task

Measure elapsed time from a defined start event to reaching completion criteria. Agree on:

- Does timing start when the moderator finishes reading or when the participant begins interacting?
- Does the clock pause if the participant asks off-topic questions?
- Is system loading time included?
- How are abandoned runs recorded?
- Which analyses include assisted runs?

Never strip system wait time when real user experience includes that latency. Interaction time and wait time can be reported separately to isolate causes.

### 7.2. Steps and Paths

Click counts alone are not always good indicators. A short-click flow prone to confusion can be worse than a longer yet clear flow. Record:

- Actual actions taken along the observed path.
- Backtracking or undo steps.
- Unnecessary screen transitions.
- Data re-entries.
- Stalls or loops preventing forward progress.

Comparing against a minimum path makes sense only when that path is verified and realistic for the user group.

### 7.3. Assistance Levels

Log separately:

- Unassisted.
- Task goal restated.
- Input data clarified.
- General hint.
- Control location pointed out.
- Step-by-step guidance or moderator intervention.

Each assistance tier can affect completion classification. Predefine criteria so two evaluators score the same session identically.

## 8. Measuring Satisfaction — Experience and Perception

Satisfaction adds subjective perspective that completion rates and timings do not fully capture.

### 8.1. Post-Task Questions

After each task, you can ask:

- How easy or difficult did you find this task?
- How confident are you that you completed it correctly?
- Was there any step where you were unsure what to do next?
- Did you feel in control of your actions and results?
- If you had to do this again, would you know where to start?

Use neutral questions and consistent rating scales. Avoid leading questions like "Did you find the new screen easier to use?" without a valid comparative basis.

### 8.2. Single Ease Question (SEQ)

SEQ is typically a brief post-task question asking participants to rate ease/difficulty on a defined scale. When using it, record scale direction, endpoint labels, and scoring method.

SEQ helps compare perceived difficulty across tasks or versions within a study. Never treat a standalone SEQ score as sufficient proof that a product satisfies all usability requirements.

### 8.3. System Usability Scale (SUS)

SUS is a standardized 10-statement questionnaire commonly used to evaluate overall perceived usability after a participant has experienced the system. Follow exact scoring and interpretation rules; do not alter questions and still label results as standard SUS.

SUS measures overall perception rather than replacing task-completion observation. A strong overall score can still conceal a high-risk workflow where users frequently fail.

### 8.4. Qualitative Observation Analysis

Record verbatim quotes or controlled summaries related to:

- Confusing terminology.
- Failure to recognize system state.
- Uncertainty about next steps.
- Anxiety over action consequences.
- Missing feedback after actions.
- Loss of control or trust.

Do not infer unstated emotions or unobservable motives from participants.

## 9. Designing Tasks for Learnability and Memorability

Usability extends beyond first-time completion. Some products require rapid onboarding for new users; others require returning users after long absences to remember workflows.

### 9.1. Learnability

Learnability indicates whether new users understand and perform tasks after reasonable onboarding.

Tests may include:

- First unguided trial.
- Subsequent trials with standard documentation or guidance.
- Comparing error counts and durations across trials.
- Verifying users grasp terminology, states, and feedback.

### 9.2. Memorability

Memorability tests whether users returning after a gap can resume tasks without relearning everything.

Test design:

- Perform tasks in initial session.
- Abstain from product use for a defined interval.
- Return to perform the same tasks or equivalent variants.
- Measure time, errors, and assistance levels.

The gap between sessions must be documented. Returning after a few minutes does not represent memorability across weeks.

### 9.3. Documentation and Help

When products rely on guidance, test specifically:

- Is help discoverable where users get stuck?
- Does content match the current product version?
- Do examples align with context and terminology?
- Can users return seamlessly to the exact step after reading?
- Does help obscure or disrupt ongoing work unnecessarily?

## 10. Designing Tests for Error Prevention and Recovery

A usable interface helps users avoid errors, recognize them, and recover safely.

### 10.1. Error Prevention

Example criteria:

- Destructive actions require clear confirmation naming the affected object.
- Action buttons disable when prerequisites are unmet.
- Forms display expected formats and limits before submission.
- Default values do not steer users toward unintended risky choices.
- Incompatible options are explained clearly.

Tests must verify both UI and server logic. A disabled button does not replace server-side validation.

### 10.2. Error Recognition

- Messages appear near the relevant field or an obvious spot.
- Copy explains the problem and how to fix it.
- State is not communicated by color alone.
- Focus moves to the field needing correction when appropriate.
- Messages do not vanish before users can read them.

### 10.3. Recovery

- Valid entered input is preserved after an error.
- Users can fix the invalid field without re-entering everything.
- Reversible actions provide undo or cancellation.
- Irreversible actions provide clear confirmation and impact warnings.
- After timeouts, the UI communicates ambiguous status and guards against duplicate financial submissions.

### 10.4. Error Tests Must Inspect More Than Messages

If a user sees "Unable to save," verify data was not partially persisted or duplicated. If a response drops after server commit, the UI should offer status lookup rather than encouraging blind retries.

## 11. Combining Usability and Accessibility

Usability and accessibility are related yet distinct. Accessibility checks whether people with diverse needs, abilities, and assistive technologies can access and use the product. A general usability test does not automatically prove accessibility conformance.

### 11.1. Interaction Modes

When relevant to target users and standards, test tasks using:

- Keyboard alone without a mouse.
- Screen readers.
- Browser zoom or magnification.
- Contrast and color modes.
- Voice control or assistive hardware.
- Mobile devices and small screens.

### 11.2. Verifiable Criteria

- All core functions operate via keyboard.
- Focus remains visible and follows a logical order.
- Control accessible names accurately describe purpose.
- Form errors associate with fields and announce to assistive tech.
- Color is never the sole indicator.
- Content and controls are not clipped at required zoom levels.

### 11.3. Representative Tasks

For instance, "change shipping address" should be executed via keyboard or screen reader if target users rely on them. Log points where users fail to perceive control names, states, or error announcements. Never run automated scanners alone and conclude an entire task is accessible.

## 12. Writing Usability Test Cases

A usability test case should specify the task, conditions, and observation rules.

### 12.1. Test Case Template

```markdown
## Test ID: USA-INV-01

- Requirement ID:
- User group/persona:
- User goal:
- Task scenario:
- Product/version:
- Device/browser/input method:
- Initial state and test data:

### Success criteria
- Correct outcome:
- Allowed alternative paths:
- Forbidden/critical errors:
- Completion classification:

### Measurements
- Start/end event:
- Time-on-task:
- Completion/partial/failure:
- Number and severity of errors:
- Assistance level:
- Backtracking/re-entry:
- Post-task satisfaction question:

### Procedure
1. Give the neutral task scenario.
2. Observe without leading the participant.
3. Record actions, errors and questions.
4. Stop at the predefined completion or time limit.
5. Ask the post-task questions.

### Evidence
- Observation notes:
- Event/log data:
- Screen recording reference, if consented:
- Result and deviations:
```

### 12.2. Example: Finding and Downloading an Invoice

**User group:** newly onboarded accounting staff.

**Context:** multiple invoices span recent months; user is given the target order ID.

**Task scenario:** "Procurement needs the invoice for order ORD-2408 for reconciliation. Find the right invoice and save the file to your downloads folder."

**Completion condition:** right file downloaded, invoice ID and order ID match, file opens cleanly, and it does not belong to another order.

**Metrics:** completion rate, time-on-task, wrong-file opens, wrong filter attempts, assistance level, and post-task SEQ.

**Critical error:** downloading or sending an invoice containing another customer's data.

### 12.3. Example: Updating a Shipping Address

**Task scenario:** "You recently moved. Update the shipping address on an order currently eligible for editing."

**Completion condition:** target order updated, new address displays after reopening, other orders untouched.

**Variant scenario:** order was already handed off to shipping and can no longer be edited. The system must explain the restriction and guide next steps.

**Metrics:** completion, time, wrong-order selections, address input errors, state comprehension, and post-action confidence.

## 13. Usability Test Moderation Workflow

1. Define evaluation goals and research questions.
2. Choose user groups and participant screening criteria.
3. Select meaningful tasks and representative data.
4. Draft neutral task scenarios without leaking interaction paths.
5. Define success, partial, failure, assisted, and critical errors.
6. Select metrics and logging procedures prior to runs.
7. Pilot scenarios to catch ambiguous wording or missing test data.
8. Train moderators to stay neutral and restrict assistance to rules.
9. Run tasks, observe, and capture evidence.
10. Ask post-task questions and debrief briefly as needed.
11. Analyze quantitative and qualitative findings by user group.
12. Document issues, impact severity, evidence, and improvement recommendations.
13. Re-test tasks after changes to verify criteria improved.

### 13.1. Moderator's Role

Moderators must:

- Read tasks verbatim as prepared.
- Never point out button locations or fix mistakes for participants.
- Answer clarifying questions strictly within predefined boundaries.
- Log every instance and level of assistance provided.
- Avoid praising or criticizing any choice during testing.
- Stop the session if data risks emerge or the participant feels uncomfortable.

### 13.2. Think-Aloud

Think-aloud asks participants to verbalize their thoughts while executing tasks. This illuminates why they choose actions or misread cues. However, speaking aloud can lengthen task times and alter behavior.

If measuring time-on-task, decide upfront whether to use think-aloud and never compare timings directly against benchmarks gathered under different conditions. Qualitative observation sessions can be separated from timed benchmark sessions.

## 14. Setting Acceptance Thresholds and Analyzing Results

Usability thresholds must not be picked after inspecting data. Set them upfront to avoid moving goalposts to make results look favorable.

### 14.1. Acceptance Criteria Examples

| Metric | Illustrative Threshold | Interpretation |
|---|---|---|
| Strict task completion | At least 90% | Users complete accurately without assistance |
| Critical error | 0 | Zero tolerance for severe-consequence errors |
| Time-on-task | Median at most 90 seconds | Evaluates typical speed; inspect full distribution too |
| Assisted completion | Reported separately | Never folded into strict success |
| SEQ | Meets agreed threshold | Evaluates post-task perceived ease |

Figures are illustrative. Financial or security tasks may demand zero critical errors alongside separate functional/security verification. Low-risk tasks may prioritize cutting time or steps.

### 14.2. Do Not Rely on Averages Alone

Task times often skew heavily due to a few very long sessions. Medians and percentiles are often more informative than means. Reports should state:

- Valid participant and run counts.
- Completion rates and classification rules.
- Medians, percentiles, or distributions of time-on-task.
- Errors by severity and frequency.
- Assistance levels.
- Satisfaction scores and scoring methods.
- Differences across user groups or devices when samples justify comparison.

### 14.3. Combining Quantitative Data with Observation

If 8/10 participants succeed yet 6 stall at the exact same step, that flags a specific friction point. If times are long with zero errors, users might be verifying details carefully or facing slow UI latency. Quantitative data reveals what happened; observation and interviews reveal why.

### 14.4. Distinguishing Usability Defects from Functional Bugs

- **Functional defect:** valid input per contract yields wrong results or fails to execute.
- **Usability defect:** the system works technically yet users struggle to discover how, understand state, or interpret outcomes.
- **Combined:** vague feedback prompts users to resubmit an already-succeeded action, producing duplicate transactions.

Log both defect category and impact. Usability issues can cause severe business errors.

## 15. Tracing Requirements to Tasks and Evidence

Each criterion must link to tasks, user groups, and execution evidence.

| Requirement ID | Requirement | User Task | Usability Criterion | Test ID | Evidence |
|---|---|---|---|---|---|
| USA-REQ-01 | Users can find invoices | Find invoice by order ID | Strict completion ≥ threshold | USA-INV-01 | Outcomes, timings, errors |
| USA-REQ-02 | Users can edit address when allowed | Update shipping address | Right order, unassisted | USA-ADDR-01 | Before/after state, observations |
| USA-REQ-03 | Users understand blocked edits | Edit handed-off order | Understands limit and next steps | USA-ADDR-02 | Responses, errors, assistance |
| USA-REQ-04 | Forms help users fix invalid input | Enter payment details | Errors recognized, valid data kept | USA-PAY-03 | Recordings/notes, responses, state |

### 15.1. Bidirectional Traceability

- Forward from requirements to tasks/tests to confirm every requirement is evaluated.
- Backward from test results to requirements to gauge failure impact.
- One task may cover multiple requirements; log every link.
- One requirement may require multiple tasks across different user groups or contexts.

## 16. Data, Privacy, and Ethics in Usability Testing

Usability tests observe participants and often record screens, audio, or account activity. Collect only within scope and state purposes clearly.

Controls required:

- Informed consent prior to audio/video recording.
- Use test accounts and synthetic data; avoid unnecessary real data.
- Mask personal details, tokens, addresses, and payment data in evidence.
- Restrict recording access and retention durations.
- Never pressure participants to continue if they wish to stop.
- Separate research findings from employee performance evaluations.
- Report findings in aggregate or de-identified forms where appropriate.

Participants are testing the product; they are not being graded on personal competence. The goal is improving systems and workflows.

## 17. Common Mistakes

**Writing tasks using button names.** Tasks turn into step-by-step instructions and fail to test discoverability. Describe goals and context instead.

**Skipping upfront success definitions.** Observers may score inconsistently or shift criteria post-hoc. Define outcomes and scoring rules upfront.

**Measuring only time.** Users can move quickly while producing wrong results. Combine completion, accuracy, error severity, and satisfaction.

**Counting assisted runs as strict success.** Inflates completion rates. Report strict success and assisted completion separately.

**Choosing unrepresentative tasks.** Simple demo tasks do not prove real-world workflows are usable. Pick tasks by frequency, risk, and user goals.

**Leading moderation.** Hinting where buttons live skews results. Standardize scripts and assistance rules.

**Using tiny samples to claim broad percentages.** Qualitative studies uncover problems yet cannot prove population rates. State sample limitations clearly.

**Treating satisfaction scores as sole evidence.** Positive sentiment does not prove accurate task completion. Pair with observed behavior.

**Ignoring accessibility.** Mouse-based completion does not prove keyboard or screen reader users can finish tasks.

**Checking UI without checking business state.** A success toast does not prove data persisted accurately. Verify final state.

## 18. User Task and Usability Criteria Review Checklist

- Are user groups and usage contexts defined?
- Do tasks originate from realistic goals?
- Are scenarios neutral without leaking paths?
- Are seeded data and initial states sufficient for task execution?
- Are success, partial, failure, abandoned, and assisted clearly defined?
- Are critical/major/minor errors consistently defined?
- Are effectiveness, efficiency, and satisfaction measured appropriately?
- Are time-on-task start/end milestones standardized?
- Are assistance levels and moderator actions logged?
- Are error recognition and recovery tested?
- Are keyboard, screen reader, and relevant accessibility needs considered?
- Are acceptance thresholds set upfront with rationale?
- Are sample sizes and inference limits reported?
- Are metrics paired with qualitative observations?
- Are outcomes verified against final business state?
- Are recordings and participant data protected?
- Do test IDs trace back to requirements and evidence?

## 19. Self-Check Questions

1. How does a user task differ from an interaction?
2. Why shouldn't a task scenario name button locations when evaluating discoverability?
3. How should strict completion and assisted completion be reported?
4. Why measure effectiveness, efficiency, and satisfaction together?
5. When should time-on-task separate user interaction time from system wait time?
6. Can a qualitative study with a few participants prove a 95% completion rate across all users?
7. Why verify business state after a participant sees a success notification?
8. How do usability testing and accessibility testing complement each other?

**Suggested answers:**

1. A user task is goal-directed work; an interaction is a specific action like clicking, typing, or selecting a control.
2. Because giving away the path measures instruction-following rather than self-guided discoverability and goal completion.
3. Define beforehand and report separately; strict completion includes only unassisted runs meeting criteria, while assisted completion involved moderator help.
4. Because accuracy, effort/time, and perceived experience are distinct dimensions; no single metric covers all of them.
5. When separating system latency from user effort; still report total elapsed time when reflecting end-to-end experience.
6. No. Small qualitative samples identify issues and explain behaviors, yet cannot generalize to population completion percentages.
7. Because the UI can display success even if data failed to persist or saved wrongly; real outcomes must be verified.
8. Usability observes goal achievement in context; accessibility verifies access and operation across diverse assistive methods and needs. Both require distinct criteria and complement each other.

## 20. Takeaways for Designing User Task Tests

- Start from user goals and context, not button lists.
- Write neutral scenarios with sufficient data and zero path leaks when testing discoverability.
- Define success, partial, failure, assisted, and critical errors upfront.
- Evaluate effectiveness, efficiency, and satisfaction using suited metrics.
- Document user groups, devices, conditions, and assistance levels.
- Pair behavioral observation with subjective feedback; never rely on one number alone.
- Test error prevention, error recognition, and safe recovery.
- Combine usability with accessibility and verify real business state.
- Set acceptance thresholds upfront, stating sample sizes and inference limits.
- Trace requirements to tasks, test IDs, outcomes, and evidence.
