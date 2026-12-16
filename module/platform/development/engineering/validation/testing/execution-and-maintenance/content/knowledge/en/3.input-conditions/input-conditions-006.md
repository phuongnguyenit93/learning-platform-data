# Identifying Blocked Tests Before Calculating Execution Results

During a test cycle, not every test case included in the plan can run through to a result. The environment may be unready, test data may not yet be created, an account may lack permissions, a dependent service may be down, or a prerequisite test may not have completed. In such cases, the test lacks sufficient conditions to yield a pass or fail verdict. The team must identify and record the **blocked** status before aggregating execution results.

Properly identifying blocked tests ensures reports truthfully reflect how much testing was actually carried out, while pointing out what needs to happen next: restoring the environment, adding data, granting permissions, fixing a dependency, or adjusting execution order. Lumping blocked tests into failures risks blaming the product without evidence. Omitting them from reports can mislead readers into believing the full scope was verified.

## 1. Understanding the Blocked Status Properly

A test is blocked when a condition required to start or continue execution is unmet, preventing the team from obtaining a reliable result aligned with the test's objective. That condition may reside in the environment, data, access permissions, dependent services, prerequisite tests, or execution tooling.

**Blocked is an execution status, not a conclusion about functional quality.** A blocked test neither proves the product is right nor proves the product is wrong. This status states that the team currently cannot evaluate the behavior the test was designed to verify.

For example, a test verifying that a user applies a valid discount code needs an order in the right state and an account permitted to use the code. If the order data has not been created, the test cannot verify discount rules. Marking it failed in this situation misattributes the cause: the team has not yet observed the behavior under test.

### 1.1. Distinguishing Common Statuses

Status names may differ across test management tools and project conventions. The team should agree on definitions and status mappings before running a campaign.

| Status | Meaning | Counted in Pass/Fail Results? |
|---|---|---|
| Passed | Test ran under defined conditions and actual result met expected result | Yes, counted toward passed |
| Failed | Test executed enough steps to evaluate, and actual result violated expectations or assertions | Yes, counted toward failed |
| Blocked | Cannot start or continue due to missing prerequisite or required dependency | No |
| Not Run | Included in plan but has not yet been put into execution | No |
| Skipped | Intentionally bypassed per a recorded decision or rule | No |
| Inconclusive | Executed, but gathered evidence is insufficient to conclude pass or fail | No |
| Aborted | Run stopped mid-way by operator or orchestration cancellation | No |

The key distinction is **why the test lacks a verdict**. `Blocked` is tied to an unavailable condition or dependency. `Not Run` means execution has not started, without necessarily identifying a blocker. `Skipped` is an intentional bypass decision. `Aborted` reflects an interrupted run. `Inconclusive` reflects insufficient evidence after completing part or all of the procedure.

If a test already ran and an assertion clearly failed before hitting an issue in a later step, preserve the failed conclusion for that assertion per project rules. Do not turn an already observed failure into `Blocked` simply because another blocker appeared afterward. For multi-step tests, per-step statuses can be recorded to preserve evidence and show exactly where interruption occurred.

## 2. When Should Blockers Be Identified?

Identification should happen at two points. Before execution, the team checks input conditions to catch tests incapable of running. During execution, operators or CI systems continue monitoring dependencies that might lose availability—such as a dropped service, locked data, or a changed deployment version.

### 2.1. Checking Before Execution

Cross-check each test or test group against required conditions:

- **Right target under test:** running build, artifact, service versions, and configuration match the test cycle baseline.
- **Environment ready:** application is deployed, required endpoints are reachable, and background services and network connectivity work within required bounds.
- **Data ready:** input data exists, is in the right state, has not been altered or locked unexpectedly by another run, and is reproducible.
- **Accounts and permissions:** accounts, roles, test tokens, and access permissions are prepared; secrets are retrieved via secure mechanisms.
- **Dependencies ready:** required APIs, external services, queues, databases, simulators, or stubs are running with the right configuration.
- **Prerequisite tests complete:** setup steps or dependent tests ran successfully, producing the state needed by the current test.
- **Tooling and resources:** required runners, browsers, devices, libraries, test fixtures, and resource capacities are ready.

Manual verification of every item for every test case is unnecessary. Tests sharing an environment or dataset can be grouped under one readiness check. However, you must know which tests depend on which conditions so that when one condition fails, the team pinpoints the exact affected subset.

### 2.2. Monitoring During Execution

A test can start normally yet become blocked when conditions change. For example, the database loses connection after data creation; the sandbox payment service stops responding; the test account gets locked; or a new deployment alters the application version mid-campaign.

When that happens, record the last completed step, incident timestamp, lost condition, and gathered evidence. Pause or defer tests dependent on that condition if continuing would yield untrustworthy results. Independent tests may continue if doing so neither distorts the baseline nor risks data integrity.

## 3. Classifying Blocker Causes

Classifying causes helps route blockers to the right owner and spot recurring issues. The following categories can be used:

| Cause Category | Common Symptoms | Initial Handling Direction |
|---|---|---|
| Environment or deployment | App unreachable, wrong build, misconfiguration, background services not started | Check deployment, health checks, logs, and environment baseline |
| Test data | Missing records, wrong data state, duplicate data, or data modified by another test | Recreate fixtures, restore data, or isolate data per run |
| Accounts and permissions | Login failure, missing role, expired token, access denied | Verify test account and grant permissions per procedure |
| Dependent services | External API, queue, database, or sandbox unresponsive | Check dependency status, connectivity, limits, and approved simulation options |
| Prerequisite tests | Setup failed, data-creation test hasn't run, or dependent step didn't pass | Restore input condition and re-determine execution order |
| Tooling or test harness | Runner fails to initialize, browser driver error, fixture or test library fails to load | Check runner, tool versions, logs, and pipeline config |
| Schedule or resources | Device unavailable, environment slot occupied, out of disk space, or out of allocated time | Re-coordinate resources or schedule and document impact |

A blocker may involve multiple factors. For instance, the runner cannot reach the database because configuration details are wrong. Record one primary cause for consistent statistics, while also saving secondary factors and technical evidence so the resolver does not miss causal links.

### 3.1. Distinguishing a Blocker from a Product Defect

Not every error appearing before test completion is a blocker. Determine what the test is trying to verify and whether the observed outcome is product behavior covered by acceptance criteria.

- If the application returns a wrong result under a valid condition that the test was designed to check, that is likely **failed** and requires opening or linking a defect.
- If the application cannot be initialized because the environment has not deployed the right artifact, affected tests are usually **blocked**; resolve the deployment issue before evaluating functionality.
- If the environment meets conditions yet the application cannot start due to a bug in the build under test itself, treat this as a product defect or deployment issue depending on the verified cause. Do not automatically assign `blocked` just because the test never reached an assertion.
- If the test harness fails before sending any request to the application, this is usually a blocker at the tooling or test infrastructure layer, not evidence about functional behavior.

When evidence is insufficient to pinpoint the error source, record a temporary status and request classification. Do not turn a guess into a defect conclusion or an environment conclusion merely to finish a report.

## 4. Procedure for Handling Blocked Tests

The workflow below helps teams handle blockers traceably and restore testing controllably.

1. **Confirm the test cannot yield a verdict.** Inspect the stopped step and required conditions. Check whether any clear assertion failure already occurred so actual results are not lost.
2. **Record the blocked status and blast radius.** List affected test cases, test steps, environment, and run. If multiple tests depend on the same service, link them to the same blocker.
3. **Collect evidence.** Save timestamp, Test Run ID, build, environment, logs, screenshots, response codes, data info, and relevant error messages. Mask or strip tokens, passwords, personal data, and operational secrets.
4. **Classify and assign.** Select cause category, impact severity, owning person or team, and criteria needed to unblock. If the owner is unclear, assign a coordinator to pick it up.
5. **Assess campaign impact.** Identify affected dependent tests, business flows, and release criteria. Decide which independent tests can continue and which must pause.
6. **Restore prerequisites.** Fix configuration, deploy the right build, prepare data, restore services, or fix access permissions per the verified cause.
7. **Verify the condition is restored.** Run the relevant readiness check or setup step. Do not close a blocker merely because an owner said it is fixed; require evidence that the actual condition is ready.
8. **Re-queue and re-execute tests.** Bind the new run to the right baseline, keep a link to the prior blocked run, and save the new outcome. Do not overwrite history of the old run.
9. **Update reports.** Record blocked duration, unblocked timestamp, root cause, restored tests, and remaining risks. If a blocker remains unresolved at release decision time, clearly state the inconclusive scope.

If a test is blocked by a prerequisite test, resolve from the first dependency node. Do not repeatedly re-run batches of downstream tests while the root condition remains unrestored; that only creates extra error logs and complicates analysis.

## 5. Dependency Models and Determining Affected Scope

A test suite often has dependency relationships. An account-creation test may be a prerequisite for login tests; an order-creation test is a prerequisite for payment tests; an authentication service may be a shared dependency across flows. When one node is blocked, identify downstream affected tests rather than marking every test in the suite with the same status.

Example dependency relationships:

```mermaid
flowchart TD
    A[Environment and build ready] --> B[Login and authentication]
    B --> C[Create cart]
    C --> D[Apply discount code]
    D --> E[Checkout]
    C --> F[Save cart]
    A --> G[View product catalog]
```

If authentication is blocked, cart creation, discount code application, checkout, and save-cart tests may be blocked along with it. Viewing the product catalog is affected only if it also requires authentication in the configuration under test. Therefore, determine each test's actual dependencies and record the reason for each decision.

A shared blocker can be represented by a single incident ID, with multiple test cases or execution records linked to it. This approach separates **one root cause affecting many tests** from multiple independent defects sharing similar symptoms.

## 6. Recording Blockers and Evidence

A blocker record must provide enough detail for someone else to understand what stopped the test, how far the impact reaches, and what condition is needed to resume. Depending on tooling, fields can live directly in the test management system, issue tracker, or execution report.

| Field | Information to Record |
|---|---|
| Blocker ID | Unique identifier to link related records |
| Test Case ID and Test Run ID | Affected test and execution run |
| Status and timestamps | Detection time, current status, and update history |
| Missing prerequisite | Unready environment, data, permissions, service, or dependent step |
| Description and evidence | Observed behavior, logs, screenshots, or response codes with sensitive info sanitized |
| Impact scope | Related test cases, test steps, business flows, environment, and build |
| Cause classification | Primary cause category and secondary factors if any |
| Impact severity | Impact on test objectives or release decision |
| Assignee | Individual or team responsible for unblocking |
| Close criteria | Specific evidence required to confirm tests can re-run |
| Related links | Defect, incident, deployment, change request, or infrastructure ticket if applicable |

Example compact YAML record:

```yaml
blocker:
  id: "BLK-042"
  status: "OPEN"
  detected_at: "2026-12-11T09:10:00+07:00"
  test_run_id: "QA-2026-041"
  affected_tests:
    - "TC-CHECKOUT-014"
    - "TC-PROMO-008"
  target:
    build_id: "build-1842"
    environment: "staging"
  category: "TEST_DATA"
  prerequisite: "Test order in PENDING state has not been created"
  evidence: "setup-step-03.log"
  impact: "Cannot verify discount code application and checkout"
  owner: "QA Data Support"
  unblock_condition: "Create PENDING order and verify with check query"
```

Values in the example are illustrative. Do not write sensitive data directly into the record. If evidence resides in an access-controlled system, store the path or reference ID so authorized reviewers can inspect it.

## 7. Calculating Execution Results When Blocked Tests Exist

Blocked tests must be presented separately in reports. Do not add them into pass or fail counts, and do not quietly drop them from the committed total scope. Readers need to see both the number of tests with verdicts and the number of tests that could not yet be evaluated.

Suppose a campaign has 120 test cases in scope and final results are categorized as follows:

| Status | Count | Share of Plan |
|---|---:|---:|
| Passed | 80 | 66.7% |
| Failed | 10 | 8.3% |
| Blocked | 15 | 12.5% |
| Not Run | 10 | 8.3% |
| Inconclusive | 5 | 4.2% |
| **Total Planned** | **120** | **100%** |

In this example, 90 tests produced a pass or fail verdict. The pass rate across tests with verdicts is:

\[
\text{Pass rate} = \frac{\text{Passed}}{\text{Passed} + \text{Failed}} \times 100\%
= \frac{80}{80+10} \times 100\% \approx 88.9\%
\]

The 88.9% figure describes only the pass proportion among the 90 tests with verdicts. It does not mean 88.9% of the total scope was verified. Only 90/120 tests—equivalent to 75%—have pass or fail verdicts; 15 tests are blocked and the remaining 15 lack verdicts due to `Not Run` or `Inconclusive`.

When reporting, publish together:

- Total number of tests in the agreed scope.
- Counts and percentages of `Passed`, `Failed`, `Blocked`, `Not Run`, `Skipped`, `Inconclusive`, or `Aborted` per project convention.
- Pass rate and the denominator used.
- Number of tests blocked before starting versus started but interrupted, if tooling distinguishes them.
- Open blockers, cause categories, affected business flows, and owners.
- High-risk tests still lacking verdicts and their impact on the release decision.

Never publish pass rate alone. If many critical tests are blocked, the pass rate of executed tests may look high while overall assurance remains low. Blocked tests must also never automatically count as having met completion criteria.

## 8. Handling Blocked Tests in CI/CD and Regression Testing

In CI/CD, blockers can leave the pipeline without enough data to make a quality decision. For example, integration tests cannot run because a dependent service failed to start; or a regression suite cannot create fixtures because the test database is broken. The pipeline must separate product failures from test infrastructure failures and report an accurate status.

Useful operational principles:

- **Check conditions before running the suite.** Use health checks, version checks, data verification, and permission checks to catch blockers early.
- **Stop dependent branches when root conditions fail.** Avoid generating a flood of secondary errors from the same cause.
- **Continue independent tests when safe.** One broken service does not necessarily halt tests that do not depend on it.
- **Preserve status and logs of every run.** When retrying after environment recovery, create a new attempt or execution record per convention; do not overwrite history.
- **Keep quality gates transparent.** If mandatory tests are blocked, the pipeline should show that evaluation is incomplete or blocked per project policy. Never convert that status to pass just to turn the pipeline green.
- **Track recurring blockers.** If the same cause repeatedly blocks the suite, create work to improve the environment, data, runner, or setup mechanism rather than fixing each instance manually.

For regression testing, re-select tests by impact after a blocker is cleared. If the cause was solely missing data and the build did not change, you can re-run affected tests plus dependent tests. If artifacts, configuration, or schemas changed while blocked, re-evaluate the baseline and regression scope before using new results.

## 9. Distinguishing Blocked Tests from Flaky Tests

Blocked and flaky tests are two distinct problems. A blocked test cannot produce a result because a required condition is unready. A flaky test can run, yet produces inconsistent results across runs under supposedly equivalent conditions—such as passing sometimes and failing other times with no intentional change.

An unready dependent service can cause a test to be blocked. A service that is ready yet responds erratically may cause a test to be flaky or failed depending on evidence and classification rules. Retrying makes sense only when the test actually executed and instability is being investigated. Retrying a test that lacks conditions to run usually just repeats the same blocker.

Once the condition is restored, record the cause and re-run the test with the right data, configuration, and baseline. If the test continues yielding inconsistent outcomes even when conditions are controlled, transition to flaky-test analysis: gather run history, compare logs, check synchronization, shared state, and time dependencies.

## 10. Example of Handling a Real Scenario

A team is running a regression suite for the ordering flow. Test `TC-PROMO-008` verifies that a customer applies a discount code before checkout. Test setup needs to create an order in `PENDING` state, but the setup step fails to create data because the seed account lacks write permission on the test schema.

The team handles it as follows:

1. Check logs and confirm the order-creation request was rejected due to the seed account's permissions. No assertions of the discount-code test ran.
2. Mark `TC-PROMO-008` as `Blocked` with cause `TEST_DATA` or `ACCESS` per project classification conventions; link setup logs and the Test Run ID.
3. Check other tests sharing the seed account. Only tests depending on that schema write permission are affected; product catalog read tests can continue if independent.
4. Assign the test data management team to verify permissions and restore the seed account per the access-granting process.
5. Run a readiness check by creating a test record and verifying data state. Once met, close the blocker with evidence.
6. Re-run the discount-code test in a new attempt, keeping a link to the blocked run. Whether the test passes or fails, the new outcome is recorded per observed behavior.
7. Reports show one prior run blocked and the outcome of the post-unblock attempt. Do not alter history to make it look like the test passed on the first run.

This example shows how recording blockers helps the team pinpoint where to fix, preserves execution history integrity, and avoids polluting product defect metrics.

## 11. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Marking failed when environment or data is unready | Creates false defects or misattributes causes | Verify execution conditions and whether assertions were actually evaluated |
| Omitting blocked tests from reports | Makes scope appear more complete than reality | Report blocked counts, percentages, and reasons separately |
| Using Blocked for all unexecuted tests | Fails to separate blockers from `Not Run` or `Skipped` | Agree on definitions and require reasons for each status |
| Marking the entire suite blocked when one dependency fails | Unnecessarily reduces test coverage | Use dependency relationships to identify the exact affected test set |
| Closing a blocker immediately upon a "fixed" notice | Tests may resume on still-unready conditions | Require a readiness check or verification evidence before closing |
| Retrying repeatedly before clearing the blocker | Creates duplicate logs and wastes CI resources | Restore root condition before re-queuing tests |
| Overwriting old run results after unblocking | Loses history and obscures blocked duration | Create a new attempt and link to the old blocker |
| Failing to assign an owner or unblock criteria | Blockers linger with no follow-up action | Record owner, SLA by impact severity, and clear close criteria |

## 12. Checklist for Identifying and Reporting Blocked Tests

- [ ] Identified which unmet condition prevents the test from starting or continuing.
- [ ] Checked whether any clear assertion failure needs to be preserved.
- [ ] Distinguished `Blocked` from `Failed`, `Not Run`, `Skipped`, `Inconclusive`, and `Aborted`.
- [ ] Identified related build, environment, data, and dependencies.
- [ ] Recorded Blocker ID, Test Case ID, Test Run ID, and detection timestamp.
- [ ] Saved necessary logs or evidence while stripping sensitive info.
- [ ] Identified affected tests and business flows via dependency relationships.
- [ ] Classified cause and assigned an owning person or team.
- [ ] Stated concrete criteria to confirm the blocker is cleared.
- [ ] Verified readiness conditions before re-running.
- [ ] Created a new run while preserving history of the blocked run.
- [ ] Included blocked metrics in reports and clarified impact on inconclusive scope.

Identifying blocked tests before calculating results helps the team separate what could not be tested from what was tested and produced wrong behavior. When statuses, causes, evidence, and dependency relationships are recorded consistently, teams can resolve blockers at the right place, recover testing controllably, and deliver reports accurately reflecting test cycle assurance.
