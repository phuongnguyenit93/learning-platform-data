# Aggregating Results and Determining Whole-Job Completion Status

> **Chapter:** Batch Processing  
> **Module:** DATA_PROCESSING  
> **Focus:** Collecting results from independent units of work, confirming exact input scope coverage, reconciling figures, and marking the entire batch job succeeded only after outputs are safely published.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **completing a task/partition**, **processing all input**, **merging results**, **publishing output**, and **completing the entire job**.
2. Design a **job manifest** specifying snapshot, expected work units, input bounds, rule version, and acceptance criteria.
3. Use **fan-in/barriers** to wait for the exact expected result set, avoiding confusing successful message count with completed partition count.
4. Merge per-key partial aggregates accurately using **`count`/`sum`/`min`/`max`**, distinguishing valid merges from duplicate additions or invalid combinations.
5. Build a **job state machine** with `RUNNING`, `VERIFYING`, `PUBLISHING`, `SUCCEEDED`, `FAILED`, and waiting/incomplete states.
6. Use **Java 17, Collections, and the Stream API** to simulate multi-task runs, retries, duplicate reports, missing-partition checks, reconciliation, and idempotent output writes.
7. Explain requirements for **batch, micro-batch, streaming, and distributed systems**: state, windows, backpressure, retries, checkpoints, atomic commits, and recoverability.

## 1. "Finished Running" Does Not Equal "Job Succeeded"

Suppose a batch processing sales transactions splits across **three partitions** `P0`, `P1`, `P2`:

~~~text
P0: complete, revenue 45,000 VND
P1: retrying due to worker failure
P2: complete, revenue 80,000 VND
~~~

If a coordinator sees **two success reports** and builds a dashboard showing 125,000 VND, `P1` data is missing. Worse, if `P0` resends its success report after a timeout, the coordinator could **mistake two messages** for two distinct partitions.

Hence a batch job must answer **multiple independent questions**:

- **What input dataset must be processed?** Which snapshot, which files/ranges/partitions?
- **Has every unit of work truly ended?** Are any failing, retrying, pending, or canceled?
- **Do task results match the right snapshot and rule version?**
- **Do task outputs overlap?** Is there double-counting from replays?
- **Are all branches reconciled?** Accepted, invalid, duplicate, filtered, pending?
- **Does merging preserve values and units?**
- **Is final output durably persisted and consistently visible at the sink?**
- **Was success status written only after sink confirmation?**

### 1.1. Scope of the Lesson

In **DATA_PROCESSING**, a batch job typically has multiple steps:

~~~mermaid
flowchart LR
    A["Freeze input snapshot / manifest"] --> B["Split partitions"]
    B --> C1["Task P0"]
    B --> C2["Task P1"]
    B --> C3["Task P2"]
    C1 --> D["Fan-in + barrier"]
    C2 --> D
    C3 --> D
    D --> E["Reconciliation & quality checks"]
    E --> F["Staging / atomic publish"]
    F --> G["Job SUCCEEDED"]
    E -->|Failed| H["FAILED / INCOMPLETE"]
~~~

Each task may perform **normalization, filtering, transformation, deduplication, grouping, and aggregation** using Java Collections/Stream API. The coordinator does not have to collect all raw records: it can receive **partial aggregates + metadata + input coverage proof** and merge them.

**Key conclusion:** Whole-job success is **a commitment over scope, correctness, and publication**, not merely `allThreadsFinished == true`.

## 2. Distinguishing Completion Levels

| Level | Typical Condition | What It Still Does Not Prove |
| --- | --- | --- |
| **Record** | Decoded, validated, and classified | Other records in the batch are processed |
| **Task attempt** | One execution try ended | Other attempts of the same task won't duplicate output |
| **Task/partition** | One partition result accepted by coordinator | Remaining partitions are complete |
| **Stage** | All mandatory tasks of the stage present | Downstream stages or sink committed |
| **Job computation** | All partials present, merged, and reconciled | Output durably published |
| **Job end-to-end** | Output committed/verified and terminal status saved | Downstream read it, used it, or business SLA met |

### 2.1. Task Attempt Differs from Task Identity

One logical task `P1` may run multiple times:

~~~text
P1 attempt-1 → FAILED
P1 attempt-2 → SUCCEEDED
P1 attempt-3 → rerun because coordinator missed ack
~~~

**Task identity** is `P1`; **attempt identity** is a single try. The job needs **one effective logical result for P1**, never counting attempt count as partition count.

If an attempt reports success and loses connection with coordinator or sink, the task may resend. This is normal in **at-least-once** systems; the coordinator must prevent duplicate effects per task key.

### 2.2. "No Longer Running" Differs from "Accepted"

A stopped task may be:

- `SUCCEEDED`: produced valid output accepted/committed at task scope.
- `FAILED`: exhausted retries or hit a fatal error.
- `CANCELLED`: canceled on request or due to job cancellation.
- `TIMED_OUT`: missed heartbeat/deadline; requires retry decision.
- `UNKNOWN`: lost contact; result status unverified.

Never lump all of these under `finished=true` and treat them as success.

## 3. Job Manifest: Defining What "Complete" Means

A coordinator **cannot prove it received all results** without knowing upfront exactly which results are expected.

Example manifest:

~~~yaml
jobId: sales-2026-11-01-v1
inputSnapshot: snapshot-sales-2026-11-01T00:00:00Z
rulesVersion: sale-normalization-v3
currency: VND
partitioning:
  strategy: frozen-input-ranges
  expectedPartitions:
    - id: P0
      expectedRows: 4
    - id: P1
      expectedRows: 3
    - id: P2
      expectedRows: 4
qualityPolicy:
  maxInvalidRows: 2
  maxConflicts: 0
publish:
  mode: replace-versioned-snapshot
~~~

This is an **illustrative contract template**, not a mandatory config for any specific batch framework.

### 3.1. Fields Needed in Practice

| Field | Role |
| --- | --- |
| `jobId`/`runId` | Identifies one run, enabling retries and idempotent sink writes |
| `inputSnapshot` or frozen watermark | Prevents source mutations while tasks read |
| `sourceId` and file/range/partition list | Specifies exact data slice to cover |
| `expectedPartitions` | Checks completeness by **exact ID set**, not just count |
| `expectedRows`/size/checksum (if known) | Detects missed reads, wrong splits, or mutated inputs |
| `rulesVersion`, `schemaVersion` | Ensures all tasks normalize/filter identically |
| `dedupScope` and `partitionStrategy` | Clarifies whether keys can span partitions |
| `currency`, `numericUnit`, `timezone` | Prevents merging mismatched units or windows |
| `qualityPolicy` | Acceptance rules for data errors, quarantine, and conflicts |
| `outputNamespace` and publish policy | Specifies where/how one consistent final version writes |

**The manifest must be frozen before deciding completion.** If tasks dynamically spawn extra partitions mid-run, the coordinator must expand the manifest via a **controlled, versioned protocol**, never mistakenly declaring completion against an outdated list.

### 3.2. Matching Count Does Not Guarantee Matching Identity

Suppose `expectedPartitions={P0,P1,P2}`. The coordinator receives:

~~~text
P0 success
P0 success (replay)
P2 success
~~~

Three messages **are not three partitions**. The check must be:

\[
\operatorname{keys}(\text{acceptedTaskResults})
=\operatorname{expectedPartitions}
\]

with every map value verified. Checking only:

~~~java
if (messages.size() == expectedPartitions.size()) {
    publish();
}
~~~

can **miss P1 and count P0 twice**.

### 3.3. Data Completeness Is More Than Row Count

Two partitions both reading **4 rows** can still read two different sets. `expectedRows=4` catches coarse omissions yet **does not prove completeness**.

Strict pipelines combine:

1. Immutable source snapshots/ranges or pinned versions.
2. **Non-overlapping partitions covering the full scope**.
3. Input fingerprints/checksums or file IDs with ETag/length.
4. Offset tracking, transaction boundaries, and source-side row counts.
5. Cross-checking against independent snapshots/counters at the same cutoff when available.

**Never treat checksums as absolute proof of correctness** without knowing the hash algorithm and hashed scope. Hashes detect alterations within algorithmic guarantees; they do not replace business contracts.

## 4. Fan-Out, Fan-In, and Completion Barriers

**Fan-out** splits a large job into parts. **Fan-in** gathers results into one or more aggregation tiers. A **barrier** blocks downstream steps from publishing success until prerequisites pass.

~~~mermaid
flowchart TD
    A["Manifest: P0, P1, P2"] --> B["Fan-out"]
    B --> P0["P0: SUCCEEDED"]
    B --> P1["P1: attempt 1 FAILED → retry"]
    B --> P2["P2: SUCCEEDED"]
    P0 --> R["Registry keyed by partitionId"]
    P1 --> R
    P2 --> R
    R --> C{"Exact set P0,P1,P2?"}
    C -->|Not yet| W["WAITING / RETRY"]
    C -->|Complete| V["MERGE + VERIFY"]
    V --> D{"Counts, quality, totals OK?"}
    D -->|No| F["FAILED / NEEDS_RECONCILIATION"]
    D -->|Yes| S["PUBLISH → VERIFY → SUCCEEDED"]
~~~

### 4.1. Four Requirements of a Sound Barrier

1. **Completeness:** Every expected `partitionId` is present.
2. **Validity:** Each partition carries valid output for the exact `jobId`, snapshot, schema, and rule version.
3. **Uniqueness:** No partition contributes more than once due to retries/duplicate reports.
4. **Durability:** Accepted results survive coordinator crashes or can be accurately recovered/replayed.

If any unit stays `PENDING`, the barrier is **not cleared**. If a task fails unrecoverably and the contract mandates full input, the job becomes `FAILED` or `INCOMPLETE`, never `SUCCEEDED`.

### 4.2. When Is Publishing Partial Output Acceptable?

Yes, if outputs are **explicitly labeled**:

- `PROVISIONAL`: temporary result subject to change.
- `PARTIAL`: covers only an enumerated subset of partitions.
- `FINAL`: satisfies full scope and finalization rules per contract.

For instance, an operational monitoring dashboard might show `P0+P2=125,000 VND` while running, **provided it explicitly displays `P1 missing`** and is never substituted for final revenue reporting.

## 5. Merging Partial Aggregates Without Double-Counting

Suppose each task finished normalization, validation, and scoped dedup and emitted a partial:

~~~text
Partition P0:
  PEN  events=2, units=5, revenue=25,000 VND
  BOOK events=1, units=1, revenue=20,000 VND

Partition P1:
  PEN  events=1, units=1, revenue=5,000 VND
  BOOK events=1, units=2, revenue=40,000 VND

Partition P2:
  BOOK events=1, units=1, revenue=20,000 VND
  USB  events=1, units=2, revenue=60,000 VND
~~~

Correct fan-in:

| SKU | Events | Total Units | Revenue |
| --- | ---: | ---: | ---: |
| BOOK | 3 | 4 | **80,000 VND** |
| PEN | 3 | 6 | **30,000 VND** |
| USB | 1 | 2 | **60,000 VND** |
| **Total** | **7** | **12** | **170,000 VND** |

### 5.1. Merge Operations Suitable for `count` and `sum`

State per SKU:

\[
S=(events,units,revenueVnd)
\]

Two partials \(A\) and \(B\) merge as:

\[
A\oplus B
=(A.events+B.events,\;
  A.units+B.units,\;
  A.revenue+B.revenue)
\]

Use `Math.addExact` to catch overflow:

~~~java
record Metric(long events, long units, long revenueVnd) {
    Metric plus(Metric other) {
        return new Metric(
            Math.addExact(events, other.events),
            Math.addExact(units, other.units),
            Math.addExact(revenueVnd, other.revenueVnd)
        );
    }
}
~~~

When `events`, `units`, and `revenue` are non-negative contributions in matching units, addition is associative/commutative and suits fan-in. **Overflow checks must also run during partial merges**, not just inside each task.

### 5.2. Prerequisite: Non-Overlapping Data Slices

Associativity of addition **does not stop duplicate additions**. Two workers both processing `E-01` and adding 10,000 VND inflate totals to 20,000 VND even though both partials look locally valid.

At least one condition must hold:

- Source ranges are designed non-overlapping, guaranteeing one logical event appears once.
- **Partition by dedup key**, ensuring all replays of an `eventId` route to one consistent stateful slice.
- Global dedup prior to fan-in, or an equivalent idempotency mechanism covering the whole scope.

**Never assume** a per-task `Set<eventId>` automatically deduplicates **across partitions**.

### 5.3. Aggregates That Must Not Merge Naively

| Metric | Correct Merge | Mistake to Avoid |
| --- | --- | --- |
| `count` | Add counts | Counting retried reports twice |
| `sum` | Add same-unit sums with overflow checks | Summing overlapping data |
| `min/max` | Merge `min`/`max`, handle empty groups | Treating 0 as min of an empty group |
| `average` | Merge `(sum,count)` then divide | Taking unweighted mean of averages |
| `p95/p99` | Merge raw data or compatible histograms/sketches | Averaging per-task p95s |
| Distinct count | Union key sets or valid sketches | Summing per-partition distinct counts when keys can repeat |
| Top-k | Merge candidates with exact algorithm | Merging top-k lists blindly when ties/filters apply |
| `SET/ADD` state | Process by business order/version | Treating as order-independent addition |

## 6. Reconciling Before Publishing Results

Do not check only the final `sumBySku`. Verify **record counts** and **classification branches**.

### 6.1. Per-Partition Classification Invariant

When every input row gets classified into exactly one branch:

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}+
N_{\mathrm{filtered}}+
N_{\mathrm{pending}}
\]

Unused branches equal 0. The practice example below uses `ACCEPTED`, `DUPLICATE`, `INVALID`, `CONFLICT` and **has no** `FILTERED` or `PENDING`.

### 6.2. Whole-Job Invariants

When partitions cover non-overlapping ranges:

\[
N_{\mathrm{job-input}}=\sum_{p\in P}N_{\mathrm{input}}(p)
\]

\[
N_{\mathrm{job-accepted}}=\sum_{p\in P}N_{\mathrm{accepted}}(p)
\]

\[
Revenue_{\mathrm{job}}=
\sum_{sku}\sum_{p\in P}Revenue_{p,sku}
\]

**These equations must evaluate on the same manifest/snapshot.** If `P1` is missing, the visible sum is only **partial**, even if every addition is accurate.

### 6.3. Reconciliation Example with 11 Deliveries

| Partition | Input | Accepted | Duplicate | Invalid | Conflict | Revenue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | 4 | 3 | 1 | 0 | 0 | 45,000 VND |
| P1 | 3 | 2 | 0 | 1 | 0 | 45,000 VND |
| P2 | 4 | 2 | 1 | 1 | 0 | 80,000 VND |
| **Whole job** | **11** | **7** | **2** | **2** | **0** | **170,000 VND** |

Reconciliation:

\[
11=7_{\mathrm{accepted}}+
2_{\mathrm{duplicate}}+
2_{\mathrm{invalid}}+
0_{\mathrm{conflict}}
\]

Yet **11 = 7 + 2 + 2** still fails to prove **source** completeness if the manifest was wrong, a range skipped, or two ranges overlapped. Pair it with **coverage** and **independent reconciliation**.

### 6.4. Quality Policy: Which Errors Are Tolerated?

Example illustrative acceptance contract:

- `invalid <= 2` provided **each invalid row is durably persisted/logged in quarantine per real operational workflow**.
- `conflict == 0`.
- **Zero pending tasks, zero missing partitions**.
- Aggregations free of overflow.
- Output committed and verified.

This is a **business policy choice**, not a universal rule that every batch with at most two bad rows succeeds. Financial accounting reports requiring 100% completeness may set `maxInvalid=0` or use a distinct **COMPLETED_WITH_REJECTIONS** status; never hide dropped data behind `SUCCEEDED`.

## 7. Whole-Job State Machine

A state machine removes the ambiguity of a single `done` boolean.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: Manifest frozen
    RUNNING --> WAITING_RETRY: Task transient failure
    WAITING_RETRY --> RUNNING: Retry scheduled
    RUNNING --> VERIFYING: All task results received
    VERIFYING --> PUBLISHING: Merge & reconciliation pass
    VERIFYING --> FAILED: Manifest/conflict/policy violation
    PUBLISHING --> SUCCEEDED: Sink commit & verification
    PUBLISHING --> RECOVERING: Publish commit outcome unknown
    RECOVERING --> PUBLISHING: Write state reconciled
    RUNNING --> FAILED: Unrecoverable error
    WAITING_RETRY --> FAILED: Retry budget exhausted
    RUNNING --> CANCELLED: Intentional cancellation
    FAILED --> [*]
    CANCELLED --> [*]
    SUCCEEDED --> [*]
~~~

### 7.1. Meaning of Each State

| State | Condition | May Report Job Succeeded? |
| --- | --- | --- |
| `CREATED` | Job/manifest created | No |
| `RUNNING` | Tasks executing or awaiting reports | No |
| `WAITING_RETRY` | Transient error, retry budget remaining | No |
| `VERIFYING` | All logical reports arrived; merging and reconciling | No |
| `PUBLISHING` | Staging/writing final output | No |
| `RECOVERING` | Commit outcome unknown or recovering post-crash | No |
| `SUCCEEDED` | Full coverage, quality pass, sink commit/readback per contract | **Yes** |
| `FAILED` | Mandatory condition violated or recovery exhausted | No |
| `CANCELLED` | Canceled on request; may require staging cleanup | No |

**Never set `SUCCEEDED` when `lastTaskFinished=true` and write the sink afterward.** If the sink fails afterward, the published job status is a lie.

### 7.2. Terminal State Must Be Durable

When the coordinator process restarts, it must know:

- Which manifest/`runId` was executing.
- Which task results were accepted.
- Which attempts failed and how many retries remain.
- Which partial aggregates were persisted in staging.
- Whether publish may already have committed, and current sink state.
- Whether the job is already in a terminal state.

Keeping everything in one process's `HashMap` is **insufficient** for production. In the Java code below, RAM structures illustrate **decision rules** only.

## 8. Retries, Duplicate Reports, and Speculative Execution

### 8.1. Retries Can Produce Multiple Reports from the Same Task

A task may succeed while its acknowledgment gets lost:

~~~mermaid
sequenceDiagram
    participant W as Worker P0
    participant C as Coordinator
    participant S as Staging/Sink
    W->>C: Result P0, attempt 1
    C->>C: Accept under key P0
    C-->>W: ACK lost
    W->>C: Resend Result P0
    C->>C: P0 already present, compare content
    C-->>W: REPLAY_IGNORED
    Note over C: P0 contributes exactly once
~~~

Coordinators store `Map<partitionId, acceptedResult>` rather than `List<allReports>`.

### 8.2. Two Successful Attempts with Different Data

Suppose `P0 attempt 1` reports revenue **45,000 VND**, while `P0 attempt 2` reports **46,000 VND**. If both supposedly ran on the same snapshot, schema, and rules:

- Never silently **add** them to get 91,000 VND.
- Never arbitrarily take the newer attempt and ignore the discrepancy.
- Flag **CONFLICTING_RESULT**, block publication, and reconcile/recompute per contract.

Discrepancies often stem from unsnapshotted inputs, unseeded randomness, wall clocks, order dependencies, mutated config, or bugs. This signals **non-reproducibility**, not merely a scheduling hiccup.

### 8.3. Speculative Execution

Systems may intentionally run multiple attempts of one task to mitigate stragglers. Therefore:

- Each attempt writes to its own **staging namespace**.
- The coordinator picks/commits **one logical result** per task.
- Verify result equivalence when reproducibility is required.
- Never allow multiple attempts to append straight into the same final aggregate without transactions/idempotency.

Using **attempt ID** as the unique key of a final aggregate has the wrong scope: multiple valid attempts of one task still represent **one unit of work**.

## 9. Publishing Output: Staging, Atomic Commit, and Idempotency

### 9.1. Why Merging Alone Is Not Complete

Coordinator memory may hold the exact right totals, yet:

- The sink has not received the data.
- The sink received only **part** of the SKUs.
- The sink received everything yet the ACK was lost.
- The job restarts and reruns the publish step.
- Downstream observes files/tables mid-write.

**End-to-end completion** requires a well-scoped write protocol.

### 9.2. Stage-Then-Commit Pattern

~~~mermaid
flowchart TD
    A["All partitions + VERIFY PASS"] --> B["Write temp artifacts per runId"]
    B --> C["Verify counts/checksums/schema"]
    C --> D{"Atomic publish or commit marker?"}
    D -->|Not yet| E["RETRY/RECOVER, not SUCCEEDED"]
    D -->|Committed| F["Read back publish state / metadata"]
    F --> G["Persist terminal SUCCEEDED"]
~~~

Depending on the storage engine:

- In a DB, use a **transaction**, staging table, upsert under `(jobId,version)`, and commit.
- In object storage, write immutable artifacts then **publish a manifest/commit marker** or version pointer; never assume multiple files rename atomically together.
- On a message queue, emit a **versioned snapshot with `jobId/version`** so downstream upserts instead of summing snapshots like deltas.
- In batch engines with an **output committer**, obey the committer's true guarantees under task retries/speculation.

**A `.done` file is trustworthy only with a real backing protocol:** it must be created after all mandatory artifacts commit and remain verifiable; writing `.done` prematurely does not make missing output right.

### 9.3. Idempotent Sink

If the same `jobId` republishes after a lost ACK, the sink should:

1. Recognize the existing equivalent version and **add no duplicate effect**.
2. Raise a **conflict** if the same job/version key carries different contents.
3. Report success only once the expected artifact/record is verifiable.

Example of snapshot overwrite:

~~~text
key = (jobId, reportVersion)
value = {BOOK=80,000, PEN=30,000, USB=60,000}
~~~

Unlike:

~~~text
APPEND revenueDelta=170,000 (each retry adds another 170,000)
~~~

**Snapshots and deltas are not interchangeable** unless downstream understands the protocol.

### 9.4. Crash After Commit Before Saving SUCCEEDED

If the sink committed output while the coordinator crashed before persisting terminal state:

- Never **guess publish failed** and append the whole total again.
- Nor guess publish succeeded without evidence.
- The coordinator reads back `jobId/reportVersion` from the sink or checks transaction/commit markers.
- Only after verifying exact output does it persist `SUCCEEDED`; if still unknown, stay in `RECOVERING`.

## 10. Hands-On: Revenue Job Split into Three Partitions

**Example assumptions:** input is already decoded into Java records; a frozen snapshot is explicitly split into three manifested partitions. Every occurrence of the **same `eventId`** in this set resides in the same partition, so local per-ID dedup suffices for **this illustrative dataset**. In real distributed data, verify partitioning strategy or apply global dedup.

### 10.1. Source Data

| Partition | Row | Event ID | SKU | Quantity | Unit price VND | Classification |
| --- | --- | --- | --- | ---: | ---: | --- |
| P0 | R-01 | E-01 | ` pen ` | 2 | 5,000 | ACCEPTED |
| P0 | R-02 | E-02 | BOOK | 1 | 20,000 | ACCEPTED |
| P0 | R-03 | E-03 | PEN | 3 | 5,000 | ACCEPTED |
| P0 | R-04 | E-02 | BOOK | 1 | 20,000 | DUPLICATE |
| P1 | R-05 | E-04 | BOOK | 2 | 20,000 | ACCEPTED |
| P1 | R-06 | E-05 | PEN | 1 | 5,000 | ACCEPTED |
| P1 | R-07 | E-06 | PEN | **−1** | 5,000 | INVALID |
| P2 | R-08 | E-07 | BOOK | 1 | 20,000 | ACCEPTED |
| P2 | R-09 | E-08 | USB | 2 | 30,000 | ACCEPTED |
| P2 | R-10 | E-09 | BOOK | **0** | 20,000 | INVALID |
| P2 | R-11 | E-08 | USB | 2 | 30,000 | DUPLICATE |

`sku` is trimmed and uppercased with `Locale.ROOT`; `quantity` and `unitPriceVnd` must be positive. `eventId` is trimmed and case-sensitive. Amounts are **integer VND**.

### 10.2. Task Timeline

~~~text
P0 attempt 1 → SUCCEEDED, sent result
P2 attempt 1 → SUCCEEDED, sent result
P1 attempt 1 → FAILED, no accepted result yet
Coordinator → WAITING (missing P1)
P1 attempt 2 → SUCCEEDED, sent result
P0 attempt 2 → resent equivalent payload (retry report)
Coordinator → ignored P0 retry, still only 3 partitions
Coordinator → MERGE → VERIFY → PUBLISH → SUCCEEDED
~~~

### 10.3. Expected Output

~~~text
input=11 accepted=7 duplicate=2 invalid=2 conflict=0
BOOK=80000 VND
PEN=30000 VND
USB=60000 VND
grandTotal=170000 VND
~~~

In this learning model, we **accept 2 invalid rows with explicit counts**. A production system must have durable quarantine/auditing if policy permits completing with rejected records.

## 11. Java 17: Coordinator Waiting for All Tasks, Merging, Verifying, and Publishing

The program uses:

- `record Row`, `Payload`, `Metric`, `PartitionResult`, `JobManifest`, `FinalReport`.
- Simulated workers processing lists with `Collections` and `Math.*Exact` overflow checks.
- `Coordinator` storing **one report per partition ID**.
- `sameContent(...)` ignoring **attempt number** while enforcing equivalent payload under the same snapshot.
- `prepare()` enforcing the **exact partition set** and quality gates.
- `InMemorySink` illustrating idempotent `jobId`-keyed writes and readback checks.
- `Collectors` and the `Stream API` for reconciliation sums.

**Important limitation:** This is an **in-RAM simulation**. `InMemorySink` is not durable, and `JobManifest` in code checks only `snapshotId` and `expectedRows`, not byte-level source checksums. This lesson teaches **completion criteria**, not transactional exactly-once guarantees of a framework.

### 11.1. Complete Source Code

Save as **BatchJobCompletionDemo.java**, using **Java 17 or newer**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class BatchJobCompletionDemo {
    record Row(
        String rowId, String eventId, String sku,
        long quantity, long unitPriceVnd
    ) {}

    record Payload(String sku, long quantity, long unitPriceVnd) {}

    record Metric(long events, long units, long revenueVnd) {
        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(events, other.events),
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd)
            );
        }
    }

    record PartitionResult(
        String partitionId, String snapshotId, int attempt,
        long inputRows, long accepted, long duplicates,
        long invalid, long conflicts,
        Map<String, Metric> bySku
    ) {
        PartitionResult {
            bySku = Map.copyOf(bySku);
        }

        long classifiedRows() {
            return Math.addExact(
                Math.addExact(accepted, duplicates),
                Math.addExact(invalid, conflicts)
            );
        }

        // Two attempts of same partition and snapshot must match payload.
        boolean sameContent(PartitionResult other) {
            return other != null
                && partitionId.equals(other.partitionId())
                && snapshotId.equals(other.snapshotId())
                && inputRows == other.inputRows
                && accepted == other.accepted
                && duplicates == other.duplicates
                && invalid == other.invalid
                && conflicts == other.conflicts
                && bySku.equals(other.bySku);
        }
    }

    record JobManifest(
        String jobId, String snapshotId,
        Map<String, Integer> expectedRows
    ) {
        JobManifest {
            expectedRows = Map.copyOf(expectedRows);
        }
    }

    record FinalReport(
        String jobId, String snapshotId,
        long inputRows, long accepted, long duplicates,
        long invalid, long conflicts,
        Map<String, Metric> bySku,
        long grandTotalVnd
    ) {
        FinalReport {
            bySku = Map.copyOf(bySku);
        }
    }

    enum Receipt { RECORDED, REPLAY_IGNORED }
    enum JobStatus { RUNNING, READY_TO_PUBLISH, SUCCEEDED }

    static String canonicalSku(String raw) {
        return raw == null ? null :
            raw.trim().toUpperCase(Locale.ROOT);
    }

    // A worker processes ONLY its assigned partition data.
    static PartitionResult processPartition(
        String partitionId, String snapshotId, int attempt,
        List<Row> rows
    ) {
        Map<String, Payload> firstById = new HashMap<>();
        Map<String, Metric> metrics = new TreeMap<>();
        long accepted = 0L;
        long duplicates = 0L;
        long invalid = 0L;
        long conflicts = 0L;

        for (Row row : rows) {
            if (row == null || row.eventId() == null
                || row.eventId().isBlank()) {
                invalid++;
                continue;
            }
            String eventId = row.eventId().trim();
            String sku = canonicalSku(row.sku());
            if (sku == null
                || !Set.of("PEN", "BOOK", "USB").contains(sku)
                || row.quantity() <= 0L
                || row.unitPriceVnd() <= 0L) {
                invalid++;
                continue;
            }

            long amount;
            try {
                amount = Math.multiplyExact(
                    row.quantity(), row.unitPriceVnd());
            } catch (ArithmeticException ex) {
                invalid++;
                continue;
            }

            Payload payload = new Payload(
                sku, row.quantity(), row.unitPriceVnd());
            Payload first = firstById.putIfAbsent(eventId, payload);
            if (first != null) {
                if (first.equals(payload)) duplicates++;
                else conflicts++;
                continue;
            }

            Metric contribution = new Metric(
                1L, row.quantity(), amount);
            metrics.merge(sku, contribution, Metric::plus);
            accepted = Math.addExact(accepted, 1L);
        }

        return new PartitionResult(
            partitionId, snapshotId, attempt,
            rows.size(), accepted, duplicates,
            invalid, conflicts, metrics);
    }

    static final class Coordinator {
        private final JobManifest manifest;
        private final Map<String, PartitionResult> accepted =
            new HashMap<>();
        private JobStatus status = JobStatus.RUNNING;

        Coordinator(JobManifest manifest) {
            this.manifest = manifest;
        }

        Receipt receive(PartitionResult report) {
            if (status != JobStatus.RUNNING) {
                throw new IllegalStateException(
                    "JOB_NOT_ACCEPTING_REPORTS");
            }
            Integer expected = manifest.expectedRows()
                .get(report.partitionId());
            if (expected == null) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_PARTITION");
            }
            if (!manifest.snapshotId().equals(report.snapshotId())) {
                throw new IllegalArgumentException(
                    "SNAPSHOT_MISMATCH");
            }
            if (report.inputRows() != expected.longValue()
                || report.classifiedRows() != report.inputRows()) {
                throw new IllegalArgumentException(
                    "PARTITION_RECONCILIATION_FAILED");
            }

            PartitionResult previous =
                accepted.get(report.partitionId());
            if (previous != null) {
                if (!previous.sameContent(report)) {
                    throw new IllegalStateException(
                        "CONFLICTING_PARTITION_RESULT");
                }
                return Receipt.REPLAY_IGNORED;
            }
            accepted.put(report.partitionId(), report);
            return Receipt.RECORDED;
        }

        Set<String> missingPartitions() {
            Set<String> missing = new TreeSet<>(
                manifest.expectedRows().keySet());
            missing.removeAll(accepted.keySet());
            return missing;
        }

        boolean hasAllPartitions() {
            return accepted.keySet().equals(
                manifest.expectedRows().keySet());
        }

        FinalReport prepare() {
            if (status != JobStatus.RUNNING
                || !hasAllPartitions()) {
                throw new IllegalStateException(
                    "JOB_INCOMPLETE");
            }

            long input = 0L;
            long acceptedRows = 0L;
            long duplicates = 0L;
            long invalid = 0L;
            long conflicts = 0L;
            Map<String, Metric> merged = new TreeMap<>();

            // Pin order for reproducible logging and merging.
            for (String partitionId :
                    new TreeSet<>(accepted.keySet())) {
                PartitionResult r = accepted.get(partitionId);
                input = Math.addExact(input, r.inputRows());
                acceptedRows = Math.addExact(
                    acceptedRows, r.accepted());
                duplicates = Math.addExact(
                    duplicates, r.duplicates());
                invalid = Math.addExact(invalid, r.invalid());
                conflicts = Math.addExact(
                    conflicts, r.conflicts());

                r.bySku().forEach((sku, metric) ->
                    merged.merge(sku, metric, Metric::plus));
            }

            long classified = Math.addExact(
                Math.addExact(acceptedRows, duplicates),
                Math.addExact(invalid, conflicts)
            );
            if (classified != input) {
                throw new IllegalStateException(
                    "JOB_COUNT_MISMATCH");
            }

            // Policy demo: allow at most 2 invalid, zero conflicts.
            // Production must persist quarantine durably.
            if (invalid > 2L || conflicts > 0L) {
                throw new IllegalStateException(
                    "QUALITY_GATE_FAILED");
            }

            long metricEvents = merged.values().stream()
                .map(Metric::events)
                .reduce(0L, Math::addExact);
            if (metricEvents != acceptedRows) {
                throw new IllegalStateException(
                    "ACCEPTED_METRIC_MISMATCH");
            }

            long grandTotal = merged.values().stream()
                .map(Metric::revenueVnd)
                .reduce(0L, Math::addExact);

            FinalReport result = new FinalReport(
                manifest.jobId(), manifest.snapshotId(),
                input, acceptedRows, duplicates,
                invalid, conflicts, merged, grandTotal);
            status = JobStatus.READY_TO_PUBLISH;
            return result;
        }

        void publish(
            FinalReport report, InMemorySink sink
        ) {
            if (status != JobStatus.READY_TO_PUBLISH) {
                throw new IllegalStateException(
                    "JOB_NOT_READY_TO_PUBLISH");
            }
            sink.publishIdempotently(report);
            if (!report.equals(sink.read(report.jobId()))) {
                throw new IllegalStateException(
                    "PUBLISH_READBACK_MISMATCH");
            }
            status = JobStatus.SUCCEEDED;
        }

        JobStatus status() { return status; }
    }

    // In-RAM sink SIMULATION, NO real durability/transactions.
    static final class InMemorySink {
        private final Map<String, FinalReport> reports =
            new HashMap<>();

        void publishIdempotently(FinalReport report) {
            FinalReport previous = reports.putIfAbsent(
                report.jobId(), report);
            if (previous != null && !previous.equals(report)) {
                throw new IllegalStateException(
                    "PUBLISH_CONFLICT");
            }
        }

        FinalReport read(String jobId) {
            return reports.get(jobId);
        }
    }

    static Row e(
        String rowId, String eventId, String sku,
        long quantity, long price
    ) {
        return new Row(rowId, eventId, sku, quantity, price);
    }

    public static void main(String[] args) {
        List<Row> p0 = List.of(
            e("R-01", "E-01", " pen ", 2, 5_000),
            e("R-02", "E-02", "BOOK", 1, 20_000),
            e("R-03", "E-03", "PEN", 3, 5_000),
            e("R-04", "E-02", "BOOK", 1, 20_000)
        );
        List<Row> p1 = List.of(
            e("R-05", "E-04", "BOOK", 2, 20_000),
            e("R-06", "E-05", "PEN", 1, 5_000),
            e("R-07", "E-06", "PEN", -1, 5_000)
        );
        List<Row> p2 = List.of(
            e("R-08", "E-07", "BOOK", 1, 20_000),
            e("R-09", "E-08", "USB", 2, 30_000),
            e("R-10", "E-09", "BOOK", 0, 20_000),
            e("R-11", "E-08", "USB", 2, 30_000)
        );

        JobManifest manifest = new JobManifest(
            "sales-2026-11-01-v1", "snapshot-v1",
            Map.of("P0", 4, "P1", 3, "P2", 4)
        );
        Coordinator coordinator = new Coordinator(manifest);

        System.out.println("P0=" + coordinator.receive(
            processPartition("P0", manifest.snapshotId(), 1, p0)));
        System.out.println("P2=" + coordinator.receive(
            processPartition("P2", manifest.snapshotId(), 1, p2)));

        // P1 worker fails before producing an accepted result.
        System.out.println("P1 attempt1=FAILED_SIMULATED");
        System.out.println(
            "missingBeforeRetry=" + coordinator.missingPartitions());

        boolean incompleteRejected = false;
        try {
            coordinator.prepare();
        } catch (IllegalStateException ex) {
            incompleteRejected =
                "JOB_INCOMPLETE".equals(ex.getMessage());
        }
        if (!incompleteRejected) {
            throw new IllegalStateException(
                "EARLY_COMPLETION_NOT_BLOCKED");
        }

        System.out.println("P1 attempt2=" + coordinator.receive(
            processPartition("P1", manifest.snapshotId(), 2, p1)));
        System.out.println("P0 retry=" + coordinator.receive(
            processPartition("P0", manifest.snapshotId(), 2, p0)));

        FinalReport result = coordinator.prepare();
        InMemorySink sink = new InMemorySink();
        coordinator.publish(result, sink);
        sink.publishIdempotently(result); // Test replay publish.

        Map<String, Metric> expected = Map.of(
            "BOOK", new Metric(3, 4, 80_000),
            "PEN", new Metric(3, 6, 30_000),
            "USB", new Metric(1, 2, 60_000)
        );
        if (coordinator.status() != JobStatus.SUCCEEDED
            || result.inputRows() != 11
            || result.accepted() != 7
            || result.duplicates() != 2
            || result.invalid() != 2
            || result.conflicts() != 0
            || !result.bySku().equals(expected)
            || result.grandTotalVnd() != 170_000
            || !coordinator.missingPartitions().isEmpty()) {
            throw new IllegalStateException(
                "FINAL_RECONCILIATION_FAILED");
        }

        System.out.printf(
            Locale.ROOT,
            "input=%d accepted=%d duplicate=%d"
                + " invalid=%d conflict=%d%n",
            result.inputRows(), result.accepted(),
            result.duplicates(), result.invalid(),
            result.conflicts());
        result.bySku().entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                Locale.ROOT, "%s=%d VND%n",
                entry.getKey(), entry.getValue().revenueVnd()));
        System.out.printf(
            Locale.ROOT, "grandTotal=%d VND%n",
            result.grandTotalVnd());
        System.out.println("jobStatus=" + coordinator.status());
        System.out.println("sinkReadback=PASS");
    }
}
~~~

Run:

~~~bash
javac BatchJobCompletionDemo.java
java BatchJobCompletionDemo
~~~

Expected output:

~~~text
P0=RECORDED
P2=RECORDED
P1 attempt1=FAILED_SIMULATED
missingBeforeRetry=[P1]
P1 attempt2=RECORDED
P0 retry=REPLAY_IGNORED
input=11 accepted=7 duplicate=2 invalid=2 conflict=0
BOOK=80000 VND
PEN=30000 VND
USB=60000 VND
grandTotal=170000 VND
jobStatus=SUCCEEDED
sinkReadback=PASS
~~~

### 11.2. Why Are Completion Checks in the Example Properly Scoped?

| Component | Rule | What Breaks If Omitted? |
| --- | --- | --- |
| `JobManifest` | Pins `P0/P1/P2`, snapshot, and row counts | No way to tell if input is complete |
| `receive` | Accepts only partitions in manifest with matching snapshot | Results from two runs could mix |
| `sameContent` | Retrying same task must match prior payload | Double-adding or picking wrong value |
| `missingPartitions` | Set difference expected − accepted | Confusing report count with task count |
| `classifiedRows` | Every task input goes to one branch | Dropping rows during filter/parse |
| `prepare` | Runs only when all tasks pass quality checks | Emitting partial output as final report |
| `Math.addExact` | Checks total additions | Overflow corrupting reports |
| `publishIdempotently` | Same `jobId` never double-appends | Retries doubling revenue |
| `readback` | Sets `SUCCEEDED` only after sink verification | Reporting success on incomplete writes |

**Two things not simulated in code** yet mandatory in practice:

1. `expectedRows` and `snapshotId` do not prove input is truly immutable or non-overlapping. You need coverage/range/file fingerprints and cross-partition dedup policies.
2. There are no **transactions, durable checkpoints, or crash recovery**. `publishIdempotently()` here guards only inside an in-RAM `HashMap`; it does not guarantee persistence across process restarts.

### 11.3. Why Not Edit the Code to "Skip P1"?

If you drop P1 while still marking `SUCCEEDED`, the sum is:

\[
45000+80000=125000\ \text{VND}
\]

versus the true total **170,000 VND**, short by **45,000 VND**. The system may expose 125,000 VND only as a **partial** result explicitly stating `missingPartitions=["P1"]`, never pretending it is final.

## 12. Special Terminal States

### 12.1. Is `SUCCEEDED_WITH_REJECTIONS` Needed?

It can be useful when the business wants to distinguish:

- Batch finished technically with **accepted quarantine records**.
- Batch finished with **every record processed as expected**.
- Batch **partially completed** missing mandatory partitions.

The lesson example allows `invalid=2` under the quality policy. Without persistent quarantine/auditing, never claim full quality compliance just because two invalid rows were counted in RAM.

A design may adopt `SUCCEEDED_WITH_REJECTIONS` or keep `SUCCEEDED` with `qualityStatus=ACCEPTED_REJECTIONS` and explicit counts. The chosen convention must be **consistent across scheduler, dashboards, and consumers**.

### 12.2. Job Failed After Writing Partial Outputs

If workers wrote partial outputs before the job failed:

- Clean staging by `runId`, or retain in a controlled manner for investigation.
- Block downstream from reading staging as final.
- Record failure state with reason, task ID, attempt ID, and source range.
- On rerun, use an appropriate `runId`/version so fresh outputs do not mix with stale ones.
- If the product supports **resume**, verify partials match the exact snapshot/rule version and remain intact.

Never blindly purge data required for forensics/reconciliation if the system has audit requirements.

### 12.3. Timeout Does Not Guarantee Task Failure

A worker may be slow, drop heartbeats, or face network partitions while still processing. The coordinator needs **leases, attempt fencing, or tokens** so two attempts cannot both publish final outputs. Expired attempts must be rejected at critical write boundaries.

## 13. Distinguishing Batch Jobs from Micro-Batch and Streaming

### 13.1. Finite Batch

A batch has a **closed input dataset**, making completion well-defined:

1. Manifest freezes source scope.
2. Every mandatory task finishes.
3. Fan-in/merge and reconciliation complete.
4. Output commits.
5. Terminal status is persisted.

If the source is mutable, first create a **snapshot or consistent query point**; otherwise two tasks running at different times read two different data versions.

### 13.2. Micro-Batch

Micro-batches process sequential offset ranges or event-time windows:

~~~text
micro-batch #41 → complete → committed offset 1200
micro-batch #42 → retrying → not yet committed
micro-batch #43 → must not blindly overwrite #42's state
~~~

Each micro-batch can use the same manifest/barrier/publish protocol as a tiny batch. Still, you must:

- Pin offset marks or window bounds for each micro-batch.
- Coordinate **state/checkpoint + sink** so retries never double-count contributions.
- Ensure commit marks never advance past unpersisted data.
- For out-of-order micro-batches, define explicit update/version rules.

### 13.3. Unbounded Streaming

An **unending stream** cannot wait for "all records of the stream" to mark a job completed like batch. Instead, completion is signaled **per window, checkpoint, or source mark**.

| Aspect | Batch | Streaming |
| --- | --- | --- |
| Dataset | Closed at defined snapshot/range | Continuously receiving new events |
| Barrier | All tasks/partitions of the job | Barriers per epoch/checkpoint/window |
| Final output | After processing full scope | Per watermark/allowed lateness or versioned snapshot |
| State | Usually finite within batch | Needs TTL/retention and state backend |
| Retry | Rerun task/job | Replay from checkpoint/offset |
| Completion | Terminal job | No stream-wide terminal state unless intentionally stopped |

**Watermarks do not prove absolutely that old data will stop arriving.** When business rules permit late events, a window already marked `FINAL` may need correction/backfill rules; "finality" requires an explicit contract.

### 13.4. Distributed Batch

On a multi-node cluster, the coordinator must:

- Identify logical tasks even when attempts reschedule across nodes.
- Accept results only with valid **epoch/fencing tokens** when needed.
- Persist coordinator/manifest state durably so leader failover does not forget finished tasks.
- Merge partials by key and rule version without state double-counting.
- Cap **concurrent tasks**, staging sizes, and fan-in buffers.
- Monitor lost workers, stragglers, skew/hot partitions, and commit latency.

**Do not mistake single-JVM `parallelStream()` for a full distributed system.** The Java Stream API processes collections, yet **does not provide task schedulers, distributed checkpoints, retries, object-storage committers, or leader election**.

## 14. Memory, Backpressure, and Performance During Result Merging

### 14.1. Fan-In Can Be a Bottleneck

Suppose 500 workers simultaneously emit partial aggregates holding millions of SKUs. If the coordinator reads and holds everything as `List<Event>`, memory explodes.

Choose suitable representations:

- Transmit only **needed partial state** (`count`, `units`, `revenue`) instead of raw rows when the contract allows.
- Write large partials to staging/stores and have the coordinator read in chunks.
- Merge each task into the accumulator **only after its unique acceptance**, never merging every retry.
- Use **hierarchical multi-tier fan-in** with per-tier manifests when worker counts are huge.
- Record metadata like counts, schemas, checksums, min/max, and lineage for verification.

**Do not incrementally merge into a publishable final output** while the job can still fail without clean rollback/versioning.

### 14.2. Estimating Merge Memory

With \(K\) groups each taking \(B\) bytes for key/accumulator/index, merge state memory is roughly:

\[
M_{\mathrm{merge}}\approx K\times B + M_{\mathrm{overhead}}
\]

This is only an **estimate**: with `HashMap`, `TreeMap`, `String`, object headers, GC, and buffers, actual byte usage varies by JVM and workload.

If a single SKU is extremely hot, the bottleneck may be **update throughput on one key** rather than total group count K. Measure branch contention, locks, I/O, and work-unit sizing instead of blindly raising heap.

### 14.3. Backpressure and Retry Bounds

When the sink or coordinator falls behind:

- Cap task results queued for merging.
- Use durable queues or quota-bounded staging if needed.
- Throttle concurrent tasks/attempts instead of spawning unbounded retries.
- Apply intentional backoff and deadlines.
- Never drop completed task reports to shed load while still marking the job succeeded.
- Monitor log/source retention if reads must pause.

**Compute errors cannot be fixed by retrying**—for instance, an overflowed aggregate or malformed source schema requires fixing the data, rules, or numeric types under proper authority.

## 15. Testing Completion and Failure Modes

### 15.1. Minimum Test Suite

| Scenario | Expected Behavior |
| --- | --- |
| No tasks in manifest | Dedicated **empty job** policy; never assume automatic success |
| Zero reports received yet | `RUNNING`, all partitions missing |
| Received P0 and P2, missing P1 | Blocked from final `prepare/publish` |
| P0 sent twice with identical content | `REPLAY_IGNORED`, counts/revenue unchanged |
| P0 resent with differing revenue | `CONFLICTING_PARTITION_RESULT`, never auto-pick |
| Report from P9 outside manifest | `UNEXPECTED_PARTITION` |
| Report with wrong snapshot | `SNAPSHOT_MISMATCH` |
| Report input count disagrees with manifest | Rejected |
| `accepted+duplicate+invalid+conflict != input` | Fails task reconciliation |
| Conflicts exceed quality policy | Never publishes `SUCCEEDED` |
| Merged partials overflow | Never publishes wrapped numbers |
| Same `eventId` in two partitions | Global dedup or re-evaluate partitioning strategy |
| Worker crashes mid-task | Retries exact task; old partial never double-counted |
| Sink fails after partial write | Not `SUCCEEDED`; recovers via atomic publish |
| Sink committed, ACK lost | Reads back by `jobId/version`; idempotent retry |
| Coordinator crashes before saving status | Restores manifest/results/commit markers |
| Stale attempt submits after losing lease | Fencing/token blocks overwrite |
| Backfill same period with new rule version | Publishes new version; never mixes states |
| Partial aggregates in two currencies | Rejects merge without explicit conversion rules |
| Partition source mutates mid-retry | Detects fingerprint/rule mismatch |

### 15.2. Automated Invariants to Check

**Partition completeness:**

\[
P_{\mathrm{accepted}}=P_{\mathrm{expected}}
\]

**Classification completeness:**

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}
\]

**Aggregation consistency:**

\[
\sum_{p}\sum_{sku}Revenue_{p,sku}
=\sum_{sku}Revenue_{\mathrm{final},sku}
\]

**Publication:**

~~~text
jobStatus == SUCCEEDED
⇒ full manifest coverage
⇒ all mandatory quality gates passed
⇒ final output version committed and verified
~~~

The converse does not automatically hold: spotting an artifact in the sink does not prove full coverage or job success. Check both **commit metadata and job status**.

### 15.3. Property / Differential Testing

For small batches, build an **oracle**:

1. Combine all inputs from the manifest into one reference set.
2. Run an independent sequential pass (validate/dedup/aggregate) across the full key scope.
3. Compare against fan-in across multiple partitions.
4. Permute report arrival order, duplicate reports, and simulate retries; final output **remains invariant** if data and contract stay fixed.
5. Inject missing partitions, conflicts, overflow, invalid rows, and sink timeouts; confirm no false `SUCCEEDED`.

Note: **the oracle itself must implement cross-partition dedup policy properly**; if the merge key itself is wrong, two matching wrong runs can still agree.

## 16. Operational Observability and Status Reporting

A job dashboard should separate **progress**, **quality**, **output**, and **terminal status**.

| Metric | Meaning |
| --- | --- |
| `expected_partition_count` | Logical tasks that must finish |
| `accepted_partition_count` | Logical tasks with accepted results |
| `missing_partition_count` | Tasks still behind the barrier |
| `task_attempts_total`, `task_retries_total` | Retry / worker failure pressure |
| `duplicate_task_report_count` | Duplicate reports from network/ACK/retries |
| `conflicting_result_count` | Same partition emitting two differing results |
| `input_rows`, `accepted_rows`, `invalid_rows` | Data scope and quality |
| `reconciliation_mismatch_count` | Failed reconciliation checks |
| `merge_duration_p95`, `fan_in_queue_depth` | Coordination/merge cost |
| `staging_bytes`, `staging_age` | Resources and uncommitted artifacts |
| `publish_attempts`, `publish_conflicts` | Output write state |
| `job_status`, `job_terminal_reason` | Job outcome with reason |
| `job_elapsed_time`, `critical_path_task` | Duration, stragglers, and schedule optimization |
| `checkpoint_age`, `recovery_duration` | Recoverability and state freshness |

### 16.1. A Final Result Manifest

Example metadata published after commit:

~~~json
{
  "jobId": "sales-2026-11-01-v1",
  "inputSnapshot": "snapshot-sales-2026-11-01T00:00:00Z",
  "rulesVersion": "sale-normalization-v3",
  "expectedPartitions": ["P0", "P1", "P2"],
  "completedPartitions": ["P0", "P1", "P2"],
  "inputRows": 11,
  "acceptedRows": 7,
  "duplicateRows": 2,
  "invalidRows": 2,
  "conflictRows": 0,
  "grandTotalVnd": 170000,
  "qualityStatus": "ACCEPTED_REJECTIONS",
  "outputVersion": "v1",
  "outputCommitted": true,
  "status": "SUCCEEDED"
}
~~~

This is an **example format**, not a default contract of any library or engine. In real systems, every field should have clear provenance and sensitive data must be access-controlled.

### 16.2. Operator Reporting

Instead of logging:

> Job finished, all tasks done.

Log verifiable details:

> Job `sales-2026-11-01-v1`: verified **3/3 partitions** of frozen snapshot; **11** deliveries classified into **7 accepted, 2 duplicate, 2 invalid**; total accepted revenue **170,000 VND**; quality policy permits 2 invalid; output version v1 committed and verified; status **SUCCEEDED**.

If only P0 and P2 arrived, report **`RUNNING / missing P1`** alongside provisional totals—never disguise it as final.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "All threads finished means job succeeded." | Threads can fail/cancel; output still needs verification and commit. |
| "Receiving 3 success messages means 3 tasks done." | Reports can repeat; check the exact partition ID set. |
| "Attempt 2 is a new task." | It is another try of the same logical task. |
| "Summing every partial from retried tasks gives a fuller total." | It double-counts contributions. |
| "P0 and P2 finished so report SUCCEEDED while P1 retries." | That is partial only; explicitly flag missing P1. |
| "Matching reconciliation counts proves exact input read." | Two different datasets can share row count; need snapshots/coverage/fingerprints. |
| "Local per-task dedup prevents job-wide duplicates." | Keys can span partitions under bad routing. |
| "Merge averages by averaging averages." | Requires `(sum,count)` or proper weights. |
| "Merge p95 by averaging task p95s." | Needs raw data or valid mergeable histogram/sketch state. |
| "Each partial fits in `long` so job total won't overflow." | Fan-in can still exceed numeric bounds. |
| "Once merged, immediately mark SUCCEEDED." | Output still needs safe publish and verification. |
| "Writing `.done` at any point suffices." | Markers must obey commit protocol and artifact completeness. |
| "Sink lost ACK, so append the whole total again." | Can double-count; use idempotent snapshot/upsert and readback. |
| "Checkpointed state guarantees exactly-once on every sink." | Must coordinate state, offsets, and sink transactions/idempotency. |
| "Unbounded streaming has a point where all data is done." | Completion applies only per window/epoch or intentional source stop. |
| "More retries fix everything." | Overflow, bad schemas, or non-determinism need investigation/fixes. |

## 18. Self-Check

### Questions

1. Distinguish `task attempt`, `partition result`, `stage completion`, and `job SUCCEEDED`.
2. With manifest `{P0,P1,P2}`, if the coordinator receives three success messages `P0,P0,P2`, is the job complete? Why?
3. If `P1` fails on attempt 1 and succeeds on attempt 2, how many completed partitions are added?
4. Why must the coordinator store `snapshotId` and `rulesVersion` with partial results?
5. If P0 has 4 rows yet wrongly reads 4 different rows, will checking `expectedRows=4` catch it? What else is needed?
6. When two attempts of P0 succeed with different revenues, can we pick the latest attempt?
7. Given three partials `P0=45,000`, `P1=45,000`, `P2=80,000` VND, what is the job total?
8. In the practice table, there are 11 inputs, 7 accepted, 2 duplicate, and 2 invalid. What is the reconciliation invariant?
9. If the job only received P0 and P2, what total may be shown and under what status?
10. Why is `Math.addExact` needed during partial merge even when each task checked multiplication?
11. Two tasks computed local p95. Can you average both p95s for the job p95?
12. If the sink committed successfully yet ACK was lost, what is the safe next step?
13. Why should `SUCCEEDED` be written **after** output commit/readback rather than right after merging?
14. When two partitions share an `eventId`, what prevents an event from being counted twice?
15. Unbounded streaming typically uses what completion boundaries instead of "end of all input"?
16. When two invalid rows are allowed by quality policy, what else is needed in production to publish `SUCCEEDED` honestly?
17. If the coordinator crashes during `PUBLISHING`, how should recovery avoid duplicate appends?
18. Name at least five operational metrics revealing whether a job is stuck on tasks, merge, or sink.

### Suggested Answers

1. **Attempt** is one try; **partition result** is the logical output of a task; **stage completion** requires all tasks of that stage; **job SUCCEEDED** also requires downstream stages, reconciliation, and contracted publication.
2. **No.** Received IDs are `{P0,P2}`; `P1` is still missing.
3. Adds **1 partition**, not 2: both attempts belong to one logical task.
4. To avoid mixing data from two snapshots or two normalization/filter rules; matching partition ID alone doesn't prove matching input.
5. **No.** You need immutable snapshots/ranges, checksums/fingerprints, and coverage reconciliation, or equivalent proof.
6. **Not automatically.** This is `CONFLICTING_PARTITION_RESULT`; investigate and recompute/resolve per policy.
7. **170,000 VND**.
8. **11 = 7 + 2 + 2**, assuming each delivery is classified into one branch.
9. May display **125,000 VND** as **PARTIAL/PROVISIONAL** with `missing P1`; never report `SUCCEEDED`.
10. Because fan-in across multiple valid sums can still exceed `long` range; regular addition wraps silently.
11. **No.** Requires merging raw data or properly mergeable histograms/sketches.
12. **Read back sink state/commit marker by `jobId/version`**, then retry via idempotent protocol if needed.
13. Because an accurate merged total in RAM might still be unwritten or half-written at the sink.
14. Partition routing by dedup key, global dedup, or another job-wide uniqueness guarantee.
15. **Checkpoint epochs, micro-batches, or event-time windows** with matching lateness policies.
16. Durable quarantine, approved error caps, transparent quality status/counts, never hiding dropped data.
17. Transition to **RECOVERING**, query the sink by idempotency key/commit marker, restore coordinator state, and verify before writing terminal status.
18. E.g., `missing_partition_count`, `task_retries_total`, `fan_in_queue_depth`, `merge_duration_p95`, `staging_bytes`, `publish_attempts`, `checkpoint_age`, `reconciliation_mismatch_count`.

## Key Takeaways

- **Completion is more than finishing tasks:** a job is published as succeeded only with **full input coverage, all logical tasks, quality-compliant data, sound merges, and committed outputs**.
- **Manifests ground completeness.** Counting messages cannot replace comparing partition ID sets; row counts cannot replace source coverage proof.
- **Retries and speculative execution can emit multiple reports per task.** Only one logical result contributes; non-matching reports must raise conflicts.
- **Partial aggregates must merge semantically**, never double-counting; `count/sum` add by key with overflow checks, while average/p95/distinct follow different rules.
- **Provisional and final results need distinct statuses.** Never publish partials as final or mark `SUCCEEDED` before sink commit and verification.
- **Batch, micro-batch, streaming, and distributed execution** all require checkpoints/recovery, idempotency, backpressure, and monitoring, though their "completion" boundaries differ.

In **DATA_PROCESSING**, aggregating a batch does not finish just because every `map/filter/groupingBy/reduce` call returned. The crucial guarantee is that **every expected slice of data was processed under the same contract, partials never overlap, and the final result can be verified, recovered, and published consistently**.
