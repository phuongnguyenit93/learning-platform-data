# Ensuring Tests Are Not Missed or Unintentionally Duplicated

When a test suite is distributed across multiple workers, shards, or pipelines, the system must answer three questions: which tests need to run, which worker is responsible for running each test, and which results prove a test has completed. If the test list changes between planning and execution, a worker disconnects, a job is cancelled, or a runner retries on its own, some tests may never run or may run multiple times unexpectedly.

Reliable work distribution starts with an inventory that has stable identifiers, generates a manifest for each run, partitions the manifest into reproducible shards, and reconciles results after all workers finish. It is necessary to distinguish **a scheduled test**, **an execution**, **an attempt**, and **an intentional rerun**. Collapsing these concepts into a single Pass/Fail status makes it hard to detect missed tests, overlapping attempts, or an initial failure masked by a later retry.

This article explains how to organize inventory, selection, sharding, worker assignment, leases, retries, report aggregation, and reconciliation so each test executes the exact number of times dictated by policy in CI/CD.

## 1. Goals and Semantics of Work Distribution

Work distribution is the process of turning a selected set of tests into execution units with an owner, history, and traceable results. The goal is not merely dividing test counts evenly among workers.

A distribution system must ensure:

- Every test requested to run appears in the plan.
- Each execution unit has a unique identifier within the scope of the run and configuration.
- Each unit has an assigned worker or shard responsible for it.
- Claiming, starting, completing, and retrying are all recorded.
- A failed worker does not cause work to disappear from the queue.
- Intentional reruns are not mistaken for unintended duplicates.
- Final results are published only after the plan has been fully reconciled against results.

### 1.1. Distinguishing Test, Execution, and Attempt

| Concept | Meaning | Example |
|---|---|---|
| Test case | A logical test case in the inventory. | OrderServiceTest creates order. |
| Execution unit | A test case that needs to run in a specific configuration. | That test on JDK 21 and PostgreSQL 16. |
| Attempt | One execution of an execution unit. | Initial run, retry 1, retry 2. |
| Run | A CI run or a test session with its own manifest. | Pipeline for a specific commit. |
| Rerun | A subsequent re-execution requested later. | Re-running failed tests from a previous run. |

One test case may require multiple execution units when running across multiple browsers, JDKs, database engines, or locales. Therefore, a method name alone cannot serve as a system-wide unique key.

### 1.2. Defining "No Duplication"

Not every repeated run of the same test ID is a duplicate. Running on two different browsers constitutes two valid execution units; re-running after a failure under a retry policy is a distinct attempt; re-running a failed subset at an operator's request is a new rerun.

Unintended duplication occurs when the same execution unit within the same run/configuration is executed concurrently by multiple workers or scheduled repeatedly outside of policy.

## 2. Building a Complete Test Inventory

The inventory is the canonical list of tests the system can select from. If the inventory is incomplete, even accurate sharding can still miss tests.

### 2.1. Inventory Sources

Depending on the framework, inventory can be obtained from:

- JUnit Platform test discovery.
- TestNG suite or XML configuration.
- Build tool test tasks and include/exclude patterns.
- Browser test registries.
- Contract test catalogs.
- Team-managed test metadata.
- Generated or parameterized test discovery.

There should be an explicit discovery step before distribution. Do not let each worker discover tests independently in its own environment if discovery results can differ.

### 2.2. Stable Test Identifiers

A test ID should be constructed from components sufficient to distinguish the logical test:

- Module or project.
- Test suite/class.
- Test method or test case name.
- Parameterized arguments or dynamic test identifier.
- Test discovery/schema version if needed.

Do not rely on test ordinal positions in output because ordering can change across runtimes or frameworks. For parameterized tests, each invocation needs its own identity if they represent independent cases.

For example, a test ID might look like:

~~~text
module=orders
suite=OrderServiceTest
case=creates-order
parameters=currency:VND,channel:web
~~~

Identifiers should normalize formatting and encoding before hashing. If a method name changes, the system must treat it as a new identity or maintain a managed migration mapping.

### 2.3. Execution Keys Must Include Configuration

An execution key can be formed from:

~~~text
executionKey = hash(
    runId,
    testId,
    targetConfiguration
)
~~~

Target configuration may include JDK, OS, browser, database version, locale, feature profile, or other environment attributes the test is required to run on.

Do not include worker ID in the execution key because the worker can change when a task is re-claimed. A worker is a temporary owner; execution identity must remain stable across reassignment.

### 2.4. Recording Inventory Version

Store the commit SHA, build ID, test discovery version, framework version, and manifest hash. When a test is missed, the team needs to know which source tree the inventory came from and which filters discovery applied.

## 3. Discovery and Test Count Reconciliation

Discovery must produce an inspectable list of tests before execution begins.

### 3.1. Counting at Multiple Levels

Track at least:

- Number of discovered test cases.
- Number of parameterized invocations.
- Number of execution units after multiplying by the configuration matrix.
- Number of tests filtered out.
- Number of disabled/ignored tests.
- Number of tests skipped due to runtime conditions.
- Number of planned tests.

Do not compare method counts directly with execution unit counts if the suite contains parameterized or dynamic tests.

### 3.2. Distinguishing Excluded, Disabled, and Skipped

| Status | Meaning | How to Record |
|---|---|---|
| Excluded | Not selected by policy/filter. | Record filter and reason. |
| Disabled/ignored | Known to the inventory but disabled. | Record annotation/config and owner. |
| Skipped | Discovered or started, but runtime conditions prevented execution. | Record reason and phase. |
| Planned | Present in the manifest to be run. | Must have a final execution result. |
| Completed | Finished with Pass/Fail or a defined terminal status. | Reconcile attempts and reports. |

Do not count disabled or excluded tests as "executed." Reports should separate them so coverage rates are not distorted.

### 3.3. Discovery Failure Must Fail Closed

If test discovery fails to complete, the manifest fails to parse, or test counts drop abnormally, the pipeline should stop in a planning failure state rather than proceeding with an incomplete list.

Alert thresholds can be set when test counts drop sharply compared to a baseline, without automatically blocking valid changes. When counts drop, provide a diff explaining: deleted tests, renamed tests, disabled tests, or new filters.

## 4. Creating a Selection Manifest for Each Run

The manifest is the contract between the planner, workers, and result aggregator. It specifies the exact execution units that must run.

### 4.1. Manifest Components

A manifest should store:

- Run ID and commit SHA.
- Creation timestamp and generator version.
- Test inventory version.
- Selection rules and include/exclude filters.
- Execution unit ID and target configuration.
- Shard assignment.
- Test metadata such as tags, owner, and estimated duration.
- Manifest checksum/hash.
- Expected execution unit count.

Abbreviated example:

~~~yaml
runId: ci-8421
commit: 9a1b2c3
selection:
  suite: regression
  includeTags:
    - api
    - database
  excludeTags:
    - manual
expectedExecutions: 3
executions:
  - id: orders.create.vnd.jdk21
    testId: orders.create
    target: jdk21-postgres16
    shard: 0
  - id: orders.cancel.vnd.jdk21
    testId: orders.cancel
    target: jdk21-postgres16
    shard: 1
  - id: users.permissions.jdk21
    testId: users.permissions
    target: jdk21-postgres16
    shard: 1
~~~

This is an illustrative structure; actual schemas must be versioned and validated.

### 4.2. The Manifest Must Be Immutable Once Execution Starts

Once workers receive the manifest, do not silently alter the list of execution units. If tests need to be added or target configurations changed, create a new manifest revision or a new run linked to the original run.

An immutable manifest helps distinguish missed tests from tests added after planning time.

### 4.3. Validating the Manifest Before Dispatch

Before launching workers, verify:

- Every execution ID is unique.
- Every execution points to a valid test ID.
- The target configuration exists.
- Every execution is assigned to exactly one shard or queue.
- The sum of executions across shards equals the expected total.
- No execution falls outside the selection rules.

If validation fails, stop at the planning step.

## 5. Selecting Tests and Avoiding Filter Omissions

Test selection reduces CI time, but an incorrect filter can accidentally drop a critical regression check.

### 5.1. Combining Suite, Tag, and Impact Analysis

Tests can be selected by:

- Suite: smoke, component, integration, regression.
- Tag: api, database, ui, security, slow.
- Changed component: tests related to changed files or modules.
- Dependency graph: tests covering affected services, schemas, or contracts.
- Risk policy: mandatory tests based on risk level.

Do not rely solely on direct file paths if changes have cross-module impact.

### 5.2. Impact Analysis Needs a Safe Fallback

If the dependency map is missing, stale, or cannot analyze the change, run a broader suite or all related suites. Do not interpret "no related tests found" as "no tests need to run" when mapping data is untrustworthy.

### 5.3. Recording Reasons for Selection and Exclusion

Each selected or excluded test should have a reason code such as matched tag, changed dependency, mandatory suite, excluded by policy, or disabled. This makes it possible to review selection without inferring from long build logs.

### 5.4. Protecting Mandatory Tests

Certain critical tests must always be included in a run by policy, such as post-deploy smoke tests or contract tests for core APIs. Do not let changed-file filters accidentally exclude these mandatory tests.

## 6. Deterministic Sharding

Sharding partitions the set of execution units into groups to run in parallel. Determinism means the same manifest, algorithm, and shard count produce the same assignment.

### 6.1. Hash-Based Sharding

A simple approach is hashing the execution ID and taking modulo the shard count:

~~~text
shardIndex = stableHash(executionId) modulo shardCount
~~~

The advantage is easy reproducibility without needing a central scheduler. However, changing `shardCount` can move many tests between shards; adding tests does not alter assignments of existing tests if `shardCount` stays constant.

Use an explicitly specified stable hash, not a process/runtime-dependent hash or an unsaved random seed.

### 6.2. Round-Robin

Sort execution units in a stable order and assign them sequentially to shards 0, 1, 2, ... This is simple, but time balancing is poor if tests have varying durations.

The sort order must be stable, and the manifest must record the assignment.

### 6.3. Duration-Aware Balancing

Use historical runtimes to estimate durations, then assign longer tests first to the shard currently having the lowest total estimated time. This reduces makespan, though assignments can shift as duration history updates.

For reproducibility, save a snapshot of duration estimates and the algorithm in the manifest; do not recompute on individual workers.

### 6.4. Consistent Hashing and Changing Worker Counts

Consistent hashing minimizes assignment churn when adding or removing workers. It is useful for dynamic distribution systems, though a manifest or mapping version is still needed for reconciliation.

Do not mix different sharding algorithms across workers within the same run.

## 7. Load Balancing While Preserving Completeness

Balancing test counts evenly does not mean balancing time evenly. One shard with a few long UI tests can run far longer than a shard with many fast unit tests.

### 7.1. Estimating Duration

Use the median or a percentile duration of recent runs per test ID and target configuration. Avoid letting a single anomalous run dictate the entire assignment.

If no history exists, use a default weight by category or distribute round-robin until data is collected.

### 7.2. Retaining Tests Without History

New tests must be included in the manifest even without a duration estimate. Assign a default weight and update history after execution.

Do not drop new tests just because the scheduler does not yet know their runtime.

### 7.3. Work Stealing

In a dynamic queue, an idle worker can claim tasks not currently leased by another worker. This improves resource utilization.

Work stealing is only safe when claiming is atomic and leases are managed. Never let two workers both believe they own an active task.

## 8. Worker Assignment and Ownership

Every execution unit needs an owner at any given point in time, along with a history of prior owners.

### 8.1. Fixed Shard vs. Dynamic Queue

| Model | How It Works | Suitable When |
|---|---|---|
| Fixed shard | Each worker receives a predetermined shard. | Simple CI matrices, easy replay. |
| Dynamic queue | Workers claim tasks one by one as ready. | Large duration variance, need work stealing. |
| Hybrid | Manifest divides into groups; workers claim tasks within a group. | Large suites requiring both balance and auditability. |

Fixed shards are easy to reconcile, but a slow worker can drag out the entire run. Dynamic queues balance better, but require claim, lease, heartbeat, and fencing mechanisms.

### 8.2. Ownership Must Be Recorded

Each claim should record:

- Execution ID.
- Run ID.
- Worker ID.
- Claim timestamp.
- Lease expiration.
- Attempt number.
- Fencing token or claim version.
- Most recent worker heartbeat.

Do not log only the shard name; you need to know which worker actually claimed and executed the task.

### 8.3. An Execution Must Not Be Claimed Concurrently

Claiming must be an atomic operation. If two workers both read the same `PENDING` state and both update it to `RUNNING`, duplicate execution can occur.

Use atomic compare-and-set, a transaction, or an appropriate queue visibility/claim primitive. Enforce uniqueness constraints on active claims if stored in a database.

## 9. Leases, Heartbeats, and Worker Failures

A lease is time-bounded ownership. A worker must renew its lease while still executing the task.

### 9.1. Why Are Leases Needed?

A worker can be killed, lose connectivity, or hang. If ownership never expires, a task can remain stuck in `RUNNING` forever. Leases allow the scheduler to reclaim a task after a period without heartbeats.

### 9.2. Heartbeats

Workers send heartbeats at an interval shorter than the lease duration. A heartbeat should carry the execution ID, attempt ID, worker ID, and fencing token.

The scheduler must distinguish a busy-but-alive worker from a disconnected worker. Lease duration must balance failure detection speed against the risk of prematurely reclaiming a slow-running worker.

### 9.3. Fencing Tokens to Block Late Results from Stale Workers

When a task is re-claimed, the scheduler issues a monotonically increasing fencing token. The result writer accepts results only if they carry the current token.

If an old worker recovers after its lease expired, it must not be allowed to overwrite the new worker's results. Checking worker ID alone is insufficient because the same worker process can restart or the task may be reassigned.

### 9.4. Reclaiming Requires Verifying the Old Attempt

An expired lease does not prove the old process stopped. Before launching a new attempt, the system should check heartbeats, job/container state, or cancellation status. If confirmation is impossible, mark the state as uncertain and use isolation/idempotency to limit the impact if two attempts overlap.

## 10. At-Most-Once, At-Least-Once, and the Limits of Exactly-Once

How a queue delivers tasks directly affects the likelihood of omissions or duplicates.

| Delivery Semantics | Behavior | Risk |
|---|---|---|
| At-most-once | Task is delivered at most once. | Worker dying after receipt can lose the task. |
| At-least-once | Task is redelivered until acknowledged. | Task may run multiple times if worker dies before ack. |
| Exactly-once effect | Final side effect occurs once within a guaranteed scope. | Requires transactions/idempotency/deduplication; not automatic from queues alone. |

In practice, queues typically choose at-least-once to avoid losing tasks. For test execution, duplicate attempts are acceptable if recorded, data-isolated, and prevented from corrupting final results.

Do not claim exactly-once execution solely because a queue supports acknowledgements. A worker can finish a test and die before sending the result; the scheduler does not know whether the test ran. To guarantee effects, idempotent setup/cleanup and a result ledger with acceptance rules are required.

## 11. Retries, Reruns, and Intentional Duplicates

A retry is another attempt of the same execution unit within the same run according to policy. A rerun is a new re-execution request, typically creating a separate run or rerun ID.

### 11.1. Preserving Each Attempt's History

One execution record can have multiple attempts:

~~~text
runId: ci-8421
executionId: orders.create.jdk21
attempts:
  - attempt: 1
    worker: worker-2
    outcome: TIMEOUT
  - attempt: 2
    worker: worker-4
    outcome: PASSED
finalOutcome: FLAKY_PASSED
~~~

Do not overwrite attempt 1 as Pass. The final outcome can be `PASSED_AFTER_RETRY` or `FLAKY_PASSED` according to the system's taxonomy.

### 11.2. Retry Only When Permitted by Policy

For example, a single retry may be allowed for a confirmed infrastructure failure. Assertion failures or data corruption should be preserved for investigation, not automatically re-run simply to clean up the report.

### 11.3. Rerunning a Failed Subset

When an operator requests a rerun of failed tests, create a new run ID with `parentRunId` pointing to the original run. The rerun manifest contains the exact failed/selected execution units and the rerun reason.

Do not mutate the old manifest or replace the old run's results with rerun results.

### 11.4. Preventing Overlapping Attempts

If attempt 1 times out without its process stopping, attempt 2 might run simultaneously. Use cancellation, fencing tokens, and separate resource namespaces per attempt. If tests have external side effects, idempotency or state checks are needed before starting a new attempt.

## 12. Dynamic, Parameterized, and Generated Tests

Tests generated at runtime make the inventory harder to keep stable.

### 12.1. Parameterized Tests

Each parameter set needs its own identity. If the framework exposes only one method yet generates multiple invocations, the manifest must list every invocation or explicitly record one execution unit encompassing all invocations.

Do not use an index tied to data order if that order can change. Prefer parameters with stable business keys or canonical hashes of inputs.

### 12.2. Dynamic Tests

Dynamic tests can be generated after the parent test begins running. If the scheduler knows only the parent ID, reports must include the actual child IDs and expected counts or generation rules.

If child tests need to be split across multiple workers, a dedicated discovery phase must materialize the child list before dispatch.

### 12.3. Generated Tests and Property-Based Tests

Property-based tests can generate many cases based on a seed and shrinking. Store the seed, property ID, iteration budget, and shrunk counterexample for replay.

A property test method can be treated as one execution unit with multiple internal generated cases, but reports must show how many cases ran and which case failed. If individual generated cases are split into separate tasks, identity must include both the seed and case input.

### 12.4. Differing Discovery Across Workers Indicates a Bug

If each worker generates a different list due to random seeds, environment, or external data, the manifest ceases to be the source of truth. Build a centralized inventory or pin generator seeds and record snapshots.

## 13. CI Matrices, Cancellation, and Partial Runs

CI may run the same tests across multiple configurations. Each configuration is an execution dimension that must be factored into the expected inventory.

### 13.1. Matrix Dimensions

For example, a matrix includes:

- JDK 17 and 21.
- PostgreSQL 15 and 16.
- Chromium and Firefox.
- Locale vi-VN and en-US.

If tests must run on all combinations, the expected execution count is the selected test count multiplied by the number of valid combinations. If combinations are excluded, the manifest must state them explicitly.

### 13.2. Fail-Fast and Cancellation

Fail-fast can cancel remaining shards when one shard fails. That saves time, but leaves the run incomplete. The final report must mark unexecuted execution units as `CANCELLED`/`NOT_STARTED`, not Pass, and must not drop them from the denominator.

### 13.3. Partial Runs

When a pipeline is cancelled, loses runners, or hits quotas, the run needs a `PARTIAL`/`INCOMPLETE` status. A rerun can be created for the unfinished portion, but it must link to the original run and preserve history.

### 13.4. Matrix Expansion Must Be Snapshotted

Do not recompute the matrix inside each job using environment variables that could change. Store the list of combinations in the manifest so all workers operate on the exact same set.

## 14. Result Aggregation and Reconciliation

Worker results must be aggregated by execution ID and attempt ID. Do not simply merge JUnit XML by class name because multiple shards may contain the same class/method.

### 14.1. Sets to Reconcile

Let:

- E: expected execution units in the manifest.
- A: execution units claimed.
- S: execution units started.
- C: execution units with a valid terminal result.
- X: execution units excluded or skipped for an approved reason.

When the run finishes, every element of E must belong to a terminal status or a recorded exception status. Executions without results are missing and must never default to Pass.

### 14.2. Checking for Duplicates

For each execution ID, check:

- How many active claims exist.
- How many attempts occurred.
- Whether any attempts overlapped in time.
- Which result is accepted according to the fencing token.
- Whether duplicates were policy-permitted retries/reruns.

Two reports with the same test name but different target configurations are not duplicates. The reconciliation key must include execution identity.

### 14.3. Final Outcome Rules

An execution can have one of these statuses:

- PASSED.
- FAILED.
- FLAKY_PASSED.
- SKIPPED_WITH_REASON.
- CANCELLED.
- NOT_STARTED.
- LOST/UNKNOWN.
- BLOCKED_BY_SETUP.

Only statuses defined as successful completion count as Pass. `LOST/UNKNOWN` or missing results require investigation or a rerun per policy.

### 14.4. Checking Total Counts

Reconcile expected, assigned, started, completed, skipped, cancelled, and missing counts. The sum of statuses must account for every execution unit in the manifest. If results exceed expected counts, look for duplicates or out-of-manifest executions.

## 15. Protecting Data and Resources During Distributed Runs

Even when the scheduler does not dispatch duplicates, tests can create conflicting data or resource contention because different execution units run in parallel.

### 15.1. Namespacing by Run, Execution, and Attempt

Use separate namespaces for database records, tenants, files, queues, bucket prefixes, or browser contexts. These can be formed from run ID and execution ID; add attempt ID if attempts can overlap.

Do not use a fixed email, order number, or file path across all workers.

### 15.2. Idempotent Fixtures and Cleanup

Setup may be invoked again when a worker retries. Fixtures should have deterministic keys and create-or-verify behavior where appropriate. Cleanup deletes only resources belonging to the current execution.

If a test needs to verify duplicate behavior, fixture data must be designed to test repeated side effects without affecting shared systems.

### 15.3. Shared Environments Need Concurrency Limits

A shared integration environment can become overloaded when all shards run simultaneously. Limit concurrency by database connections, browser capacity, API rate limits, or test data domains.

The scheduler should support resource constraints or semaphores when certain tests cannot safely run in parallel.

### 15.4. Tests Requiring Exclusive Execution

Some tests modify global configuration, run schema migrations, or reset shared services. Attach exclusive/resource-lock metadata so the scheduler runs them sequentially or in a dedicated environment.

Do not guess which tests need exclusivity based on test names; ownership and resource requirements must be declared.

## 16. Detecting and Handling Missed Tests

Missing tests can arise from discovery, filters, sharding, dispatch, worker crashes, or report aggregation.

### 16.1. Pipeline-Stage Diagnostics

~~~text
Source tests
    |
    v
Discovery inventory
    |
    v
Selection manifest
    |
    v
Shard assignment
    |
    v
Worker claim and execute
    |
    v
Attempt result store
    |
    v
Aggregation and reconciliation
    |
    v
Final run status
~~~

If a test is missing from the inventory, investigate discovery/build configuration. If it is in the manifest but unassigned, it is a planner bug. If assigned but unclaimed, it is a dispatch bug. If started without a result, investigate worker crashes, timeouts, or result uploads.

### 16.2. Missing Results Are Not Valid Skips

A test lost by a worker is not equivalent to a test skipped with a reason. Use `LOST` or `MISSING_RESULT` to force investigation.

### 16.3. Comparing Against a Baseline

Track test inventory counts, execution counts per suite/tag, and disabled/excluded counts. When large shifts occur, require review or a reason code. The baseline is only a change-detection signal, not a replacement for the current run's manifest.

### 16.4. Verifying Each Shard's Artifacts

Each shard should upload a report containing run ID, shard ID, manifest hash, and the list of execution IDs. If artifacts are missing or hashes mismatch, aggregation must not silently ignore the shard.

## 17. Example Distribution and Reconciliation Flow

Suppose a regression suite has 120 test methods. Of these, 10 methods are parameterized and each creates 5 invocations. After discovery, the inventory has 110 regular tests plus 50 invocations, totaling 160 execution units for one target configuration. A matrix runs across two JDKs, so the manifest has 320 execution units if every case applies to both JDKs.

Flow:

1. Discovery builds the inventory and assigns an identifier to each invocation.
2. Selection applies suite/tag/impact policies and records reasons.
3. Matrix expansion creates execution units for each target.
4. The planner generates an immutable manifest, computes its checksum, and sets expected count.
5. The sharder distributes 320 units across 8 shards using snapshotted duration estimates.
6. Workers claim tasks atomically and receive leases/fencing tokens.
7. Workers record attempt starts, heartbeats, and results by execution ID.
8. If a worker disconnects, the scheduler waits for lease expiry, checks the old attempt, and reclaims per policy.
9. The result aggregator collects reports from all shards and verifies the manifest hash.
10. Reconciliation verifies that all 320 execution units have terminal outcomes or valid reasons.
11. If 2 executions lack results, the run is marked `INCOMPLETE`; a rerun is created strictly for those 2 units in a new run linked to the original run.

Do not use the test method count shown in an IDE to reconcile against 320 execution units. Comparisons must be at the same identity level and target configuration.

## 18. Operational Checklist

### Before Running

- [ ] Discovery completed and inventory is versioned.
- [ ] Test IDs are stable; parameterized/dynamic identities are defined.
- [ ] Selection manifest stores include/exclude rules and reasons.
- [ ] Execution identity includes target configuration.
- [ ] Manifest includes expected count, checksum, and commit SHA.
- [ ] Shard assignment is deterministic or snapshotted.
- [ ] Each execution unit is assigned to exactly one shard/queue.
- [ ] Resource requirements and exclusive tests are declared.
- [ ] Worker concurrency fits environment capacity.

### During Execution

- [ ] Claiming is an atomic operation.
- [ ] Leases and heartbeats are monitored.
- [ ] Fencing tokens prevent stale workers from writing late results.
- [ ] Attempt ID is separated from execution ID.
- [ ] Retries follow policy and preserve attempt history.
- [ ] Cancellations are not recorded as Pass.
- [ ] Each worker uploads artifacts carrying run/shard/manifest identity.
- [ ] Resource namespaces are separated per execution/attempt.

### After Running

- [ ] Reports from all shards were collected.
- [ ] Manifest hashes in reports match the run.
- [ ] Expected, assigned, started, and completed counts are reconciled.
- [ ] Missing results, duplicate claims, and overlapping attempts are detected.
- [ ] Skipped/excluded/disabled tests have explicit reasons.
- [ ] First failures are still retained after retries.
- [ ] Reruns have their own run ID and link to the original run.
- [ ] The run is marked complete only when every execution has an explainable outcome.
- [ ] Unusual inventory count changes have review and an owner.

## Conclusion

To ensure tests are neither missed nor unintentionally duplicated, you need a single source of inventory truth, stable test identities, and an immutable manifest for each run. Sharding must be deterministic or have its assignments saved; worker claims must be atomic; leases, heartbeats, and fencing tokens enable recovery from worker failures without letting stale results overwrite new ones.

Retries and reruns must have distinct attempt/run identities, while result aggregation must reconcile all expected execution units against actual outcomes. When every test is accounted for with planned, started, completed, skipped, cancelled, or missing statuses, the team can accurately detect lost tests, out-of-policy duplicates, and incomplete runs—keeping CI/CD reproducible and traceable.
