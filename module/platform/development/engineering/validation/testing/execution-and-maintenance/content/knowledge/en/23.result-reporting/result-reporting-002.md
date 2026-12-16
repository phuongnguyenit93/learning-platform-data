# Distinguishing Test Cases, Executions, and Parameterized Instances

A test report might state "1,000 tests," yet that figure does not reveal how many scenarios were designed, how many data variants ran, how many executions actually occurred, or how many retries happened. When these concepts are conflated, teams easily miscalculate pass rates, misjudge test scope, and cannot explain why metrics differ across CI, test runners, and dashboards.

When organizing and operating a test suite, clearly distinguish **test case definition**, **parameterized test instance**, **execution**, and **attempt**. These concepts are related, but they do not share the same counting unit. A good report publishes each count alongside its aggregation rules so readers know the exact denominator behind every metric.

## 1. Four Concepts to Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| Test case definition | A designed test scenario comprising objective, preconditions, actions, and expected outcome | "Unauthorized user cannot edit an address" |
| Parameterized test instance | A concrete variant generated from a test definition by substituting an input parameter set | The same scenario run under `viewer`, `guest`, and `anonymous` roles |
| Execution (logical execution) | One scheduled and executed occurrence of a test instance in a specific context such as a run, environment, or commit | The `viewer` case executed on staging in pipeline 8421 |
| Attempt | One actual runner run of an execution; retries or reruns can create additional attempts | First attempt timed out; retry attempt ran again and passed |

A test suite run is an execution session of a selected set of tests within a pipeline or test request. A suite run may be split across multiple jobs/shards, but sharding by itself does not increase the number of test case definitions. An execution may have multiple attempts if the system retries; attempts must link back to the same execution so they are not counted as independent test instances.

## 2. Test Case Definition: The Unit of Design and Scope Management

A test case definition describes what needs verification, independent of run-specific data. A good definition has a stable ID, objective, preconditions, high-level input data, steps, and expected outcome.

Example definition:

```text
ID: AUTH-014
Name: Unauthorized user cannot edit an address
Precondition: An address belonging to the test tenant exists
Action: Send an update request using an identity without edit permission
Expected outcome: System rejects the request and data remains unchanged
```

This definition remains one test case even when run across multiple users, address types, or environments. When reporting design scope, count unique definition IDs in the selected test suite version. Do not count parameterized data rows or retry counts as designed test cases.

IDs should remain stable across display name edits or file reorganizations. Using only the test name as an ID can cause dashboards to misinterpret renaming a function as deleting an old test and adding a new one. Keep an explicit test ID in annotations, markers, or framework metadata.

## 3. Parameterized Tests: One Definition, Multiple Variants

Parameterized tests allow running the same scenario against multiple data sets. The goal is to reduce code duplication and check multiple input conditions under the same rule. Each parameter set expands into an instance that the runner can collect and report individually.

Example with pytest:

```python
import pytest

@pytest.mark.parametrize(
    "role, expected_status",
    [
        pytest.param("viewer", 403, id="viewer-denied"),
        pytest.param("guest", 403, id="guest-denied"),
        pytest.param("anonymous", 401, id="anonymous-unauthorized"),
    ],
)
def test_user_without_edit_permission_cannot_update_address(
    client, role, expected_status
):
    response = client.as_role(role).put(
        "/test-data/address-1",
        json={"label": "Home updated"},
    )
    assert response.status_code == expected_status
```

At the design level, this is **1 test case definition**. After pytest expands the three parameter sets, the runner has **3 parameterized instances**. If each instance runs once on staging, there are 3 initial executions. Explicit `id` labels such as `viewer-denied` help identify variants in logs and reports.

Not all frameworks represent parameterized tests the same way. Some runners emit a separate test result for each parameter set; some report one parent test with child results. Therefore, standardize counting conventions at the reporting data layer rather than assuming identical XML structures or display names across frameworks.

### Choosing Meaningful Parameters

Each parameter set should represent a distinct condition worth verifying, such as:

- Roles or permission groups.
- Valid, invalid, or boundary data classes.
- Locale, timezone, or date format.
- Supported API version or client type.
- Business states and state transitions.

Avoid generating thousands of redundant parameter sets without adding meaningful coverage. Across multiple parameter dimensions, a Cartesian product can explode instance counts rapidly. For example, 4 roles × 5 data classes × 3 locales generates 60 instances for a single definition. Determine which combinations truly require verification, apply equivalence partitioning or pairwise testing where appropriate, and document combinations excluded from scope.

Never embed passwords, tokens, real emails, or personal data in parameter IDs, as IDs frequently appear in logs, report URLs, and artifact names. Use stable, non-sensitive labels such as `viewer`, `invalid-date`, or `locale-vi`.

## 4. Execution and Attempt: Separating Run Occurrences from Retries

An execution is one placement of a parameterized instance into a defined test context. That context usually includes the test run, commit or artifact, environment, configuration, and runner. Running the same instance on staging and production creates two different executions if both environments are separate verification targets.

An attempt is one runner try at executing that execution. Automatic retries after timeouts, rerunning a failed test, or re-running the same job can create new attempts. To prevent skewed metrics, store the parent-child relationship:

```text
Test case definition: AUTH-014
  Parameter instance: AUTH-014[viewer-denied]
    Execution: run-8421 / staging / AUTH-014[viewer-denied]
      Attempt 1: failed (timeout)
      Attempt 2: passed
```

In this example, there is 1 definition, 1 parameter instance, 1 execution, and 2 attempts. The final outcome of the execution may be defined as `passed_after_retry`, while the first attempt history is still preserved to identify flaky tests or environment issues.

### How Do Retry and Rerun Differ?

A retry is typically triggered automatically by the runner or CI policy after a classified failure. A rerun may be triggered manually by an operator re-executing a test, job, or entire suite. For reporting purposes, both can create additional tries, but the reason and initiator/trigger condition must be recorded.

Organizations can choose one of two data models for manual reruns:

- If the rerun continues investigating the same execution under the same conditions, link it as the next attempt and record `trigger=manual-rerun`.
- If the rerun is a new campaign or test run, create new execution/run IDs and link back to the previous one via `rerun_of`.

What matters is consistency. Do not add a rerun into the original campaign's parameter instance count if dashboards measure unique instances; nor drop that run if reports measure total effort or stability.

## 5. Counting Example in a Campaign

Suppose there is one definition `AUTH-014` with three parameter sets: `viewer`, `guest`, and `anonymous`. The pipeline runs all three instances across two environments: staging and pre-production. One execution times out and is retried once.

| Counting Unit | Calculation | Result |
| --- | --- | ---: |
| Test case definitions | One design ID | 1 |
| Parameterized instances | Three parameter sets | 3 |
| Initial executions | 3 instances × 2 environments | 6 |
| Attempts | 6 initial runs + 1 retry | 7 |

If the report states "7 test cases," readers may mistakenly think the design scope covers seven scenarios. If it states "3 executions," the metric omits execution across two environments. Clear presentation reports 1 definition, 3 parameter instances, 6 executions, and 7 attempts separately.

For campaigns with many tests, supplement counts by final execution status: passed, failed, skipped, blocked, cancelled, and not run. Also report retried attempts and executions whose outcome changed after retry. Do not count a failed first attempt and a passing subsequent attempt as two independent executions when both belong to the same execution.

## 6. Identifiers for Linking Report Data

A data model can use the following keys:

| Field | Role |
| --- | --- |
| `test_case_id` | Stable definition identifier |
| `parameter_instance_id` | Identifier for an expanded parameter combination |
| `execution_id` | Identifier for an instance executed in a specific context |
| `attempt_id` | Identifier for one runner execution of an execution |
| `test_run_id` | Identifier for a suite run or campaign |
| `environment_id` | Target environment or deployment configuration under test |
| `shard_id` | Runner/shard receiving the execution |
| `commit_sha` / `artifact_digest` | Source code revision or artifact under test |

Example attempt record:

```json
{
  "test_case_id": "AUTH-014",
  "parameter_instance_id": "AUTH-014[viewer-denied]",
  "execution_id": "exec-8421-001",
  "attempt_id": "attempt-2",
  "test_run_id": "run-8421",
  "environment_id": "staging",
  "shard_id": "shard-01",
  "commit_sha": "a1b2c3d4e5f6",
  "attempt_number": 2,
  "trigger": "automatic-retry",
  "status": "passed"
}
```

This record is illustrative data. Parameter instance IDs must not contain sensitive values or full input payloads. If investigating via parameter values is needed, store controlled test data separately and reference it only by dataset ID or version.

## 7. Aggregating Results Without Double Counting

When combining reports from multiple shards, jobs, or environments, define keys for deduplication. A useful rule of thumb:

- Count definitions by unique `test_case_id` within the suite version.
- Count parameter instances by `test_case_id + parameter_instance_id`.
- Count executions by unique `execution_id` within the campaign.
- Count attempts by unique `attempt_id`.
- Compute the final outcome as a single status derived from attempts under the published policy.

Do not use bare test names as deduplication keys if the same test runs across multiple environments or shards. Do not use `test_case_id` to collapse parameter instances, as that erases variant information. When a report is resent due to an upload retry, deduplicate by record ID rather than summing received rows.

### Statuses and Denominators

Statuses must be distinguished:

| Status | Meaning in Report |
| --- | --- |
| Passed | Execution completed and met final criteria per policy |
| Failed | Execution completed, but unresolved assertions or test errors remain |
| Passed after retry | First attempt failed, subsequent attempt passed; retry indicator must be retained |
| Skipped | Test instance was discovered/selected but skipped under explicit conditions |
| Blocked | Could not run due to dependencies, environment, or prerequisites |
| Cancelled | Cancelled before a final result was reached |
| Not run | Within planned scope, but was not executed |

Do not merge `skipped`, `blocked`, `cancelled`, and `not run` into `passed`. Nor should undiscovered or out-of-scope tests be included in the denominator without explicitly documenting the rule.

For example, execution-level pass rate can be defined as:

\[
Pass\ Rate = \frac{Passed\ executions}{Completed\ executions} \times 100\%
\]

Here `Completed executions` is the sum of executions with final status `passed`, `failed`, or `passed after retry`, depending on organizational policy. If computing by attempt, name the metric `attempt pass rate` and use total attempts as the denominator. The two metrics answer different questions and are not interchangeable.

If an execution fails on the first attempt and succeeds on a later attempt, the report may classify the final outcome as `passed after retry`. The final pass rate can still count it as an execution pass, while retry rate and flaky execution count are reported separately. This preserves both outcome and stability perspectives.

## 8. Handling Parameterized Tests in CI and Sharding

When runners expand parameterized tests, decide whether sharding occurs at the definition level or the parameter instance level. Assigning an entire definition to one shard can overload that shard if the definition has many parameter sets. Distributing individual parameter instances can balance load better, provided data independence is ensured and reports preserve linkage back to the parent definition.

Distribution manifests should record both identifiers. Example:

```json
{
  "test_run_id": "run-8421",
  "shard_id": "shard-01",
  "items": [
    {
      "test_case_id": "AUTH-014",
      "parameter_instance_id": "AUTH-014[viewer-denied]"
    },
    {
      "test_case_id": "AUTH-014",
      "parameter_instance_id": "AUTH-014[guest-denied]"
    }
  ]
}
```

Aggregated reports must group results by the proper keys. If the same parameter instance runs across two environments, there must be two execution IDs. If an execution retries on a different shard, the new attempt still points to the original execution and records that attempt's actual shard/runner.

For frameworks exporting JUnit XML, verify how the adapter represents parameterized tests and retries. Some adapters use `classname`/`name` to emit separate `<testcase>` entries; others record retry metadata via extensions. Never assume the `tests` attribute in every report corresponds to designed definition counts. Normalize reports into the internal ID model before computing dashboards.

## 9. Designing Dashboards and Result Reports

A useful report separates counts by tier:

| Metric Group | What to Display |
| --- | --- |
| Design scope | Number of test case definitions, suite version, and new/modified definitions |
| Expanded scope | Number of parameter instances, data sets, and instances per group |
| Execution | Number of executions by environment, commit, shard, and test type |
| Reliability | Number of attempts, retry rate, passed after retry, flaky executions, and timeouts |
| Final outcomes | Passed, failed, skipped, blocked, cancelled, not run |
| Timing | Execution duration, total effort by attempt, and suite completion time |

For management summaries, show definition counts and scope coverage in the overview; operational views should display instances, executions, attempts, and detailed statuses. Never present a single "total tests" figure without an explicit definition.

Place calculation notes alongside metrics or in dashboard documentation. For example: "Execution pass rate computed over executions with final outcomes; retries are rolled into the original execution; skipped and blocked are excluded from the denominator." This keeps figures comparable across dashboard versions and teams.

## 10. Report Consistency Verification Workflow

Before publishing a report, follow these steps:

1. Confirm the test suite version and list of definitions in scope.
2. Confirm parameter instances have expanded; check parameter set counts and duplicate IDs.
3. Confirm every execution has a clear context: run, commit/artifact, environment, and shard.
4. Confirm every attempt links to the right execution and includes attempt number/retry reason.
5. Aggregate each execution's final status per policy without counting attempts as new executions.
6. Reconcile per-shard counts against the aggregated report; check for duplicate uploads or missing reports.
7. Publish denominator definitions, handling of skipped/blocked/not run, and retry calculation rules.

Signs of inconsistent data:

- Executions fewer than parameter instances even though all were scheduled on a single environment.
- One parameter instance having multiple execution IDs within the same run with no recorded rerun reason.
- Attempts referencing non-existent executions.
- Sum of final statuses not equaling total completed and incomplete executions per the reporting model.
- Aggregated report showing higher test counts than the sum of shards because the same artifact was uploaded or ingested multiple times.

Discrepancies can stem from filters, test discovery, retries, shard failures, or report adapters. Preserve source data and aggregation logs to pinpoint causes before manually adjusting numbers.

## 11. Completion Criteria

A report accurately separates counting units when:

- Every test case definition has a stable ID and is counted separately from parameter instances.
- Every parameter combination has a safe identifying ID without exposing sensitive data.
- Every execution links to its test run, commit/artifact, environment, and shard.
- Every attempt has a unique ID, sequence number, status, and retry/rerun reason.
- Final execution status is calculated under published policy while retaining attempt history.
- Reports from shards/jobs merge without double counting or omissions.
- Dashboards clearly state counting units, denominators, and treatment of skipped, blocked, cancelled, and not run tests.

Try taking a parameterized test with at least three data sets, running it across two environments, and intentionally simulating one retry in a test environment. Compare definition, parameter instance, execution, and attempt counts across both raw reports and dashboards. Once the numbers match the defined model and trace back to individual records, the team can rely on reports to assess scope, quality, and suite stability consistently.
