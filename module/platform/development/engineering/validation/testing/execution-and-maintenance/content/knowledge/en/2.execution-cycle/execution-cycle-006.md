# Handling Interrupted or Partially Completed Runs

A test cycle can stop before completion because a pipeline was cancelled, a test machine lost connectivity, a process timed out, the environment experienced an incident, or someone manually halted it. There are also cases where part of the suite finished running while the remaining tests were never executed. In such moments, the team must accurately determine which results remain trustworthy, which have unclear statuses, and how to continue testing without losing evidence.

Properly handling an incomplete run consists of three sequential tasks: **preserving initial run data, reconciling individual test statuses, and executing controlled recovery**. The goal is to complete the planned test scope, preserve traceability, and avoid turning unrun or mid-flight tests into passing outcomes.

## 1. Distinguishing Run-Level Status from Test-Level Status

Before acting, separate the overall status of the execution cycle from the status of individual test cases. A pipeline may be cancelled while many tests already reached `PASS`; conversely, a pipeline may report completion while several tests were marked `SKIP` or `BLOCKED`.

**Run-level status** describes the condition of the entire execution batch. Specific names vary by test runner or CI platform, but typically carry similar meanings:

| Run-level status | Meaning |
| --- | --- |
| `COMPLETED` / `SUCCESS` | Selected test suite finished per run configuration; still requires checking individual test statuses and exit criteria |
| `FAILED` | Run finished with failures causing the run to fail, due to tests or infrastructure |
| `CANCELLED` | Run was actively cancelled by a user or system |
| `TIMED_OUT` | Configured time limit was exceeded |
| `INTERRUPTED` / `ABORTED` | Process or worker stopped abnormally before finishing |
| `PARTIAL` / `INCOMPLETE` | Only part of the planned scope has final results |

**Test-level status** shows what happened to each individual case:

| Test status | Interpretation during evaluation |
| --- | --- |
| `PASS` | Test executed and all verification criteria passed |
| `FAIL` | Test executed and evidence shows behavior failed to meet expected results |
| `SKIPPED` / `NOT RUN` | Test was not executed per configuration or never reached its turn |
| `BLOCKED` | Unable to evaluate due to missing preconditions, data, permissions, or dependencies |
| `ABORTED` / `INTERRUPTED` | Test started but lacks a final result due to interruption |
| `ERROR` | Test runner or setup hit an error preventing normal execution |
| `UNKNOWN` | Insufficient data to determine whether the test started, ended, or produced side effects |

Do not lump every non-`PASS` case into `FAIL`. `FAIL` is a conclusion about tested behavior; `ABORTED`, `BLOCKED`, `ERROR`, and `NOT RUN` describe distinct situations requiring different handling. Likewise, an overall `FAILED` run status does not mean every test failed.

## 2. Why Can a Run Be Interrupted or Only Partially Completed?

Identifying the true cause helps select recovery actions and prevent recurrence. Common cause categories include:

- **Intentional cancellation:** an operator stops the pipeline upon spotting wrong configuration, an unsuitable build, environment risk, or needing to free resources.
- **Timeout:** a job, test case, or entire pipeline exceeds its timeout. Timeouts may stem from CI limits, test runner limits, API calls, or wait operations inside tests.
- **Worker or agent failure:** the test machine reboots, process gets killed, container is reclaimed, or worker disconnects from the orchestrator.
- **Unstable test environment:** a dependent service goes down, database becomes unreachable, network drops, or shared resources exhaust.
- **Orchestration error:** a shard fails to spawn, a dependent job fails to start, the queue breaks, or the pipeline exits before collecting all reports.
- **Test or script bug:** process hangs, infinite loop occurs, cleanup fails, or a script crashes the runner.

Some causes affect only a single worker; others invalidate the entire environment. Therefore, determine the blast radius before deciding to retain existing results.

## 3. Preserving Evidence Immediately Upon Detecting Interruption

Upon detecting an incomplete run, the first priority is saving current state. Do not delete workspaces, logs, containers, data, or reports before collecting information needed for investigation.

Information to preserve includes:

1. **Run identification:** run ID, pipeline/job ID, shard or worker ID, start time, and interruption timestamp.
2. **Tested version:** commit, build number, artifact or image digest, and test suite version.
3. **Execution configuration:** environment, non-secret config variables, feature flags, runtime version, run command, test filters, and timeout limits.
4. **Test progress:** planned test list, started tests, tests with final outcomes, unrun tests, and tests with undetermined status.
5. **Evidence:** runner logs, application logs, XML/JSON reports, screenshots, traces, requests/responses, and CI platform error info.
6. **Environment and data state:** status of dependent services, seed or fixture IDs, resources in use, and data effects that may not have been rolled back.

Store artifacts under the run ID and keep originals intact. If format conversion or report aggregation is needed, generate derived copies linked to source artifacts. Never overwrite old reports with retry results, as that erases the narrative of the original run.

A brief incident note should state who or which component detected the interruption, observed symptoms, affected scope, actions taken, and timestamps. This note lets the next handler pick up work without guessing state from fragmented error messages.

## 4. Reconciling Individual Test Statuses Before Recovery

After preserving artifacts, reconcile the planned test list against the execution report. Do not rely solely on summary pass/fail counts; determine each test's status using stable IDs.

You can build a reconciliation table as follows:

| Test group | Evidence to look for | Initial handling |
| --- | --- | --- |
| Has final `PASS` or `FAIL` | Assertion outcomes, logs, and completion time | Retain result if execution conditions remain valid |
| Started but interrupted | Last step log, trace, data state, and cleanup | Mark inconclusive; verify side effects before rerunning |
| Not started | No start event or outcome | Include in scope to be executed |
| `BLOCKED` or `ERROR` | Environment, setup, permission, or runner error | Fix root cause, then rerun appropriate scope |
| Status undetermined | Missing or inconsistent artifacts | Investigate; if validity cannot be proven, treat as unverified |

Reconciliation must account for parallel execution. A worker may finish a test yet fail to report back to the orchestrator before dropping. Conversely, logs may show a test started while the process stopped before the final assertion. Thus, cross-check runner reports against worker logs, timestamps, and application-side evidence whenever possible.

If a test is interrupted mid-way, you cannot conclude `PASS` just because earlier steps succeeded. Only mark `PASS` when all required verifications completed and have final evidence.

## 5. Choosing Resume, Targeted Rerun, or Full Rerun

Not every run should be recovered the same way. The decision depends on test runner resume capability, environment stability, test independence, and ability to prove existing results remain valid.

### Resume from Checkpoint

Choose resume when the tool supports checkpoints or safe test distribution, environment state remains intact, and completed tests can be accurately identified. Resume suits long suites, independently sharded tests, or workflows persisting progress state.

Before resuming, confirm the checkpoint matches the original build, test suite, and configuration. Check that workers remain healthy, data was not unexpectedly altered, and in-flight tests can be recovered. If the runner cannot resume a mid-flight test, move that test into the rerun group.

### Targeted Rerun of Incomplete Scope

Choose a targeted rerun when you can precisely identify which tests did not run, were interrupted, or lack trustworthy outcomes. Target tests by stable ID or filter, record the source run ID, and create a new run ID for the recovery run.

Tests that already reached final outcomes can be retained when build, test code, configuration, data, and environment meet defined equivalence conditions. If any of these conditions changed in a way that could affect outcomes, rerun related tests that previously passed as well.

### Full Rerun

Choose a full rerun when individual test statuses cannot be reliably determined, the environment changed significantly, shared data is corrupted, or the suite strongly depends on execution order. Also consider a full rerun when the runner lacks resume support and reconciliation cost exceeds rerunning.

Before doing a full rerun, fix the cause of interruption, establish a clean environment or data baseline, and keep the old run ID for investigation. A full rerun creates a new run; it does not erase prior run history.

### Quick Decision Table

| Observed condition | Appropriate handling |
| --- | --- |
| Valid checkpoint exists, environment intact, runner supports resume | Resume from checkpoint and verify in-flight tests |
| Unrun or inconclusive tests clearly identified, other results valid | Targeted rerun |
| Lost reports, unable to reconcile tests, or unclear environment state | Establish fresh baseline and rerun full verification scope |
| Root cause is a reproducible product defect | Preserve evidence, log defect, and retest after fix |
| Root cause is infrastructure or configuration | Restore infra/config, run health checks, then rerun affected portion |

## 6. Handling In-Flight Tests and Side Effects

An interrupted test may have created data or triggered actions before terminating. Rerunning immediately without checking state can create duplicate records, send duplicate notifications, deduct inventory multiple times, or alter data used by other tests.

Before rerunning an in-flight test, determine:

- Did the test already send a request or perform a write operation?
- Did the system finish processing that operation or only partially accept it?
- Did cleanup or teardown run, and did it succeed?
- Does current data still satisfy the test's preconditions?
- Is the test safe to repeat, or does it need fresh data?

For operations with side effects, design tests to be safely repeatable. Use unique transaction IDs or idempotency keys per execution, test-isolated data, transaction rollbacks where appropriate, or controlled cleanup APIs. However, do not assume every operation is idempotent by default; verify actual system behavior before retrying.

If you cannot tell whether a prior operation was processed, query system state or reconcile data first. When needed, restore the baseline or generate a new dataset before executing again. Log recovery actions so reviewers understand the conditions of the subsequent run.

For example, an order creation and payment request test is interrupted after sending the request but before receiving a response. The system may have already created the order even though the test runner never got a reply. Resending the exact request without deduplication could create a second order. The fix is looking up the order via the execution's correlation ID or idempotency key, verifying current state, and then deciding whether to resume checking the old order or create fresh data.

## 7. Restoring Environment and Data Before Continuing

After determining which tests need rerunning, verify the environment has returned to a controllable state. Recovery may include:

1. Restarting failed workers, containers, or services per environment procedures.
2. Confirming connectivity to databases, queues, APIs, and dependent services.
3. Checking that configuration, secret references, feature flags, and artifact versions still match the intended run.
4. Reconciling or recreating test data; cleaning up half-finished records per business rules.
5. Checking required access permissions, disk capacity, CPU, memory, and connection limits.
6. Running smoke tests or health checks to confirm environment readiness.

Do not share one dataset across multiple workers if tests can overwrite each other. For parallel runs, give each worker its own namespace, tenant, account, or dataset; if shared resources are unavoidable, enforce appropriate locking or coordination.

When an environment has been rebuilt or reset, record that fact. Passing results prior to a reset should only be reused if testing rules permit and evidence supports that the reset did not alter relevant conditions. When uncertain, rerun affected tests.

## 8. Organizing Retries and Reruns in CI/CD

Automatic retries are useful for transient faults, such as a brief worker disconnect. However, retries must be bounded and each attempt logged. Do not configure infinite retries or publish only the final outcome while discarding earlier failures.

A result management model should distinguish **test case**, **attempt**, and **run**:

```text
Test case: PAY-012
  Run: build-8421
    Attempt 1: INTERRUPTED (worker disconnected)
    Attempt 2: PASS (after restoring worker and data)
```

In this example, the test's final outcome may be `PASS` per published aggregation policy, yet history must still show the first attempt was interrupted. If the first attempt captured evidence of a product defect, a subsequent passing attempt must not automatically erase that finding; the team must investigate the discrepancy.

When designing pipelines, you should:

- Use separate timeouts for test cases, jobs, and the entire pipeline; pick values based on real durations and operational thresholds.
- Ensure artifacts always export in cleanup or `finally` steps where possible, even when tests fail or are cancelled.
- Store run ID, attempt ID, shard ID, and test ID in reports for accurate aggregation.
- Separate infrastructure retries from business-logic failure retries; both carry different meanings.
- Limit retry counts, log reasons, and monitor tests that frequently require retries.
- Disallow the aggregation step from marking a pipeline green if mandatory tests remain unrun, blocked, or undetermined.

If using test sharding, the aggregator must verify every expected shard submitted a report. A disconnected shard must not be interpreted as having zero tests to run. The overall report must show which shards completed, which failed, and which tests lack results.

## 9. Consolidating Results Between Initial and Recovery Runs

Once necessary tests have resumed or rerun, build a consolidated report linking the source run and recovery runs. Aggregation should use stable test IDs rather than relying solely on display names or log positions.

The report should show at a minimum:

- Planned test scope of the cycle.
- Number of tests with final results in the initial run.
- Number of tests interrupted, unrun, blocked, or undetermined.
- List of run IDs / attempt IDs used for recovery.
- Final outcome of each test and history of related attempts.
- Tests retained from the prior run and why they remain valid.
- Changes in build, environment, configuration, or data between runs.
- Artifacts, defects, and open decisions.

For example, a regression suite plans 100 tests. The first run finishes 40 tests, with 38 `PASS` and 2 `FAIL`; the worker disconnects while test 41 is running. Fifty-nine tests have not started. After reconciliation, test 41 is found to have sent a data-creation request without a final verification result. The team inspects data via correlation ID, restores preconditions, and reruns test 41 plus the 59 unstarted tests.

If build, configuration, and environment for the 40 completed tests remain valid, those results can be kept in the consolidated report. The two initial `FAIL` tests must still be preserved and analyzed; do not turn them into passes just because the recovery run only executed missing tests. Only when all 100 tests have explained statuses does the team evaluate the cycle's exit criteria.

## 10. Evaluating Completion After Recovery

A recovery run finishing does not mean the test cycle is complete. Reconcile the consolidated results against the previously defined scope and exit criteria.

Questions to answer include:

1. Do all mandatory tests have final outcomes or documented handling decisions?
2. Do any tests have only partial evidence or undetermined status?
3. Do retained results from the old run share the same build, configuration, and required conditions?
4. Were interrupted tests checked for side effects and preconditions before rerunning?
5. Are confirmed defects, environment issues, and flaky tests classified separately?
6. Does the report link completely to run IDs, attempts, logs, and artifacts?
7. Are entry/exit criteria and risk thresholds met?

If `BLOCKED`, `NOT RUN`, `ABORTED`, or `UNKNOWN` tests remain, the report must explicitly state the scope and reason. The release owner or quality owner may decide to accept the risk per organizational process, provided that decision is documented. Never manually flip unverified statuses to `PASS` to polish metrics.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Rerunning everything without saving initial logs | Loses evidence of interruption cause and initial outcomes | Save artifacts, run ID, and progress before recovery |
| Marking an in-flight test `FAIL` or `PASS` immediately | Misclassifies interruption as defect or pass | Keep status inconclusive until sufficient evidence exists |
| Retrying write operations without reconciliation | Creates duplicate records or side effects | Check state, use isolated data, and apply proper deduplication |
| Looking only at the last run's pass rate | Hides unrun tests or failures from earlier attempts | Aggregate by test ID and keep attempt history |
| Reusing old results after changing build or resetting environment | Mixes results from non-equivalent conditions | Assess equivalence and rerun affected tests |
| Retrying infinitely until pipeline eventually turns green | Masks flaky tests and persistent infra bugs | Cap retries, log causes, and track trends |
| Treating pipeline finish as all tests finished | Misses disconnected shards or unscheduled tests | Reconcile planned test list against every shard report |

## 12. Checklist for Operating an Incomplete Run

Before closing the incident, operators can use this checklist:

- [ ] Saved run ID, attempt ID, build, configuration, and interruption timestamp.
- [ ] Preserved logs, reports, traces, and artifacts from the initial run.
- [ ] Reconciled planned test list against each test and each shard status.
- [ ] Distinguished `FAIL` tests from interrupted, blocked, unrun, or undetermined tests.
- [ ] Identified root cause and impact scope of the incident.
- [ ] Checked data, cleanup, and side effects of in-flight tests.
- [ ] Selected resume, targeted rerun, or full rerun based on evidence.
- [ ] Verified environment health and preconditions before continuing.
- [ ] Preserved attempt history and linked recovery results to the source run.
- [ ] Re-evaluated scope, defects, risks, and exit criteria.

Handling an interrupted run is a normal part of test operations, because results only hold value when you know which tests actually executed, under what conditions, and which evidence supports conclusions. Preserving history, reconciling per test, performing controlled environment recovery, and aggregating by stable identifiers let the team resume safely, reproducibly, and traceably in CI/CD.
