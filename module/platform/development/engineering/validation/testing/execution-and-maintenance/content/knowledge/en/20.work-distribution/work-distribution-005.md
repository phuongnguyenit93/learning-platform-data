# Keeping Identifiers Stable When Aggregating Results Across Multiple Workers

When a test run is distributed across multiple workers, results often arrive out of order: fast workers send reports first, slow workers send them later, a worker may disconnect and be replaced, and a test may be retried in a subsequent attempt. If the aggregation system relies only on machine names, line sequence numbers, or report arrival timestamps, the same test may be counted multiple times or an old result may overwrite a newer one.

To aggregate accurately, stable identifiers are needed across the entire execution chain: run, test invocation, work item, worker assignment, and attempt. A test's identifier must exist independently of the worker executing it. Each result must carry enough keys to trace back to the original run and test; the aggregator must handle duplicate messages, late results, retries, and replaced workers according to deterministic rules.

## 1. Why Stable Identifiers Matter

A test suite may run on one machine or be distributed across many processes/containers. In a distributed environment, the following scenarios are normal:

- Two workers send results to an aggregator at the same time.
- A worker sends a report successfully but misses the acknowledgement, so it resends.
- A worker loses its heartbeat, the work item is handed to another worker, and then the old worker unexpectedly sends a result.
- A test fails and is retried; both the first and later attempts must be preserved.
- Results arrive in different orders across runs.
- One shard finishes while another shard is still running or gets cancelled.
- A report is missing, duplicated, or carries a different schema version.

Without stable identifiers on every report, the aggregator struggles to distinguish "one result sent twice" from "two distinct tests with similar contents." The system can miscount tests, assign the wrong final status, lose flaky evidence, or blame the wrong worker for a defect.

Stable identifiers help:

- Uniquely identify a run and each test invocation.
- Separate logical tests from the workers/processes executing them.
- Store individual attempts without creating phantom test cases.
- Deduplicate when messages are redelivered.
- Reject stale results from workers that have lost ownership.
- Reconstruct the exact same report regardless of message arrival order.
- Trace from results back to source revision, test data, worker, and evidence.

## 2. Multi-Level Identifier Model

Do not use a single `id` field for every entity. Each level has a different lifecycle and meaning.

| Identifier | Represents | Lifecycle | Changes on Retry/Reassign? |
|---|---|---|---|
| `run_id` | An execution session initiated by the orchestrator. | From planning until the run closes. | Unchanged within the same run. |
| `suite_id` / `plan_id` | The selected test suite or distribution plan. | Tied to run configuration. | Unchanged within the run; revision recorded separately. |
| `test_case_id` | A logical test in the catalog. | Stable across multiple runs. | Does not change merely due to worker or display name changes. |
| `invocation_id` | A specific invocation of a test case, including parameter/data case. | One invocation within one run. | Unchanged when the invocation is retried or moved to another worker. |
| `work_item_id` | A unit of work distributed by the orchestrator. | Within a run or plan. | Unchanged on reassignment. |
| `worker_slot_id` | A logical slot in the run's worker pool. | Within a run. | May stay the same when a process is replaced. |
| `worker_instance_id` | An actual process/container. | From process startup until termination. | Changes when a worker process is replaced. |
| `assignment_id` / `lease_id` | One assignment of a work item to a worker. | A specific lease/assignment. | Newly created on reassignment. |
| `attempt_no` | Sequence number of an invocation's attempt. | Within the invocation. | Increments on retry. |
| `attempt_id` | Unique identifier of a single attempt. | A specific execution. | Each attempt has its own ID. |
| `event_id` / `result_id` | An emitted result message or record. | Per event/result. | Unchanged when resending the same event. |

A typical relationship:

```text
run_id
  |
  +-- invocation_id (test_case_id + data/parameter identity)
  |      |
  |      +-- attempt 1 / attempt_id A
  |      |       +-- assignment X -> worker_instance_1
  |      |
  |      +-- attempt 2 / attempt_id B (retry)
  |              +-- assignment Y -> worker_instance_2
  |
  +-- another invocation_id
         +-- attempt 1 / attempt_id C
                 +-- assignment Z -> worker_instance_3
```

`worker_instance_id` indicates which process executed the attempt. It is not the test's identifier. If an attempt moves from worker 1 to worker 2, `invocation_id` remains the same; `assignment_id`, `worker_instance_id`, and `attempt_id` reflect the new execution.

## 3. Generating the Run ID Once at the Orchestrator

The orchestrator generates `run_id` when starting a test session and passes that exact value to every shard, worker, subprocess, and result reporter. Workers must not generate their own run IDs, or the aggregator will treat reports from the same session as separate independent runs.

A run ID should be:

- Unique across the result storage system.
- Independent of hostname, PID, or worker startup order.
- Generated prior to distributing work.
- Present in logs, artifact paths, events, and reports.
- Never reused when rerunning the same commit or suite.

UUID or ULID can be used as a run ID. If using ULID for approximate creation-time sorting, do not substitute ULID order for business execution order across workers. Creation time and completion order are two different concepts.

Example:

```text
run_id = 01JEV8Q9K6Z7R4M2W5P3N1A0BC
source_revision = 8f1a2d7
suite_revision = regression-v42
environment_id = qa-cluster-03
```

The run ID is a correlation key. Attributes such as source revision, suite revision, and environment should be separate fields rather than concatenated into the ID string, as they can be long, sensitive, or change format.

## 4. Test Case and Test Invocation Identifiers

`test_case_id` represents the logical test and should not depend on worker names or positions in a report. You can use explicit IDs in a test catalog or a stable convention derived from module/class/method and framework identifiers.

Example:

```text
test_case_id = checkout.payment.declined-card
```

Display names can change for readability, but if an ID is used in history, dashboards, and defect linkage, changing the ID must be treated as a data contract change. Keep `display_name` separate so the ID is not forced to serve presentation purposes.

### 4.1. Parameterized Tests Need Distinct Invocation IDs

A test case can be invoked multiple times with different parameter sets. If only `test_case_id` is used, the aggregator will collapse multiple invocations into a single result.

For example, a test checking three card types:

| `test_case_id` | `case_key` | `invocation_id` |
|---|---|---|
| `checkout.payment.authorization` | `visa-declined` | `runA:checkout.payment.authorization:visa-declined` |
| `checkout.payment.authorization` | `mastercard-expired` | `runA:checkout.payment.authorization:mastercard-expired` |
| `checkout.payment.authorization` | `amex-valid` | `runA:checkout.payment.authorization:amex-valid` |

`case_key` should be a stable code for the dataset. Do not use a CSV row index if row order can change. If an ID must be derived from parameters, canonicalize parameters first and hash with a stable algorithm such as SHA-256; do not use `Object.hashCode()` or default hashes that can differ across processes/runtimes.

### 4.2. Canonicalizing Data Before Hashing

If an invocation ID includes a parameter hash, define canonicalization rules:

- Sort object/map keys before serializing.
- Normalize numeric types and string formats.
- Define clearly how `null`, absent fields, and default values are represented.
- Normalize Unicode if input data can take equivalent forms.
- Strip random fields or timestamps not part of test logic.
- Never put passwords, tokens, or personal data into IDs.

Preferably, use a `case_key` managed by test data. Hashing canonical parameters should only be a fallback when no stable data key exists and input changes must be detected.

### 4.3. Stable IDs Do Not Mean Keeping IDs When Test Logic Changes

If a test is split into two distinct scenarios or its semantics change significantly, create new IDs or manage migrations/aliases explicitly. Do not reuse an old ID for different test logic just to avoid a new row on a dashboard; doing so strips historical results of meaning.

## 5. Work Item and Worker Identifiers

The orchestrator often wraps test invocations into work items and assigns them to workers. A work item should have its own ID, such as `work_item_id`, and reference the `invocation_id` it represents.

### 5.1. Distinguishing Worker Slots and Worker Instances

- `worker_slot_id` is a logical slot such as `worker-02` within a run. It can be reused if a process dies and restarts.
- `worker_instance_id` identifies a concrete process/container, such as a UUID generated at worker startup.
- `hostname`, `PID`, container ID, and executor thread name are diagnostic metadata; they should not serve as globally unique keys.

Hostnames can collide across containers, PIDs are recycled after processes exit, and thread names repeat across workers. Log these values for investigation, but keep a separate `worker_instance_id`.

### 5.2. Work Items Stay Constant Across Reassignment

When a worker stops sending heartbeats, the orchestrator can revoke its lease and assign the same work item to another worker. `work_item_id` and `invocation_id` remain unchanged. Generate a new `assignment_id`/`lease_id` to distinguish the new assignment.

If each reassignment generated a new work item ID, the aggregator might treat them as two independent tests and double-count. If the assignment ID stayed unchanged, results from the old lease could not be distinguished from the new lease.

### 5.3. Fencing Tokens to Prevent Late Writes from Stale Workers

Suppose worker A holds lease version 4, times out, and the orchestrator reassigns the work to worker B with lease version 5. Worker A later finishes and sends a late result. If the aggregator only checks `work_item_id`, A's result could overwrite B's result.

Use a monotonically increasing fencing token or assignment generation:

```text
work_item_id = work-784
worker A assignment_generation = 4
worker B assignment_generation = 5
```

The aggregator accepts authoritative status only from the current generation per policy. Results from older generations can still be stored in an audit/late-result area for investigation, but must not overwrite the state of a reassigned work item.

Fencing tokens must be enforced at the storage boundary where results are written, not only inside the worker. If an old worker still has permission to write directly to the database without a generation check, lease timeouts alone will not prevent stale writes.

## 6. Attempt ID and Retry History

An invocation can have multiple attempts. Every attempt must be stored separately to preserve failure history, timing, logs, and evidence.

Example:

```text
run_id: run-1842
invocation_id: run-1842:checkout.payment.declined-card:case-07
attempt_no: 1
attempt_id: attempt-01
status: FAILED
worker_instance_id: worker-instance-a

run_id: run-1842
invocation_id: run-1842:checkout.payment.declined-card:case-07
attempt_no: 2
attempt_id: attempt-02
status: PASSED
worker_instance_id: worker-instance-b
```

The invocation's final outcome is computed per retry policy, not by deleting previous attempts. When attempt 1 fails and attempt 2 passes, both facts must be kept and can be classified as `flaky = true`.

### 6.1. `attempt_no` and `attempt_id` Serve Different Purposes

`attempt_no` is a human-readable sequence number within an invocation. `attempt_id` is the unique ID of an actual execution. If a message from attempt 1 is resent, it keeps the exact same attempt ID and event ID; never create a new attempt merely because of a delivery retry.

Increment `attempt_no` only when the orchestrator decides to actually re-run the test. Resending a report due to a missed acknowledgement is not a new test execution.

### 6.2. Distinguishing Execution Retries from Message Retries

| Scenario | `attempt_no` | `attempt_id` | `event_id` |
|---|---|---|---|
| Worker resends the same report due to missing ACK | Unchanged | Unchanged | Unchanged |
| Test re-runs after a failure | Increments | Newly created | Newly created for the new result event |
| Worker is replaced and re-executes the invocation | Increments per policy | Newly created | Newly created |
| Aggregator reprocesses event due to consumer restart | Unchanged | Unchanged | Unchanged |

Distinguishing these two types of retries prevents the system from counting one report redelivery as a new test execution.

## 7. Designing a Unified Result Envelope

All workers should emit the same result schema, regardless of framework or execution language. Optional fields can be added, but core identifier keys must be standardized.

JSON example:

```json
{
  "schema_version": 1,
  "event_id": "evt-7c2f1d",
  "run_id": "run-1842",
  "suite_id": "regression-v42",
  "source_revision": "8f1a2d7",
  "test_case_id": "checkout.payment.declined-card",
  "invocation_id": "run-1842:checkout.payment.declined-card:case-07",
  "work_item_id": "work-784",
  "assignment_id": "assign-912",
  "assignment_generation": 5,
  "worker_slot_id": "worker-02",
  "worker_instance_id": "worker-instance-b",
  "attempt_no": 2,
  "attempt_id": "attempt-02",
  "status": "PASSED",
  "started_at": "2026-12-11T04:10:02.100Z",
  "finished_at": "2026-12-11T04:10:03.420Z",
  "duration_ms": 1320,
  "evidence": [
    {
      "type": "junit-xml",
      "uri": "artifacts/run-1842/worker-02/attempt-02/result.xml",
      "sha256": "<64-hex-character-digest>"
    }
  ]
}
```

The values in the example are illustrative; the digest string is a 64-character hex placeholder. `started_at` and `finished_at` are wall-clock timestamps for traceability; `duration_ms` should be measured using a monotonic clock inside the worker. Do not calculate duration by subtracting timestamps from two different machines unless clock skew is controlled.

### 7.1. Schema Version

`schema_version` tells the aggregator how to parse the report. When adding required fields or changing semantics, increment the version or apply clear compatibility rules. Never silently alter the meaning of `status`, `duration_ms`, or `invocation_id`.

### 7.2. Metadata Is Not Identity

Fields such as `hostname`, `container_id`, `branch_name`, `browser_version`, `os_name`, and `display_name` hold diagnostic value, but they do not replace identifier keys. Metadata can change while the logical invocation remains the same.

### 7.3. Evidence URIs Must Be Namespaced

Artifact paths should include `run_id`, worker, or attempt to prevent overwrites:

```text
artifacts/<run_id>/<worker_instance_id>/<attempt_id>/result.xml
artifacts/<run_id>/<worker_instance_id>/<attempt_id>/screenshot.png
```

If a test is reassigned, the new attempt gets its own path. Do not use a shared `report.xml` for every worker in the same directory because workers can overwrite one another.

## 8. The Aggregator Must Be Idempotent

In distributed systems, messages can be delivered at-least-once. A consumer may finish processing an event and crash before ACKing; the broker will redeliver it. Therefore, the aggregator must accept the same event multiple times without duplicating results.

### 8.1. Deduplicating by Event ID

Store `event_id` with a unique constraint. When an event already exists with the same payload hash, treat subsequent deliveries as valid duplicates and return an ACK. If the same `event_id` arrives with a different payload, do not silently overwrite; log a conflict to investigate producer bugs or corruption.

### 8.2. Using Business Keys for Logical Results

A natural key for an attempt result can be:

```text
(run_id, invocation_id, attempt_id)
```

A key for attempt numbers can be:

```text
(run_id, invocation_id, attempt_no)
```

If the schema guarantees one attempt ID per attempt number, both can be enforced. The invocation result summary is keyed by:

```text
(run_id, invocation_id)
```

Do not include `worker_instance_id` in the logical result key because an invocation can execute on a different worker after reassignment.

### 8.3. Example Result Storage Schema

```sql
CREATE TABLE test_attempt_results (
    run_id VARCHAR(80) NOT NULL,
    invocation_id VARCHAR(200) NOT NULL,
    attempt_id VARCHAR(80) NOT NULL,
    attempt_no INTEGER NOT NULL,
    event_id VARCHAR(100) NOT NULL UNIQUE,
    worker_instance_id VARCHAR(100) NOT NULL,
    assignment_generation BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    duration_ms BIGINT,
    payload_hash VARCHAR(64) NOT NULL,
    received_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_id, invocation_id, attempt_id),
    UNIQUE (run_id, invocation_id, attempt_no)
);
```

This is an illustrative schema. Adjust timestamp types, length limits, upsert syntax, and isolation levels for your DBMS. `received_at` is when the aggregator received the event, not when the test started or finished.

### 8.4. Transactional Event Ingestion

Within a transaction, the aggregator should:

1. Check or insert `event_id` into an inbox/deduplication table.
2. Validate the run, invocation, attempt, and assignment generation.
3. Insert the attempt result using unique keys.
4. Update the summary if the event is still authoritative per policy.
5. Commit before ACKing the message.

If the transaction commits but the ACK is lost, redelivered messages will be recognized as duplicates. If the transaction rolls back, the message can be reprocessed safely. Never ACK before durably persisting the result.

## 9. Protecting Against Late Results and Stale Workers

Late results are not always wrong. An attempt may finish after the run deadline closed, or an old worker may send a report after its lease was revoked. The aggregator must distinguish late results that have audit value from results permitted to mutate current state.

### 9.1. Checking Assignment Generation

Each assignment increments `assignment_generation` or the fencing token. When receiving a result:

- Current generation: can update the work item per policy.
- Older generation: store in late-result/audit storage if needed, but do not overwrite authoritative results.
- Non-existent generation: reject or quarantine the event.

### 9.2. Do Not Use Arrival Timestamps as Authoritative Ordering

A late message may have an earlier `finished_at` yet arrive later; clocks across workers can skew. Do not use `received_at` to decide which attempt is newer. Use `attempt_no`, assignment generation, and orchestrator-issued state transitions.

Timestamps are still useful for investigating latency, but should not be the sole mechanism for resolving race conditions.

### 9.3. Closing a Run and Late Result Policy

When a run transitions to closed, clearly define:

- Are late reports accepted within a grace period?
- Can late reports update the final summary?
- When are reports stored solely for audit?
- Who is allowed to reopen a run?
- Does a published report need a new version if a late result is accepted?

Do not silently mutate finalized reports. If policy allows updates, create a new report revision and record the change history.

## 10. Rules for Aggregating Multi-Attempt Statuses

The aggregator must separate three concepts:

- **Attempt status:** the outcome of one specific execution.
- **Invocation final status:** the final outcome of a test invocation after applying retry policy.
- **Run status:** the overall status of the test session.

Attempt statuses may include:

| Status | Meaning |
|---|---|
| `PASSED` | Assertions and verification steps of the attempt succeeded. |
| `FAILED` | Business/test assertion failed. |
| `ERROR` | Test harness error, setup failure, or non-assertion exception. |
| `TIMEOUT` | Attempt exceeded its time budget. |
| `SKIPPED` | Test was not executed per an explicit skip condition. |
| `CANCELLED` | Attempt was cancelled by orchestrator/CI request. |
| `INFRA_ERROR` | Infrastructure failure prevented concluding test logic. |

### 10.1. Final Status According to Retry Policy

Example policy for an invocation:

- No retry: final status equals the single attempt.
- Retry up to N times and at least one attempt passes: final status can be `PASSED`, with `flaky = true` if an earlier attempt had fail/error/timeout.
- All attempts fail: final status is `FAILED` or `ERROR` per the final classification/policy.
- Run cancelled before any attempt finishes: `CANCELLED` or `INCOMPLETE`, never counted as pass.
- No report despite the invocation being planned: `MISSING_RESULT`/`INCOMPLETE`, never automatically converted to `SKIPPED`.

This is a sample policy; projects must publish their official rules. Keep complete attempt history so readers know whether a test passed on the first attempt or only after retries.

### 10.2. Do Not Add Attempt Counts to Test Counts

If an invocation runs three attempts, the dashboard still counts one logical test and three execution attempts. Display separately:

- Expected invocations.
- Completed invocations.
- Attempt count.
- Final pass/fail/error/timeout.
- Flaky invocation count.
- Missing/incomplete invocation count.

Adding all attempts into total test counts distorts pass/fail rates whenever retries occur.

### 10.3. A Run Is Only Complete When the Expected Work Set Is Known

The aggregator needs a manifest or plan specifying the expected invocation list. Looking only at the number of received reports is not enough to know whether the suite finished. A run with 99 reports might be complete if the plan had 99 invocations, or missing a report if the plan had 100.

The manifest should be saved with the run along with plan revision, invocation IDs, and shard assignments. A run is marked complete only when every invocation reaches a terminal state per policy or the run is explicitly closed/cancelled.

## 11. Deterministic Shard Distribution

Given the same plan and invocation set, stable shard distribution helps reproduce failures, compare timings, and avoid unnecessary assignment churn.

### 11.1. Do Not Use File Order as Identity

Do not identify tests by line 25 of a report, array index after runtime-dependent sorting, or filesystem file order. Order can change when tests are added, runners change, or tests run in parallel.

### 11.2. Using Stable Hashes or a Partition Manifest

A simple method is canonicalizing the invocation ID and computing a stable hash:

```text
shard = unsigned(SHA-256(invocation_id)) mod shard_count
```

This is a conceptual example; exact byte encoding, which slice of the hash is used, and unsigned integer conversion must be defined identically across every implementation. If `shard_count` changes, modulo can shift many tests to different shards. For systems needing minimal movement, consider consistent hashing or storing the run's partition manifest.

### 11.3. Recording the Partition Plan

A run's manifest should record:

- `shard_count`.
- Partition algorithm and version.
- List of invocations in each shard.
- Plan revision.
- Worker assignment generation.

When debugging, you can reproduce the exact distribution of an old run rather than recomputing under a new configuration.

## 12. Deterministic Result Aggregation

Results must be identical regardless of message arrival order, provided the valid event set and policy are unchanged.

### 12.1. Do Not Use Arrival Order as Test Order

Sort reports by a stable key, for example:

1. `test_case_id`.
2. `invocation_id` or `case_key`.
3. `attempt_no`.
4. `attempt_id` to break ties uniquely.

Do not sort by the time the aggregator received events if the goal is reproducible reports. A separate chronological view can be offered for timeline investigations.

### 12.2. Do Not Use Receive-Time Incrementing Counters as IDs

If the aggregator assigns `result_number = 1, 2, 3...` in message arrival order, sequence numbers will differ across runs. Use stable keys as IDs; if display numbering is needed, generate it after sorting by deterministic rules.

### 12.3. Recomputing Summaries from Source Data

Summaries should be reproducible aggregations over attempt results and the run manifest. Avoid updating counters with non-idempotent increments when receiving messages. If a materialized summary is needed for fast reads, update it transactionally or make it rebuildable from source data.

### 12.4. Aggregations Must Be Semantically Accurate

Some values can be summed directly once events are deduplicated, such as total duration of final invocations. However, the sum of multiple attempts' durations is not the logical test duration if the goal is measuring user wait time. Define metrics clearly:

- `attempt_duration_ms`: duration of one execution attempt.
- `invocation_elapsed_ms`: from first attempt start to final completion, including backoff/retries if measuring total experience.
- `worker_busy_ms`: time workers were actually busy.
- `run_wall_time_ms`: from run start to run completion.

Do not sum parallel workers' durations to derive the run's wall-clock duration.

## 13. Example of an Aggregator Handling Duplicate Events and Late Results

Suppose the aggregator receives three events:

| Event | Invocation | Attempt | Generation | Status | Notes |
|---|---|---:|---:|---|---|
| `evt-A` | `inv-01` | 1 | 4 | `TIMEOUT` | First attempt from worker A. |
| `evt-B` | `inv-01` | 2 | 5 | `PASSED` | Retry on worker B, new lease. |
| `evt-A` (redelivered) | `inv-01` | 1 | 4 | `TIMEOUT` | Duplicate delivery of the same event. |

The aggregator processes them as follows:

1. Stores `evt-A` and attempt 1.
2. Stores `evt-B` and attempt 2; generation 5 is current, so attempt 2 is the authoritative execution after reassignment.
3. Receives `evt-A` again; unique `event_id` shows the event was already processed, so it ACKs without incrementing attempt counts or overwriting the summary.
4. Invocation final status is `PASSED` per retry policy; `flaky = true` because attempt 1 timed out.
5. The report displays one invocation, two attempts, one retry, and one flaky test.

If `evt-A` has the same event ID but a different payload, the aggregator logs a conflict and quarantines it rather than picking the later-arriving payload. If an event from an older generation had never been received before, it can still be saved for audit, but must not overwrite the authoritative state of generation 5.

## 14. Example Data Structure and Queries

A storage model can separate runs, invocations, attempts, and the event inbox:

```sql
CREATE TABLE test_runs (
    run_id VARCHAR(80) PRIMARY KEY,
    plan_revision VARCHAR(100) NOT NULL,
    source_revision VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL,
    started_at TIMESTAMP WITH TIME ZONE NOT NULL,
    finished_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE test_invocations (
    run_id VARCHAR(80) NOT NULL,
    invocation_id VARCHAR(200) NOT NULL,
    test_case_id VARCHAR(200) NOT NULL,
    case_key VARCHAR(160),
    final_status VARCHAR(30),
    flaky BOOLEAN NOT NULL DEFAULT FALSE,
    max_attempts INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (run_id, invocation_id),
    FOREIGN KEY (run_id) REFERENCES test_runs(run_id)
);

CREATE TABLE processed_result_events (
    event_id VARCHAR(100) PRIMARY KEY,
    payload_hash VARCHAR(64) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

The `test_attempt_results` table from earlier stores individual attempts. `max_attempts` is the planned retry limit, not the number of attempts executed; actual counts are queried from the attempt table. These tables merely illustrate keys and relationships; real systems can use an event store, document database, or object storage instead of a relational schema.

Querying attempt history for an invocation:

```sql
SELECT attempt_no, attempt_id, worker_instance_id,
       assignment_generation, status, duration_ms
FROM test_attempt_results
WHERE run_id = :run_id
  AND invocation_id = :invocation_id
ORDER BY attempt_no, attempt_id;
```

Queries must sort by stable keys. Do not rely on default database ordering.

## 15. Ensuring Provenance and Traceability

A test result must answer: where it ran, with which code, which data, which worker, which attempt, and where the evidence lives.

Metadata should include:

- Run ID, plan/suite revision, and source commit.
- Test case ID, invocation ID, and data case key.
- Attempt ID/number and assignment generation.
- Worker slot/instance ID, runtime version, and environment.
- Browser/OS/DBMS versions where relevant.
- Started/finished timestamps and monotonic duration.
- Result status, error category, and redacted failure message.
- Evidence URI, checksum, and retention metadata.
- Aggregator schema version and receive/processing timestamps.

Do not include tokens, passwords, cookies, or personal data in identifiers or reports. If test data involves sensitive information, use aliases and synthetic data; artifacts require clear access controls and retention periods.

### 15.1. Correlation IDs Across the Pipeline

Propagate `run_id`, `invocation_id`, and `attempt_id` through log contexts, request headers, message metadata, and database audit fields where appropriate. When tests call asynchronous services, use correlation IDs to link commands, worker events, and final outcomes.

Do not use one shared ID for all layers. For example, `run_id` correlates the entire session; `attempt_id` correlates one execution; `event_id` deduplicates one message. Each ID has its own scope.

### 15.2. Immutable Evidence

After a worker uploads an artifact, store its checksum and path tied to the attempt ID. If the same artifact is re-uploaded, an identical checksum confirms unchanged content. If the same URI arrives with a different checksum, do not silently replace the old evidence; version it or raise a conflict.

## 16. Integrity Checks Before Closing a Run

Before the aggregator marks a run complete, verify invariants:

- Every invocation in the manifest has a final status or is marked missing/cancelled per policy.
- Every attempt belongs to the right run and invocation.
- Attempt numbers do not collide within an invocation.
- Event IDs do not collide with different payloads.
- Assignment generations match assignment history.
- No stale result overwrote current state.
- Summary counts match unique invocations, not event/attempt counts.
- Artifact URIs are accessible and checksums are valid per policy.
- The run has a terminal status and closing timestamp.

If reports are missing, do not auto-fill `PASSED`. Mark `INCOMPLETE` or `MISSING_RESULT`, generate diagnostics, and keep the run incomplete if policy requires. This prevents false-green pipelines caused by missing workers.

## 17. Diagnosing Identification and Aggregation Bugs

| Symptom | Possible Cause | How to Check |
|---|---|---|
| A test appears twice in the report | Invocation ID depends on worker or events are not deduplicated. | Compare run/invocation/attempt/event IDs. |
| Retries are counted as new tests | Attempt ID or worker ID used as test identity. | Inspect logical invocation keys. |
| Old result overwrites newer result | Missing assignment generation check or using arrival timestamp. | Inspect lease history and fencing tokens. |
| Report changes between two aggregations | Sorted by arrival order or receive-time counter. | Sort by test/invocation/attempt key. |
| First attempt lost after retry | Summary overwrites attempt history. | Separate attempt table from invocation summary. |
| Run reports pass despite missing worker report | Expected manifest not reconciled. | Compare expected invocations against received final results. |
| Artifacts overwritten | Paths use a fixed shared filename across workers. | Namespace by run/worker/attempt. |
| Duplicate events inflate counters | Consumer is not idempotent. | Unique event ID and transactional inbox. |
| Stale worker keeps writing after reassignment | Lease lacks fencing token enforcement at storage boundary. | Check generation on writes. |
| Parameterized cases collapsed | Using only test case ID. | Add stable case key/invocation ID. |

When investigating, retain raw events and payload hashes so you can reconstruct how the aggregator computed the summary. Do not store only the final aggregated report because details about duplicates, late events, or conflicts may be lost.

## 18. Work Distribution and Aggregation Review Checklist

### Identifiers

- [ ] Orchestrator generates one `run_id` and passes it to all workers.
- [ ] `test_case_id` is stable and separated from display name.
- [ ] Parameterized invocations have distinct `case_key`/`invocation_id`.
- [ ] `work_item_id` remains unchanged on reassignment.
- [ ] Worker slots and worker process instances are distinguished.
- [ ] Assignments/leases carry a generation or fencing token.
- [ ] Attempt ID is distinct from event ID and stays constant when resending the same message.

### Results and Aggregation

- [ ] All workers emit the same versioned result schema.
- [ ] Event ID has a unique constraint and payload hash.
- [ ] Attempt results have an idempotent key.
- [ ] Invocation summaries are computed from attempt history and retry policy.
- [ ] Duplicate events do not increment counters or create new records.
- [ ] Late/stale results do not overwrite authoritative state.
- [ ] Reports are sorted by stable keys.
- [ ] Expected manifest is reconciled before closing the run.

### Traceability and Operations

- [ ] Logs, artifacts, and messages carry run/invocation/attempt correlation IDs.
- [ ] Artifact paths are namespaced and checksummed.
- [ ] Raw events, conflicts, and late results have appropriate retention.
- [ ] Dashboards distinguish logical tests, attempts, retries, and flaky tests.
- [ ] No secrets or personal data are stored in IDs or reports.
- [ ] Aggregator is tested against duplicates, out-of-order delivery, stale workers, and partial runs.

## 19. Maintaining Identifier Stability in CI/CD

Define the result schema and identity contract in a shared reporter library. The orchestrator is responsible for creating the run, invocation manifest, work items, and assignment generations. Workers only supply worker instance, attempt, and results for their assigned work. The aggregator validates keys, deduplicates events, stores attempt history, and computes summaries per a versioned policy.

When changing test ID conventions, partitioning algorithms, or result schemas, treat it as a change affecting history and dashboards. Version it, support legacy data during transition periods, and verify readability of past run reports. Do not change hashing or canonicalization algorithms without recording the partition/schema version.

In CI, monitor expected/received invocations, duplicate events, late results, stale generations, retries, flaky rates, missing reports, and aggregation time. These metrics reveal whether issues stem from test logic, workers, transport, or the aggregator.

When every layer uses identifiers with the proper scope, multi-worker results can be aggregated regardless of arrival order, retries do not inflate test counts, stale workers cannot overwrite newer results, and every failure traces back to a concrete attempt and evidence. This is the foundation for reproducible work distribution and trustworthy test reporting.
