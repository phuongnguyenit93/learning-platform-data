# Aggregating Results Across Multiple Modules, Shards, and Environments

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, a test run may span multiple modules, multiple shards, and multiple environments. Each job produces its own report, yet quality decisions typically rely on the entire planned scope. Looking at only a single job's status or summing pass counts across reports without understanding how tests were distributed risks missing unexecuted tests, double-counting tests, or masking failures that only surface in one environment.

The goal of result aggregation is to build a unified picture while preserving traceability down to each test, attempt, module, shard, and environment. An overall report must answer: which scope was tested, which parts are missing, what initial results looked like, how retries affected outcomes, which environment had issues, and whether quality gates passed.

## 1. Understanding the Three Distribution Dimensions

The three distribution dimensions carry distinct meanings and must remain separate in reporting data.

**Module** represents a functional area or product component—for example, orders, payments, accounts, or reporting. Aggregating by module reveals which functional areas have defects, low coverage, or rising failure trends.

**Shard** is a subset of the same test suite assigned to a worker for parallel execution. Shards within the same scope must normally combine to form the complete planned suite. Aggregating by shard helps detect failing workers, missed tests, duplicate assignments, and shards with anomalous durations.

**Environment** is a combination of execution configurations—such as operating system, runtime, browser, database, or service version. The same test may run across multiple environments to verify compatibility. Aggregating by environment reveals defects occurring only on a specific platform or configuration.

| Dimension | Reporting Unit | Question to Answer |
|---|---|---|
| Module | Module, suite, or functional group | Which functional area passes, fails, or lacks testing? |
| Shard | Worker and assigned test subset | Did all shards finish, cover the full scope, and avoid double counting? |
| Environment | A configuration combination | Did tests pass across all required environments? |

The three dimensions can intersect. A test in the payments module might execute in shard 2 on the Linux/Runtime 22 environment. Reports must retain enough identifiers to locate that exact result rather than merely stating "payments had 1 failing test."

## 2. Defining Expected Scope Before Running

A report cannot be verified as complete without knowing beforehand what was supposed to run. Before creating jobs, lock down a **test plan** or manifest containing:

- List of modules and suites in scope.
- Canonical test ID for each test case.
- Required environments and the test scope applicable to each environment.
- Sharding rules and the list of tests assigned to each shard, or enough information to reproduce the partitioning.
- Required tests, optional tests, quarantined tests, and reasons.
- Test suite version, commit, artifact, and execution configuration.

Scope across environments need not be identical. For instance, UI tests apply only to browsers; file-permission checks apply only to relevant operating systems; some integration tests apply only to supported database versions. Therefore, the coverage denominator must be based on tests **required to run in each environment**, not mechanically multiplying the entire repository's test count by the number of environments.

Test identifiers must be stable and unique across the product. Use keys like `module/suite/test_id`; if the same test ID appears in two modules, namespacing prevents ambiguity. When parameterized or data-driven tests produce multiple independent cases, decide explicitly whether each case is a separate test execution or merely an iteration within the same test.

## 3. Result Data Model

A useful aggregation model distinguishes runs, attempts, and logical test outcomes.

| Field | Meaning | Example |
|---|---|---|
| `run_id` | Unique identifier for the test run | `run-2026-12-11-042` |
| `commit_sha` | Revision under test | `a1b2c3d...` |
| `module_id` | Owning module for the test | `payments` |
| `suite_id` | Test suite or group | `payment-regression` |
| `test_id` | Stable test case identifier | `refund_rejects_expired_order` |
| `environment_id` | Configuration combination | `linux-node22-postgres16` |
| `shard_id` | Worker or execution partition | `shard-2-of-4` |
| `attempt` | Attempt number within the same execution slot | `1`, `2` |
| `status` | Attempt status | `passed`, `failed`, `error`, `skipped` |
| `duration_ms` | Attempt duration | `1840` |
| `artifact_refs` | Links to report, log, trace, or screenshot | URL or internal artifact key |

Each attempt is a separate record. The final result of a test in an environment is derived from the sequence of attempts according to retry policy. This structure lets reports show both the first-run result and whether the test passed after retry.

Example JSON result record:

```json
{
  "run_id": "run-2026-12-11-042",
  "commit_sha": "a1b2c3d",
  "module_id": "payments",
  "suite_id": "payment-regression",
  "test_id": "refund_rejects_expired_order",
  "environment_id": "linux-node22-postgres16",
  "shard_id": "shard-2-of-4",
  "attempt": 1,
  "status": "failed",
  "duration_ms": 1840,
  "artifact_refs": ["reports/payments/shard-2/junit.xml"]
}
```

This example depicts one failed attempt. If the test reruns and passes, the second attempt is recorded as a new entry with `attempt: 2`; do not overwrite the first attempt's result.

## 4. Aggregation Workflow from Job to Run-Wide Report

Aggregation should be implemented in independently verifiable steps:

1. **Freeze scope:** store the test plan, commit, required environments, and sharding rules for the run.
2. **Collect artifacts:** ingest reports from every job, including passing, failing, canceled, or infrastructure-errored jobs.
3. **Normalize formats:** convert runner/framework reports into a shared model; keep references to the original artifacts.
4. **Verify completeness:** compare the test plan against observed tests, checking for missing shards, missing tests, duplicates, and environments lacking results.
5. **Merge attempts:** derive logical outcomes per test per environment under the retry policy.
6. **Aggregate by shard:** verify shard completion and report validity.
7. **Aggregate by module and environment:** compute counts, rates, durations, and failure classifications.
8. **Compute run-wide status:** apply quality gates across required scope and exception rules.
9. **Publish report and evidence:** generate an overview page with drill-down links to module, environment, shard, test, and logs.

```mermaid
flowchart TD
    A[Test plan and manifest] --> B[Run jobs by module, environment, and shard]
    B --> C[Collect reports and artifacts]
    C --> D[Normalize result records]
    D --> E[Check missing, duplicate, and mismatched IDs]
    E --> F[Merge attempts by test and environment]
    F --> G[Aggregate shards]
    G --> H[Aggregate modules and environments]
    H --> I[Apply quality gates]
    I --> J[Run-wide report and drill-down]
```

Never skip completeness verification. A report showing 100% passing tests is still untrustworthy if one shard failed to upload its report or a critical module never ran.

## 5. Distinguishing Test Case, Execution Slot, and Attempt

This is the single most important distinction to avoid miscounting.

- **Test case** is the logical definition of a test scenario, e.g. `refund_rejects_expired_order`.
- **Execution slot** is running that test case within a specific run and environment. Running the same test case on Linux and Windows creates two distinct execution slots.
- **Attempt** is one try of the same execution slot. Retries add attempts but do not add test cases or execution slots.

Example of one test case running across three environments, where the second environment retries twice:

| Environment | Attempt | Result | Meaning |
|---|---:|---|---|
| Linux | 1 | Passed | Passed on first attempt |
| Windows | 1 | Failed | First attempt failed |
| Windows | 2 | Passed | Passed after retry; must record flaky/retry-pass |
| macOS | 1 | Passed | Passed on first attempt |

These results represent **1 test case**, **3 execution slots**, and **4 attempts**. Summing passes by attempt would record three passes; looking only at final results could hide that Windows failed initially. A good report exposes all three levels.

When sharding, shards within the same environment normally partition execution slots into disjoint sets. In matrix runs, the same test case intentionally repeats across different environments. Therefore, duplicate detection must use the appropriate key: duplicate `test_id` across environments is expected; duplicate `test_id + environment_id` across two shards is likely an assignment error unless the test was explicitly declared for repeated execution.

## 6. Normalizing Statuses Before Calculating Rates

Frameworks may use different status names. For instance, `error`, `broken`, `aborted`, `cancelled`, `ignored`, or `pending` do not always carry identical semantics. Before aggregating, map them to a canonical status set and preserve the source status.

| Canonical Status | Meaning | How to Handle in Reports |
|---|---|---|
| `PASSED` | Test passed on the first attempt | Count toward clean passes |
| `FAILED` | Assertion or product behavior failed after retry policy | Count as failure; preserve error and evidence |
| `RETRY_PASSED` | Failed initially but passed on retry | Count as final pass with warning; preserve first-run and retry history |
| `SKIPPED` | Test was intentionally skipped per configuration or condition | Record reason and verify skip is allowed |
| `BLOCKED` | Could not run because a dependency or prerequisite was unmet | Count as unverified scope |
| `NOT_RUN` | Test was in plan but had no attempts | Count as missing execution coverage |
| `CANCELLED` | Job or test was canceled before completion | Report separately and decide if rerun is needed |
| `INFRA_ERROR` | Runner, service, or infrastructure prevented a conclusive verdict | Do not treat as pass; investigate and rerun under control |

Beyond final outcome status, reports should carry separate **quality and policy labels**:

| Label | Meaning | How to Report |
|---|---|---|
| `FLAKY` | Test showed inconsistent outcomes across equivalent runs | Tag the test and store history; may accompany `RETRY_PASSED` or `FAILED` |
| `QUARANTINED` | Test is isolated under an approved policy | Display owner, reason, impacted scope, and review deadline; never treat as passing |

A test can simultaneously carry the `FLAKY` label and have final status `PASSED` or `RETRY_PASSED`. Thus, final outcome status and test quality label must be separate fields. Do not erase flaky history merely because the last attempt passed.

## 7. Computing Coverage and Pass Rates with Correct Denominators

A report should present multiple metrics with clear denominators rather than a single percentage.

Let:

- `P` be the number of required execution slots in the test plan.
- `E` be the number of execution slots for which a runner actually started at least one attempt; an attempt interrupted mid-run by infrastructure still counts here.
- `C` be the number of execution slots with a conclusive final test outcome: `PASSED`, `RETRY_PASSED`, or `FAILED`. Do not include `SKIPPED`, `BLOCKED`, `NOT_RUN`, `CANCELLED`, or `INFRA_ERROR` in `C`.
- `F` be the number of execution slots ending in failure.
- `R` be the number of execution slots passing after retry.
- `S` be the number of execution slots passing on the first attempt.

Reference metrics:

**Execution coverage** = `E / P × 100%`. Indicates what share of planned execution slots started running. Skipped or unexecuted tests do not count as executed.

**Conclusive completion rate** = `C / P × 100%`. Indicates what share of execution slots reached a classified final outcome. A slot interrupted by infrastructure may have started without reaching a valid conclusion.

**Clean pass rate** = `S / C × 100%`. Reflects the proportion of conclusive slots that passed on the very first attempt; report separately slots that started but lacked conclusions due to infrastructure errors.

**Final pass rate over conclusive slots** = `(S + R) / C × 100%`. Reflects final outcomes, but cannot replace clean pass rate or flaky test counts.

Do not count retries as new tests in the denominators above. If the organization needs attempt pass/fail statistics, give it a distinct name such as `attempt_pass_rate` and state clearly that the denominator is total attempts.

## 8. Example Aggregation Across Modules, Shards, and Environments

Suppose a test plan includes three modules: `orders`, `payments`, and `accounts`. Each module has 40 tests applicable to two required environments: Linux/Runtime 22 and Windows/Runtime 22. Each environment is divided into two shards. Thus:

- There are 120 logical test cases.
- Each test case must run on two environments, creating 240 execution slots.
- Each module/environment has two shards; there are 12 shard jobs in total.
- Retries are extra attempts and do not increase planned execution slots.

Illustrative aggregated results:

| Execution Slot Final Outcome | Linux | Windows | Total |
|---|---:|---:|---:|
| Passed first attempt (`PASSED`) | 115 | 112 | 227 |
| Passed after retry (`RETRY_PASSED`) | 2 | 3 | 5 |
| Failed (`FAILED`) | 1 | 2 | 3 |
| Skipped (`SKIPPED`) | 1 | 2 | 3 |
| Not run (`NOT_RUN`) | 1 | 1 | 2 |
| **Total planned execution slots** | **120** | **120** | **240** |

In this example, 235 slots started running (227 clean passes + 5 retry passes + 3 failures), giving execution coverage of `235 / 240 = 97.9%`. Out of 235 slots with attempts, 232 passed finally, equivalent to `98.7%` final pass over executed slots. Clean pass rate is `227 / 235 = 96.6%`. The two unrun slots and three skipped slots must still be surfaced; they do not vanish just because the final pass rate is high.

If the quality gate requires all mandatory slots to run and pass on the first attempt, this run fails: there are retry-passes, failures, skips, and unrun slots. If policy allows retries for infrastructure errors, classify each retry-pass individually before deciding. For example, there is not enough data to call all five retry-passes flaky without examining the cause of each attempt.

The total of 240 is the planned execution slots across two environments, not 240 logical test cases. When reporting functional scope, still report 120 test cases; when reporting environment coverage, report 240 planned execution slots.

## 9. Aggregating by Shard and Verifying Completeness

Each shard should output its assigned test manifest alongside its execution report. The aggregator must compare three sets:

1. **Expected set:** tests assigned to the shard by the test plan.
2. **Actual set:** tests appearing in the shard's report.
3. **Valid outcome set:** tests having attempts and classifiable statuses.

From this, detect:

- **Missing test:** in the expected set, absent from the report.
- **Unexpected test:** present in the report, outside the run or shard scope.
- **Duplicate assignment:** same execution slot assigned to multiple shards without an explicit repeat declaration.
- **Missing shard report:** worker failed to upload artifact or report is unreadable.
- **Incomplete shard:** report exists, but job was canceled, tests were cut off mid-run, or terminal statuses are missing.
- **Duration imbalance:** one shard takes far longer than others and becomes a bottleneck.

Never mark a shard successful solely because the process exited with code 0 if the report omits required tests. Conversely, a job exiting non-zero due to test failures may still produce a valid report and should be aggregated as a failed outcome rather than discarding its artifacts.

## 10. Aggregating by Module and Dependencies

Module reports should display planned tests, executed tests, pass/fail/retry/skip counts, coverage, duration, and related defects. If a module contains tests spanning multiple suites, avoid counting the same execution slot twice when merging reports.

Do not take a simple unweighted average of module pass rates when test counts differ. For example, module A has 10 tests at 100% pass, and module B has 1,000 tests at 90% pass. The simple mean of the two rates is 95%, whereas the executed-test pass rate is `(10 + 900) / 1010 = 90.1%` if all tests carry equal weight. Both figures answer different questions; the report must state its method clearly.

For systems with varying risk levels, you can add rates weighted by risk or business criticality. However, never let a weighted aggregate score hide a severe failure in a critical module. Mandatory gates for critical modules must be displayed independently.

If module A is a dependency of module B, a failure in A may cause B's tests to be `BLOCKED`. Reports must distinguish tests in B that never ran due to dependencies from tests in B that ran and failed. This avoids blaming the dependent module unfairly and establishes the proper remediation order.

## 11. Aggregating by Environment

Each environment must have its own result row with fields such as OS, runtime, browser, database, service versions, applicable test count, coverage, clean pass, retry-pass, fail, skip, blocked, infra error, and flaky/quarantined test counts.

When comparing environments, pay attention to:

- Compare only identical test scopes, or explicitly highlight scope differences.
- Do not collapse a pass on Linux and a failure on Windows into a single generic pass status.
- Isolate compatibility failures appearing in only one environment.
- Explicitly mark environments where a test does not apply, avoiding counting them as unintended skips.
- Verify the actual image, runtime, and services rather than trusting configuration environment labels alone.

If a test suite supports multiple browsers or runtimes, present a matrix so readers immediately spot failing cells. When environments have differing scopes, display the applicable count per cell rather than fabricating a uniform denominator.

## 12. Rules for Overall Status and Quality Gates

Overall status should reflect both test results and run completeness. An example rule set:

| Run Status | Suggested Condition |
|---|---|
| `PASSED` | All required execution slots have valid outcomes, pass gates, and have no unapproved exceptions |
| `FAILED` | Required test failures or critical gate violations exist |
| `INCOMPLETE` | Required shard/environment/module did not run, was canceled, or lacks reports |
| `BLOCKED` | Prerequisites or dependencies prevented most of the scope from starting |
| `WARNING` | Retry-passes, flaky/quarantined tests, or non-blocking warnings per policy |
| `INFRA_ERROR` | Infrastructure prevented conclusive results; rerun or investigation required |

Define precedence clearly when multiple conditions coexist. For example, if required tests fail while a shard is simultaneously missing, the report may display primary status `FAILED` alongside an `INCOMPLETE` flag, or primary status `INCOMPLETE` alongside known failure alerts. What matters is losing zero information. A single overall status cannot replace granular flags.

Quality gates should check at least:

- All required modules, environments, and shards produced valid reports.
- No required tests are `FAILED` or `BLOCKED` outside policy.
- No tests are skipped/quarantined outside scope or without approval.
- First-attempt pass rate and retry/flaky counts stay within agreed thresholds.
- Critical tests, security gates, and mandatory regression checks all passed.
- Artifacts and evidence trace back to the commit and run ID.

Never make release decisions based solely on overall pass rate. A run with 99% pass rate can still fail if the remaining 1% covers security, payments, or core data integrity flows.

## 13. Designing Multi-Level Reports

An easy-to-use report typically provides four drill-down levels:

1. **Run overview:** status, commit, timing, scope, coverage, clean passes, retries, failures, skips, missing results, and gate decision.
2. **By module:** status and trends for each functional area, along with related defects.
3. **By environment and shard:** result matrix, slow workers, missing reports, duplicates, or configuration-specific failures.
4. **By test case and attempt:** expected/actual, duration, retry history, logs, traces, screenshots, and reproduction data.

Include both absolute counts and percentages. Percentages enable comparing across scales; absolute counts convey actual failure volume. Whenever displaying a rate, note the denominator alongside it or in the description so readers understand how it was calculated.

Example overview layout:

```text
Run: run-2026-12-11-042
Commit: a1b2c3d
Scope: 3 modules / 2 environments / 2 shards per module-environment
Planned execution slots: 240
Executed slots: 235 (97.9%)
Passed first attempt: 227
Passed after retry: 5
Failed: 3
Skipped: 3
Not run: 2
Quality gate: FAILED - required slots incomplete and failures present
Details: module -> environment -> shard -> test -> attempts
```

This is an illustrative layout, not real run data. In a production system, every line should link to the corresponding report and artifacts.

## 14. Storage, Traceability, and Maintenance of Report Data

Each run should have its own storage space or namespace to avoid overwriting reports from other runs. Retain metadata and artifacts according to organizational retention policies. Key artifacts include the test plan, shard manifest, environment manifest, raw reports, normalized results, summary reports, and logs.

Maintain consistent identifiers throughout: `run_id`, `commit_sha`, `module_id`, `environment_id`, `shard_id`, `test_id`, and `attempt`. When test or module names change, store mappings or history so trends remain comparable across versions.

Never place secrets, tokens, cookies, or sensitive data into reports. Redact data before sharing; restrict artifact access; record retention periods and report sources. If reports are transformed, retain raw originals per policy and record the adapter version to explain any discrepancies.

Whenever a framework changes how it exports statuses or report formats, update normalization adapters and test them against sample reports. A minor change in mapping `skipped`, `error`, or retries can skew entire aggregated rates if left unchecked.

## 15. Pre-Publication Checklist for Aggregated Reports

- [ ] Test plan and required scope are frozen for the run.
- [ ] All required modules, suites, environments, and shards are listed.
- [ ] Test IDs have stable namespaces; execution slots and attempts are separated.
- [ ] Reports from all jobs are collected and normalized; raw originals remain accessible.
- [ ] Missing tests, out-of-scope tests, missing shards, and duplicate assignments are detected.
- [ ] Retries are not counted as new tests; first-attempt results are preserved.
- [ ] `PASSED`, `RETRY_PASSED`, `FAILED`, `SKIPPED`, `BLOCKED`, `NOT_RUN`, and infrastructure errors are classified separately; `FLAKY`/`QUARANTINED` labels are stored separately.
- [ ] Every rate has an explicit denominator and applicable scope.
- [ ] Module, shard, and environment breakdowns do not obscure differences across dimensions.
- [ ] Overall status reflects both failing tests and incomplete scope.
- [ ] Quality gates are enforced against mandatory requirements and approved exceptions.
- [ ] Drill-down links exist from overview to test, attempt, logs, traces, and artifacts.
- [ ] Sensitive data is redacted and report access permissions are properly scoped.

Aggregating across modules, shards, and environments is a controlled consolidation process, not merely summing numbers from reports. When the test plan clearly defines scope, data separates test cases from execution slots and attempts, statuses are normalized, and quality gates verify both outcomes and completeness, reports accurately reflect test quality and support traceable release decisions.
