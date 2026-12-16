# The Bug Report Lifecycle and Verification After a Fix

> **Chapter:** Results and Bug Reports  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and test types; designing test cases, preparing data and environments, choosing manual or automated testing, logging bugs, and assessing risk-based coverage.

## 1. A Valuable Bug Report Must Help the Team Reproduce and Confirm the Issue

A tester runs the ticket booking flow. When two customers try to hold the same seat simultaneously, the system occasionally creates two active holds. The tester sends a message: "Ticket booking has a bug, please fix." The developer does not know which build, which showtime, which data, whether the two requests ran concurrently, or what the expected result is. The team has to ask follow-up questions, rerun multiple times, and may fail to reproduce it.

Later, the tester submits a different bug report containing: build, environment, test accounts, showtime, seat, two request IDs, steps to reproduce, expected result, actual result, timestamp, and sanitized logs. The team can investigate, determine the impact scope, fix the bug, and plan verification.

A **defect/bug report** is a structured record describing a discrepancy between actual behavior and required or expected behavior, accompanied by the information needed to assess, reproduce, resolve, and verify it. A good bug report helps different roles share a single verifiable truth.

The **defect lifecycle** is the sequence of states and activities from detection, logging, classification, prioritization, assignment, fixing, and re-verification through closure or reopening. Specific status names and workflows vary across teams, yet each state transition must have clear conditions and responsibilities.

Bug reports are not meant to blame individuals. The goal is to describe risks and evidence so the team improves the product.

### Learning Objectives

After this lesson, learners can:
- Distinguish observed failure, defect in the product, and the defect report recording the defect.
- Write clear titles, descriptions, steps to reproduce, expected/actual results, and evidence.
- Record build, environment, data, frequency, and occurrence conditions.
- Distinguish severity from priority and assess impact by risk.
- Participate in triage and handle duplicates, incomplete reports, not-a-defect items, and cannot-reproduce cases.
- Track the lifecycle from New to Closed/Reopened per team workflow.
- Confirm fixes with retest and assess related regression scope.
- Record verification outcomes, limitations, and evidence to support release decisions.

## 2. Distinguishing Failure, Defect, and Defect Report

These three concepts are often used interchangeably, yet they describe different things.

| Concept | Meaning | Example |
|---|---|---|
| **Error** | A human action or misconception that can introduce an issue. | The author of a fee formula omits a coupon condition. |
| **Defect/Fault/Bug** | A flaw in a product, code, config, document, or data. | The total calculation function fails to subtract discounts properly. |
| **Failure** | Incorrect behavior observed when running or using the system. | A customer is charged 300,000 VND instead of 250,000 VND. |
| **Defect report** | An evidence-based record describing and tracking a defect. | A ticket recording build, inputs, expected/actual, steps, and impact. |

Not every defect produces a failure under all conditions. A faulty code branch may never be triggered. Conversely, an observed failure can stem from environment, data, or test setup rather than a product defect.

### 2.1. When Should a Defect Report Be Created?

Create a bug report when there is evidence of a discrepancy against requirements, contracts, standards, or accepted behavior. If the cause is uncertain, an investigation issue can still be logged with an appropriate label, provided it describes observations and uncertainty level.

Do not immediately conclude "code bug" after seeing a single timeout. Record the failure, conditions, environment, and evidence; then classify together with the team.

### 2.2. Do Not Turn Every Question into a Defect

These situations may require different handling:
- Unclear requirement: create a clarification/question.
- Incorrect environment config: log an environment issue or incident per workflow.
- Faulty test script: create a test defect.
- Behavior matches requirements yet fails to meet a user need: propose a change/enhancement.
- Irreproducible failure: preserve evidence, continue investigating, or monitor per policy.

Proper classification keeps the defect backlog reflective of product risk.

## 3. Bug Reports Sit Inside the Quality Feedback Loop

A defect typically passes through multiple roles:
- Tester or user detects and logs it.
- QA/triage checks information quality and scope.
- Product owner or business owner assesses impact.
- Developer analyzes cause and proposes a fix.
- Reviewer inspects the change.
- QA confirms the fix.
- Release owner decides whether sufficient evidence exists to release.

One person may wear multiple hats in a small team. What matters is that decisions and evidence are recorded.

### 3.1. A Bug Report Must Answer Four Questions

1. **What happened?** Describe the concrete observation.
2. **What should have happened?** State the expected result and grounding source.
3. **How to reproduce it?** Provide sufficiently accurate conditions and steps.
4. **What is the impact?** State affected users, data, business flows, frequency, and severity.

If any of these four questions is missing, the recipient may need additional investigation before starting work.

## 4. Clear and Searchable Bug Report Titles

The title should state the incorrect behavior, object, or key condition. Avoid generic titles like:
- "Bug".
- "Ticket booking error".
- "Does not work".
- "Urgent!!!".

A useful pattern:

~~~text
[Area] [Condition] — [Observed incorrect behavior]
~~~

Examples:
- [Booking] Two concurrent hold requests for the same seat create two ACTIVE holds
- [Payment] Callback with duplicate event ID issues an additional ticket
- [Import] Accented UTF-8 files render garbled in reports
- [Access] Tenant B user can view Tenant A orders

### 4.1. Titles Should Not Assert Causes Without Evidence

"Database race condition causes duplicate hold" may be a hypothesis, not a proven fact. The title should describe the observation: "Two concurrent requests create two ACTIVE holds for the same seat". Root cause analysis is recorded separately once backed by evidence.

## 5. Key Fields of a Defect Report

A bug report may use the following template:

| Field | Information to Record | Why It Is Needed |
|---|---|---|
| ID | Unique identifier assigned by tool | Referencing and linking. |
| Title | Specific incorrect behavior | Searching and triage. |
| Summary | Brief description of the issue | Quick comprehension. |
| Environment | QA/staging, OS, browser, device, service version | Determining scope. |
| Build/commit | Version exhibiting the failure | Reproducing and verifying fix. |
| Preconditions | Initial state, permissions, data | Recreating right conditions. |
| Steps to reproduce | Sequential, exact steps | Reproduction. |
| Expected result | Correct behavior and basis | Establishing oracle. |
| Actual result | Observation, error code, wrong value | Proving failure. |
| Reproducibility | Always, intermittent, rate | Assessment and investigation. |
| Severity | Impact seriousness | Risk assessment. |
| Priority | Remediation urgency | Planning. |
| Evidence | Sanitized logs, screenshots, traces, request IDs | Investigation. |
| Scope/impact | Affected users, tenants, data, flows | Assessing scope. |
| Workaround | Way to reduce impact if any | Temporary operation. |
| Links | Requirements, test cases, releases, incidents, duplicates | Traceability. |

Not every tool has all fields. Some details can go into the description, as long as readers can find and update them.

## 6. Writing Repeatable Steps to Reproduce

Steps to reproduce should be concrete actions, in exact sequence, sufficient for someone else to execute.

### 6.1. Basic Structure

1. Open the right environment and build.
2. Log in with the appropriate test role/account.
3. Prepare initial data.
4. Perform the action.
5. Record timestamps or request IDs if available.
6. Observe the result.

Example:

~~~text
Preconditions:
- Environment: QA
- Build: web 2.8.1, booking-service 2.8.1
- Show: SHOW-101, status OPEN
- Seat: A12, status AVAILABLE
- Customers: H1 and H2, both have booking permission
- No active hold exists for SHOW-101/A12

Steps:
1. Sign in as H1 in browser session A.
2. Sign in as H2 in browser session B.
3. Submit the hold request for SHOW-101/A12 from both sessions
   within the same test window.
4. Record both request IDs and response bodies.
5. Query the active holds for SHOW-101/A12 using the approved test view.

Expected:
- Exactly one request succeeds.
- The other request is rejected as unavailable/conflict.
- Exactly one active hold exists.

Actual:
- Both requests returned success.
- Two active holds exist for the same show and seat.
~~~

This is an illustrative example. Actual endpoints, statuses, and error codes must follow the contract of the system under test.

### 6.2. Avoid Vague Steps

Do not write:
- "Try booking a few times".
- "Do as usual".
- "Refresh then error".
- "Run test and see fail".

State exact page, action, data, role, timing, and observation. If the bug depends on concurrency, describe how concurrency was created and the corresponding evidence.

### 6.3. If Not Consistently Reproducible

Record:
- Attempt count and occurrence count.
- Time window, load, or special conditions.
- Build, environment, and device.
- Request/event/correlation IDs.
- Logs or traces.
- Factors that changed between passing and failing runs.

Example: "Occurred 3/20 times when two requests started in the same time window; did not reproduce when run sequentially." This is more useful than concluding "random bug".

## 7. Expected Result and Actual Result Must Be Separated

Expected results must come from requirements, acceptance criteria, API contracts, business rules, or agreed standards. Actual results must be verifiable observations.

| Item | Good Example | Insufficient Example |
|---|---|---|
| Expected | "Only one ACTIVE hold per show/seat." | "System works properly." |
| Actual | "Two ACTIVE holds HOLD-101 and HOLD-102 were saved." | "Looks duplicated." |
| Expected source | "Booking rule BR-12, acceptance criterion AC-4." | No source. |
| Evidence | Request ID, state query, filtered trace. | Verbal account only. |

Do not write expected results based on how the current implementation works. If requirements conflict or are unclear, note clearly that confirmation is needed rather than deciding unilaterally.

## 8. Severity and Priority Are Not the Same

**Severity** describes how serious the impact is when the defect occurs. **Priority** describes how urgently or in what order it should be addressed in the plan. The two are related yet distinct.

| Example | Possible Severity | Possible Priority |
|---|---|---|
| Overcharging many customers | Critical/High | P0/P1 |
| Core feature lost for a small role | High | P1/P2 depending on release |
| Alignment bug on rarely used page | Low | P3/P4 |
| Personal data leaked across tenants | Critical | P0 |
| Typo on upcoming campaign banner | Low | Possibly P1 due to timing |

Level names and scales depend on the organization. Do not apply this table as a rigid rule.

### 8.1. Assessing Severity

Consider:
- Business or financial damage.
- Number of affected users/tenants.
- Whether data is lost, corrupted, or leaked.
- Whether security, privacy, or compliance is violated.
- Whether a core function is blocked.
- Whether a safe workaround exists.
- Whether the failure can spread or repeat.

### 8.2. Assessing Priority

Consider:
- How near the release/deadline is.
- Impact on current goals.
- Whether a workaround exists.
- Cost of delay.
- Dependencies with other work.
- Frequency and exploitability.
- Agreed resources and handling order.

A high-severity defect usually needs high priority, yet final decisions consider release context and overall risk. Do not lower severity just because fixing is not yet scheduled.

## 9. Reproducibility and Occurrence Frequency

Reproducibility helps the team assess evidence reliability and how to investigate.

You can record:
- Always: reproduces on every attempt under the same conditions.
- Frequent: occurs often though not every time.
- Intermittent: occurs irregularly, often depending on timing/state.
- Once: observed only once, not yet reproduced.
- Not reproducible: could not reproduce under tried conditions.

Include the denominator when possible, e.g., 8/10 attempts. "Sometimes" is insufficient for assessment.

### 9.1. Unable to Reproduce Does Not Mean Nonexistent

Failures can depend on:
- Race conditions.
- Load or resources.
- Rare data.
- Clock/timezone.
- Cache/replica lag.
- Browser/device/version.
- Event ordering or retries.
- Feature flag configuration.
- Network or providers.

Keep original evidence and describe tried conditions. Do not auto-close just because one rerun passed.

## 10. Evidence: Screenshots, Logs, Traces, and Data

Evidence must help the recipient confirm observations and reproduce, while staying safe.

### 10.1. Useful Evidence

- Screenshots or videos showing UI state.
- Secret-stripped requests/responses.
- Request ID, event ID, workflow ID, and correlation ID.
- Logs with timestamps and component/version.
- Relevant traces or spans.
- Before and after records/states.
- Minimal input file that reproduces the issue.
- Browser console/network captures when appropriate.
- Automated test results and reports.

### 10.2. Evidence Needs Context

A screenshot without build, user role, or prior steps can be hard to use. Filenames should link to defect ID or execution ID; captions should state what the image proves.

### 10.3. Protecting Sensitive Data

- Do not attach passwords, API keys, session cookies, or tokens.
- Mask emails, phone numbers, addresses, and personal data when unnecessary.
- Use test/synthetic data instead of real customer data.
- Do not include card details or secrets in screenshots/logs.
- Restrict access to artifacts.
- Comply with retention and evidence deletion workflows.

If sensitive data is needed for investigation, use secure channels and approved access; do not paste directly into general tickets.

## 11. Triage: Assessing and Classifying Bug Reports

Triage is the team activity of reviewing bug reports to decide validity, impact, priority, owner, and handling direction.

### 11.1. Triage Questions

1. Is there enough information to understand and reproduce?
2. Is the expected result grounded?
3. Is this a product defect, test issue, environment issue, or change request?
4. Is there a duplicate bug report?
5. What are the scope and impact?
6. Are severity/priority appropriate?
7. Is there a workaround or risk mitigation?
8. Who owns it and when is the next decision needed?

### 11.2. Common Triage Outcomes

- Accept: confirm defect requires action.
- Need information: need additional steps/evidence.
- Duplicate: link to original bug report.
- Not a defect: behavior matches requirement/contract.
- Environment issue: error caused by config/infrastructure.
- Test issue: error in script, data, or setup.
- Deferred: risk accepted and intentionally postponed.
- Enhancement: proposal to change beyond current behavior.

Do not use "Not a defect" to dismiss a real user need; logging a separate enhancement or clarification may be needed.

## 12. Duplicates and Linking Bug Reports

Multiple people may spot the same issue. Duplicates should link to the original bug report to:
- Maintain a single place tracking fix status.
- Preserve evidence from different discoveries.
- Understand broader impact scope.
- Avoid counting the same defect multiple times in reports.

When marking a duplicate:
- Record the original bug report ID.
- Check whether new evidence adds different conditions or environments.
- Retain information on affected users/flows if different.
- Do not delete the original report or valuable evidence.

If two failures share the same symptom yet have different causes, two linked defects may be needed instead of hastily merging.

## 13. Bug Report Lifecycle and Responsibilities at Each Step

Sample workflow:

~~~mermaid
flowchart TD
    A["Detected"] --> B["New / Reported"]
    B --> C["Triage"]
    C -->|Need details| D["Need Information"]
    D --> C
    C -->|Accepted| E["Assigned"]
    C -->|Duplicate| F["Linked to Existing"]
    C -->|Not a defect / Environment / Test issue| G["Reclassified or Closed"]
    C -->|Deferred| H["Deferred"]
    E --> I["In Progress"]
    I --> J["Resolved / Ready for Retest"]
    J --> K["Retest"]
    K -->|Pass| L["Closed"]
    K -->|Fail| M["Reopened"]
    M --> I
    H --> C
~~~

This is a reference workflow. Teams may use other statuses, yet entry/exit criteria must be clearly defined.

| Stage | Primary Responsibility | Evidence/Outcome |
|---|---|---|
| Detected/Reported | Finder | Observation and defect report. |
| Triage | QA, product, engineering | Classification, severity, priority, owner. |
| Assigned | Assignee | Scope and plan. |
| In Progress | Developer/team | Analysis, changes, and linked commit/PR. |
| Resolved/Ready for Retest | Developer/reviewer | Build with fix and change description. |
| Retest | QA/tester | Verification result on the right build. |
| Closed | Owner per workflow | PASS evidence and closing conditions. |
| Reopened | QA/triage | Evidence that fix did not resolve defect. |
| Deferred | Product/release owner | Accepted risk, reason, and review date. |

### 13.1. Resolved Does Not Mean Closed

Resolved usually means the development team provided a fix or marked it handled. Closed should be used only when the workflow's verification criteria are met. Some workflows use "Fixed" instead of "Resolved"; meanings must still be agreed upon.

### 13.2. Do Not Change Status Without Evidence

If a developer says "fixed" without a testable build yet, the defect may sit in Ready for Retest/Resolved per workflow, but should not be closed yet. Testers must record an independent verification result.

## 14. Cause Analysis and Fix Notes

Developers can investigate root cause, though initial bug reports do not need to guess causes. Separate:
- Observation: what was seen.
- Hypothesis: theory under investigation.
- Root cause: verified cause.
- Fix: change made to resolve it.
- Prevention: process/architecture/test changes to reduce recurrence.

### 14.1. Information When Moving to Retest

The fixer should provide:
- Build/commit containing the fix.
- Brief description of changed behavior.
- Confirmed condition or cause if known.
- Required configuration/feature flags.
- Migrations or data to prepare.
- Affected areas.
- Tests the developer ran.
- Remaining limitations.

Do not write just "Done". Testers need to know which build can be verified and what conditions changed.

## 15. Retest: Confirming the Defect Is Fixed

**Retest** (confirmation testing) is re-executing the test or scenario that detected the defect on a build containing the fix to determine whether the original discrepancy is resolved.

### 15.1. Before Retesting

Verify:
- Build/version matches the fix.
- Environment and configuration are appropriate.
- Feature flags and migrations are applied.
- Initial data satisfies preconditions.
- Test account has the right role/permissions.
- Necessary dependencies are ready.
- Original bug report and expected result remain accurate.

If run against an old build by mistake, a fail does not prove the fix failed. If setup differs from original conditions, a pass does not prove the defect is fixed.

### 15.2. Performing Retest

1. Reread the defect report and steps.
2. Recreate preconditions.
3. Execute the exact steps that caused the failure.
4. Observe actual result on the fixed build.
5. Compare with expected result.
6. Check related states/side effects.
7. Collect new evidence.
8. Record PASS/FAIL/BLOCKED and execution conditions.

Retest should reproduce the original bug-triggering condition. If the defect involves concurrency, running sequentially is not an adequate retest. If the bug occurred only on one browser/version, verify in that environment or state the limitation clearly.

### 15.3. Retest Outcomes

- **PASS:** original failure no longer occurs and confirmation criteria are met.
- **FAIL:** defect still reproduces or a related discrepancy remains.
- **BLOCKED:** cannot verify because build, environment, data, or dependencies are unavailable.
- **INCONCLUSIVE:** evidence is insufficient or reproduction conditions were uncontrolled.

Do not change BLOCKED to PASS just because no error appeared in an invalid run.

## 16. Reopened or New Defect?

If retest shows the same defect persists, reopen the original bug report per workflow. Add:
- Build tested.
- Reproduction steps.
- New expected/actual.
- New evidence.
- Differences compared to the previous attempt.

If the fix resolved the original bug yet introduced a different bug, create a new defect and link it to the original defect. Do not lump every regression into the old ticket, as history and scope are lost.

### 16.1. Example

- Original bug: duplicate callback creates two tickets.
- After fix: duplicate callback creates no duplicate ticket, yet a valid first callback issues no ticket.
- The original defect may PASS retest under the duplicate condition.
- The new bug is a distinct regression needing a new ticket, linked to the fix change.

If part of the same rule remains wrong, the original defect may be reopened. Triage decides based on verified scope and cause.

## 17. Retest Does Not Replace Regression Testing

**Retest** answers: "Is this specific defect fixed?" **Regression testing** answers: "Did the change break other previously working behavior?"

| Aspect | Retest | Regression |
|---|---|---|
| Objective | Confirm original defect. | Detect unintended side effects. |
| Scope | Narrow, focused on initial failure. | Related features based on risk. |
| Test basis | Original defect report and expected result. | Requirements, dependencies, and risk history. |
| Outcome | PASS/FAIL/BLOCKED for the defect. | Results of related tests. |
| Timing | After a fix is available. | After changes and before release per policy. |

Example fix to discount calculation logic:
- Retest: rerun the exact order and coupon that produced the wrong amount.
- Regression: check other discount types, minimum thresholds, refunds, invoices, and totals across related flows.

### 17.1. Selecting Regression by Risk

Consider:
- Changed components and dependencies.
- Business flows calling the component.
- Severity of the original defect.
- Similar historical defects.
- Affected data and permissions.
- Release scope and time.
- Invariants that could be violated.

You do not need to run the entire suite in every case, yet you must clearly record which scope ran and which did not.

## 18. Checking the Fix Across Multiple Conditions

A fix may solve the reproduction case while still failing on boundaries or other branches.

After the main retest, consider:
- Boundary values before/after conditions.
- Valid and invalid inputs.
- Different roles/permissions.
- Duplicate data and retries.
- Before/after states.
- Affected browsers/devices/versions.
- Load/concurrency if relevant.
- Side effects and pre-existing data.
- Backward compatibility or migrations.

Do not expand retest endlessly. Pick variants tied to the defect, change, and risk; the rest belongs to regression or other test scopes.

## 19. Post-Fix Verification Evidence

A retest note should include:

| Field | Example |
|---|---|
| Defect ID | BUG-204 |
| Fix build | web 2.8.2 / service 2.8.2 |
| Environment | QA |
| Retest date | Execution date/time in recorded timezone |
| Tester | Executor role/person per workflow |
| Original scenario | Two customers hold the same seat concurrently |
| Preconditions | Show open, seat AVAILABLE, two valid accounts |
| Result | PASS/FAIL/BLOCKED |
| Actual observation | One hold succeeded, the other request was rejected |
| State verification | Only one ACTIVE hold |
| Evidence | Request IDs, trace, sanitized screenshots |
| Regression scope | Tests run and not run |
| Remaining risk | Remaining limitations if any |

### 19.1. Evidence Must Attach to the Right Build

Record exact version or commit. A post-fix screenshot lacking build/environment may fail to prove which release was verified.

### 19.2. Do Not Delete Old Failure Evidence

Keep links to original evidence for before/after comparison. New evidence supplements retest results; do not overwrite history so the team keeps the audit trail.

## 20. Complete Example: Bug Report and Fix Verification for Duplicate Callbacks

### 20.1. Initial Bug Report

**Title:** [Payment] Callback with same event ID issues two tickets for one order

**Summary:** When the provider resends a success callback with the same event ID, the system creates an extra ticket for an already paid order.

**Environment:** QA, payment sandbox, build booking-service 2.8.1.

**Preconditions:**
- Order O-200 is in PENDING status.
- No ticket exists for the order yet.
- Event EVT-9001 has a valid signature.
- Test account and sandbox reference are isolated.

**Steps:**
1. Send success callback EVT-9001.
2. Wait for workflow processing to complete.
3. Verify order is PAID and ticket is created.
4. Resend identical callback EVT-9001.
5. Wait for workflow to finish.
6. Query ticket count belonging to order O-200.

**Expected:**
- Duplicate callback is handled idempotently.
- Order remains PAID.
- Only one ticket exists for the order.
- No second payment logic is triggered.

**Actual:**
- Two tickets exist for the same order after the second callback.

**Evidence:**
- Both request/correlation IDs.
- Event ID EVT-9001.
- Build and timestamp.
- Query result with sensitive data removed.
- Traces of both executions.

### 20.2. Post-Fix Verification

Developer provides build 2.8.2 and change link. Tester:
1. Verifies build 2.8.2 in QA.
2. Creates a new order O-201 in PENDING.
3. Sends callback EVT-9002.
4. Waits for task to reach terminal state.
5. Resends identical EVT-9002.
6. Waits for duplicate processing.
7. Verifies order is PAID and only one payment/ticket logic executed.
8. Stores new evidence.

If all criteria pass, record retest PASS for the original defect. Then run regressions covering valid callbacks, declined callbacks, amount/currency mismatches, distinct event IDs, and retries after timeout.

## 21. Test Result Reporting and Defect Summaries

A test run report should distinguish:
- Passed: test ran and met expected.
- Failed: test ran and observed discrepancy.
- Blocked: unable to run or conclude due to dependency/precondition.
- Not run: not executed yet.
- Inconclusive: insufficient evidence.

Do not merge Blocked or Not run into Passed. When reporting defects:
- Total defects by severity/priority.
- New, reopened, deferred, and closed defects.
- Open defects by release.
- Defects with workarounds.
- Security/data-loss defects.
- Retest PASS/FAIL/BLOCKED.
- Regression scope and results.

### 21.1. Reading Numbers in Context

A release with few open defects does not automatically have high quality if coverage is low or tests are blocked. A release with many defects found during testing may reflect stronger detection activity.

Look alongside:
- Risk coverage.
- Test execution coverage.
- Severity distribution.
- Escaped defects.
- Reopen rate.
- Defect age.
- Failure diagnosis time.
- Flaky/blocked test rate.

Do not use raw bug counts alone to rank individuals or teams.

## 22. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Title "Bug does not run" | Hard to search and triage. | State area, condition, and wrong behavior. |
| Missing expected result | No oracle to determine defect. | Cite relevant requirement/contract. |
| Vague steps | Others cannot reproduce. | Record preconditions, data, and each step. |
| Guessing root cause in report | Investigation steered wrong. | Separate observation and hypothesis. |
| Omitting build/environment | Occurrence scope unknown. | Record version, config, and device. |
| Merging severity and priority | Inconsistent remediation decisions. | Assess impact and urgency separately. |
| Closing when developer says fixed | No proof fix works. | Retest on the right build. |
| Retesting only happy path | Misses boundaries and related branches. | Choose regression by risk. |
| Running against wrong build | Pass/fail conclusion unreliable. | Verify build before retest. |
| Reopening every regression into old ticket | Loses history and new bug scope. | Create new defect and link when behavior differs. |
| Not keeping original evidence | Cannot compare before/after. | Preserve evidence per retention. |
| Attaching secrets/PII | Creates security and privacy risk. | Mask and use test data. |
| Merging blocked into pass | False quality report. | Keep statuses separate. |

## 23. Defect Report and Retest Record Templates

### 23.1. Defect Report Template

~~~text
DEFECT ID:
TITLE:

SUMMARY:
[What happens, under what conditions, what impact?]

ENVIRONMENT:
- Environment:
- Build / commit:
- OS / browser / device:
- Config / feature flags:

PRECONDITIONS:
- Role/account alias:
- Data state:
- Dependency state:

STEPS TO REPRODUCE:
1.
2.
3.

EXPECTED RESULT:
[Behavior per requirement/contract; cite source.]

ACTUAL RESULT:
[Specific observation; error code/value/state.]

REPRODUCIBILITY:
[Always / frequency / attempts]

IMPACT:
[User, data, business flow, scope]

SEVERITY:
PRIORITY:
WORKAROUND:

EVIDENCE:
[Sanitized logs/traces/request IDs/screenshots]

RELATED:
[Requirement / test case / duplicate / incident]
~~~

### 23.2. Retest Record Template

~~~text
DEFECT ID:
FIX BUILD / COMMIT:
ENVIRONMENT:
RETEST DATE:
TESTER / ROLE:

ORIGINAL SCENARIO:
PRECONDITIONS:
STEPS EXECUTED:

EXPECTED:
ACTUAL:
RESULT: PASS / FAIL / BLOCKED / INCONCLUSIVE

STATE / SIDE EFFECT CHECK:
EVIDENCE:
REGRESSION SCOPE:
REGRESSION RESULT:
REMAINING RISK:
NEXT ACTION:
~~~

### 23.3. Pre-Submission Checklist

- [ ] Title describes specific incorrect behavior.
- [ ] Includes build, environment, and configuration.
- [ ] Preconditions and data are reproducible.
- [ ] Steps are sufficiently precise.
- [ ] Expected has a grounded source.
- [ ] Actual is a concrete observation.
- [ ] Reproducibility includes frequency/denominator if available.
- [ ] Severity and priority assessed separately.
- [ ] Evidence links to right request/trace/build.
- [ ] Secrets and personal data protected.
- [ ] Checked for duplicates or related issues.

### 23.4. Pre-Closure Checklist

- [ ] Right build with fix verified.
- [ ] Retest used right preconditions and original scenario.
- [ ] Expected/actual recorded clearly.
- [ ] Related states and side effects checked.
- [ ] New evidence stored and linked.
- [ ] Risk-based regression executed or limitations recorded.
- [ ] Original failure no longer exists.
- [ ] If another failure exists, decided whether to reopen or create new defect.
- [ ] Closed status follows workflow and owner.

## 24. Practice Exercise

### Scenario

In the QA environment, a tester notices that after successful payment, the order history page occasionally still shows PENDING for a few seconds. A confirmation email arrives afterward. Upon refreshing, the status usually changes to PAID. Another time, a customer is charged yet sees no ticket.

**Tasks:**
1. Determine whether this may be one or multiple defects.
2. Record observations, expected results, and clarification questions on eventual consistency.
3. Write a title and defect report for the case where the customer is charged but has no ticket.
4. Propose severity/priority based on impact.
5. Identify evidence to collect.
6. List possible triage outcomes.
7. Propose post-fix retest.
8. Select regression tests for payment, order history, ticket issuance, and notification.
9. Distinguish when to reopen the original ticket vs. create a new defect.
10. State conditions required before closing the defect.

### Guided Solution

PENDING appearing for a few seconds may be valid consistency delay or a defect if it exceeds committed limits. Clarify the SLA/contract for status and update latency, recording timestamp, build, order ID, payment reference, and correlation ID.

Being charged without receiving a ticket carries high financial and business impact. The bug report should record:
- Masked order/payment reference.
- Timestamp and provider response/callback.
- Payment/order/ticket states.
- Request/event/correlation IDs.
- Reproduction steps and frequency.
- Expected: after payment success, ticket issuance workflow proceeds per contract or exposes clear processing/compensation status.

Retest must use the fixed build and fresh sandbox references, verifying valid callbacks, duplicate callbacks, timeouts, retries, amount mismatches, and worker failures. Regression must cover order history status, ticket issuance, notifications, and idempotency. If the original failure persists, reopen; if the fix resolved it yet introduced a different failure, create a new defect and link it.

## 25. Takeaways

**A good bug report turns an observation into reproducible, prioritizable, and verifiable information.** Separate expected result from actual result, record build/environment/data, describe exact steps, and provide safe evidence. Severity reflects impact; priority reflects remediation urgency. Triage determines the right issue type and owner.

When a developer delivers a fix, Resolved does not automatically mean Closed. Retest must rerun the original scenario on the right build and preconditions, verify state/side effects, and store evidence. Regression expands by risk to catch unintended impacts. If the original bug persists, reopen; if different wrong behavior appears, create a new defect and link it.

Before closing a bug report, ask: **"Can someone else reproduce the issue from this report, confirm the fix on the right build, and clearly understand which regressions were or were not tested?"**
