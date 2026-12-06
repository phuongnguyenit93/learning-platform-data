# Per-Key, Per-Stage, and Job-Wide State

## 1. Why Must We Distinguish Three State Scopes?

In the **DATA_PROCESSING** module, a pipeline can read data from collections, files, queries, or event sources, then normalize, filter, transform, group, join, and aggregate using Java Collections, the Stream API, or a distributed batch/streaming platform. To operate reliably, a pipeline must know not only **what results have been computed**, but also **how far processing has progressed**, **which inputs have been accepted**, **what can be rerun**, and **when results may be published**.

The word *state* spans at least three critical scopes:

1. **Per-key state:** accumulated data for a business key, such as customer A's total revenue in a 5-minute window or the latest version of an order.
2. **Per-stage state:** progress, outputs, and errors of steps like `VALIDATE`, `DEDUP`, `AGGREGATE`, or `SINK`, potentially tracked down to each partition and attempt.
3. **Job/run-wide state:** the overall status of a run, such as `RUNNING`, `READY_TO_COMMIT`, `COMPLETED`, `FAILED`, or `CANCELLED`.

These three scopes are **related but not interchangeable**. One customer having a correct total does not prove the job is complete; a stage finishing in RAM does not prove results were written to the sink; a job reporting `FAILED` does not mean every stage's intermediate output is useless.

### 1.1. Running Scenario

Suppose job `daily-payments-2026-11-29` processes 4 record arrivals:

| Source Position | eventId | customerId | amount (USD) | Meaning |
| --- | --- | --- | ---: | --- |
| 1 | `e-1` | A | 10.00 | Valid event |
| 2 | `e-2` | A | 5.00 | Valid event |
| 3 | `e-2` | A | 5.00 | Replayed duplicate |
| 4 | `e-3` | B | 7.50 | Valid event |

After deduplication, three unique events remain. Grouping by `(customerId,currency)` gives:

| Scope | Sample State |
| --- | --- |
| Per-key `(A,USD)` | `count=2`, `sum=15.00` |
| Per-key `(B,USD)` | `count=1`, `sum=7.50` |
| Stage `VALIDATE` | `input=4`, `output=4`, `SUCCEEDED` |
| Stage `DEDUP` | `input=4`, `output=3`, `duplicate=1`, `SUCCEEDED` |
| Stage `AGGREGATE` | `input=3`, `outputGroups=2`, `SUCCEEDED` |
| Job | `READY_TO_COMMIT` while only computed in RAM; `COMPLETED` only after durable output commit per contract |

Valid total revenue is **22.50 USD**, not 27.50 USD. More importantly, **a sum of 22.50 is still not enough to declare the job finished** until outputs and processing progress have been safely persisted.

### 1.2. Learning Objectives

After this lesson, learners can:

- Design all three state scopes, specifying identifying keys, lifecycles, storage locations, and completion criteria.
- Distinguish **business state**, **execution state**, and **commit evidence**.
- Use Java `Map`, `Set`, `record`, and the Stream API to implement simple state, detect duplicates, and reconcile results.
- Understand the boundary between in-memory state and durable state, snapshots, checkpoints, and event logs.
- Handle retries, partitions, race conditions, idempotency, cross-stage failures, and logic version changes.
- Manage keyed state, windows, TTL, watermarks, late events, and backpressure in streaming.
- Test count invariants, aggregation correctness, and the job completion lifecycle.

## 2. Three-Tier State Model

| Aspect | Per-Key | Per-Stage | Job-Wide |
| --- | --- | --- | --- |
| Target | A `customerId`, `orderId`, or `(key,window)` | A stage/operator/partition/attempt | A `jobId + runId` |
| Core data | `sum`, `count`, revision, dedup flags, timers | In/out/error counts, offsets, phase, attempt, watermark | Stage outcomes, source/snapshot, manifest, final status |
| Lifecycle | Created, updated, expired, or evicted per contract | Pending → Running → Succeeded/Failed/Skipped | Created → Running → Committing → Completed/Failed/Cancelled |
| Size scaling | Scales with active keys and open windows | Scales with stages, tasks, and partitions | Scales with job/run history retention |
| Recoverability | Keyed state/checkpoint/changelog or DB | Stage checkpoints, progress metadata, logs | Orchestrator/metadata store and commit status |
| Typical mistake | Wrong key, duplicate counting, too-short TTL | Miscounting retries, marking `SUCCEEDED` too early | Marking `COMPLETED` while a sink still failed |

### 2.1. State Differs from Event Data and Metrics

Distinguish clearly between:

- **Event/data record:** input information such as `PaymentCreated(eventId, amount, eventTime)`.
- **State:** values retained across operations, such as `sumByCustomer[A] = 15.00`.
- **Decision/audit:** why an event was accepted or rejected, or why a job transitioned states.
- **Metric:** operational telemetry such as `records_processed_total` and `checkpoint_latency_ms`.

Not every metric is recoverable state. A dashboard counter may overcount across retries; an aggregate used to decide monetary payouts written to a sink requires stronger consistency guarantees.

In small batch jobs, state may live in a `HashMap`. In distributed systems, keyed state may live in a state store and be rebuilt via checkpoints/changelogs. Job state is typically stored in an orchestrator's metadata store; it **cannot be replaced** by a map of monetary totals.

### 2.2. Choosing Adequately Scoped Identifiers

Examples:

~~~text
Keyed state:
  (tenantId, customerId, currency, windowStart, policyVersion)

Stage execution state:
  (jobId, runId, stageId, partitionId, attemptId)

Job execution state:
  (jobId, runId)
~~~

Do not use `customerId` alone if the same ID can appear across multiple tenants, currencies, or windows. Do not use `stageId` alone to record progress when a stage executes multiple attempts or spans multiple partitions.

**`jobId`** identifies the logical job; **`runId`** distinguishes individual executions. One job may be rerun with the same input, backfilled for another date, or executed under a new rule version. Without separating these two identifiers, retries and backfills can overwrite historical metadata.

## 3. Per-Key State: Accumulators, Versions, and Windows

### 3.1. Classifying Keyed State

| Keyed State Type | Example | What Must Be Controlled |
| --- | --- | --- |
| **Aggregate state** | Customer's `(count, sum)` | Dedup, currency, merge semantics, overflow |
| **Latest-state** | Highest revision of an order | Late events, tombstones, same-revision conflicts |
| **Dedup state** | `eventId → fingerprint` | Uniqueness scope, TTL, replay |
| **Join state** | Side-A record awaiting side-B record | Wait deadline, join cardinality, unmatched records |
| **Window state** | Customer A's sum in `[10:00,10:05)` | Event time, watermarks, allowed lateness |
| **Timer/session state** | Active unclosed session | Timers, idle timeout, window merging |
| **Review state** | Decision for a record awaiting inspection | Version, approval, security, and concurrency |

A single key may carry several state components, yet stuffing everything into one giant object is not necessarily wise. Separating by function and lifecycle reduces memory overhead and avoids reading or writing unrelated fields.

### 3.2. Per-Key State Transition Function

A typical update:

\[
S_{k,t+1} = F(S_{k,t}, e_t, policyVersion).
\]

Where:

- `S` is the current state for key `k`.
- `e_t` is the processed input event.
- `F` is the published state transition function.
- `policyVersion` specifies the processing ruleset.

For sum/count:

\[
count' = count + 1,\qquad sum' = sum + amount.
\]

This formula holds only if **each event is counted exactly once**. If `e-2` is replayed, invoking the addition again corrupts state even though `BigDecimal` arithmetic itself is exact.

Before updating:

1. Validate schema, types, and units.
2. Normalize keys according to rules agreed by both sides.
3. Check idempotency/dedup and same-ID conflicts.
4. Apply the state transition function.
5. Persist state and outputs per the chosen durability guarantees.

### 3.3. Purity and Determinism

Ideally, `F` has no uncontrolled side effects and does not depend on `Locale.getDefault()`, the current wall clock, or non-deterministic reference data. If exchange rates, blocklists, or price tables are needed, supply a deterministic snapshot/version.

When replaying the same history under the same policy, state must reconstruct identically. For `BigDecimal` sums without intermediate rounding, finite addition order does not alter the mathematical value. With `double`, however, addition order can change rounding error; similarly, applying `MathContext` or `setScale` at different steps can make partial aggregates diverge.

### 3.4. Keyed State Does Not Free Itself

A stream can have millions of `customerId`s, and a single customer can hold state across multiple windows. Measure:

- `active_keys` and `active_key_windows`.
- State bytes and new keys per minute.
- `state_ttl_evictions` and `state_restore_duration`.
- Rate of events arriving past TTL or past watermark.

**TTL protects resources, yet it can alter semantics.** If dedup state is kept for only 24 hours, an event replayed after 30 hours may be treated as new unless another durable unique constraint exists. If window state is evicted before a late event arrives, reports risk missing data.

## 4. Per-Stage State: Progress and Failures of Each Step

A pipeline often consists of stages such as:

~~~text
READ → PARSE → NORMALIZE → VALIDATE → DEDUP → TRANSFORM
     → GROUP/AGGREGATE → SINK → VERIFY
~~~

Per-stage state should not be merely a `boolean done`. For every stage, track:

- **Input:** how many records or source positions were received.
- **Output:** how many records, groups, or bytes were produced.
- **Side branches:** rejected, quarantined, duplicated, or pending review.
- **Execution:** phase, attempt, owner, start/end timestamps, last error.
- **Durability:** output manifest, checkpoint, or transaction ID.
- **Dependencies:** whether the upstream stage has a stable output and whether the downstream stage has consumed it.

### 4.1. Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Start attempt
    RUNNING --> SUCCEEDED: Finished and durability met
    RUNNING --> FAILED: Error occurred
    RUNNING --> CANCELLED: Cancelled
    PENDING --> SKIPPED: Conditionally bypassed
    FAILED --> RUNNING: Retry with new attempt
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    SKIPPED --> [*]
~~~

In this model, `SUCCEEDED` means the **stage's completion criteria have been satisfied**. If a stage is responsible for writing to a sink, it must not report success merely after serializing payloads in RAM. If a stage is a pure transformation inside an uncommitted job, it can report `COMPUTED` or `READY` separately instead of claiming outputs are published.

**Retrying does not rewind history.** A stage may fail on attempt 1 and succeed on attempt 2. Keep the history of both attempts alongside the current effective status. Overwriting `FAILED` with `SUCCEEDED` without recording `attemptId` destroys investigation trails and blurs retries with fresh runs.

### 4.2. Stages with Multiple Partitions/Tasks

If the `AGGREGATE` stage has 8 partitions, the stage as a whole should be marked successful only when **all required partitions** have met completion criteria and their outputs are acknowledged.

Example status:

~~~text
stage = AGGREGATE
runId = run-42
partition 0: SUCCEEDED, checkpoint=cp-100
partition 1: SUCCEEDED, checkpoint=cp-100
partition 2: FAILED, attempt=3
partition 3..7: SUCCEEDED, checkpoint=cp-100
stage effectiveStatus: FAILED / RETRYING, not SUCCEEDED
~~~

Do not declare a stage successful just because "7/8 partitions are done." Some systems preserve partial outputs to avoid recomputing everything; however, **manifests and commit protocols** are required so an old attempt's output is never duplicated alongside a new attempt's output.

### 4.3. Record Counts Across Stages Are Not Always Equal

Transformations can change row counts:

| Stage | Input | Output | Reason |
| --- | ---: | ---: | --- |
| VALIDATE | 4 | 4 | No invalid records in example |
| DEDUP | 4 | 3 | Dropped 1 redelivery |
| AGGREGATE | 3 | 2 | Three events into two groups |
| SINK | 2 groups | 2 groups | Wrote two summaries |

Therefore, **do not enforce `input_count == output_count` across every stage**. Invariants must reflect semantics:

\[
N_{\mathrm{dedupInput}}
= N_{\mathrm{uniqueOutput}} + N_{\mathrm{duplicates}}
\]

when both branches are mutually exclusive and every record is classified; for a grouping where each event belongs to exactly one group:

\[
N_{\mathrm{uniqueOutput}} = \sum_k count(k).
\]

With one-to-many joins or records spanning multiple hopping windows, record/assignment counts differ; adjust the reconciliation equations accordingly.

## 5. Job-Wide State: From Start to Commit

Job state describes the overall progress of a **run** with specific inputs, policies, and outputs.

### 5.1. Recommended Phases

| Job Phase | Meaning | When to Transition |
| --- | --- | --- |
| `CREATED` | Job/run identified, processing not yet started | Run request received |
| `VALIDATING_INPUT` | Verifying parameters, snapshot, permissions, and schema | Inputs verified |
| `RUNNING` | At least one stage is executing | Execution starts |
| `READY_TO_COMMIT` | Results computed/pre-checked, not yet durably published | Compute stages meet conditions |
| `COMMITTING` | Writing or publishing outputs via commit protocol | Commit starts |
| `COMPLETED` | All required outputs, checkpoints, and reconciliations satisfy contract | Commit and verification succeed |
| `FAILED` | Cannot complete under current attempt | Unrecoverable error or retry policy exhausted |
| `CANCELLED` | Stopped via controlled cancellation | Cancel signal processed |
| `PARTIAL` | Some outputs succeeded, overall goal not fully met | Only if contract permits partial publication |

`PARTIAL` must never be labeled `COMPLETED`. For unbounded streams, jobs normally stay `RUNNING` indefinitely and are tracked via **checkpoints, watermarks, and lag**. "Completing a checkpoint" does not mean "the event stream has ended."

### 5.2. Completion Criteria Must Be Explicit

To mark a batch reporting job `COMPLETED`:

1. Inputs are fixed via `snapshotId`, manifest, or offset boundaries.
2. All required stages were processed per policy.
3. No `PENDING` records or partitions were left behind.
4. Outputs to be published are persisted **durably**, not only in RAM.
5. Necessary error/quarantine/audit branches are written or explicitly accounted for.
6. Record counts, aggregates, and policy versions are reconciled.
7. Commit metadata or checkpoints are safely stored, aligned with sink guarantees.
8. Reports are published under the appropriate version, if publishing is part of the job.

**A stage returning `SUCCEEDED` does not replace job-wide completion criteria.** For instance, `AGGREGATE` finishes, yet `SINK` times out: the job must remain `COMMITTING`, transition to `FAILED`, or retry—never be declared completed.

### 5.3. Job ID, Run ID, and Attempt ID

Example:

~~~text
jobId = daily-payments
runId = 2026-11-29-v1
stageId = AGGREGATE
partitionId = 3
attemptId = 2
~~~

This key distinguishes a partition retry from a separate backfill run. If the same job is rerun to fix last month's data, use distinct run/snapshot/version identifiers. Do not rely solely on the current date as an identifier if multiple runs can occur in a single day.

## 6. Relationships Among the Three State Scopes

~~~mermaid
flowchart TD
    J["Job run: RUNNING / COMMITTING"] --> V["Stage VALIDATE + metrics"]
    J --> D["Stage DEDUP + source checkpoint"]
    J --> A["Stage AGGREGATE + partition attempts"]
    J --> S["Stage SINK + output manifest"]
    A --> K1["Key A/USD: count=2, sum=15.00"]
    A --> K2["Key B/USD: count=1, sum=7.50"]
    S --> C["Durable commit + reconciliation"]
    C --> F["Job COMPLETED"]
~~~

Relationships should be designed around **contracts and durability boundaries**:

- `keyState` feeds summary computation; it can be rebuilt from logs if sufficient events are retained.
- `stageState` tells where an operator/task stands, where its outputs were written, and what errors occurred.
- `jobState` coordinates cross-stage dependencies and decides whether overall results may be published.

All three do not have to live in the same database. What matters is knowing the **consistency point**: job metadata can declare `COMPLETED` only when specific outputs and versions are known to be committed.

### 6.1. Write Ownership Map

| State | Component That Should Hold Write Authority | To Prevent |
| --- | --- | --- |
| Keyed aggregate | Key/partition owner or concurrency-controlled transaction | Two workers adding the same event twice |
| Stage progress | Task/coordinator with `attemptId` and version | Stale attempt overwriting newer progress |
| Job status | Orchestrator/coordinator managing the run | A single worker marking the entire job successful |
| Audit/quarantine | Error branch with appropriate permissions | Losing evidence due to auxiliary sink failures |
| Output manifest | Commit/publish component | Publishing incomplete outputs or mixing two runs |

In batch, there may be a single coordinator; in distributed systems, **fencing tokens, optimistic locking, or version checks** are needed so a deposed worker cannot overwrite current state.

## 7. Java 17 Example: In-Memory Three-Scope Model

This example illustrates a small batch processed in RAM. It **is not wired to a durable sink**, so upon finishing computation it returns `READY_TO_COMMIT` rather than `COMPLETED`.

Sample contract:

- Records are already parsed, schema-valid, with `amount` as exact USD decimals at uniform scale.
- `eventId` is unique per event. Same ID with a different payload is a conflict.
- Aggregate under `(customerId,currency)`; never sum across currencies.
- `eventTime` is an `Instant`; `latestEventTime` is auxiliary per-key state.
- Items in the `List` have an order, but business time is never inferred from list position.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class ThreeScopeStateExample {

    enum Stage { VALIDATE, DEDUP, AGGREGATE }
    enum StageStatus { SUCCEEDED }
    enum JobStatus { READY_TO_COMMIT }

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount,
        Instant eventTime
    ) {}

    record GroupKey(String customerId, String currency) {}

    record KeyState(
        long count, BigDecimal total, Instant latestEventTime
    ) {
        static KeyState first(Payment p) {
            return new KeyState(1L, p.amount(), p.eventTime());
        }

        KeyState add(Payment p) {
            Instant latest = p.eventTime().isAfter(latestEventTime)
                ? p.eventTime() : latestEventTime;
            return new KeyState(
                Math.addExact(count, 1L),
                total.add(p.amount()),
                latest
            );
        }
    }

    record StageState(
        long inputRecords,
        long outputRecords,
        long discardedRecords,
        StageStatus status
    ) {}

    record JobSnapshot(
        String runId,
        JobStatus status,
        Map<GroupKey, KeyState> byKey,
        Map<Stage, StageState> byStage
    ) {}

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        Objects.requireNonNull(p.eventId(), "eventId");
        Objects.requireNonNull(p.customerId(), "customerId");
        Objects.requireNonNull(p.currency(), "currency");
        Objects.requireNonNull(p.amount(), "amount");
        Objects.requireNonNull(p.eventTime(), "eventTime");

        if (p.eventId().isBlank() || p.customerId().isBlank()) {
            throw new IllegalArgumentException("Blank identity field");
        }
        if (!"USD".equals(p.currency())
                || p.amount().signum() < 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException("Invalid USD amount");
        }
    }

    static JobSnapshot computeInMemory(
            String runId, List<Payment> inputs) {
        Map<String, Payment> firstByEvent = new HashMap<>();
        Map<GroupKey, KeyState> keyed = new HashMap<>();
        long discardedDuplicates = 0L;

        for (Payment p : inputs) {
            validate(p);
            Payment previous = firstByEvent.putIfAbsent(
                p.eventId(), p);

            if (previous != null) {
                if (!previous.equals(p)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + p.eventId()
                    );
                }
                discardedDuplicates =
                    Math.addExact(discardedDuplicates, 1L);
                continue;
            }

            GroupKey key = new GroupKey(
                p.customerId(), p.currency());
            keyed.compute(
                key, (k, state) -> state == null
                    ? KeyState.first(p)
                    : state.add(p)
            );
        }

        long rawCount = inputs.size();
        long uniqueCount = firstByEvent.size();
        EnumMap<Stage, StageState> stages =
            new EnumMap<>(Stage.class);

        stages.put(Stage.VALIDATE,
            new StageState(rawCount, rawCount, 0L,
                StageStatus.SUCCEEDED));
        stages.put(Stage.DEDUP,
            new StageState(rawCount, uniqueCount,
                discardedDuplicates, StageStatus.SUCCEEDED));
        stages.put(Stage.AGGREGATE,
            new StageState(uniqueCount, keyed.size(), 0L,
                StageStatus.SUCCEEDED));

        return new JobSnapshot(
            runId,
            JobStatus.READY_TO_COMMIT,
            Map.copyOf(keyed),
            Map.copyOf(stages)
        );
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-11-29T10:00:00Z");

        List<Payment> rows = List.of(
            new Payment("e-1", "A", "USD",
                new BigDecimal("10.00"), t),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00"), t.plusSeconds(1)),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00"), t.plusSeconds(1)),
            new Payment("e-3", "B", "USD",
                new BigDecimal("7.50"), t.plusSeconds(2))
        );

        JobSnapshot snapshot =
            computeInMemory("run-2026-11-29", rows);

        System.out.println(snapshot.status());
        // READY_TO_COMMIT (no durable sink yet)

        System.out.println(snapshot.byKey().get(
            new GroupKey("A", "USD")).total()); // 15.00
        System.out.println(snapshot.byKey().get(
            new GroupKey("B", "USD")).total()); // 7.50

        System.out.println(snapshot.byStage().get(
            Stage.DEDUP).discardedRecords()); // 1

        long groupedCount = snapshot.byKey().values()
            .stream().mapToLong(KeyState::count).sum();

        BigDecimal grandTotal = snapshot.byKey().values()
            .stream().map(KeyState::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println(groupedCount); // 3
        System.out.println(grandTotal);   // 22.50
    }
}
~~~

### 7.1. What the Sample Demonstrates

- **Per-key state:** `Map<GroupKey, KeyState>` holds count, total, and latestEventTime per group.
- **Per-stage state:** `Map<Stage, StageState>` records input/output/discarded counts and logical calculation status.
- **Job state:** `JobSnapshot` holds `runId`, sub-states, and `READY_TO_COMMIT`.
- **Dedup before aggregate:** `firstByEvent` blocks the replayed `e-2`; differing payloads with the same ID fail fast.
- **Arithmetic:** `BigDecimal` adds decimal amounts; `Math.addExact` updates counters.
- **Immutability:** `record` and `Map.copyOf` create a snapshot safe from accidental mutation, though the underlying inputs remain in RAM.
- **Stream API:** aggregates `KeyState` entries to reconcile counts and totals.

The code only exercises valid inputs and exact duplicates. If `validate` or the conflict check throws, the method **does not return a successful JobSnapshot**. Production systems must emit error records, set stage status to `FAILED`, or route to quarantine depending on the contract.

### 7.2. Why Stage `SUCCEEDED` Is Still Not Job `COMPLETED`

In the example, `AGGREGATE` finished computing summaries **in RAM**. However, the program has not yet:

- Persisted summaries to a database or object store.
- Persisted duplicate and conflict audit records if required.
- Produced an output manifest.
- Committed source read progress.
- Verified that record counts and monetary totals were durably persisted.

Hence the highest valid job status is `READY_TO_COMMIT`. In a real pipeline, `SINK` or `PUBLISH` maintains its own state; the coordinator transitions the job to `COMPLETED` **only once all completion criteria are satisfied**.

### 7.3. Scaling Out for Large Datasets

The example uses `List` and `HashMap`, keeping all inputs and dedup keys in memory. With millions of keys or unbounded streams:

- Read via batches/cursors rather than holding an entire `List`.
- Use a state store or database to persist keyed state.
- Apply TTL/windows for time-bounded state without silently sacrificing correctness.
- Define unique constraints or dedup state aligned with the replay scope.
- Persist stage/job metadata in a recoverable store.
- Benchmark performance and memory bounds relative to key/window counts.

## 8. Consistency When One Record Affects Multiple State Scopes

A single valid event typically has at least three effects:

1. Updating `KeyState(customerId,currency)`.
2. Incrementing `StageState(AGGREGATE)` counters and recording partition progress.
3. Contributing toward the job's completion condition.

If the system persists only part of these updates, the states **diverge**. For example, customer A's total increased by 5.00 USD while `e-2`'s offset was not committed. After a restart, the broker replays `e-2`; without dedup/idempotency, the total increases by another 5.00.

### 8.1. Three Boundaries to Distinguish

| Boundary | Question | Approach |
| --- | --- | --- |
| **Atomicity inside state store** | Are keyed state updates and local progress atomic? | Transactions or framework snapshots/checkpoints per commit scope |
| **Atomicity between state and sink** | Did state increment while output was not written? | End-to-end transactions if supported, outbox, idempotent upserts, commit protocols |
| **Atomicity across multiple sinks** | Did aggregate succeed while audit/quarantine failed? | Staging/manifests, outbox, idempotent retries, or controlled compensation |

"Exactly-once" should never be assumed solely from a broker feature name. Define the **end-to-end scope** spanning sources, state, sinks, and external side effects. Effectively-once semantics can be achieved via at-least-once delivery paired with idempotent sinks and controlled conditional updates.

### 8.2. Crash Timeline

~~~text
t0  Consumer reads event e-2 at offset 100
t1  Dedup confirms not yet processed
t2  KeyState[A] adds 5.00
t3  Sink writes summary successfully
t4  Worker crashes before committing offset 100
t5  Consumer replays event e-2
~~~

If state at t2 was not checkpointed yet sink at t3 wrote, replay can cause duplicate writes or unintended overwrites. A safe protocol must define how state, checkpoints, and sinks tie together and how t5 re-executes.

If the sink writes an **aggregate snapshot keyed by `(runId,groupKey)`** via idempotent upsert, replaying the same state writes the same value. If instead the sink executes `balance = balance + 5.00` on every retry without an idempotency key or transaction, the sum doubles.

### 8.3. Never Substitute Operational Counters for Business Truth

A metric like `attempts_processed_total` increases on every retry. By contrast:

- `unique_events_applied` must reflect logical events that actually mutated keyed state.
- `records_read` may count source arrivals or read attempts; document the definition.
- `stage_output_committed` increments only from, or is derived from, committed outputs.
- `job_status` must rely on durable state, not metrics that reset on restart.

## 9. Retries, Idempotency, and State Versioning

### 9.1. An Attempt Is Not a New Run

A stage may retry multiple times within the same `runId`. Information to retain:

~~~text
jobId: daily-payments
runId: 2026-11-29-v1
stageId: AGGREGATE
partitionId: 2
attemptId: 3
checkpointRef: cp-2026-11-29-42
policyVersion: v1
status: RUNNING
~~~

When attempt 2 fails, attempt 3 must not overwrite newer progress with stale progress. Enforce version/lease/fencing tokens; if an old worker is still alive, prevent it from committing after the coordinator reassigns the task to a new worker.

### 9.2. Optimistic Concurrency for Business State

A state row in a database can carry a monotonically increasing `version`. SQL concept:

~~~sql
UPDATE customer_state
SET total_amount = :new_total,
    version = version + 1
WHERE customer_id = :customer_id
  AND currency = :currency
  AND version = :expected_version;
~~~

If 0 rows are updated because the version changed, the worker must re-read state and recompute per policy rather than blindly overwriting the newer row. This snippet is illustrative only; you still need transactions, row-count checks, initial-insert handling, duplicate-ID protection, and uniqueness constraints.

**Never equate a DB row's `version` with business `revision`.** Row versions increment on metadata updates; business revisions must follow the source contract.

### 9.3. Versioning State When Logic Changes

Changing a rule from `groupKey=(customerId,currency)` to `(customerId,currency,businessDate)` changes the **key domain**. Old state cannot be reinterpreted as new state merely by renaming fields. You must:

1. Identify `stateSchemaVersion` and `aggregationPolicyVersion`.
2. Define how to backfill or migrate keyed state.
3. Plan for partition/repartition and TTL changes.
4. Handle legacy checkpoints and rollback paths.
5. Reconcile key counts, record counts, and totals before and after across an equivalent scope.

Similarly, changing timezones or Unicode normalization rules moves records into different groups/windows. Logic changes must be treated as **state contract changes**, not single-line code tweaks.

## 10. Batch: Snapshots, Stage Checkpoints, and Job Completion

Batch has a bounded scope. A job typically knows its start and end:

~~~text
inputSnapshot = s3://.../manifest-42 or databaseSnapshotId
sourceRange = fileId + row ranges, or query with snapshot
runId = job-2026-11-29
outputVersion = v42
~~~

Reference workflow:

~~~mermaid
flowchart TD
    A["CREATED: identify run"] --> B["VALIDATE INPUT: pin snapshot"]
    B --> C["RUNNING: stages + per-key summaries"]
    C --> D["READY_TO_COMMIT: reconcile"]
    D --> E["COMMITTING: durable sink/manifest"]
    E -->|Verification passed| F["COMPLETED"]
    B -->|Error| G["FAILED / awaiting action"]
    C -->|Error| G
    D -->|Reconciliation mismatch| G
    E -->|Commit error| H["RETRY / recovery"]
    H --> E
~~~

### 10.1. Stage Checkpoints in Batch

If input is split into 20 partitions, progress can be recorded per partition so only failed partitions retry. However, checkpoints must capture enough to recognize previously written outputs. For example:

- `inputSnapshotId`.
- `stageId`, `partitionId`, `attemptId`.
- `lastDurableSourcePosition`.
- `partialOutputManifest` or transaction ID.
- `stagePolicyVersion` and result checksums if needed.

Recording only "read up to row 10000" without knowing whether earlier rows' outputs committed can drop or double-count records on rerun.

### 10.2. Multi-File Outputs and Atomic Publishing

If stage `AGGREGATE` produces hundreds of partition files, do not expose individual files as a complete report while other files are still missing. Write into a **`runId`-scoped staging directory** and publish a manifest/snapshot marker only after every required file exists and passes validation.

Rename/manifest/object-store atomicity varies across storage systems, so verify the **actual guarantees of your storage layer**. Never assume directory renames across systems are atomic transactions.

### 10.3. Error Records and Whether a Job Can Complete

A job with 10 invalid records out of 1 million can still reach `COMPLETED` **if the contract permits completion with quarantine**, all invalid records were safely persisted, and the error rate stays within threshold.

If the contract demands zero data errors, those same 10 records must fail the job or pause for remediation. **Job status** must reflect published completion criteria, not simply the presence or absence of any error log.

## 11. Streaming: Keyed State, Watermarks, and Unbounded Progress

Streaming normally processes unbounded sources. A `RUNNING` job is healthy as long as lag, checkpoints, and watermarks stay within acceptable bounds. Do not treat `COMPLETED` as the default status of an active stream.

### 11.1. Per-Key State and Event-Time Windows

Example payment totals by `(customerId,currency,windowStart)` in 5-minute windows:

~~~text
window = [10:00, 10:05)
keyState[A, USD, 10:00] = {count:2, sum:15.00}
keyState[B, USD, 10:00] = {count:1, sum:7.50}
~~~

If e-2 occurred at 10:04:59 but reaches the worker at 10:07, it still belongs to the 10:00 window by **event time**. Whether it updates the result depends on the watermark and allowed lateness. A job may have emitted a provisional result and need to emit a correction/retraction when a valid late event arrives.

Once a window closes, state can be freed per policy. However, if **replaying** from before state eviction, you need a way to identify already-processed events; window-state TTL does not replace dedup/unique constraints.

### 11.2. Stage Progress in Streaming

A stage can track:

- Read offsets and committed offsets per partition.
- Watermark / event-time progress.
- Queued records and in-flight requests.
- Last successful checkpoint ID and checkpoint duration.
- State bytes and restore duration after restart.
- Lag, throughput, deserialization errors, timeouts, and side-outputs/quarantine.

For sources without a global order, **do not take the maximum offset across partitions** as meaningful overall progress. Evaluate progress per partition alongside the platform's watermark mechanism.

### 11.3. Job-Wide Health Differs from Job Completion

A streaming job might report:

~~~text
jobStatus = RUNNING
health = DEGRADED
reason = "partition 3 lag > threshold"
lastCheckpoint = cp-101
watermarkLag = 2 minutes
~~~

`RUNNING` describes lifecycle; `DEGRADED` describes operational health. Collapsing both into a single `status` field loses signals needed for alerting and automated recovery.

If a system is instructed to process a bounded snapshot from a broker up to target offsets, the job can reach `COMPLETED` once **the entire declared boundary has been processed and committed**, without assuming the topic stopped receiving new events.

### 11.4. Backpressure and Load Distribution

A hot key can cause one partition to lag perpetually even when the stage overall has many workers. Adding workers will not fix it if all events for that key must still run on a single owner.

Monitor:

- `active_keys`, `state_bytes`, `per_partition_lag`.
- `checkpoint_duration`, `restore_duration`.
- `processing_latency_p95`, queue depth, memory, and GC.
- Event distribution by key and hot-key share.

Under backpressure, never mark an offset processed merely because a record entered a buffer before reaching durable output per contract.

## 12. Distributed State and Common Pitfalls

### 12.1. Two Workers Modifying One Key

If two workers read `sum=10`, each adds 5, and both write `sum=15`, the true result should be `20`, yet the final state is `15`. This is a **lost update**.

Solutions depend on the platform:

- Route all events for a key to the same partition/key owner.
- Use atomic updates/transactions.
- Use compare-and-swap or optimistic locking with versions.
- Design associative partial merges paired with explicit idempotency.

Do not treat `ConcurrentHashMap` as an end-to-end solution across multiple JVMs or nodes. Its concurrency guarantees apply **within a single process** per its API.

### 12.2. Keeping State Only in RAM

A `HashMap` is lost if the process crashes. If the source can replay and processing is deterministic, state can be rebuilt. However, if the sink already wrote partially or source retention expired, replay is insufficient; you need checkpoints/snapshots/changelogs and an appropriate sink protocol.

### 12.3. Marking a Stage Succeeded Before Writing Outputs

The stage finishes computing while outputs are not yet durable; the coordinator advances to the next stage, which then reads missing or uncommitted data. Define `SUCCEEDED` clearly per stage and persist output references.

### 12.4. Evaluating Quality Only by Job Status

A `RUNNING` job may be hours behind in lag, nearing state-store exhaustion, or retrying endlessly. Separate health metrics and alerts are required. A `COMPLETED` job may still need data-quality verification if reconciliation criteria were underspecified; monitor data quality as well.

### 12.5. Mixing Per-Key State and Per-Stage State

Using a single `Map<String,Object>` holding `customerId`, `stageStatus`, and `runId` invites namespace collisions, unmanageable schema evolution, and mismatched lifecycles. Use structured types and separated stores/namespaces.

### 12.6. Missing Versioning When Rules Change

Changing `customerId` normalization, dedup policies, timezones, or state schemas and then restoring an incompatible old checkpoint can misgroup keys or corrupt state. Assess migrations and rollback paths before deploying.

### 12.7. Ignoring Deletes and Corrections

For latest-state by `orderId`, a DELETE event at the newest revision may be the active state. Filtering out DELETE before selecting latest can "resurrect" stale state. For aggregates, refunds/corrections typically require idempotent subtraction or retraction rather than blindly adding positive amounts.

## 13. Designing Observability and Reconciliation Across Three Scopes

### 13.1. Per-Key Invariants

If every valid post-dedup event belongs to exactly one group:

\[
\sum_{k} count(k)=N_{\mathrm{uniqueAcceptedEvents}}.
\]

With uniform currency and no special adjustments:

\[
\sum_{k} sumAmount(k)
= \sum_{e\in UniqueAcceptedEvents} amount(e).
\]

In the example: `2+1=3` and `15.00+7.50=22.50`. With hopping windows, one record can belong to multiple windows, so summed group/window counts exceed the source event count; reconcile against **window assignment counts**.

### 13.2. Per-Stage Invariants

If `DEDUP` classifies every input as either unique or an exact duplicate (with no conflicts/invalids):

\[
N_{\mathrm{dedupInput}} =
N_{\mathrm{uniqueOutput}} + N_{\mathrm{duplicates}}.
\]

If `VALIDATE` has three branches `VALID`, `REJECTED`, `REVIEW`, their sum equals input **only when** branches are mutually exclusive and each record is counted once per source position. Retries must not inflate logical metrics.

For a distributed stage, committed record counts across partitions must be derived from **acknowledged** data/manifests/progress—not raw attempt invocation counts.

### 13.3. Job-Wide Invariants

A `COMPLETED` job must have:

- A defined `inputSnapshotId` or source boundary.
- A confirmed `outputManifestId` or destination data.
- Corresponding policy/schema/state versions.
- All required stages meeting completion criteria.
- No unexplained pending outputs.
- Reconciliation reports and exception counts handled within contracted thresholds.

If any required component is missing, the appropriate state is `RUNNING`, `COMMITTING`, `FAILED`, or `PARTIAL`—**never silently `COMPLETED`**.

### 13.4. Recommended Metrics

| Scope | Metrics |
| --- | --- |
| Per-key | `active_key_count`, `state_bytes`, `key_updates`, `late_updates`, `state_evictions` |
| Per-stage | `stage_input`, `stage_output`, `stage_rejected`, `stage_retries`, `stage_latency`, `partition_lag` |
| Per-job | `job_elapsed_time`, `job_status`, `last_checkpoint_age`, `commit_success`, `reconciliation_errors` |
| Across scopes | `dedup_unique_count`, `sum_by_currency`, `failed_commits`, `policy_version_mismatch` |

Avoid using raw `customerId` as a metric label for every key when cardinality is high; this can overload monitoring systems and leak sensitive data. Use buckets, histograms, access-controlled top hot keys, or separate investigation queries.

## 14. Testing State Behavior and Recovery

Test suites must verify **values, state transitions, and replayability**, not merely that code runs without throwing exceptions.

| Case | Data / Scenario | Expected Result |
| --- | --- | --- |
| T01 | Single valid event | KeyState count=1; stage counts accurate |
| T02 | Two distinct IDs for same key A | KeyState[A] count=2 and exact sum |
| T03 | Same ID, same payload replayed | No double-count; `DEDUP.discarded=1` |
| T04 | Same ID with different amount | Conflict detected, not silently added |
| T05 | 4-arrival sample from section 1 | Unique=3, A=15.00, B=7.50, total=22.50 |
| T06 | `AGGREGATE` finished without sink | Job is only `READY_TO_COMMIT`, not `COMPLETED` |
| T07 | SINK timeout after key state updated | Retry/rollback or idempotent commit; no doubled money |
| T08 | Crash after sink write, before offset commit | Replay produces no double count or duplicate output |
| T09 | Stage has 8 partitions, 1 fails | Stage/job not `COMPLETED` |
| T10 | Old attempt finishes after new worker takes over | Fencing/version prevents overwrite |
| T11 | Two workers update same key | No lost update |
| T12 | Invalid schema or missing ID | Error/quarantine per contract, no bogus key created |
| T13 | Key differs in Unicode NFC/NFD | State follows published canonical key |
| T14 | Mix of USD and EUR | Aggregate amounts never summed together |
| T15 | Unbounded stream running normally | Job stays `RUNNING` with healthy metrics/checkpoints |
| T16 | Late event into unclosed window | State updated per watermark/allowed lateness |
| T17 | Late event past TTL | Handled per correction/side-output policy, not silently dropped |
| T18 | Aggregation key changes between versions | Migration/backfill and legacy state checks exist |
| T19 | Backfill on same snapshot with different runId | Run history preserved without ambiguous overwrites |
| T20 | Job allows up to 10 quarantined records | `COMPLETED` only if exceptions are safely persisted and within limit |
| T21 | Job cancelled while committing | Recovery procedure distinguishes committed vs uncommitted outputs |
| T22 | Sudden spike in state store keys | Cardinality/backpressure alerts trigger instead of silent crash |
| T23 | State schema version changes on restore | Blocked or migrated under control |
| T24 | Broken count rule during retry | Logical event reconciliation catches mismatch |

### 14.1. Testing the State Machine

Beyond data tests, verify:

- No direct transition from `CREATED` to `COMPLETED` before criteria are met.
- No transition from `FAILED` to `SUCCEEDED` by mutating an old attempt; retries must create a new attempt.
- A stage worker cannot mark the job `COMPLETED` while a sink remains unconfirmed.
- Repeated `COMMIT_SUCCEEDED` events do not publish the same output version twice.
- If the output manifest does not match the partition count, the coordinator rejects completion.
- Restoring a checkpoint leads to identical state upon replay under a compatible policy.

## 15. Practical Scenario: State Across a Payment Pipeline

A DATA_PROCESSING system ingests historical batch files and a live stream of transaction events. The stages are:

~~~text
READ → NORMALIZE → VALIDATE → DEDUP → AGGREGATE_BY_CUSTOMER_DAY → WRITE_REPORT
~~~

Each record has `eventId`, `customerId`, `currency`, `amount`, `eventTime`, and `schemaVersion`. Replays and refunds occur. Reports require total revenue per customer/business day in `Asia/Ho_Chi_Minh`; sources can arrive up to 10 minutes late.

**Design requirements:**

1. Define keyed state for `(customerId,currency,businessDate)`, including count/sum and refund/correction application.
2. Define dedup state by `eventId`, TTL/retention matching the replay window, and same-ID conflict detection.
3. Design `StageState` per stage and partition with `input`, `output`, `rejected`, `attemptId`, `checkpointRef`.
4. Design batch `JobState` using `jobId,runId,inputSnapshotId,outputManifestId` and `COMPLETED` rules.
5. Explain which states are lost on a JVM crash and which must recover from checkpoints/event logs/DB.
6. Specify policies for event time, watermarks, late events, window state TTL, and updating published reports.
7. Trace a crash after writing the report but before committing offsets, and a crash after saving stage metadata but before writing to the sink.
8. Reconcile read/unique/quarantined event counts and totals before/after grouping; keep amounts separated by currency.
9. Evaluate switching the timezone from UTC to Vietnam time and explain required migrations/backfills.
10. Propose metrics/dashboards for job health, stage latency, active keys, checkpoint age, and commit errors.

**Answer hints:**

- KeyState must include currency and businessDate under a fixed timezone.
- Dedup must rely on event identity, never dropping refund messages merely because they share an `orderId`.
- Per-stage state must carry `attemptId`, `partitionId`, and output references so stale attempts cannot overwrite.
- The job completes only when all required outputs are committed and reconciled—not merely when `AGGREGATE` exhausts items.
- Window state may need corrections/retractions for late events; never silently drop events past TTL.
- Retry/idempotency must span from source through state to sink, not stop at a Java `HashMap`.

### 15.1. Mini Java Coding Exercises

Starting from `ThreeScopeStateExample`:

1. Add record `e-4` for customer A, amount `2.50`: verify A has count 3, sum `17.50`; overall sum becomes `25.00`.
2. Add an exact duplicate of `e-4`: total stays unchanged, duplicate count increases by 1.
3. Add `e-4` with amount `9.00`: the function must detect a conflict instead of adding.
4. Build a `FakeSink` that fails on the second write; ensure the job never reaches `COMPLETED` until the sink succeeds durably.
5. Design `RunMetadata` with `outputVersion`, `snapshotId`, and checkpoint ID, then demonstrate how retries verify idempotency.

## 16. Pre-Production Checklist for Processing State

- [ ] Clearly separated **per-key**, **per-stage/partition/attempt**, and **job/run** state.
- [ ] Every state scope has explicit identifiers, schema/version, owner, and lifecycle.
- [ ] Group/state keys are normalized, include currency/window/tenant where needed, and guard against collisions.
- [ ] Keyed state updates are protected against duplicates, lost updates, and late events.
- [ ] Durability, checkpoint/changelog/snapshot, and recovery strategies exist for every state.
- [ ] Stage `SUCCEEDED` reflects durable completion criteria, not just in-memory computation.
- [ ] Distributed stages track per-partition progress/manifests and attempt history.
- [ ] Job reaches `COMPLETED` only when required outputs and exceptions are committed, reconciled, and published under the right version.
- [ ] Retries, rollbacks, crash recovery, and idempotent sinks have test scenarios.
- [ ] For streaming, event time, watermarks, allowed lateness, TTL, backpressure, and health are defined.
- [ ] State schema migration, repartitioning, and backfill plans exist for rule changes.
- [ ] Verified record count invariants, per-currency sums, and completion conditions.
- [ ] Metrics avoid high cardinality, with dashboards per-key/per-stage/per-job and access-controlled tracing.

**Conclusion:** Per-key state answers **"what is being accumulated for this entity or window?"**; per-stage state answers **"what has each step done, in which partition and attempt?"**; job-wide state answers **"has this run finished and published safely?"**. In DATA_PROCESSING, properly combining these three state scopes with Java Collections and the Stream API, deduplication, checkpointing, window handling, idempotency, and reconciliation makes batch, streaming, and distributed pipelines recoverable without trading away data correctness.
