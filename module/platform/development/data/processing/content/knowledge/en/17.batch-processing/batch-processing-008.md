# Distinguishing Retrying the Same Run vs. Creating a New Run

## 1. Why Are These Two "Reruns" Not the Same?

In the **DATA_PROCESSING** module, a batch pipeline may read collections, files, queries, or bounded event sets; then normalize, filter, transform, deduplicate, join, group, and aggregate using Java Collections, the Stream API, or a distributed system. When a worker fails, operators often say "rerun the job." Yet that phrase can mean two very different actions:

- **Retrying/resuming the same run**: making another attempt to fulfill the **same target**, keeping the same run identity, dataset, and frozen policies. It may reread part or all of the source, yet must not produce a new business output beyond the original objective.
- **Creating a new run/rerun**: launching an **independent execution entity** for a new data period, new snapshot, fixed logic, backfill, or reconciliation comparison. A new run needs its own execution history and output identity, even if the input happens to match the previous run.

Confusing the two can cause the system to **double-count revenue**, apply a checkpoint from the wrong source version, publish an incomplete report, or silently overwrite approved results.

### 1.1. Running Scenario

Job `daily-payments` processes snapshot `payments-2026-11-29-s42`:

| Position | eventId | customerId | amount (USD) | Classification |
| ---: | --- | --- | ---: | --- |
| 1 | `e-1` | A | 10.00 | Keep |
| 2 | `e-2` | A | 5.00 | Keep |
| 3 | `e-2` | A | 5.00 | Duplicate |
| 4 | `e-3` | B | 7.50 | Keep |

After deduplicating by `eventId`, there are **4 occurrences**, **3 unique events**, and **1 duplicate**. Customer totals are **A = 15.00 USD**, **B = 7.50 USD**; grand total is **22.50 USD**.

Suppose `run-42/attempt-1` successfully writes both summaries to the sink, then crashes before updating run status. `run-42/attempt-2` is a **retry of the same run**: it verifies the committed output and finishes without adding another 22.50 USD. By contrast, `run-43` is a **new run**. Even if run on the same snapshot yielding 22.50 USD, it is a **separate computation result set**, not newly accrued revenue.

### 1.2. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `jobId`, `runId`, `attemptId`, `stageId`, `partitionId`, and `outputVersion`.
2. Decide when to retry/resume the **same run** vs. create a **new run**.
3. Pin snapshot, schema, policy, code artifact, and source positions so retries are reproducible.
4. Design checkpoints, staging, manifests, and idempotent sinks to survive crashes before/after commit.
5. Write a Java 17 example managing runs/attempts and non-duplicating data aggregation.
6. Understand the boundaries between **full rerun**, **incremental delta**, **publish**, and **business side effects**.
7. Build test matrices, reconciliation checks, and recovery procedures in distributed batch/streaming.

## 2. Identifier Levels That Must Not Be Mixed Up

| Identifier | Meaning | Retry Same Run | Create New Run |
| --- | --- | --- | --- |
| `jobId` | Logical job, e.g., `daily-payments` | Usually kept | Usually kept |
| `runId` | One specific logical execution | **Keep unchanged** | **Create new** |
| `attemptId` | One execution try within a run | **Create new** | Start fresh attempt sequence |
| `stageId` | READ, VALIDATE, DEDUP, AGGREGATE, SINK | Keep functional role | May share name |
| `partitionId` | Work/source partition | Keep when checkpoint needs it | Per new run's plan |
| `taskAttemptId` | Execution try for one stage/partition | Increments on task retry | Scoped to new run namespace |
| `snapshotId` | Frozen source version | **Never change silently** | May intentionally keep or change |
| `policyVersion` | Normalization, dedup, join, rounding rules | **Never change silently** | May update |
| `outputVersion` | Result set version | Usually kept | Managed separately |
| `eventId` | Business event identity | Kept | Does not change on rerun |

Example:

~~~text
jobId = daily-payments
runId = run-42
snapshotId = payments-s42
policyVersion = revenue-v1
outputVersion = report-2026-11-29-v1

attemptId = run-42/attempt-1
attemptId = run-42/attempt-2   <- retry same run

runId = run-43                   <- new run
attemptId = run-43/attempt-1
snapshotId = payments-s43
policyVersion = revenue-v2
outputVersion = report-2026-11-29-v2
~~~

Naming varies across frameworks. Some call a logical execution a *job execution* and retries *task attempts*; others use *run attempts*. What matters is explicitly documenting **how a logical run is identified** and **how individual attempts are tracked**.

### 2.1. RunSpec: Immutable Contract Within the Same Run

A run should have a durably persisted specification:

~~~text
RunSpec {
    jobId, runId,
    inputSnapshotId / fileManifestDigest / partitionOffsetRanges,
    schemaVersion,
    processingPolicyVersion,
    codeArtifactVersion,
    businessDate,
    businessTimezone,
    referenceDataSnapshot,
    outputVersion
}
~~~

A new attempt must validate that `RunSpec` matches what was captured at creation. If the same `runId` changes sources, swaps dedup algorithms, or changes timezone, it is **no longer the same problem**. Reject the retry or create a new run per procedure.

Operational parameters such as timeouts, thread count, or batch size may be adjusted **only if** they do not break semantics, required ordering, or checkpoint/output boundaries. Changing batch size must never alter first-wins tie-breaking in a way that changes results.

## 3. Retry and Resume Within the Same Run

**Retry** means reattempting an operation after a failure. **Resume** means continuing from a confirmed progress boundary. Both can create additional attempts **within the same run**.

~~~text
run-42:
  attempt-1:
    READ      -> SUCCEEDED
    DEDUP     -> SUCCEEDED
    AGGREGATE -> SUCCEEDED
    WRITE     -> UNKNOWN (request timeout)
  attempt-2:
    verify whether output already committed
    write only missing parts via idempotent sink
    VERIFY -> SUCCEEDED
  run-42 status -> COMPLETED
~~~

Attempt 2 may reread the whole snapshot if ephemeral memory was lost, yet must still produce the **exact same result identified by run-42**, never adding a separate report because the attempt number incremented.

### 3.1. When Is Resuming from a Checkpoint Valid?

A checkpoint may record:

~~~json
{
  "runId": "run-42",
  "stageId": "WRITE",
  "partitionId": "p-03",
  "lastDurableSourcePosition": "offset-1099",
  "inputSnapshotId": "payments-s42",
  "policyVersion": "revenue-v1",
  "outputManifestId": "run-42/p03-v1",
  "checkpointVersion": 8
}
~~~

Resuming from that position is valid only if:

- The checkpoint is compatible with the current snapshot and policy.
- Results for records before that position **are already committed** or can be idempotently retried.
- There are no gaps in the completed range.
- Output manifest/transaction IDs remain accessible for reconciliation.
- Stage/partition ownership and the new attempt are properly coordinated.

**A checkpoint after reading** is not necessarily a **checkpoint after durable writing**. If the source replays due to a crash before persisting progress, the sink must prevent double-counting.

### 3.2. Retrying from the Beginning Can Still Be the Same Run

If no checkpoint is usable while the snapshot remains immutable, you can recompute from the first row provided committed outputs are safely checked/overwritten. **Recomputing from scratch** is a technical recovery option; it does not automatically make the work a new run.

## 4. When Must a New Run Be Created?

| Scenario | Typical Action | Reason |
| --- | --- | --- |
| Crash while run is incomplete | Retry same run, new attempt | Objective unchanged |
| One partition times out | Retry task of same run | Preserve valid output parts |
| Next reporting day/period | New run | New data scope |
| Source amended with a new snapshot | New run | Different input contract |
| Rounding/dedup rule changed | New run | Different processing policy |
| Backfill a historical month | New run | Needs separate provenance |
| Recompute to audit a completed run | New verification run | Do not overwrite history |
| Published report needs correction | Correction run/new version | Carries supersedes/approval relationship |
| Old attempt committed but status update failed | Reconcile within old run | Do not create a new run to dodge UNKNOWN state |

Some orchestration systems allow reopening or resetting a run. This is safe only with **explicit contracts for immutability, history, output versioning, and permissions**. Standard designs avoid silently flipping a terminal `COMPLETED` run back to `RUNNING` and overwriting old outputs.

### 4.1. Same Snapshot, Same Policy, Yet a New Run

An operator might launch `run-43` reusing snapshot `s42` and policy `v1` for verification. The result is still **22.50 USD**. However:

- The run gets its own identity and attempt history.
- Its comparison output can be saved unpublished.
- It must not regenerate payment events.
- It must not add `22.50 + 22.50` to get 45.00 USD.
- Replacing the public report requires an explicit publish decision.

### 4.2. Snapshot Has Changed

If `s43` adds a 2.50 USD transaction, the new snapshot's result is **25.00 USD**.

- **Full replacement:** replace the 22.50 report with the 25.00 report.
- **Incremental delta:** apply **+2.50** if proven to be the exact net change.
- **Compare only:** keep both versions for comparison without switching the published result.

A fatal bug is computing `22.50 + 25.00 = 47.50` by treating the **entire snapshot of the new run** as a delta. With UPDATEs/DELETEs or group key changes, deltas must be computed from per-entity `before/after` states rather than blindly subtracting totals.

## 5. Run State Machine and Attempt History

A reference state machine:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: start attempt
    RUNNING --> READY_TO_COMMIT: compute + validate
    RUNNING --> RECOVERING: worker failure
    READY_TO_COMMIT --> COMMITTING: publish request
    COMMITTING --> COMPLETED: durable outputs + reconciliation
    COMMITTING --> RECOVERING: commit unknown
    RECOVERING --> RUNNING: retry same run
    RECOVERING --> FAILED: retry exhausted
    RUNNING --> CANCELLED: cancellation
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

These are **run** states. Attempts can have `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `TIMED_OUT`. A run with two attempts, where attempt 1 failed and attempt 2 succeeded, **can still complete**.

Never overwrite attempt 1 with attempt 2. Attempt history should retain `attemptId`, worker, timestamps, stage, errors, and checkpoints for traceability.

### 5.1. COMMITTING and Unknown Outcomes

A database request may succeed while the response gets lost. A worker receiving a timeout **does not prove the transaction rolled back**.

In `RECOVERING`:

1. Inspect output manifest/transaction ledger/unique key.
2. If already committed with matching payload and version, recognize the prior result.
3. If uncommitted, retry with appropriate idempotency keys.
4. If committed with a different payload under the same identity, raise **CONFLICT**.
5. Transition the run to `COMPLETED` only after verifying mandatory outputs.

## 6. Locking Inputs for Reproducible Retries

If you retry the same SQL query on a mutating table, attempt 2 may read different rows than attempt 1 even with the same `runId`.

| Source | How Scope Is Fixed | Hazard |
| --- | --- | --- |
| CSV/Parquet | Manifest file versions, checksums, row ranges | Filenames do not prove immutable content |
| Object storage | Object version/digest and manifest | Listing/editing files between attempts |
| Database | Snapshot isolation, export, or snapshot ID | Querying "current data" returns shifting results |
| Broker | Topic/partition and offset ranges | "Latest N records" shifts over time |
| Java Collection | Immutable copy or frozen dataset | Mutable collection edited during retry |
| Paginated API | Committed snapshot token/next cursor | Pages coming from different versions |

For jobs joining multiple sources, consider **cross-source consistency**. A database snapshot and a reference file may reflect different instants; publish the exact data cutoffs or document reproducibility bounds.

### 6.1. Versioning Processing Rules and Reference Sources

Version every factor affecting outputs:

- Schema parser, Unicode normalization, canonical keys.
- Filters, dedup policies, conflict rules, and join semantics.
- Rounding, units, currency, `BigDecimal` scale.
- Business date/timezone, event-time windows, and tie-breakers.
- Reference data such as FX rate tables or dimension snapshots.
- Computation code artifact and state schema.

If attempt 1 uses yesterday's FX rate while attempt 2 reads today's, retries no longer reproduce the same result. **Separate attempt metadata** like `startedAt`, duration, and `workerId` from **business output**; never substitute `Instant.now()` for event time.

## 7. Per-Run Output and Per-Attempt Staging

A file/object sink layout:

~~~text
/jobs/daily-payments/run-42/
  run-spec.json
  attempts/
    attempt-1/parts/...    <- may be incomplete
    attempt-2/parts/...    <- another candidate
  commits/
    manifest-v1.json       <- list of accepted parts

/reports/daily-payments/2026-11-29/
  current-version -> report-v1
~~~

Paths are illustrative. Goals:

- Attempts have isolated temp output areas, preventing two attempts from overwriting each other.
- The run manifest points to **one complete set of parts**.
- Result sets carry checksums, row counts, versions, and provenance.
- A separate publish pointer prevents comparison runs from prematurely replacing public reports.

**Never assume renaming multiple objects is an atomic transaction.** Verify commit markers, conditional writes, manifests, and consistency guarantees of your actual storage system.

### 7.1. Commit and Publish Are Not One Step

`READY_TO_COMMIT` may mean computation finished in RAM. `COMMITTED` means results are durable per contract. `PUBLISHED` means that version is selected as the active effective result.

A run can be **computed and committed** yet still awaiting publication approval. Model these states explicitly instead of overloading one `done=true` flag for all three.

### 7.2. Two Runs for the Same `businessDate`

If both `run-42` and `run-43` generate a report for `2026-11-29`, you need a rule for choosing the published version. Use `expectedCurrentVersion` with compare-and-set so an older run arriving late cannot overwrite a newer run. Rolling back to an older version also requires an audited action, not editing original output.

## 8. Idempotency at Three Levels

**Idempotency** means repeating the same logical operation creates no unintended extra effects.

| Level | Illustrative Key | Goal |
| --- | --- | --- |
| Business event | `(sourceSystem,eventId)` | Prevent double-charging/double-booking across runs |
| Run output | `(runId,partitionId,outputVersion)` | Prevent retries from duplicating parts or summaries |
| Attempt | `(runId,attemptId,stageId)` | Trace execution attempts; never treat as business record |

`runId` is a solid key to distinguish **two report sets**, yet insufficient to stop one `PaymentCaptured` from being processed as two payments when two runs read the same event.

### 8.1. Upsert vs. Increment Differ

~~~text
UPSERT report(run-42,A,USD) = 15.00
INCREMENT total_revenue(A,USD) BY 15.00
~~~

An `UPSERT` on a versioned key can be idempotent when the payload is identical. An `INCREMENT` can run multiple times on retry; it is safe only when protected by a transaction or an idempotency ledger keyed to the exact delta/event.

Never blindly use `INSERT ... ON CONFLICT DO NOTHING` to hide conflicting payloads: the same key with differing data must raise a conflict.

### 8.2. Changing Batch Size Does Not Change Event Identity

Attempt 1 splits into 1,000-record batches while attempt 2 uses 500. If the dedup key is `batchNumber`, new batches no longer align with old ones. You need stable event identities or pre-defined source ranges/manifests. Changing technical tuning parameters must never make a source event appear as a brand-new transaction.

### 8.3. Exactly-Once Must Have a Scope

Brokers, frameworks, and sinks support transactions over differing scopes. Never deduce **end-to-end exactly-once** merely because one component has checkpoints. External DBs/HTTP services need transactions, idempotent writes, outboxes, or matching reconciliation.

## 9. Java 17 Example: Two Attempts of the Same Run and a New Run

The following is an **in-RAM simulation** illustrating run identity and idempotency. It is not a durable checkpoint system. Contract:

- `eventId` is unique per transaction; duplicates with matching payload count once.
- Amount is USD, non-negative, scale 2.
- `RunSpec` is immutable; retries may not alter snapshot/policy/output version.
- Output ledger is keyed by `runId`: identical result rewrites harmlessly; different result throws conflict.
- A new run has its own ID and output; publishing sits outside the example.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class BatchRunRetryExample {

    record RunSpec(
        String jobId,
        String runId,
        String snapshotId,
        String policyVersion,
        String outputVersion
    ) {}

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary add(BigDecimal amount) {
            return new Summary(
                Math.addExact(count, 1L),
                total.add(amount)
            );
        }
    }

    enum RunStatus { CREATED, RUNNING, COMPLETED }

    static final class Run {
        final RunSpec spec;
        final List<String> attemptIds = new ArrayList<>();
        RunStatus status = RunStatus.CREATED;

        Run(RunSpec spec) {
            this.spec = Objects.requireNonNull(spec);
        }

        String beginAttempt(RunSpec requested) {
            if (!spec.equals(requested)) {
                throw new IllegalArgumentException(
                    "RunSpec changed: create a new run");
            }
            if (status == RunStatus.COMPLETED) {
                throw new IllegalStateException(
                    "Cannot retry a completed run");
            }
            // Sequential demo; production needs lease/fencing.
            String id = spec.runId() + "/attempt-"
                + (attemptIds.size() + 1);
            attemptIds.add(id);
            status = RunStatus.RUNNING;
            return id;
        }

        void markCompleted(OutputLedger ledger) {
            if (!ledger.hasCommitted(spec.runId())) {
                throw new IllegalStateException("Output missing");
            }
            status = RunStatus.COMPLETED;
        }
    }

    static final class OutputLedger {
        private final Map<String, Map<GroupKey, Summary>>
            committed = new HashMap<>();

        void commit(String runId, Map<GroupKey, Summary> output) {
            Map<GroupKey, Summary> snapshot =
                Map.copyOf(output);
            Map<GroupKey, Summary> previous =
                committed.putIfAbsent(runId, snapshot);
            if (previous != null && !previous.equals(snapshot)) {
                throw new IllegalStateException(
                    "Conflicting output for " + runId);
            }
        }

        boolean hasCommitted(String runId) {
            return committed.containsKey(runId);
        }

        Map<GroupKey, Summary> get(String runId) {
            return committed.get(runId);
        }

        int committedRunCount() {
            return committed.size();
        }
    }

    static Map<GroupKey, Summary> aggregate(
            List<Payment> rows) {
        Map<String, Payment> seen = new HashMap<>();
        Map<GroupKey, Summary> result = new HashMap<>();

        for (Payment p : rows) {
            Objects.requireNonNull(p, "payment");
            if (p.eventId() == null || p.eventId().isBlank()
                    || p.customerId() == null
                    || p.customerId().isBlank()
                    || !"USD".equals(p.currency())
                    || p.amount() == null
                    || p.amount().signum() < 0
                    || p.amount().scale() != 2) {
                throw new IllegalArgumentException("Invalid row");
            }

            Payment old = seen.putIfAbsent(p.eventId(), p);
            if (old != null) {
                if (!old.equals(p)) {
                    throw new IllegalStateException(
                        "Same eventId but different payload");
                }
                continue;
            }

            GroupKey key = new GroupKey(
                p.customerId(), p.currency());
            result.compute(key, (k, value) -> value == null
                ? new Summary(1L, p.amount())
                : value.add(p.amount()));
        }
        return Map.copyOf(result);
    }

    static List<Payment> sample() {
        return List.of(
            new Payment("e-1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00")),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00")),
            new Payment("e-3", "B", "USD",
                new BigDecimal("7.50"))
        );
    }

    public static void main(String[] args) {
        List<Payment> sourceSnapshot = sample();
        OutputLedger ledger = new OutputLedger();

        RunSpec spec42 = new RunSpec(
            "daily-payments", "run-42", "payments-s42",
            "policy-v1", "report-v1");
        Run run42 = new Run(spec42);

        System.out.println(run42.beginAttempt(spec42));
        // run-42/attempt-1
        ledger.commit("run-42", aggregate(sourceSnapshot));
        // Simulate lost response/status after in-memory write.
        // markCompleted() has not been called yet.

        System.out.println(run42.beginAttempt(spec42));
        // run-42/attempt-2
        ledger.commit("run-42", aggregate(sourceSnapshot));
        run42.markCompleted(ledger);

        System.out.println(run42.status); // COMPLETED
        System.out.println(run42.attemptIds.size()); // 2
        System.out.println(ledger.committedRunCount()); // 1

        Map<GroupKey, Summary> output42 =
            ledger.get("run-42");
        System.out.println(output42.get(
            new GroupKey("A", "USD")));
        // Summary[count=2, total=15.00]
        System.out.println(output42.get(
            new GroupKey("B", "USD")));
        // Summary[count=1, total=7.50]

        // Independent new run on the same data:
        RunSpec spec43 = new RunSpec(
            "daily-payments", "run-43", "payments-s42",
            "policy-v1", "report-v2");
        Run run43 = new Run(spec43);
        run43.beginAttempt(spec43);
        ledger.commit("run-43", aggregate(sourceSnapshot));
        run43.markCompleted(ledger);

        System.out.println(ledger.committedRunCount()); // 2
        // Two computation results, NOT doubled revenue.
    }
}
~~~

### 9.1. What the Java Sample Demonstrates

- Attempt 1 and 2 share the **same `runId=run-42`**, with distinct attempt IDs.
- Writing the **exact same result** again to the ledger leaves `run-42` with a single committed entry.
- Writing different content for the same run throws a **conflict**.
- New run `run-43` creates a separate committed entry even with identical input.
- Dedup by `eventId` counts `e-2` only once.
- Group A = 15.00, B = 7.50; results of two runs are never summed together.

### 9.2. What the Code Does Not Do

`OutputLedger` is an in-RAM `HashMap` that **vanishes on a real JVM crash**. "Simulating" only skips one call in the same process to illustrate logic; production systems must persist `RunSpec`, statuses, transaction IDs, and output manifests **durably**, reloading and reconciling on restart.

`HashMap.putIfAbsent` is **not** a cross-JVM transaction; when two workers run concurrently, you need unique constraints, compare-and-swap, locks/leases, or fencing at the commit store. `markCompleted` here checks only for an entry's presence, whereas production must verify **complete partitions, matching snapshot/policy, and all mandatory outputs**.

### 9.3. Stream API for Reconciling Results

Within the same `BatchRunRetryExample` class after retrieving `output42`:

~~~java
long uniqueCount = output42.values().stream()
    .mapToLong(Summary::count)
    .reduce(0L, Math::addExact);

BigDecimal total = output42.values().stream()
    .map(Summary::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(uniqueCount); // 3
System.out.println(total);       // 22.50
~~~

Arithmetically correct outputs **do not prove** durable writes. Across multiple currencies, reconcile per currency rather than summing mixed currency units.

## 10. Retrying Across Multiple Partitions and Stages

A large batch may divide a snapshot into 4 partitions:

~~~text
run-42 / AGGREGATE
  p0: input 0..999      output part-0 committed
  p1: input 1000..1999  output part-1 committed
  p2: input 2000..2999  attempt-1 failed
  p3: input 3000..3999  output part-3 committed
~~~

With reliable checkpoints, retry p2 **within the same run** and then publish `{p0,p1,p2,p3}`. Never select both p2 outputs from two attempts if they cover the same range.

### 10.1. Evidence to Persist per Partition

- `runId`, `stageId`, `partitionId`, source range.
- `snapshotId`, `policyVersion`, checkpoint/state schema version.
- `attemptId` that wrote the candidate output.
- `outputPartRef`, row count, checksum, transaction/manifest ID.
- `lastDurablePosition` and commit status.
- Fencing generation to block late writes from stale workers.

If 3/4 partitions finish, the stage is **not complete**. The coordinator may publish only when all mandatory parts exist with no overlapping/missing ranges and reconciliation passes.

### 10.2. Changing the Partition Plan May Be Unsafe

Attempt 1 batches 1,000 records; attempt 2 uses 500. That can shift output boundaries. If checkpoints bind to **old partition ranges**, retain the plan or ensure retries apply each record/partial exactly once. You cannot simply alter `batchSize` and reuse batch-index checkpoints.

### 10.3. Stale Workers and Fencing Tokens

Task attempt 1 disconnects yet keeps running; the coordinator assigns p2 to attempt 2. When attempt 1 comes back, it can write stale output. **Different `attemptId`s alone do not prevent races.**

You need owner leases/fencing generations, conditional commits, or attempt-isolated staging with transactional winner selection. An expired worker must be rejected at commit time.

## 11. Recovery Actions by Failure Point

| Failure Point | What May Have Happened | Action Within Same Run |
| --- | --- | --- |
| Before reading | No side effects | New attempt |
| Read finished, computed only in RAM | Ephemeral state lost | Resume/recompute |
| Staging file half-written | Incomplete candidate | Ignore/detect and replace incomplete file |
| Confirmed transaction rollback | Transaction uncommitted | Safe transactional retry |
| Request timeout | May already have committed | Query transaction/unique key before retry |
| Sink committed, checkpoint unwritten | Source may redeliver | Reconcile + idempotency |
| Manifest published, run status un-updated | Output already active | Verify manifest, finalize metadata |
| One partition failed | Whole-job output incomplete | Retry failed partition |
| Old attempt writes after new attempt | Risk of overlapping output | Reject via fencing/conditional write |
| Source snapshot changed | Input no longer identical | Halt retry, restore snapshot or start new run |
| Policy changed | Same run would yield different output | New run with new `policyVersion` |
| Old run already COMPLETED | Results must be preserved | Independent rerun/backfill run |

### 11.1. Error Classification

- **Transient:** timeouts, throttling, network blips, deadlocks — usually bounded retry with backoff.
- **Data contract:** missing keys, bad schema, same `eventId` with differing payload — quarantine or fix source.
- **RunSpec mismatch:** policy/snapshot changed — do not retry same run.
- **Commit ambiguous:** inspect actual commit state.
- **Resource exhaustion:** tune concurrency, queues, batching within semantic contract bounds.

Never create a new run every time a timeout hits; that masks persistent source/sink errors and spawns multiple conflicting outputs for the same period.

## 12. Storing Metadata in a Database and Managing Publication

A logical schema might contain:

~~~sql
CREATE TABLE batch_run (
    run_id VARCHAR(120) PRIMARY KEY,
    job_id VARCHAR(120) NOT NULL,
    snapshot_id VARCHAR(200) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    output_version VARCHAR(120) NOT NULL,
    status VARCHAR(40) NOT NULL,
    fencing_version BIGINT NOT NULL
);

CREATE TABLE batch_attempt (
    run_id VARCHAR(120) NOT NULL,
    attempt_no BIGINT NOT NULL,
    status VARCHAR(40) NOT NULL,
    PRIMARY KEY (run_id, attempt_no)
);

CREATE TABLE report_result (
    run_id VARCHAR(120) NOT NULL,
    customer_id VARCHAR(120) NOT NULL,
    currency VARCHAR(12) NOT NULL,
    event_count BIGINT NOT NULL,
    total_amount DECIMAL(28,2) NOT NULL,
    PRIMARY KEY (run_id, customer_id, currency)
);
~~~

Statements are illustrative, omitting full foreign keys, transactions, indexes, and publication logic. Create a new run by **INSERTing a new `runId`**. To retry the same run, read old metadata, verify the spec, and insert a **new attempt record**.

### 12.1. Conditional Update

~~~sql
UPDATE batch_run
SET status = 'COMPLETED',
    fencing_version = fencing_version + 1
WHERE run_id = :run_id
  AND status = 'COMMITTING'
  AND fencing_version = :expected_version;
~~~

Check updated row count: 0 means status or generation changed. **This SQL alone does not prove outputs are durable**; callers must verify manifests and outputs before transitioning status.

### 12.2. Relationship Between Old and New Runs

Record lineage:

~~~text
run-43:
  parentRunId = run-42
  reason = CORRECTION
  inputSnapshotId = payments-s43
  processingPolicyVersion = revenue-v2
  replacesOutputVersion = report-v1
  proposedOutputVersion = report-v2
  publicationStatus = PENDING_APPROVAL
~~~

A verification run might set `reason=VERIFY` and never publish. A backfill may propose `report-v2` while awaiting approval/reconciliation before flipping the current pointer. **Reusing caches/partials** from an old run can be valid if identical input/policy and lineage are proven; never confuse reusing an artifact with reusing a run identity.

## 13. Batch, Streaming, CDC, and Side Effects

### 13.1. Full Snapshot vs. Incremental Delta

A new run on snapshot `s43` may compute the **full 25.00 USD**. An incremental job reading only new events may emit a **+2.50 USD delta** if the source proves no other edits/deletes occurred. Clearly define whether input is a snapshot or changelog.

With UPDATEs/DELETEs, you may need to retract the old contribution and apply the new one per entity key; never treat a full recompute result as an additive delta event.

### 13.2. Backfill Running Alongside Live Streaming

When a backfill reads history while live consumers process fresh events:

- Pin a consistent cutoff/snapshot + CDC position.
- Write backfill to a separate output version instead of blindly overwriting live state.
- Define a publish/cutover rule once source positions catch up.
- Deduplicate business events across backfill and live paths.
- Use transactions/version guards whenever both paths can touch the same projection.

A long-running streaming job stays `RUNNING` indefinitely; retrying offsets or restoring checkpoints **does not mean creating a new reporting run**. Micro-batch IDs and event-time watermarks are not `runId` or `eventId`.

### 13.3. Accounting Entries and Payments

Creating `run-43` does not authorize charging the same `eventId` again. Event-level idempotency must protect monetary side effects, whereas run-level idempotency protects **computation result sets**. Both layers serve distinct goals and are needed whenever pipelines trigger business actions.

## 14. Metrics, Lineage, and Cross-Attempt Reconciliation

| Metric / Attribute | Scope | Meaning |
| --- | --- | --- |
| `job_id`, `run_id` | Run | Execution identity |
| `attempt_id`, `task_attempt_id` | Attempt | Which attempt encountered errors |
| `run_status`, `attempt_status` | Separate per level | Avoid confusing attempt failure with run failure |
| `snapshot_id`, `policy_version` | Run | Verify contract consistency across retries |
| `output_version`, `manifest_id` | Run/output | Which result set committed |
| `committed_partitions`, `pending_partitions` | Stage | Whether all partitions exist |
| `source_occurrences`, `unique_events`, `duplicates` | Data | Source classification per run |
| `commit_unknown_count` | Sink | Needs timeout outcome inspection |
| `stale_attempt_rejected` | Coordinator | Fencing activity |
| `retry_attempt_count`, `retry_delay` | Operations | Recovery cost |
| `reconciliation_mismatch` | Run | Result correctness |
| `publish_conflict`, `superseded_run` | Publication | Report version management |

Never put `eventId` or `customerId` as metric labels for every record: cardinality and sensitive data will overload monitoring. Detailed lineage belongs in access-controlled audit stores.

### 14.1. Reconciling Counts Without Multiplying by Attempts

In the four-occurrence example:

\[
N_{\mathrm{source}}=N_{\mathrm{unique}}+N_{\mathrm{duplicate}}=3+1=4.
\]

If each unique event belongs to exactly one group:

\[
N_{\mathrm{unique}}=\sum_{g}count(g)=2+1=3.
\]

In USD:

\[
\sum_{\mathrm{unique}} amount
=\sum_g total(g)=15.00+7.50=22.50.
\]

Attempt 1 and attempt 2 may **each read 4 occurrences**, yet unique committed events for the run remain **3**, not 6. `processing_attempts` may increment on retry; `logical_events_committed` must not increment with retries.

### 14.2. Run Completion Conditions

A `COMPLETED` run requires:

1. Frozen snapshot and policy.
2. Complete outputs for every mandatory stage/partition.
3. Durable manifest/transaction with verified checksums/counts.
4. Audits, quarantines, and exceptions resolved within contract thresholds.
5. Record counts and business values reconciled against the logical source.
6. Zero unverified ambiguous commits remaining.
7. Publication status managed separately when publishing requires approval.

## 15. Test Matrix and Fault Injection

| Test | Scenario | Expected Behavior |
| --- | --- | --- |
| T01 | Create initial run | Has `runId`, snapshot, policy, attempt-1 |
| T02 | Retry incomplete run | Keeps `runId`, increments `attemptId` |
| T03 | Retry with altered snapshot | Reject `RunSpec` mismatch |
| T04 | Retry with altered policy/rounding | Reject; create new run |
| T05 | Fail before reading | Can retry same run |
| T06 | Fail after in-RAM computation | Can replay/recompute |
| T07 | Half-written staging file | Never publish partial part |
| T08 | Sink committed, status still RUNNING | Reconcile then complete |
| T09 | Sink timeout, commit unknown | Check ledger/unique key before retry |
| T10 | Write identical result to existing `runId` | Idempotent |
| T11 | Write differing result to existing `runId` | Conflict, no overwrite |
| T12 | p2 failed, p0/p1/p3 committed | Retry p2, not yet COMPLETED |
| T13 | Stale attempt writes after new attempt | Fencing rejects |
| T14 | Change batch size across attempts | Event identity and output unaffected |
| T15 | Duplicate event across two batches | Cross-batch dedup |
| T16 | New run on same snapshot | Two run outputs, no revenue double-counting |
| T17 | New snapshot adds 2.50 | Replace with 25.00, do not add 25.00 to 22.50 |
| T18 | New run updates policy | Versioned and reconciled |
| T19 | New run computed but unpublished | Current report unchanged |
| T20 | Two runs race to publish | Conditional publish, no bad overwrite |
| T21 | Backfill and live process same event | Event-level idempotency |
| T22 | Input file content mutated | Digest/snapshot mismatch |
| T23 | JDBC partial commit | Rollback/reconcile per contract |
| T24 | Real JVM restart after commit | Recover from durable ledger/state |
| T25 | Four-occurrence fixture | Unique=3, duplicate=1, USD=22.50 |
| T26 | Two attempts read same four occurrences | Only one committed output set for the run |
| T27 | Invalid/conflicting inputs | Quarantine and clear completion rules |
| T28 | Cancel run while staging files exist | Never publish partial output |
| T29 | Retry already COMPLETED run | Reject or audited new-run workflow |
| T30 | Recompute across multiple partitions | Matches baseline on same snapshot |

### 15.1. State Machine Tests

Also test:

- Never transition directly `CREATED → COMPLETED` without a manifest.
- A failed attempt does not force the run to `FAILED` while valid retries remain.
- Never allow mutating input spec of an executing run.
- Never allow a stale worker to commit after losing ownership.
- Duplicate `COMMIT_SUCCEEDED` events do not publish twice.
- A new run never blindly inherits `COMPLETED` or old checkpoints.

## 16. Practical Exercise: Recovering a 12-Million-Transaction Batch

A `daily-revenue` job processes **12 million records** from historical files and a frozen CDC boundary, computing revenue by `(customerId,currency,businessDate)` and writing to a database and object storage.

Active run:

~~~text
jobId: daily-revenue
runId: r-100
snapshotId: payments-2026-11-29-s100
policyVersion: revenue-v1
outputVersion: report-2026-11-29-v1
partitions: 20
~~~

At minute 12, the WRITE stage has committed 18/20 partitions; worker p19 times out and crashes before the coordinator saves status.

**Requirements:**

1. Identify `runId`, `attemptId`, `partitionId`, and checkpoint fields.
2. Explain why p19 should retry inside **r-100** instead of immediately creating r-101.
3. What evidence is needed to preserve the 18 already-committed output parts?
4. If p19 timed out yet actually wrote, how do you recover without double-writing?
5. Design attempt-isolated staging and run-level final manifests.
6. Define when `r-100` may be marked `COMPLETED`.
7. Next day the source changes, creating r-101 with snapshot s101: contrast full replacement vs. delta.
8. If r-101 is a backfill changing rounding policy, design a comparison report and controlled publish.
9. Deliberately change the partition plan between attempts 1 and 2; evaluate whether resume works or redesign is needed.
10. Design a dashboard showing per-partition commit status, attempt failures, output manifest, and reconciliation.

**Solution hints:** keep run identity r-100; create a new task attempt for the failed partition; inspect manifests/transactions before retrying; publish only when all 20/20 partitions exist and reconcile. Run r-101 is a separate entity with its own provenance and output version. If side effects charge money, enforce cross-run dedup by `eventId`.

### 16.1. Java Extension Exercises

Starting from `BatchRunRetryExample`:

1. Add `RECOVERING`, `READY_TO_COMMIT`, and attempt statuses.
2. Simulate a sink timeout **after** the ledger has persisted the map. Read the ledger back before retrying.
3. Store `RunSpec` inside the ledger as well, not just `runId`.
4. Add checksum/count/total validation before `markCompleted`.
5. Call `beginAttempt` with a differing `RunSpec`: verify rejection.
6. Call `beginAttempt` after `COMPLETED`: verify rejection.
7. Create a new run on the same source with a separate `publishedRunId` pointer. Switch the pointer only upon approval.
8. Add a 2.50 USD transaction in a new snapshot: prove full replacement equals 25.00 USD.

## 17. Pre-Deployment Checklist

- [ ] Distinguished `jobId`, `runId`, `attemptId`, `stage/partition`, and `outputVersion`.
- [ ] Immutable `RunSpec`: source, snapshot, schema, policy, artifact, timezone, and reference data.
- [ ] Retrying/resuming the same run never creates duplicate business events or independent report sets.
- [ ] New runs carry distinct identities, histories, reasons, and output versions.
- [ ] Checkpoints/manifests persist per stage/partition and reliable source ranges.
- [ ] Evidence distinguishes READ, COMPUTED, STAGED, COMMITTED, and PUBLISHED.
- [ ] Sink supports event-level and run/partition-level idempotency as needed.
- [ ] Reconciliation handles commit timeouts/UNKNOWN and partial success.
- [ ] Fencing/conditional commits prevent late writes by stale attempts.
- [ ] Full replacement is never confused with incremental delta.
- [ ] New runs do not automatically replace active outputs without policy approval.
- [ ] Retry policy separates transient errors, data contract errors, and `RunSpec` mismatches.
- [ ] Reconciled record counts, duplicates, sums/currencies, and partition completeness.
- [ ] Tested fault injection right before/after sink commit and source checkpoint.
- [ ] Audits/metrics/provenance cover runs, attempts, snapshots, and publication.

**Conclusion:** **Retrying the same run** continues toward completing an already-defined batch target, preserving `runId`, snapshot, policies, and output identity while potentially adding attempts. **Creating a new run** starts an independent execution with its own history and result version, even when rereading old data. In DATA_PROCESSING, separating these two cases lets you combine Java Collections, Stream API, checkpoints, idempotency, and manifests without dropping, duplicating, or silently overwriting data across retries, backfills, and distributed runs.
