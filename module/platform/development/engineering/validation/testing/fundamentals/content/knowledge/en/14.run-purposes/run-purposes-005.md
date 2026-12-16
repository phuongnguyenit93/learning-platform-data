# Verifying New Features and Verifying Behavior That Must Remain Intact

## 1. One Change Requires Two Testing Questions

A meeting room booking system is running stably. The team adds a **recurring booking** feature so employees can book the same room every Monday for six weeks. After deployment, tests for the new feature may confirm six bookings are scheduled properly. However, this change also touches calendar logic, conflict checks, booking permissions, notifications, and list filters. One successful run for the new feature does not prove single-booking flows still work as before.

Therefore, when software adds a feature or is modified, the team needs to answer two questions:

1. **Does the new behavior work properly according to requirements?** This is the goal of verifying a new feature or changed behavior.
2. **Do behaviors that must remain valid still work?** This is the goal of regression testing.

When a defect has been fixed, there is an even more specific question: **has the previously failing scenario actually been fixed?** This activity is commonly called confirmation testing / retesting. Retesting verifies the specific defect has been resolved; regression testing checks areas that may be impacted by the change.

In the **Run Purposes** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson focuses on selecting and organizing test runs to verify new features and protect existing behavior.

After this lesson, you will be able to:

1. Distinguish new feature testing, confirmation testing/retesting, and regression testing.
2. Identify the objective, test basis, scope, conditions, and exit criteria of each run.
3. Analyze change impact to select suitable regression test cases.
4. Prioritize tests by risk, dependencies, defect history, and impact level.
5. Organize smoke tests, targeted regression, and full regression in pipelines or before release.
6. Prepare builds, environments, data, and initial states so results are repeatable.
7. Evaluate Pass, Fail, Blocked, Not Run, and flaky tests without exaggerating coverage.
8. Report evidence for new behavior, fixed defects, and preserved behavior.

**Running scenario (learning hypothesis):** a meeting room booking app has a web UI, Booking API, database, Calendar Provider, and Notification Service. The team adds recurring bookings and fixes a booking cancellation bug at an exact time boundary. Rules, IDs, and numbers in this lesson are examples only; real projects must use approved requirements and baselines.

## 2. Three Purposes to Distinguish

### 2.1. Verifying New Features or Changed Behavior

This activity checks whether new functionality meets approved requirements, acceptance criteria, and design.

For example, with recurring bookings:

- User selects frequency, end date, and time slot.
- System creates the exact bookings in the series.
- Invalid dates or dates exceeding limits are rejected.
- If one date conflicts, the system handles it per agreed rules.
- Users can view, edit, or cancel the series within supported scope.

The primary test basis consists of new requirements, acceptance criteria, API contracts, data/state models, and related interaction rules.

### 2.2. Confirmation Testing / Retesting

**Confirmation testing** re-runs the case that exposed a failure after a fix is applied, aiming to verify that the specific defect is resolved under the recorded conditions.

Example: previously, cancelling a booking at exactly 120 minutes before start time was wrongly rejected. After fixing, re-run the test with the same account type, booking, timestamp, and oracle to confirm the behavior is now right.

Retesting should focus on:

- Conditions that trigger the defect.
- Initial data and state.
- The build containing the fix.
- The confirmed expected result.
- New evidence and results compared to the prior Fail.

A Retest Pass confirms the checked scenario under those conditions. It does not prove other related areas are unaffected.

### 2.3. Regression Testing

**Regression testing** checks behaviors that already worked and must remain accurate after a change. A change can be a new feature, defect fix, refactor, library upgrade, schema change, config change, or infrastructure deployment.

For example, adding recurring bookings may affect:

- One-time booking.
- Room availability and conflict checks.
- Cancelling a single booking.
- Owner/admin permissions.
- List display and filters.
- Calendar Provider synchronization.
- Sending notifications and handling retries.

Regression is not merely re-running every old test mechanically. The goal is to select a test set sufficient to check behaviors at risk of impact, based on change analysis and risk.

### 2.4. Comparison Table

| Perspective | New / Changed Feature | Confirmation / Retest | Regression |
| --- | --- | --- | --- |
| Primary question | Does the new behavior meet requirements? | Has the specific defect been fixed? | Does existing behavior remain accurate after the change? |
| Test basis | New or modified requirements/acceptance criteria | Defect report and authoritative expected result | Current requirements and behaviors to preserve |
| Scope | New flow and its conditions | Previously failed case and directly related conditions | Directly/indirectly impacted areas and risks |
| Timing | When the feature is testable | After a fix is available | After any change carrying side-effect risk |
| Example | Create a six-booking series | Cancel at exact 120-minute boundary | One-time booking still works, no double booking |
| Conclusion | New feature passes within tested scope | Specific failure no longer reproduces under tested conditions | Selected behaviors still pass within regression scope |

A single run can include all three purposes if clearly categorized by test case and result. However, reports should separate **new features**, **retests**, and **regression** so readers understand which claim each piece of evidence supports.

## 3. Distinguishing Test Run, Test Case, and Test Suite

### 3.1. What Is a Test Case?

A **test case** describes a condition to verify, data, preconditions, execution steps, and expected result. For example, TC-RECUR-VALID-01 tests creating a valid booking series.

### 3.2. What Is a Test Suite?

A **test suite** is a collection of test cases grouped by feature, objective, risk, or level. For example:

- NewFeature_RecurringBooking
- Retest_CancellationBoundary
- Regression_CoreBooking
- Regression_Notifications

Suites may be reorganized by release or pipeline.

### 3.3. What Is a Test Run?

A **test run** is a single execution of a set of test cases on a specific build, configuration, data, and environment. Running the same suite on two different builds constitutes two different test runs.

A test run should record at minimum:

- Run ID and objective.
- Build/commit and configuration.
- Environment and test data.
- List of test cases/versions.
- Executor or pipeline.
- Start/end timestamps.
- Results, evidence, defects, and limitations.

Do not simply say "suite Passed" without specifying suite version, build, and the specific run.

## 4. Identifying Test Basis and Decision Criteria

### 4.1. Sources for New Features

Before running tests, confirm:

- Requirement ID and version.
- Acceptance criteria.
- API contract/schema.
- Data model and state transitions.
- Business rules and exceptions.
- Permissions, roles, and limits.
- Non-functional requirements if the feature has quality impacts.

For example, recurring bookings require clarifying: supported frequencies, maximum occurrences, holiday handling, timezone behavior, partial conflicts, and permission to cancel the whole series vs. individual occurrences.

### 4.2. Sources for Retesting

A defect report should contain:

- Requirement/test basis that established expected behavior.
- Reproduction steps and data.
- Original build and environment.
- Actual failure.
- Reproducibility rate.
- Identified fix or commit.

If the expected result in the defect report was wrong or requirements changed, update the basis before retesting. Do not keep verifying against an outdated expected result.

### 4.3. Sources for Regression

Regression requires knowing:

- Existing requirements that must be preserved.
- Dependencies between modules and services.
- Areas of code/config/schema that changed.
- Flows with defect history.
- Risks that can spread via shared interfaces or shared data.
- Mandatory release criteria.

An old test case is not automatically still valid if requirements changed. Check version and oracle before using it as regression evidence.

### 4.4. Oracles and Expected Results Must Be Independent and Clear

For all three purposes, you must know why the expected result is right. For example, "book weekly for six weeks" must have rules specifying which dates are created, how holidays are handled, and stop conditions. Do not infer rules from current code behavior.

If requirements are unclear:

- Record the question and authorized respondent.
- Mark the test as pending clarification if no oracle exists.
- Continue independent tests that are already clear.
- Do not open a defect solely because actual differs from a personal assumption.

## 5. Systematic New Feature Testing

### 5.1. Moving from Main Flow to Boundary Conditions

For a new feature, analyze by category:

1. **Happy path:** valid inputs and primary flow.
2. **Validation:** missing fields, invalid formats, out-of-range values.
3. **Boundary:** minimum/maximum values, time boundaries, and quantity limits.
4. **State transition:** before/after states and invalid actions.
5. **Permission:** authorized and unauthorized roles.
6. **Integration:** APIs, databases, queues, and external providers.
7. **Error handling:** timeouts, dependency failures, retries, and partial failures.
8. **Non-functional:** performance, security, accessibility, or compatibility per risk.

### 5.2. Example Recurring Booking Requirements

Hypothetical rules:

- Employees are permitted to create weekly recurring series.
- A series has at most six bookings.
- Each occurrence has the same duration and same room.
- If a date is occupied, the system clearly reports the conflicting date; rules for creating the remaining occurrences must be confirmed by the product owner.
- Each created booking has its own ID and links to a series ID.
- Users can view the series and cancel individual occurrences according to granted permissions.

These rules serve as an example basis. If the real product skips conflicting dates or rejects the whole series, expected results must reflect the approved decision.

### 5.3. Test Condition Matrix for a New Feature

| Category | Condition | Verification Point |
| --- | --- | --- |
| Happy path | Create six-occurrence series, no conflicts | Booking count, dates, times, series ID, and status |
| Limit | Create series exceeding max count | Validation and no unintended data created |
| Boundary | Series with only one occurrence | Behavior complies with rules |
| Calendar dates | Series crosses month-end/year-end | Dates calculated accurately |
| Timezone | User and server have different timezones | Absolute timestamp and display are accurate |
| Conflict | One date is occupied | Outcome matches agreed policy |
| Permissions | Viewer creates or cancels series | Rejected with no side effects |
| Retry | Client resends same request after timeout | No duplicate series created |
| Cancellation | Cancel one occurrence or whole series | Scope of change is accurate |
| Integration | Calendar Provider or Notification Service fails | Sync state and recovery behave properly |

### 5.4. Sample New Feature Test Case

**TC-RECUR-VALID-01 — Create a valid recurring booking series**

- **Objective:** verify a user can create a booking series per acceptance criteria.
- **Test basis:** REQ-RECUR-01, AC-RECUR-01, and API contract v2 (hypothetical).
- **Preconditions:** Employee account has permission; ROOM-A is free for all six slots; environment and timezone recorded.
- **Input:** Mondays for six consecutive weeks, 09:00–10:00, same room ROOM-A.
- **Steps:** log in → open recurring feature → enter frequency and end date → preview series → confirm → query bookings by series ID.
- **Expected:** exactly six bookings created; each has accurate date/time, shared series ID, unique booking ID, and status per contract; UI displays series accurately.
- **Evidence:** request/response, series ID, booking IDs, final data, screenshots, and build.
- **Initial status:** Not Run.

### 5.5. Do Not Check Only the UI

A UI test may verify a user can enter frequency, yet you must also verify:

- API receives the right recurrence rule.
- Database persists series and occurrences properly.
- No duplicate bookings are created.
- Retries do not create extra series.
- Corresponding events and notifications fire the exact number of times.
- Cancelling one occurrence does not accidentally cancel the whole series.

New features often touch multiple layers. Choose observation points suited to the claim being proven.

## 6. Confirmation Testing / Retesting After a Defect Fix

### 6.1. Purpose and Scope

Retesting answers: **does the reported failure still happen after the fix?**

Example defect: cancelling a booking at exactly 120 minutes before start time is rejected, even though acceptance criteria allow cancellation at that exact boundary.

Retesting should:

- Reuse the conditions and data that triggered the defect.
- Run on the build containing the fix.
- Keep the oracle based on confirmed requirements.
- Collect fresh actual results.
- Document clearly if environment or conditions changed.

### 6.2. Sample Retest Test Case

**TC-RETEST-CANCEL-BOUNDARY-01 — Cancel booking at exact 120-minute boundary**

- **Defect:** BUG-CANCEL-017 (hypothetical).
- **Test basis:** AC-CANCEL-04, requiring owner to be allowed to cancel when at least 120 minutes remain.
- **Preconditions:** booking Confirmed, matching owner account, startAt is 10:00 in the agreed timezone.
- **Input:** send cancellation request at 08:00:00.
- **Steps:** create booking → verify Confirmed status → set test clock to boundary → send cancel request → read response and final state.
- **Expected:** request accepted and booking transitions to Cancelled.
- **Evidence:** fixed build, clock, request ID, response, and final record.
- **Conclusion:** Pass if the specific failure no longer occurs under recorded conditions; Fail if it still reproduces.

### 6.3. When Is Retesting Not Enough?

Retesting does not replace regression if the fix can affect:

- Adjacent time boundaries.
- Admin/owner cancellation permissions.
- Cancelling recurring series.
- Notifications and Calendar sync.
- Retries or concurrent transactions.
- Flows sharing the time-calculation function.

Retesting verifies the specific defect; regression looks for side effects that may surface elsewhere.

## 7. Regression Testing: Preserving Existing Behavior

### 7.1. Regression Does Not Mean Running Every Test After Every Change

A large full regression suite can take hours or days, require complex environments, and generate results that are hard to triage. For small changes, teams can select targeted regression based on impact analysis. For deep changes, high risk, or pre-release, scope can expand.

Selection must be grounded in:

- Modified components and files.
- Related APIs/schemas or contracts.
- Dependency graph.
- Shared components used by multiple flows.
- Tests that previously caught defects in that area.
- Severity if behavior breaks.
- Magnitude of change and suite reliability.

### 7.2. Change Impact Analysis

A reference workflow:

1. Read the change request, commit, or fix description.
2. Identify affected modules, APIs, schemas, configs, and dependencies.
3. Link related requirements and risks.
4. Locate test cases directly covering those components.
5. Expand to shared flows or data dependencies.
6. Add tests for new failure modes created by the change.
7. Document which tests were selected, excluded, and why.

~~~mermaid
flowchart TD
    A["Code / config / schema / requirement change"] --> B["Identify components and dependencies"]
    B --> C["Link requirements, risks, and defect history"]
    C --> D["Select directly affected tests"]
    D --> E["Expand to shared flows and adjacent areas"]
    E --> F["Prioritize by risk"]
    F --> G["Run targeted or full regression"]
    G --> H["Evaluate results and gaps"]
~~~

### 7.3. Example Regression After Adding Recurrence

If the new feature shares the Booking Service, the regression set may include:

- One-time room booking.
- Rejecting overlapping bookings.
- Two bookings touching at time boundaries handled properly.
- Cancelling a booking.
- Owner and admin permissions.
- Calendar display in list views.
- Calendar Provider synchronization.
- Notification after booking becomes Confirmed.
- Retry with same idempotency key.
- Searching by room and time range.

These tests do not test the new recurring feature; they test existing behaviors that must remain preserved after shared code changed.

### 7.4. Sample Regression Test Case

**TC-REG-BOOK-ONCE-01 — One-time booking still works after recurrence changes**

- **Objective:** protect single-booking flow.
- **Test basis:** BR-BOOK-01 and current contract.
- **Preconditions:** ROOM-B free, valid Employee account.
- **Input:** specific date, 14:00–15:00, no recurrence sent.
- **Steps:** submit one-time booking request → read response → query booking → view calendar.
- **Expected:** exactly one booking created; no unexpected series ID or recurrence metadata; state and display accurate.
- **Evidence:** request/response, booking record, UI, build, and test data.
- **Regression significance:** ensures recurrence changes did not accidentally route single bookings into series-creation logic.

### 7.5. Regression Must Check Side Effects Too

A change may leave the main response intact while still impacting:

- Emitted events.
- Emails or notifications.
- Audit logs.
- Reports.
- Caches and search indexes.
- Access permissions.
- Legacy data and migrations.

Choose observation points by risk. For example, API returning 201 is insufficient if recurrence accidentally generates seven notification events instead of six.

## 8. Classifying Regression Suites by Scope and Timing

### 8.1. Smoke Test

A **smoke test** is a quick, relatively broad basic check to determine whether a build/environment is stable enough for deeper testing.

Example:

- App starts and passes health check.
- Login succeeds.
- Room search works.
- Simple booking can be created.
- Newly created booking can be read back.

Smoke tests do not prove comprehensive quality. If smoke fails, the team should investigate the build or environment before running long suites.

### 8.2. Sanity Check

A **sanity check** is usually a narrow check focused on a recent change or fixed area to verify the build appears ready for the next testing step. Usage varies across organizations; define it in your team's workflow.

For example, after fixing recurrence validation, a sanity check might quickly test:

- Valid series is accepted.
- Over-limit series is rejected.
- One-time booking flow still opens.

Sanity does not replace full retesting or required regression.

### 8.3. Targeted Regression

Targeted regression selects tests directly and indirectly tied to the changed area. Well suited for pull requests, hotfixes, or well-understood scoped changes.

### 8.4. Full Regression

Full regression runs a broad test set across defined product or release scope. Typically suitable:

- Before major release milestones.
- After major architectural or shared-component changes.
- After wide-reaching runtime/framework upgrades.
- When propagation risk is high or impact analysis lacks sufficient confidence.

Full regression still has limits: it cannot test every combination of data, users, devices, and timestamps.

### 8.5. Scope Comparison

| Run Type | Scope | Objective | Typical Timing |
| --- | --- | --- | --- |
| Smoke | Very basic, broad | Confirm build can proceed to testing | After deploy/new build |
| Sanity | Narrow, change-based | Quickly check recently changed area | After minor fix or update |
| Retest | Specific defect | Confirm defect is fixed | After fix |
| Targeted regression | Changed area and dependencies | Detect likely side effects | After change/PR |
| Full regression | Broad regression suite | Assess preserved behaviors before release | Release candidate/major milestone |

Names matter less than objectives and criteria. A team can use different labels, yet must avoid mixing smoke, retest, and regression into an ambiguous status.

## 9. Selecting Regression Test Cases by Risk

### 9.1. Prioritization Factors

Each test can be evaluated by:

- **Impact:** consequences if behavior breaks.
- **Likelihood:** probability that the change causes an effect.
- **Change proximity:** closeness to modified code/API/schema.
- **Dependency reach:** number of dependent flows or systems.
- **Defect history:** areas with past bugs.
- **Usage/exposure:** usage level and number of affected users.
- **Detectability:** chance a bug is caught before reaching users.
- **Recovery/workaround:** ease of recovery or temporary mitigation.

You do not need to convert every factor into a precise numeric score. Qualitative scales work, provided the team documents prioritization rules and decision-makers.

### 9.2. Example Matrix After Booking Service Changes

| Area | Relation to Change | Consequence if Broken | Regression Priority |
| --- | --- | --- | --- |
| Create single booking | Shared service | High: cannot book rooms | High |
| Overlap check | Shared logic | High: double bookings | High |
| Cancel booking | Shared state/transaction | High: cannot cancel or wrong cancellation | High |
| Calendar sync | Post-commit side effect | Medium/High | High |
| Notifications | Events may change | Medium | Medium/High |
| Historical reports | Reads booking data | Medium | Per impact/schema |
| Static help page | Independent of changed code | Low | Low |

### 9.3. Coverage Is Not Just the Number of Tests Run

A regression report should indicate:

- Which components or requirements are linked.
- Which tests actually ran on the target build.
- Which boundary/state conditions were tried.
- Which tests were Blocked/Not Run.
- Which environments were unrepresentative.
- Which risks still lack evidence.

100% of test cases in a suite passing does not prove 100% quality. The suite might lack tests for a critical failure mode.

### 9.4. Code Coverage Supports but Does Not Replace Risk Coverage

Line/branch coverage can reveal unexecuted code. However:

- Executed code does not mean assertions are right.
- Covered branches do not mean all data and states were checked.
- High-coverage tests can still use a wrong oracle.
- A rare code path with high security impact may require dedicated tests.

Combine code coverage with requirement/risk coverage and assertion quality.

## 10. Preparing Build, Environment, and Data for Each Run

### 10.1. Explicitly Record Build and Configuration

Each run must record:

- Build ID, commit, or artifact version.
- API/schema version.
- Feature flags and configuration.
- Database migration/version.
- Browser/device/runtime if relevant.
- Dependent service or sandbox versions.
- Timestamp and executor/pipeline.

Do not compare results between two runs without knowing which build and configuration each ran on.

### 10.2. Test Data Must Fit the Purpose

For new features:

- Valid and invalid data.
- Recurrence count boundaries.
- Dates crossing month/year-end.
- Timezones and special timestamps.
- Partial or full series conflicts.
- Various roles and states.

For retesting:

- Keep defect-triggering conditions.
- Record before/after data.
- Use dedicated IDs or reproducible seeds.

For regression:

- Include historical and representative data.
- Avoid depending on records mutated by other tests.
- Check migrations and old-data compatibility if schemas changed.

### 10.3. Prevent Test Runs from Interfering with Each Other

- Use dedicated test namespaces or tenants.
- Generate unique IDs for bookings/series.
- Perform controlled cleanup.
- Do not run tests modifying the same data in parallel unless designed for concurrency.
- Reset state when tests require a fixed initial state.
- Record which tests share external sandboxes or quotas.

A regression failure may happen because another test mutated data rather than a product bug. Verify isolation before opening a defect.

## 11. Manual and Automation Across Test Runs

### 11.1. When to Automate?

Repetitive regression is typically suited for automation if:

- Expected results are clear and stably verifiable.
- Data and environments can be created/reset.
- Tests run at high frequency.
- Results are observable via API, database, or stable UI.
- Script maintenance cost is justified by benefit.

Examples: single booking creation, overlap check, permission verification, idempotency retry.

### 11.2. When Are Manual/Exploratory Tests Valuable?

Manual or exploratory testing is useful when:

- The new feature is still changing rapidly.
- Requirements include experience or copy needing judgment.
- Testers need to explore unpredicted action sequences.
- Messages, user comprehension, or physical devices need checking.
- The environment is not yet stable enough for automation.

Manual does not mean undisciplined: objectives, charters, data, observations, and result logging are still required.

### 11.3. Automation Does Not Replace Impact Analysis

Running the entire pipeline on every commit can help, yet if the suite fails to cover changed areas or uses wrong oracles, green results create false confidence. Maintain traceability and review tests against changes.

## 12. Organizing Test Runs in CI/CD and Pre-Release

### 12.1. A Layered Strategy

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Static checks + unit tests"]
    B --> C["Smoke / component integration"]
    C --> D["Targeted regression by change impact"]
    D --> E["Deploy to integration/staging"]
    E --> F["Feature tests + confirmation retest"]
    F --> G["Broader regression / non-functional tests"]
    G --> H["Summarize risk coverage and blockers"]
    H --> I["Release decision"]
~~~

This is a conceptual diagram. Real pipelines may run some tests in parallel or place different gates according to risk level.

### 12.2. Choosing Gates by Time and Risk

- **Pull request:** unit tests, static checks, contract checks, and fast targeted regression.
- **Post-integration deploy:** smoke, feature tests, integration, and retesting.
- **Nightly:** broader regression, longer stability tests, planned compatibility/performance runs.
- **Release candidate:** appropriate full regression, risk-based security/performance/recovery, open defect review, and limitations assessment.

Do not cram all long tests into every commit if time and environments are unsuitable. Yet do not drop critical tests from release gates purely for speed without a formal risk decision.

### 12.3. Entry and Exit Criteria for a Run

**Entry criteria** may include:

- Build deployed and version identified.
- Environment/endpoints ready.
- Valid test data and accounts.
- Approved test basis and oracle.
- No severe blockers in dependencies.

**Exit criteria** may include:

- Mandatory tests have results.
- High-priority defects addressed or formally dispositioned.
- Blocked/Not Run items explained.
- Remaining risks have owners.
- Evidence and summary archived.

Entry/exit criteria must be tailored to run purpose. A smoke run has different criteria from full regression.

## 13. Managing Results and Flaky Tests

### 13.1. Result Statuses

| Status | Meaning |
| --- | --- |
| **Pass** | Actual meets expected per oracle and recorded conditions |
| **Fail** | Actual deviates from expected; needs triage |
| **Blocked** | Unable to run or conclude due to environment/dependency/missing oracle |
| **Not Run** | Not executed in the run |
| **Skipped** | Bypassed per rule or condition; reason must be recorded |
| **Inconclusive** | Executed, yet evidence insufficient to conclude |
| **Flaky** | Result varies inconsistently under supposedly equivalent conditions; needs investigation |

Specific definitions may vary by tool. Never convert Blocked or Not Run to Pass to inflate pass rates.

### 13.2. What Is a Flaky Test?

A flaky test produces inconsistent results when repeated under supposedly equivalent conditions. Causes may include:

- Genuine product timing/race conditions.
- Test relying on fixed sleep durations.
- Shared data or incomplete cleanup.
- Unstable environment or external service.
- Brittle UI selectors.
- Test order dependencies.
- Assertions assuming unguaranteed ordering.

Do not assume every flaky test is a test bug. Sometimes instability is an actual system failure, especially around concurrency or eventual consistency.

### 13.3. Handling Flaky Tests

1. Preserve logs, timestamps, and failing runs.
2. Re-run under control and record attempt counts.
3. Compare builds, data, environments, and test ordering.
4. Inspect timing, dependencies, and state cleanup.
5. Distinguish product bugs, test harness bugs, and environment issues.
6. If quarantining a test, document owner, reason, lost coverage scope, and resolution deadline.
7. Never delete a test merely because it frequently Fails.

Automatic retries can help gather extra data, yet must never mask the initial failure or turn a flaky test into a clean Pass without trace.

## 14. Analyzing and Reporting Results by Purpose

### 14.1. New Feature Report

State:

- Which new requirements were tested.
- Which main, boundary, error, and permission flows ran.
- Tests Pass/Fail/Blocked/Not Run.
- Defects and their impact.
- Which conditions or acceptance criteria remain unverified.

### 14.2. Retest Report

State:

- Defect ID and original failure.
- Build containing the fix.
- Whether retest conditions stayed equivalent.
- New results and evidence.
- Whether the defect still reproduces or is verified fixed.
- Limitations if original conditions could not be recreated.

### 14.3. Regression Report

State:

- Which change served as the trigger.
- Impact analysis used.
- Which suites/test cases were selected and why.
- Which important existing behaviors were verified.
- Excluded areas and reasons.
- New defects or side effects.
- Remaining risks.

### 14.4. Example Test Summary

> On build RC-7, the team tested the recurring booking feature against acceptance criteria for six-occurrence series, creation permissions, and calendar data. Valid series creation and limit validation passed; one partial-conflict case is Blocked because occurrence-handling policy is awaiting product owner decision. The defect for cancelling a booking at the exact 120-minute boundary was retested and Passed on build RC-7. Regression for single bookings, overlap checks, cancellations, and notifications executed; one filter display bug was opened. Target-load testing has not run yet. Available evidence supports basic flows within executed scope, but is insufficient to conclude conflict policy and performance are fully verified.

This summary clearly separates new features, retesting, and regression while stating limitations instead of collapsing everything into a single Pass percentage.

## 15. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Testing only the new feature | Side effects breaking old functionality go undetected | Perform impact analysis and run regression |
| Calling retest regression | Unclear whether specific defect or adjacent behavior was checked | Separate goals and results for each type |
| Re-running entire suite without analysis | Wastes time, hard to triage, can still miss risks | Pick targeted regression by impact; expand when needed |
| Testing only new feature happy path | Misses boundaries, permissions, errors, and states | Analyze conditions and risks |
| Using old tests with outdated oracles | Wrong conclusions against changed requirements | Verify baseline/version before running |
| Marking Blocked as Pass | Hides evidence gaps | Keep true status and assign owners |
| Ignoring flaky tests | Real failures may be masked | Investigate root causes, don't just retry |
| Relying solely on code coverage | Unknown if tests have right assertions and oracles | Combine with requirement/risk coverage |
| Comparing runs across builds without versions | Cannot trace changes | Tie build, config, and dataset to every run |
| Using one Pass rate for release decisions | Severe risks hidden behind many small passing cases | Evaluate defects, blockers, and residual risk separately |

## 16. Practice Exercise: Organizing Runs for a Change

### 16.1. Scenario

The team is preparing to release the recurring booking feature and a fix for cancelling bookings at the 120-minute boundary. Hypothetical details:

- New feature creates up to six bookings per series.
- One booking in the series has a conflict; handling of remaining occurrences needs product owner confirmation.
- Old defect: owner cancelling at exact 120-minute boundary was rejected.
- Booking Service and Notification Worker are shared with the single-booking flow.
- Build RC-7 is deployed on staging.
- Test data includes free rooms, occupied rooms, Employee and Admin accounts.

**Tasks:**

1. Classify which tests belong to feature testing, retest, and regression.
2. Write at least three test cases for the new feature.
3. Write one retest test case for the cancellation defect.
4. Select at least five regression test cases and explain impact.
5. Identify smoke tests to run before the suite.
6. Point out which data/environment needs resetting or isolation.
7. Identify which tests are Pending clarification and why.
8. Write a test summary with Pass/Fail/Blocked/Not Run.
9. Propose conditions for the release owner to consider releasing.

### 16.2. Suggested Classification

| Test Case | Purpose | Reason |
| --- | --- | --- |
| Create valid six-booking series | Feature testing | Verify new behavior |
| Reject series exceeding limit | Feature testing | Verify new validation |
| One conflicting occurrence | Feature testing / pending clarification | Needs locked expected result |
| Cancel at exact 120-minute boundary | Confirmation/retest | Verify defect is fixed |
| One-time room booking | Regression | Existing behavior to preserve |
| Reject overlap | Regression | Shared logic |
| Cancel booking at other timestamps | Regression | Avoid side effects from boundary fix |
| Send notifications | Regression | Shared worker |
| Owner/admin permissions | Regression | Roles and policies may be impacted |
| Retry series creation | Feature + integration regression | Check idempotency and side effects |

One test can support multiple goals, yet the run report must state the primary claim and its basis.

### 16.3. Self-Assessment Criteria

A strong solution:

- Distinguishes feature testing, retesting, and regression.
- Includes tests for valid flows, validation, boundaries, and errors.
- Bases regression on impact analysis rather than random selection.
- Does not count Blocked/Pending clarification tests as Pass.
- Clearly documents build, data, environment, and oracles.
- States both evidence and limitations in conclusions.

## 17. Record Templates for Test Runs

### 17.1. Test Run Charter

~~~text
Run ID:
Run purpose (feature / confirmation / regression / smoke / sanity):
Product / build / commit:
Requirement / defect / change IDs:
Environment / configuration:
Test suites / test case versions:
Entry criteria:
Test data / account / initial state:
Execution owner / pipeline:
Exit criteria:
Risks / dependencies:
Evidence location:
Limitations:
~~~

### 17.2. Change Impact Record

~~~text
Change ID:
Changed component / API / schema / config:
Related requirements:
Direct dependencies:
Shared workflows:
Historical defects:
Risk assessment:
Selected regression tests:
Excluded tests and reasons:
Environment/data needs:
Owner / review date:
~~~

### 17.3. Test Result Record

~~~text
Test run ID:
Test ID / version:
Run purpose:
Build / environment:
Preconditions / test data:
Expected:
Actual:
Status (Pass / Fail / Blocked / Not Run / Inconclusive / Flaky):
Evidence:
Defect / follow-up:
Limitations:
~~~

### 17.4. Run Summary

~~~text
Run ID / purpose:
Build / environment:
Feature tests: Pass / Fail / Blocked / Not Run
Confirmation tests: Pass / Fail / Blocked / Not Run
Regression tests: Pass / Fail / Blocked / Not Run
Defects / severity / priority:
Risk coverage:
Important untested areas:
Flaky / quarantined tests:
Conclusion within tested scope:
Decision / owner / next action:
~~~

## 18. Summary: Verifying the New and Protecting What Works

When software changes, the team must verify **new behavior works properly** and **existing behavior remains preserved**. Confirmation testing/retesting verifies a specific defect has been fixed; regression testing searches for side effects in areas that may be impacted. The three goals are related yet cannot substitute for one another.

Organize every run around these questions:

1. **What is the purpose?** New feature, fix confirmation, regression, smoke, or sanity?
2. **What basis determines expected results?** Requirements, acceptance criteria, defect report, or baseline?
3. **Where does the change impact?** Code, APIs, schemas, configs, dependencies, and shared flows?
4. **Which tests are selected by risk?** Direct, adjacent, defect history, and critical behaviors?
5. **Under what conditions did the run execute?** Build, environment, data, accounts, and timestamps?
6. **What does the evidence tell us?** Pass, Fail, Blocked, Not Run, flaky, and residual risk?

A good run is not just many passing tests. It answers the right objective, uses an authoritative oracle, chooses grounded scope, and shows decision-makers **what has been verified along with what remains unknown**.