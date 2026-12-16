# Recognizing Biases When Testing Only From Familiar Experience

Experience helps testers spot anomalous signals, pick data likely to expose defects, and understand how users actually work. However, relying only on what feels familiar makes testers repeat old paths, test what they expect to see, and miss infrequent scenarios. A test suite can run many times without ever touching new risks.

**Cognitive bias** is a tendency to think or judge in a habitual way that draws attention to certain information while downplaying other information. In testing, biases can affect how requirements are read, data is selected, hypotheses are framed, results are interpreted, and stopping decisions are made.

This lesson focuses on recognizing biases when designing and conducting experience-based testing. The goal is not to discard experience, but to turn experience into testable hypotheses, add independent perspectives, and use evidence to decide scope. Testers need to know which assumptions they rely on, where those assumptions come from, and what could prove them wrong.

## Learning objectives

After this lesson, learners can:

- Explain why experience is valuable yet can create blind spots in testing.
- Recognize confirmation, anchoring, availability, familiarity, normalcy, recency, optimism, and automation biases.
- Spot signs of bias in selecting paths, data, environments, and expected results.
- Turn experiential assumptions into verifiable questions or hypotheses.
- Broaden scope using user perspectives, exploratory tours, failure scenarios, and unusual data.
- Combine experience-based testing with systematic techniques and risk assessment.
- Record evidence, scope decisions, and remaining limitations.
- Review test suites to find repeated familiar paths and under-tested areas.

## 1. Experience in testing: benefits and blind spots

Experienced testers typically know:

- Which features often fail after a release.
- Which data easily exposes parsing or conversion bugs.
- Which sequences users usually follow.
- Which components have many dependencies or frequent changes.
- Which environments often differ from production.
- Which anomalous signs merit deeper investigation.

These insights make testing fast and focused. Yet experience is also shaped by what a tester has previously seen. Unprecedented situations, rare users, new configurations, or unreported defect modes may lie outside initial thinking.

For example, someone who has tested an assignment submission feature many times may always:

1. Log in with a familiar learner account.
2. Open an active assignment.
3. Choose a small PDF file.
4. Submit before the deadline.
5. Check the success message.

This path needs testing, yet does not represent all scenarios. It says nothing about empty files, oversized files, filenames with special characters, network drops mid-upload, submitting near deadlines across timezones, resubmitting after grading, or learners losing access rights.

### 1.1. Experience should be used as hypotheses

An experiential statement can be very useful, yet must be converted into verifiable questions:

| Familiar belief | Question to test |
|---|---|
| Users usually submit PDFs | How does the system handle DOCX, images, empty files, and unsupported formats? |
| Network in the test lab is stable | What happens if connection drops after the server receives partial data? |
| Deadlines are usually end of day | Which timezone determines timestamps, and how is the exact deadline instant handled? |
| Learners only submit once | How does policy handle resubmitting, replacing, or withdrawing submissions? |
| Teachers always have grading rights | What happens when permissions are revoked while the grading page is open? |

Hypotheses can be confirmed, refuted, or left inconclusive. Recording status prevents turning personal experience into an unsourced business rule.

### 1.2. Experience does not replace specifications

Testers may remember how a system used to behave, yet requirements may have changed. When expectations are unclear, check against requirements, acceptance criteria, API contracts, policies, and decisions from business owners.

If documentation and current behavior conflict, record the conflict and seek authoritative confirmation. Never use "it has always worked this way" as an oracle for a new version.

## 2. Common biases in testing

Biases often appear together. One person might anchor on old practices, seek evidence confirming that view, and attend only to defects encountered recently. The table below outlines common forms and how they affect test design.

| Bias | Manifestation in testing | Blind spots it can create |
|---|---|---|
| Confirmation bias | Seeking only tests that prove initial understanding right | Ignoring data or branches that could refute assumptions |
| Anchoring bias | Clinging to the first example, number, or result | Underestimating other conditions or updated thresholds |
| Availability heuristic | Prioritizing easily recalled or recent defects | Overlooking severe risks that are rarely discussed |
| Familiarity bias | Using only familiar roles, data, devices, and paths | Failing to test other users, configurations, or behaviors |
| Normalcy bias | Assuming system and users will behave as usual | Skipping outages, corrupt data, interruptions, and abnormal states |
| Recency bias | Over-focusing on the newest change or bug | Missing older features, integrations, and overlooked regressions |
| Optimism bias | Assuming actions succeed and failures are rare | Lacking failure, retry, timeout, and recovery tests |
| Automation bias | Trusting tool or automated suite output without inspecting evidence | Accepting false greens, buggy tests, or insufficient coverage |
| Curse of knowledge | Assuming users know terms and workflows like team members | Overlooking confusion, missteps, and help needs |
| Status quo bias | Keeping test approaches unchanged because old suites pass | Failing to assess new risks when product or users evolve |

These labels are self-review tools, not judgments on individuals. A single oversight does not mean a tester holds a fixed bias. Examine concrete decisions and evidence.

## 3. Confirmation bias: looking only for what you want to see

Confirmation bias arises when a tester forms an understanding and then primarily looks for evidence supporting it. Contradictory data may be dismissed as edge outliers, environment glitches, or unimportant without investigation.

### 3.1. Example

Requirement states: "Learners can submit assignments before the deadline." A tester interprets this as any valid submission being accepted before the deadline. They test only:

- Active learner account.
- Open assignment.
- Valid PDF file.
- Submitting several hours before the deadline.

All tests PASS. The tester concludes submission works well. Yet they never tested locked learners, manually closed assignments, invalid files, modified deadlines, or duplicate submissions.

### 3.2. How to reduce confirmation bias

- Write at least one falsifiable hypothesis.
- For each successful test, ask "what condition would cause this action to be rejected?".
- Seek counterexample data rather than adjusting data only in favorable directions.
- Ask someone else to read the requirement and propose alternative interpretations.
- Use decision tables to list conditions and actions, including rejection combinations.
- Record unanswered questions instead of filling in expectations yourself.

A helpful practice is writing two columns before running tests:

| What I currently believe | Evidence that would change my mind |
|---|---|
| Submissions before deadline are always accepted | Locked accounts or closed assignments are still rejected |
| Resubmitting replaces the old submission | History may retain multiple submissions or disallow resubmission |
| Uploaded files are stored intact | Hash, size, or content post-upload differs from original data |

## 4. Anchoring bias: clinging to the first example or threshold

Anchoring bias occurs when initial information overly influences subsequent judgments. In testing, the first example in requirements, an old cap, or default data can become an unexamined reference point.

### 4.1. Example

Old documentation states maximum upload size is 10 MB. A new version raises the limit to 25 MB, yet testers still use only 2 MB and 8 MB files because old test datasets are handy. They never try 24 MB, 25 MB, or 26 MB.

Another case is deadline thresholds. Teams routinely test "before deadline" and "after deadline" without checking exact expiration timestamps or timezone offsets.

### 4.2. How to reduce anchoring bias

- Verify the source and version of every number used as a reference.
- Recalculate boundary values against current requirements.
- Apply boundary value analysis: immediately below, at, and immediately above thresholds.
- Craft tests from data independent of documentation examples.
- Whenever a limit changes, search all tests, fixtures, and configurations using the old limit.

Do not assume a default value or illustrative example is an official limit unless requirements confirm it.

## 5. Availability bias: easily recalled bugs dominate attention

Availability bias makes people judge likelihood or importance of an event by how easily examples come to mind. A recent product bug can consume most planning time, while infrequent yet high-impact risks go ignored.

### 5.1. Example

Last week the team found a bug where filenames with Vietnamese diacritics displayed incorrectly. In the next testing cycle, most tests focus on filenames and encoding. Meanwhile, recent changes also affected submission read permissions and retention policy, yet these two areas receive only cursory checks.

### 5.2. How to reduce availability bias

- Use a risk matrix to evaluate likelihood and impact severity.
- Cross-check defect history against current change scope.
- Supplement risks across architecture, data, security, integration, and operations.
- Distinguish "easy to reproduce" from "important to test."
- Record prioritization rationale so others on the team can review it.

Defect history is valuable input, not a complete list of everything that can break.

## 6. Familiarity bias: testing only users and environments you know

Testers often stick to familiar accounts, browsers, devices, data, and roles. This speeds up execution yet can produce an overly narrow test sample.

### 6.1. Example in an online learning platform

The team uses only full-permission learner accounts on desktop computers. The test suite may overlook:

- Teachers, teaching assistants, administrators, or guests.
- Learners with locked or unverified accounts.
- Mobile devices, screen readers, or alternative browsers.
- Slow networks, disconnects, or switching from Wi-Fi to cellular.
- Archived classes, closed courses, or legacy data.
- Users in other timezones.

### 6.2. Broadening perspectives

List dimensions that can alter behavior:

| Dimension | Exploratory question |
|---|---|
| Roles and permissions | Who is permitted to view, edit, submit, grade, or delete? |
| Account status | What about new, locked, expired, or permission-revoked accounts? |
| Devices and accessibility | Do keyboards, small screens, and screen readers work? |
| Data | What about empty, very long, Unicode, duplicate, or inconsistent data? |
| Time | What about on-time, past-due, different timezones, or mid-action schedule changes? |
| Connectivity | What if network drops before, during, or after sending a request? |
| Data lifecycle | What about archived, soft-deleted, or in-processing records? |
| Integrations | What if external services are slow, fail, or return non-compliant data? |

There is no need to test every combination of every dimension in one test. Use equivalence partitioning, decision tables, T-way, and risk assessment to choose meaningful configurations.

## 7. Normalcy bias and optimism bias

These two biases lead teams to underestimate unfavorable conditions.

**Normalcy bias** occurs when repeated anomalies gradually come to be seen as normal. For example, the system routinely takes several minutes to sync grades, so the team accepts the lag without checking timing requirements or the impact of delayed sync.

**Optimism bias** leads testers to assume operations will succeed, networks will stay steady, data will be valid, and users will follow instructions properly.

### 7.1. Warning signs

- Tests contain only valid data.
- Tests run only when dependent services are available.
- No timeout or retry cases exist.
- Known issues are noted without owners or remediation plans.
- Users must retry multiple times to succeed, yet the team treats it as normal.
- Cleanup or post-failure recovery is untested.

### 7.2. How to reduce these biases

- Design tests for failures possible at each boundary.
- Test timeouts, retries, duplicate callbacks, and indeterminate outcomes.
- Ask "if the next step never runs, what is the current state?".
- Verify response times and latency against agreed criteria.
- Log operational deviations and find an owner to decide acceptance or remediation.

Do not inject random failures without a goal. Pick controlled failure points, determine before/after states, and test recovery.

## 8. Recency bias and status quo bias

Recency bias causes teams to fixate on the latest change or incident. Status quo bias keeps teams clinging to old testing practices because they have been used long-term and feel stable.

Both tendencies can appear together: the team adds tests only for new bugs without checking whether old test structures still fit; or preserves old suites intact and misses shifts in how users operate features.

### How to reduce these biases

- Map tests against change scope and related dependencies.
- Regression-test older behaviors likely to be affected.
- Periodically review tests that no longer reflect requirements.
- Flag tests that exist solely due to an outdated assumption or configuration.
- Use usage data and user feedback to find new flows, while verifying data sources and limits.

A long-standing test suite can be highly valuable. What matters is its current rationale, not its age.

## 9. Automation bias and over-trusting tool output

Automation helps re-run tests rapidly and consistently. Yet tool output can mislead if tests are outdated, data is not set up as expected, or coverage reports misrepresent actual scope.

Examples:

- Pipeline turns green because tests were skipped by configuration conditions.
- Tests assert only HTTP 200 without verifying persisted data.
- Mocks always return success, masking integration bugs.
- Coverage reports show high numbers while critical modules are excluded from measurement.
- Snapshots are updated to approve a broken UI.

### How to reduce automation bias

- Inspect which tests ran, which were skipped, and why.
- Verify actual input data and preconditions.
- Review whether assertions prove behavior or merely check response codes.
- Verify scope, filters, and versions of coverage tools.
- Use integration tests or independent checks at critical boundaries.
- Investigate flaky tests rather than re-running until green.

Automated output is evidence to interpret, not a substitute for tester judgment.

## 10. Curse of knowledge: forgetting users do not know what you know

Builders or testers of a product understand internal terminology, workflows, and technical constraints. They may assume users also know:

- "Processing" status differs from "Submitted."
- A small icon is an expand button.
- The save button only saves a draft, not submits the work.
- Changing timezone does not alter stored deadline timestamps.
- Users must wait for callbacks before refreshing the page.

New or infrequent users may not understand these nuances.

### How to reduce this bias

- Test by user goal rather than screen names or menu structures.
- Use accounts and data close to real usage contexts.
- Ask someone outside development to perform a task.
- Watch where they pause, misunderstand, or have to retry.
- Inspect help text, error messages, and pending states.
- Do not assume users will read documentation before acting.

Observing users does not replace technical testing; it adds evidence on comprehensibility and task completion.

## 11. A practical workflow to counter blind spots

Before testing a feature, follow this workflow:

1. **Read requirement sources.** Note version, scope, actors, conditions, and expected results.
2. **Write down current assumptions.** State beliefs rooted in experience, old data, or habits.
3. **Seek counterexamples.** For each assumption, find scenarios that could falsify it.
4. **Broaden perspectives.** Consider roles, data, time, devices, states, connectivity, and integrations.
5. **Assess risk.** Prioritize by likelihood, impact severity, and difficulty of detection.
6. **Choose suitable techniques.** Apply equivalence partitioning, boundary values, decision tables, state transitions, T-way, or code structure.
7. **Create tests with oracles.** Each test needs data, execution steps, results, and evidence.
8. **Test adversarially.** Try making operations fail, repeat, interrupt, or enter abnormal states.
9. **Seek independent review.** Ask another person to spot untested assumptions or alternative interpretations.
10. **Record limitations.** Note untested areas, reasons, and residual risks.

This workflow need not turn every test session into a heavy form. For small changes, jot down key assumptions and counterexamples; for high-risk features, save full rationale and evidence.

## 12. Using exploratory tours to break out of familiar paths

Exploratory testing is learning about a product while designing and executing tests. Testers observe system responses, adjust hypotheses, and choose the next step from newly gathered evidence.

An exploratory tour is a perspective or theme guiding exploration. The following tours can be used:

| Tour | Focus | Example questions |
|---|---|---|
| User tour | Different goals and roles | What do learners, teachers, and administrators see? |
| Data tour | Values and data lifecycle | How are empty, long, old, duplicate, or soft-deleted data handled? |
| Error tour | Rejection and recovery | When services fail or actions fail, what does the user see? |
| Time tour | Timestamps and sequences | What differs on time, overdue, across dates, or under slow processing? |
| UI tour | Controls and accessibility | How do keyboards, small screens, and screen readers behave? |
| Integration tour | External dependencies | What if APIs are slow, fail, return missing fields, or duplicate callbacks? |
| State tour | Transitions and repeated actions | Can users resubmit, cancel, restore, or run the same action twice? |
| Limits tour | Thresholds and capacity | How does the system react at minimum, maximum, and beyond limits? |

Tours are not fixed test lists. They are ways to pick observation angles to find unimagined scenarios. When a stable rule or reproducible defect is discovered, convert findings into structured test cases for regression protection.

## 13. End-to-end example: testing assignment submission

Suppose an online learning platform lets learners upload assignment files before a deadline. Learners can replace submissions if assignment policy allows. Teachers view and grade submissions afterward.

### 13.1. The familiar path

Testers typically choose:

- Learner with an active account.
- Open course.
- Assignment not yet expired.
- Valid, small PDF file.
- Stable connection.
- Submit once and receive success message.

This path verifies the main flow. It does not thoroughly test permissions, timing, data, idempotency, states, and integration failures.

### 13.2. Listing assumptions

| Assumption | Potential anchoring source | How to test counterexamples |
|---|---|---|
| Learners always submit once | Habit when running tests | Resend same request; replace submission; reload page after submitting |
| PDF is the only format that matters | Old dataset | Try other supported formats and prohibited formats |
| Submitting before deadline always succeeds | Main flow | Try locked accounts, closed assignments, or revoked permissions |
| Network is stable | Test environment | Disconnect before, during, and after upload |
| Deadline follows local time | UI display | Change timezone, test exact boundary, and compare against server time |
| Success message means data saved | UI text | Re-read records and download file after receiving response |
| Teachers can view all submissions | Familiar role | Try another class, archived items, and revoked permissions |

### 13.3. Expanding tests across dimensions

| Code | Scenario | Outcome to verify |
|---|---|---|
| SUB-01 | Submit valid PDF before deadline | Submission saved; learner sees submitted status |
| SUB-02 | Empty file | Rejected with clear reason; no phantom submission created |
| SUB-03 | Oversized file | Rejected; displayed limit and error code consistent |
| SUB-04 | Unsupported format | Rejected; invalid file not saved |
| SUB-05 | Filename with Unicode and special characters | Name displays properly; path or content not corrupted |
| SUB-06 | Submit at exact expiration instant | Result obeys confirmed timestamp boundary rule |
| SUB-07 | Submit past deadline | Rejected or flagged late per policy |
| SUB-08 | Network drops mid-upload | No fake completed record created; retry handles properly |
| SUB-09 | Send same request twice | No duplicate records or files created outside policy |
| SUB-10 | Learner loses permissions while page is open | Request blocked based on permissions at processing time |
| SUB-11 | Teacher outside class views submission | Unauthorized data inaccessible |
| SUB-12 | Assignment closed during upload | Outcome obeys status check timing and contract |

These tests are starting points. Exact outcomes for SUB-06, SUB-07, and SUB-12 must be determined from policy on server receive timestamp, upload completion time, and assignment locking rules.

### 13.4. Crafting a test to refute an assumption

Example assumption: "If the UI reports submission succeeded, the work was saved."

Refutation test:

1. Upload a valid file in the test environment.
2. Cause the storage service to fail after the API receives data yet before write completion.
3. Observe API response and UI message.
4. Re-read submission list and test file download.
5. Check job status and logs by correlation ID.

Expected result must match the contract: the system must not report submitted successfully if data is not durably saved. If processed asynchronously, status may be Processing; the test must distinguish that state from Submitted.

## 14. From exploratory findings to reusable test cases

A finding from an exploratory testing session becomes a useful regression test only when reproducible and paired with a clear oracle.

Record at minimum:

| Field | Content |
|---|---|
| Finding ID | Unique identifier |
| Context | Version, environment, role, and configuration |
| Initial assumption | What the tester thought would happen |
| Actions | Steps and data used |
| Observations | Responses, states, logs, or side effects |
| Expectation | Rule or source defining correct behavior |
| Discrepancy | How actual differed from expected |
| Reproducibility | Always, conditional, or not yet reproduced |
| Risk | Impact and affected scope |
| Regression test | Test case or automation created from the finding |

If expectations are unclear, log it as a question or finding needing confirmation—do not invent a PASS/FAIL test from guesses.

### 14.1. Session-based exploratory testing

Exploration can be organized into sessions with fixed duration and goals:

- **Charter:** objective, scope, and risks to explore.
- **Setup:** data, accounts, environment, and tools.
- **Session:** execute, observe, adjust hypotheses.
- **Notes:** record actions, findings, questions, and areas tried.
- **Debrief:** summarize evidence, remaining risks, and tests to convert to regression.

Example charter:

"Explore assignment submission on mobile devices near the deadline. Focus on access permissions, upload states, disconnects, duplicate submissions, and time display. Record states that learners might misinterpret as successfully submitted."

Charters keep exploration purposeful while letting testers adapt paths when unexpected behavior appears.

## 15. Using systematic techniques to balance experience

Experience and exploration should combine with test design techniques to reduce reliance on memory.

| Technique | How it helps reduce blind spots |
|---|---|
| Equivalence partitioning | Forces considering both valid and invalid classes |
| Boundary value analysis | Draws focus immediately below, at, and immediately above thresholds |
| Decision tables | Lists combinations of conditions and actions instead of only familiar flows |
| State transitions | Examines intermediate states, transitions, and repeated actions |
| T-way testing | Systematically covers interactions among multiple parameters |
| Structural coverage | Finds unexecuted branches and conditions in code |
| Risk-based testing | Balances memorable bugs against consequence and likelihood |
| Specification by example | Clarifies behavior via concrete examples and acceptance criteria |

You do not need every technique for every change. Pick techniques based on feature structure, risk level, and the type of blind spot being addressed.

## 16. Reviewing bias during a test design session

Before finalizing a test suite, ask yourself:

**On understanding**

- Am I relying on current requirements or remembering how the old system worked?
- Are any terms or conditions interpreted purely from personal experience?
- Is there another reasonable interpretation not yet considered?

**On data and paths**

- Am I using only familiar accounts, devices, and data?
- Do any tests run only the success flow?
- Have boundary values, empty data, duplicates, and unusual data been considered?
- Were any states or combinations skipped because setup seemed hard?

**On evidence**

- Are PASS conclusions based on oracles and actual state?
- Are automated tests skipped, overly mocked, or asserting too weakly?
- Am I dismissing an observation that contradicts my initial assumption?

**On priorities**

- Am I spending too much time on easily recalled bugs?
- Have rare yet high-impact risks been considered?
- Are untested scope and reasons recorded?

## 17. Recording assumptions and residual risks

No project can test every scenario. What matters is knowing which areas remain untested and why.

A simple tracking table:

| ID | Assumption or untested area | Current evidence | Residual risk | Decision |
|---|---|---|---|---|
| ASM-01 | Deadline uses server time | API spec does not state clearly | UI and server may diverge | Await owner confirmation |
| ASM-02 | Retry with same request ID creates no duplicate submission | Idempotency contract | Duplicate record possible on timeout | Add integration test |
| ASM-03 | Screen reader can operate submit button | No accessibility testing yet | Users unable to finish task | Add accessibility tour |

Do not write "no risk" merely because no defects were found. Record what was tested, evidence sources, and test limitations.

## 18. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Using only frequently run test cases | Repeats old paths and misses new risks | Periodically seek counterexamples and new exploratory tours |
| Treating personal experience as a rule | Unfounded oracles | Confirm with requirements and business owners |
| Seeking only evidence confirming assumptions | Misses contradictory data | Write tests capable of refuting assumptions |
| Focusing solely on recent defects | Misses less-mentioned risks | Evaluate by impact and likelihood |
| Using only familiar accounts and devices | Lacks role and environment perspectives | Expand personas, devices, permissions, and data |
| Assuming networks and services are always up | Fails to test errors, timeouts, and recovery | Inject faults at dependency boundaries |
| Trusting automated reports without checking | May accept skipped tests or weak assertions | Inspect scope, data, and actual evidence |
| Treating exploration as random clicking | Findings hard to reproduce and trace | Use charters, notes, and debriefs |
| Trying to eliminate all bias with checklists | Checklists turn into formal ritual | Use questions to spark new angles and verify evidence |

## 19. Bias recognition checklist before finalizing tests

- [ ] Experience-based assumptions are explicitly recorded.
- [ ] Each critical assumption has at least one verification or counterexample.
- [ ] Expectations are checked against current requirements and version.
- [ ] Focus is not limited to easily remembered bugs or recent changes.
- [ ] Perspectives of relevant roles and user groups are included.
- [ ] Valid, invalid, empty, duplicate, and boundary data are considered.
- [ ] Timing, timezones, connectivity, retries, and abnormal states are examined.
- [ ] Failure and recovery tests exist at key boundaries.
- [ ] Automated results are inspected for scope, skips, and assertions.
- [ ] At least one independent perspective or extra exploratory tour is included.
- [ ] Reproducible exploratory findings are logged as tests or questions.
- [ ] Untested areas, reasons, and residual risks are recorded.

## Conclusion

Experience is a powerful source of insight, yet can trap testers into repeating familiar paths, clinging to old assumptions, and overlooking contradictory evidence. Confirmation, anchoring, availability, familiarity, normalcy, optimism, and automation biases can all skew a test suite. Reducing blind spots requires stating assumptions explicitly, actively seeking counterexamples, broadening user and data perspectives, using exploratory tours, combining systematic test design techniques, and seeking independent review. When every conclusion rests on oracles, evidence, and explicit limits, experience becomes a verifiable advantage rather than a source of blind spots.
