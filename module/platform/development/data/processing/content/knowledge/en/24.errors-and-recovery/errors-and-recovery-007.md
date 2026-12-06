# Recovering from a Confirmed Checkpoint

> **Chapter:** Errors and Recovery  
> **Module:** DATA_PROCESSING  
> **Focus:** Select only a checkpoint with proof of completion and restorability; return the processing system to a state consistent with source positions, replay only the unpreserved portion, and verify results before resuming or publishing.

## Learning Objectives

After this lesson, you can:

1. Distinguish an **in-progress checkpoint**, one **ACKed by a single worker**, one **confirmed complete by the coordinator**, and one **durably retained and usable for restore**.
2. Explain why **the highest-generation checkpoint is not necessarily valid for recovery**; you must verify manifests, metadata, state, and component accessibility.
3. Determine the replay starting point **per source/partition**, distinguishing `fetchedOffset`, `safeNextOffset`, and `sourceAcknowledgedPosition`.
4. Restore **keyed state, dedup history, pending events, window/timer metadata, source progress, and output state** to the same consistent cut.
5. Analyze failure windows: **crashes before checkpoint completion, lost ACKs, source progress advancing ahead of state, sink commits ahead of ACKs, and failures mid-restore/replay**.
6. Use **Java 17, Collections, and Stream API** to simulate a confirmed checkpoint C10, an incomplete C11, a crash, selecting C10, replaying two partitions, reconciling C12, and writing to an idempotent sink.
7. Plan recovery, fault-injection testing, backpressure, checkpoint retention, source log retention, and unreplayable data handling across **batch, streaming, and distributed processing**.

## 1. A Newer Checkpoint Is Not Always Safer

Suppose a revenue-aggregating pipeline processes two partitions `P0`, `P1`:

~~~text
Checkpoint C10:
  P0 safe up to offset 2 (exclusive)
  P1 safe up to offset 1 (exclusive)
  State: BOOK=120, PEN=65
  Coordinator: COMPLETED / CONFIRMED

Checkpoint C11:
  P0 ran up to offset 3 (exclusive)
  P1 ran up to offset 3 (exclusive)
  Some workers wrote snapshots
  Coordinator: PENDING, missing P1 ACK

CRASH!
~~~

After restart, picking **C11 merely because 11 exceeds 10** can corrupt data. P1's snapshot, in-flight records, dedup state, or aggregators may not match the cursor in C11.

**Safe choice under the example contract:** Use only **C10**, because C10 was completed by the coordinator with valid manifest/state. Changes after C10 must **be replayed** from a replayable source.

A common pitfall: **a worker reporting "I wrote my state" does not mean the whole job has a confirmed checkpoint**. If one operator saved state while a downstream operator had not yet processed the barrier, the overall snapshot does not form a consistent recovery point.

### 1.1. How This Topic Fits DATA_PROCESSING

A pipeline typically follows:

~~~mermaid
flowchart LR
    A["Source / broker"] --> B["Decode / normalize"]
    B --> C["Validate / filter / dedup"]
    C --> D["Keyed state / join / window"]
    D --> E["Group / aggregate"]
    E --> F["Sink / report"]
    D --> G["Checkpoint state"]
    A --> H["Checkpoint source positions"]
    G --> I["Confirmed manifest"]
    H --> I
    I --> J["Restore + replay after failure"]
    J --> A
~~~

When a worker fails, recovery is more than "re-reading the file". It must return all **computation state and source progress** to the same point, then ensure replays neither drop nor duplicate contributions at the sink.

## 2. Five States of a Checkpoint

In this lesson, we define a logical lifecycle:

~~~text
REQUESTED
    ↓
IN_PROGRESS
    ↓
SNAPSHOTS_READY
    ↓
CONFIRMED
    ↓
RETAINED / ELIGIBLE_FOR_RESTORE
~~~

Failure branches:

~~~text
IN_PROGRESS ──timeout / missing snapshot──> ABORTED
SNAPSHOTS_READY ──verify fail─────────> ABORTED
CONFIRMED ──corrupted/missing artifact──> UNUSABLE
~~~

**These state names are a teaching model**, not a universal API for Kafka, Flink, Spark, or any specific framework.

| State | What Happened? | Select for Immediate Restore? |
| --- | --- | --- |
| `REQUESTED` | Coordinator initiated checkpoint | **No** |
| `IN_PROGRESS` | Workers capturing state/barriers, inputs may still be incomplete | **No** |
| `SNAPSHOTS_READY` | Some/all components reported done; coordinator has not committed completion manifest | **No**, unless protocol defines equivalent proof |
| `CONFIRMED` | Coordinator confirmed a consistent checkpoint and persisted completion per protocol | **Candidate** for restore |
| `RETAINED / ELIGIBLE_FOR_RESTORE` | Confirmed version still retains intact data, compatible versions, and read access | **Yes**, after validation |
| `ABORTED` | Checkpoint did not finish or was cancelled | **No** |
| `UNUSABLE` | Metadata claims completed yet state artifact is missing/corrupt/incompatible | **No**, fall back or escalate error |

### 2.1. What Counts as "Confirmed" Evidence?

In a distributed checkpointing system, proof typically requires:

- A unique **checkpoint ID/generation** within job/epoch scope.
- State snapshots of **every mandatory operator/partition** persisted per protocol.
- A manifest identifying state handles/objects, source positions, and metadata.
- The coordinator or backend **committed completion status** via durable/atomically guarded writes.
- Verifiable artifact existence, checksums/schemas, and access permissions.
- Compatibility of rule versions, state serializers, topology, and ownership.

Never assume "all snapshot files exist in the folder" means the checkpoint is **confirmed**. Outputs, in-flight buffers, or completion markers may still be missing.

### 2.2. Operator ACK Differs from Full Checkpoint Confirmation

~~~mermaid
sequenceDiagram
    participant CP as Checkpoint coordinator
    participant P0 as Worker P0
    participant P1 as Worker P1
    participant AGG as Aggregator
    CP->>P0: Start C11
    CP->>P1: Start C11
    CP->>AGG: Start C11
    P0-->>CP: ACK snapshot P0
    AGG-->>CP: ACK snapshot AGG
    Note over P1: Crash / un-ACKed
    Note over CP: C11 NOT CONFIRMED
~~~

`P0` and `AGG` sending ACKs does not make `P1` complete. The system may **retry checkpointing** or **abort C11**, yet recovery must look to **the last completed recoverable checkpoint**, such as C10.

### 2.3. CONFIRMED Metadata Still Needs Verification

A manifest saying `COMPLETED` whose state handle was deleted by broken retention **cannot restore**. Recovery algorithms must check **usable**, not just `status`.

If C11 is `CONFIRMED` yet corrupted while C10 remains intact, an engine may **fall back to C10** if policy permits. If no usable checkpoint exists, fail/rebuild cleanly from canonical sources—**never initialize empty state while keeping acked cursors**.

## 3. Selecting a Checkpoint for Recovery

A recovery workflow picks **a point that is both trustworthy and compatible**:

~~~mermaid
flowchart TD
    A["Worker / job restarts"] --> B["List confirmed checkpoints"]
    B --> C["Inspect newest candidate"]
    C --> D{"Manifest + state handles intact?"}
    D -->|No| E["Mark unusable + inspect older point"]
    D -->|Yes| F{"Schema, rules, topology compatible?"}
    F -->|No| E
    F -->|Yes| G{"Source still replayable from saved position?"}
    G -->|No| H["BLOCK / snapshot-backfill recovery"]
    G -->|Yes| I["Restore state + positions + timers"]
    I --> J["Fence old owner, start replay"]
    J --> K["Reconcile then resume checkpointing"]
    E --> C
~~~

### 3.1. Selection Rules

1. List checkpoints **confirmed complete** in metadata for the exact `jobId/runId`.
2. Order by protocol-defined generation/recovery point, not filename strings or OS timestamps.
3. Verify the **manifest**, required component count, state handles, checksums, and readability.
4. Verify **schema/rulesVersion/serializer/topology** compatibility or approved migration paths.
5. Verify the source can **replay from saved positions**; if retention expired, having state alone is insufficient.
6. Only after verification, replace working state, offsets/cursors, watermarks, timers, dedup, and ownership epoch.
7. If a candidate is unusable, fall back to an older checkpoint **only while replayability and idempotency hold**; never pick an incomplete generation just to speed up recovery.

**Note:** Some frameworks handle checkpoint selection internally without exposing fallback choices to user code. The steps above serve as **a model for verifying correctness guarantees**, not an instruction to rewrite engine internals.

### 3.2. Never Pick by "Highest Offset"

Example:

~~~text
C10 confirmed: P0.next=2, P1.next=1
C11 pending  : P0.next=3, P1.next=3
~~~

Picking C11 because `3 > 2` risks skipping records read on P1 that **never completed their state snapshot**. **A larger position does not mean safer progress.**

Even if both partitions show `next=3`, that alone creates no **global ordering**. You need a cut/source snapshot consistent with operator state, not `max` across offsets.

## 4. A Checkpoint Must Restore Matching State and Positions

Logically:

\[
Checkpoint_C =
\bigl(
Positions_C,\ State_C,\ Metadata_C
\bigr)
\]

In the simple case where `Positions_C` is a per-partition **safe prefix**:

\[
State_C =
Fold\Bigl(\bigcup_p InputPrefix(p,Positions_C[p])\Bigr)
\]

with defined normalization, filters, dedup, business rules, and ordering. When in-flight data exists or operators cannot reconstruct state purely from a prefix, checkpoints must also capture **in-flight records** or use appropriate snapshot barriers.

### 4.1. `nextOffset` Is the Next Position to Read

Under this example's contract:

~~~text
P0 safely processed offsets 0,1
P0.nextOffset=2

P1 safely processed offset 0
P1.nextOffset=1
~~~

Recovery reads from **P0 offset 2** and **P1 offset 1**, not `max(2,1)` for both. In Kafka and other logs, offsets may be non-contiguous due to compaction or control records; follow the **source connector contract** rather than assuming `next=last+1`.

### 4.2. Four Easily Confused Progress Markers

| Name | Meaning | Sufficient to Restore? |
| --- | --- | --- |
| `lastFetched` | Saw a message at this position | No |
| `lastDispatched` | Handed off to a worker task | No |
| `lastApplied` | Updated in-flight working state | Not guaranteed durable |
| `safeCheckpointedNext` | Prefix checkpointed together with state | Yes, if checkpoint is **confirmed and usable** |
| `sourceAckedNext` | Prefix the source believes consumer finished per contract | Does not replace checkpoint/sink |

A system might have fetched to 100, applied to 95, checkpointed at 80, and acked the source at 80. After crashing, the worker must restore **state at 80 and replay from 80** (per this example's `nextOffset` style), not resume from 101.

### 4.3. Which States Must Return to the Same Cut?

| State | Why Needed? | Consequence of Mismatched Restore |
| --- | --- | --- |
| Per-key accumulators/counts/sums | Reflects prefix already read | Drops or double-counts aggregates |
| Dedup signatures/IDs | Separates replays from same-ID conflicts | Double-counts identical events |
| Pending out-of-order/gaps | Holds events awaiting predecessors | ACKed then lost pending events |
| Window state + watermarks + timers | Drives ON_TIME/FINAL/cleanup accurately | Duplicate finals or dropped late events |
| Join/reference state | Holds records awaiting the other stream | Dropped join matches |
| Source positions/epochs | Defines replay points and ownership | Skipped or re-read prefixes |
| Output versions / pending commits | Separates report snapshots/deltas and retries | Duplicate sink writes |
| Rules/schema/serializer versions | Interprets restored state | Folds diverge from original rules |

These fields need not sit in **a single file**. Yet a guaranteed recovery must explain how all components are **preserved, linked, and restored consistently**.

## 5. After Restore: Replay Does Not Mean Recomputing Everything from Scratch

Suppose C10 holds:

~~~text
nextOffsets = {P0:2, P1:1}
totals      = {BOOK:120, PEN:65}
seen IDs    = {E-100,E-101,E-104}
~~~

While C11 remains unconfirmed, all mutations past C10 are **untrusted working progress**. On restart:

1. **Discard working state** from the crashed run; never merge it with C10.
2. Restore `totals`, `seen IDs`, and `nextOffsets` from **the same C10**.
3. Re-read offsets `2,3,...` from P0 and offsets `1,2,...` from P1.
4. For each record, rerun validation/dedup/transform/aggregation using the exact rules version.
5. Advance safe source positions **only after a subsequent checkpoint confirms** per protocol.
6. Verify source ranges/manifests and sink reports before declaring completion.

**Never compute "the diff between pre-crash RAM and C10" and add it as a delta.** Pre-crash RAM may hold unpersisted updates, retries, partials, or inconsistent states.

### 5.1. Replays Can Repeat Attempts Without Repeating Business Counts

An event may process during the crashed run and get **re-read** after restart. Those read/processing attempts **are not** separate final business contributions.

Example:

~~~text
C10: state does not yet contain E-102
Working attempt pre-crash: added E-102
Crash: uncheckpointed working state discarded
Replay E-102 from source: adds E-102 once into fresh state
~~~

Meanwhile, if `E-100` was already in C10 and reappears on another partition, **dedup state restored from C10** suppresses the duplicate. Those are two different phenomena: **post-crash replay of uncheckpointed work** vs. **business duplicate already inside the checkpoint**.

### 5.2. The Sink May Have Committed Before the Crash

If the producer sent **delta** `ADD(30)` to the sink and crashed before checkpointing, replaying the delta can double the effect.

Options:

- Coordinate output commits/transactions with checkpoints.
- Use idempotency keys by `(source,eventId)` or an appropriate namespace.
- Use versioned snapshot/upserts keyed by `(key,version)` with conflict checks.
- Use outbox/transactional state stores where appropriate.
- Lacking those, explicitly document **at-least-once delivery** and duplicate risk.

**A confirmed checkpoint alone does not prove an external sink is also exactly-once.** Define commit scopes and potential duplicate effects clearly.

## 6. Failure Windows: Confirming a Checkpoint Is Not Just Receiving ACKs

| Failure Point | What Remains Trustworthy | Recovery Behavior |
| --- | --- | --- |
| Before requesting checkpoint | Oldest usable completed point | Restore that point and replay |
| While workers snapshot state | Snapshot may be partial | Discard unconfirmed checkpoint |
| Some operators ACKed, others did not | No completed manifest | Do not select individual snapshots |
| All workers ACKed before coordinator writes completion marker | Protocol-dependent; no durable completion proof | Never self-declare completed |
| After confirmed marker, before source ACK | State/cursor snapshot safe; source can replay | Restore snapshot and handle replay/ack cleanly |
| After source ACK, before sink commit | Safe only if checkpoint still retains state to retry publish | Re-publish output from snapshot |
| Sink committed, ACK to coordinator lost | Sink may already hold result | Readback / idempotent retry |
| Confirmed checkpoint has missing/corrupt state object | Manifest no longer usable | Fall back or BLOCK |
| Source log retention expired before `safeNextOffset` | Prefix unreplayable | BLOCK / read canonical snapshot and reconcile |
| Crash mid-restore | New state may be half-loaded | Discard partial restore, restart from confirmed checkpoint |

### 6.1. "All Workers ACKed" May Still Not Be Durable

In some protocols, ACKs arrive before the coordinator persists its completion marker. If the coordinator crashes after receiving ACKs yet **before** persisting the marker, restarts find no durable completion proof.

Never stitch together stray worker ACKs into a "self-confirmed" checkpoint. **Completion must be defined by the checkpoint protocol itself**.

### 6.2. "Checkpoint C11 Exists on Disk" Is Insufficient

State files may upload to object storage before coordinator confirmation. If the job aborts C11 because one operator failed, those files are merely **orphan/prepared artifacts**.

Scanning a folder for the highest generation number and restoring from it is dangerous. Rely strictly on **confirmed manifests**; when cleaning orphans, avoid deleting shared state handles referenced by earlier valid checkpoints.

### 6.3. Checkpoints Must Pass Integrity Checks

A usable candidate typically requires:

- All referenced artifacts still exist.
- Checksums/hashes confirm no storage/transfer corruption, if supported by backend.
- Schema/serializer compatibility.
- Encryption keys and read permissions remain valid.
- Base snapshots plus all incremental deltas remain intact.
- Source positions stay within replayable retention.

An unreadable `CONFIRMED` checkpoint **is not** a usable recovery point. Fall back cleanly or halt explicitly.

## 7. Confirmed Checkpoints Differ from Savepoints and Output Commits

| Concept | Primary Purpose | Does Not Guarantee By Itself |
| --- | --- | --- |
| **Completed checkpoint** | Recoverable state/input progress cut per protocol | External sink outputs committed |
| **Savepoint** | Intentional state snapshot for migrations/upgrades in some engines | Same retention/semantics as automatic checkpoints |
| **Source ACK/commit** | Tells source which prefix finished per contract | Worker state remains restorable |
| **Sink commit** | Target results persisted/visible | All source partitions finished |
| **Job SUCCEEDED** | Finite scope and publication requirements verified | An unbounded stream ended |

A streaming job can take **thousands of completed checkpoints** while still consuming events indefinitely. Never mark an entire stream `SUCCEEDED` just because the latest checkpoint confirmed.

In batch, checkpoints enable **mid-job resumption**, yet the job only completes when **manifests, quality gates, partial aggregates, and sink commits** satisfy the contract.

## 8. Illustrative Two-Partition Recovery Contract

We use a **finite** example with an immutable source snapshot. Fields:

~~~text
SourceRecord(partitionId, offset, eventId, sku, amountVnd)
~~~

Contract:

1. `partitionId` is in `{P0,P1}`, with offsets per partition **contiguous 0..3**; this is an assumption of the simulated source, not a property of every broker.
2. `sku` accepts only `BOOK` or `PEN`; `amountVnd` must be **> 0**, integer `long`, summed with `Math.addExact`.
3. `eventId` is unique **job-wide**; identical ID/payload across partitions is `DUPLICATE`, while same ID with differing payload is **CONFLICT and fail-closed**.
4. Each record classifies as `ACCEPTED`, `DUPLICATE`, or `INVALID`; invalids are **counted and advance the source prefix** per this lesson's policy rather than being silently ignored.
5. A checkpoint must capture **simultaneously** `nextOffsets`, `totals`, `seenEventIds`, counters, and `rulesVersion/inputSnapshot`.
6. The coordinator confirms a checkpoint only after ACKs from **`P0`, `P1`, and `AGGREGATOR`** and a simulated completion-marker write.
7. Never ACK source progress from an **unconfirmed** candidate.
8. On recovery, pick the latest valid confirmed checkpoint, replay to the final manifest, reconcile by SKU, and publish a **snapshot** to the sink keyed by `(jobId,reportVersion)`.

### 8.1. Source Data

| Partition | Offset | Event ID | SKU | Amount (VND) | Contract Outcome |
| --- | ---: | --- | --- | ---: | --- |
| P0 | 0 | E-100 | BOOK | 120 | `ACCEPTED` |
| P0 | 1 | E-101 | PEN | 40 | `ACCEPTED` |
| P0 | 2 | E-102 | BOOK | 30 | `ACCEPTED` |
| P0 | 3 | E-103 | PEN | 50 | `ACCEPTED` |
| P1 | 0 | E-104 | PEN | 25 | `ACCEPTED` |
| P1 | 1 | E-100 | BOOK | 120 | Cross-partition `DUPLICATE` |
| P1 | 2 | E-105 | PEN | −9 | `INVALID` |
| P1 | 3 | E-106 | BOOK | 80 | `ACCEPTED` |

Complete source truth:

\[
8_{\mathrm{received}}=6_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+1_{\mathrm{invalid}}
\]

\[
BOOK=120+30+80=230\;\mathrm{VND}
\]

\[
PEN=40+50+25=115\;\mathrm{VND}
\]

\[
GrandTotal=345\;\mathrm{VND}
\]

### 8.2. Two Checkpoints and a Crash

Execution timeline:

~~~text
P0 offset 0: E-100 BOOK+120
P1 offset 0: E-104 PEN+25
P0 offset 1: E-101 PEN+40

C10 PREPARED → all operators ACK → C10 CONFIRMED
C10 nextOffsets={P0:2,P1:1}
C10 totals={BOOK:120,PEN:65}
C10 received=3,accepted=3,duplicate=0,invalid=0

P0 offset 2: E-102 BOOK+30
P1 offset 1: E-100 DUPLICATE
P1 offset 2: E-105 INVALID

C11 PREPARED → P0 ACK, AGGREGATOR ACK, P1 un-ACKed
C11 PENDING (must not be selected)

CRASH!
~~~

Before the crash, working state held:

~~~text
nextOffsets={P0:3,P1:3}
totals={BOOK:150,PEN:65}
received=6,accepted=4,duplicate=1,invalid=1
~~~

Yet the latest **confirmed** checkpoint remains C10. After restoring C10:

~~~text
nextOffsets={P0:2,P1:1}
totals={BOOK:120,PEN:65}
received=3,accepted=3,duplicate=0,invalid=0
~~~

### 8.3. Replay and Checkpoint C12

After restore:

~~~text
P0 replays offsets 2,3
P1 replays offsets 1,2,3
~~~

`E-100` in C10's seen set detects the duplicate at P1 offset 1. After processing all remaining positions:

~~~text
nextOffsets={P0:4,P1:4}
totals={BOOK:230,PEN:115}
received=8,accepted=6,duplicate=1,invalid=1
~~~

C12 is **confirmed**, and the source ACKs safely. Only after full source and snapshot reconciliation does the pipeline publish report version 1 to the sink.

### 8.4. Lost Sink ACK

~~~text
publish run=sales-recovery-01/v1 → STORED
First publish ACK lost
re-publish identical content    → REPLAY_IGNORED
readback                        → BOOK=230, PEN=115, total=345
~~~

Resending the **snapshot** with the same `(jobId,version)` creates no duplicate contribution. Same version key with differing content triggers **CONFLICT** rather than overwriting blindly.

In this simulation, state, checkpoints, and sink reside purely in JVM RAM to teach mechanics. **There is no crash durability or power-loss transaction safety**, and simulated source ACKs are not real broker APIs.

## 9. Java 17: Restore Only Confirmed Checkpoints

The example builds a minimal pipeline with:

| Component | Role | What Is Simulated |
| --- | --- | --- |
| `State` | Sums revenue, validates rows, dedups across partitions | In-memory working state |
| `Snapshot` | Immutable copy of state and `nextOffsets` | Candidate checkpoint payload |
| `Catalog` | Tracks snapshots and component ACKs, produces `CONFIRMED` | In-memory coordinator + completion marker |
| `SourceAcks` | Permits acking only positions from confirmed snapshots | Source progress barrier |
| `InMemorySink` | Stores reports keyed by `(jobId,version)` | In-memory upsert/idempotency |
| `main` | Simulates C10, pending C11, crash, replay, C12, and sink retry | Invariant test suite |

**The program does not write Java files to disk in STEP 4**; the snippet is instructional content for learners to save and run locally.

### 9.1. Complete Source Code: `ConfirmedCheckpointRecoveryDemo.java`

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class ConfirmedCheckpointRecoveryDemo {
    record Event(String id, String sku, long amountVnd) {}

    record SourceRow(int offset, Event event) {}

    record Snapshot(
        int generation, String jobId,
        String inputSnapshot, String rulesVersion,
        Map<String, Integer> nextOffsets,
        Map<String, Long> totals,
        Map<String, Event> seenEventIds,
        long received, long accepted,
        long duplicate, long invalid
    ) {
        Snapshot {
            // Event is a record of String and long only.
            // Snapshot does NOT share mutable Maps with State.
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
            seenEventIds = Map.copyOf(seenEventIds);
        }
    }

    static final class State {
        final Map<String, Integer> nextOffsets =
            new TreeMap<>();
        final Map<String, Long> totals =
            new TreeMap<>();
        final Map<String, Event> seenEventIds =
            new HashMap<>();

        long received;
        long accepted;
        long duplicate;
        long invalid;

        State(Collection<String> partitions) {
            for (String partition : partitions) {
                nextOffsets.put(partition, 0);
            }
        }

        static State restore(Snapshot snapshot) {
            State result = new State(
                snapshot.nextOffsets().keySet());
            result.nextOffsets.clear();
            result.nextOffsets.putAll(snapshot.nextOffsets());
            result.totals.putAll(snapshot.totals());
            result.seenEventIds.putAll(
                snapshot.seenEventIds());
            result.received = snapshot.received();
            result.accepted = snapshot.accepted();
            result.duplicate = snapshot.duplicate();
            result.invalid = snapshot.invalid();
            return result;
        }

        Snapshot snapshot(
            int generation, String jobId,
            String inputSnapshot, String rulesVersion
        ) {
            return new Snapshot(
                generation, jobId, inputSnapshot,
                rulesVersion, nextOffsets, totals,
                seenEventIds, received, accepted,
                duplicate, invalid);
        }

        void consume(String partition, SourceRow row) {
            Integer expected = nextOffsets.get(partition);
            if (expected == null || row == null
                || row.offset() != expected) {
                throw new IllegalStateException(
                    "SOURCE_POSITION_MISMATCH");
            }

            int nextPosition = Math.addExact(expected, 1);
            long nextReceived = Math.addExact(
                received, 1L);
            Event event = row.event();

            if (event == null
                || event.id() == null
                || event.id().isBlank()
                || event.sku() == null
                || !Set.of("BOOK", "PEN")
                    .contains(event.sku())
                || event.amountVnd() <= 0L) {
                long nextInvalid = Math.addExact(
                    invalid, 1L);
                // Demo policy: invalid was classified and
                // counted, so prefix advancement is permitted.
                invalid = nextInvalid;
                received = nextReceived;
                nextOffsets.put(partition, nextPosition);
                return;
            }

            Event old = seenEventIds.get(event.id());
            if (old != null) {
                if (!old.equals(event)) {
                    // Do not advance offset on conflict:
                    // source/quarantine decision required.
                    throw new IllegalStateException(
                        "SAME_ID_PAYLOAD_CONFLICT");
                }
                long nextDuplicate = Math.addExact(
                    duplicate, 1L);
                duplicate = nextDuplicate;
                received = nextReceived;
                nextOffsets.put(partition, nextPosition);
                return;
            }

            long nextSkuTotal = Math.addExact(
                totals.getOrDefault(event.sku(), 0L),
                event.amountVnd());
            long nextAccepted = Math.addExact(
                accepted, 1L);

            // Compute first, mutate after; single-threaded demo.
            totals.put(event.sku(), nextSkuTotal);
            seenEventIds.put(event.id(), event);
            accepted = nextAccepted;
            received = nextReceived;
            nextOffsets.put(partition, nextPosition);
        }

        long grandTotal() {
            return totals.values().stream()
                .mapToLong(Long::longValue)
                .reduce(0L, Math::addExact);
        }
    }

    static final class Catalog {
        private static final Set<String> REQUIRED =
            Set.of("P0", "P1", "AGGREGATOR");

        private final NavigableMap<Integer, Snapshot> staged =
            new TreeMap<>();
        private final Map<Integer, Set<String>> acks =
            new HashMap<>();
        private final NavigableMap<Integer, Snapshot> confirmed =
            new TreeMap<>();

        void prepare(Snapshot snapshot) {
            if (snapshot.generation() <= 0
                || staged.containsKey(snapshot.generation())
                || (!staged.isEmpty()
                    && snapshot.generation()
                        <= staged.lastKey())) {
                throw new IllegalStateException(
                    "INVALID_CHECKPOINT_GENERATION");
            }
            staged.put(snapshot.generation(), snapshot);
            acks.put(
                snapshot.generation(), new HashSet<>());
        }

        void ack(int generation, String component) {
            Set<String> recorded = acks.get(generation);
            if (recorded == null
                || !REQUIRED.contains(component)) {
                throw new IllegalStateException(
                    "UNKNOWN_CHECKPOINT_COMPONENT");
            }
            recorded.add(component);
        }

        int ackCount(int generation) {
            Set<String> recorded = acks.get(generation);
            if (recorded == null) {
                throw new IllegalStateException(
                    "UNKNOWN_CHECKPOINT");
            }
            return recorded.size();
        }

        void confirm(int generation) {
            Snapshot candidate = staged.get(generation);
            Set<String> recorded = acks.get(generation);
            if (candidate == null
                || recorded == null
                || !recorded.containsAll(REQUIRED)) {
                throw new IllegalStateException(
                    "CHECKPOINT_NOT_FULLY_ACKED");
            }
            if (!confirmed.isEmpty()
                && generation <= confirmed.lastKey()) {
                throw new IllegalStateException(
                    "CHECKPOINT_CONFIRMATION_OUT_OF_ORDER");
            }

            // Production: this marker must be DURABLE, with
            // consistent snapshot and state-handle protocol.
            confirmed.put(generation, candidate);
        }

        boolean isConfirmed(Snapshot candidate) {
            Snapshot saved = confirmed.get(
                candidate.generation());
            return candidate.equals(saved);
        }

        Snapshot latestConfirmed() {
            if (confirmed.isEmpty()) {
                throw new IllegalStateException(
                    "NO_CONFIRMED_CHECKPOINT");
            }
            return confirmed.lastEntry().getValue();
        }
    }

    static final class SourceAcks {
        private final Map<String, Integer> acknowledgedNext =
            new TreeMap<>(
                Map.of("P0", 0, "P1", 0));

        void advance(Snapshot checkpoint, Catalog catalog) {
            if (!catalog.isConfirmed(checkpoint)) {
                throw new IllegalStateException(
                    "ACK_REQUIRES_CONFIRMED_CHECKPOINT");
            }
            if (!acknowledgedNext.keySet().equals(
                    checkpoint.nextOffsets().keySet())) {
                throw new IllegalStateException(
                    "PARTITION_SET_CHANGED");
            }
            for (Map.Entry<String, Integer> entry
                    : checkpoint.nextOffsets().entrySet()) {
                int before = acknowledgedNext.get(
                    entry.getKey());
                if (entry.getValue() < before) {
                    throw new IllegalStateException(
                        "SOURCE_ACK_MUST_NOT_REWIND");
                }
            }
            acknowledgedNext.putAll(
                checkpoint.nextOffsets());
        }

        Map<String, Integer> view() {
            return Map.copyOf(acknowledgedNext);
        }
    }

    record Report(
        String jobId, int reportVersion,
        String inputSnapshot, String rulesVersion,
        Map<String, Integer> nextOffsets,
        Map<String, Long> totals,
        long received, long accepted,
        long duplicate, long invalid,
        long grandTotal
    ) {
        Report {
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
        }
    }

    enum PublishResult {
        STORED, REPLAY_IGNORED
    }

    static final class InMemorySink {
        private final Map<String, Report> reports =
            new HashMap<>();

        static String key(Report r) {
            return r.jobId() + "/v"
                + r.reportVersion();
        }

        PublishResult publish(Report report) {
            String reportKey = key(report);
            Report old = reports.putIfAbsent(
                reportKey, report);
            if (old == null) return PublishResult.STORED;
            if (old.equals(report)) {
                return PublishResult.REPLAY_IGNORED;
            }
            throw new IllegalStateException(
                "REPORT_VERSION_CONFLICT");
        }

        Report read(String idempotencyKey) {
            return reports.get(idempotencyKey);
        }

        int reportCount() { return reports.size(); }
    }

    static SourceRow row(
        int offset, String id, String sku, long amount
    ) {
        return new SourceRow(
            offset, new Event(id, sku, amount));
    }

    static void apply(
        State state,
        Map<String, List<SourceRow>> source,
        String partition, int index
    ) {
        state.consume(
            partition, source.get(partition).get(index));
    }

    static String sorted(Map<String, ? extends Number> values) {
        return new TreeMap<>(values).toString();
    }

    static void verify(
        State state, Map<String, Integer> offsets,
        Map<String, Long> totals,
        long received, long accepted,
        long duplicate, long invalid
    ) {
        if (!state.nextOffsets.equals(offsets)
            || !state.totals.equals(totals)
            || state.received != received
            || state.accepted != accepted
            || state.duplicate != duplicate
            || state.invalid != invalid
            || state.received !=
                Math.addExact(
                    Math.addExact(accepted, duplicate),
                    invalid)) {
            throw new IllegalStateException(
                "STATE_RECONCILIATION_FAILED");
        }
    }

    public static void main(String[] args) {
        String jobId = "sales-recovery-01";
        String inputSnapshot = "sales-input-v1";
        String rulesVersion = "sum-dedup-v1";

        Map<String, List<SourceRow>> source = Map.of(
            "P0", List.of(
                row(0, "E-100", "BOOK", 120),
                row(1, "E-101", "PEN", 40),
                row(2, "E-102", "BOOK", 30),
                row(3, "E-103", "PEN", 50)
            ),
            "P1", List.of(
                row(0, "E-104", "PEN", 25),
                row(1, "E-100", "BOOK", 120),
                row(2, "E-105", "PEN", -9),
                row(3, "E-106", "BOOK", 80)
            )
        );

        Catalog catalog = new Catalog();
        SourceAcks sourceAcks = new SourceAcks();
        State state = new State(source.keySet());

        // P0:0, P1:0, P0:1 -> C10.
        apply(state, source, "P0", 0);
        apply(state, source, "P1", 0);
        apply(state, source, "P0", 1);
        Snapshot c10 = state.snapshot(
            10, jobId, inputSnapshot, rulesVersion);
        catalog.prepare(c10);
        for (String participant :
                List.of("P0", "P1", "AGGREGATOR")) {
            catalog.ack(10, participant);
        }
        catalog.confirm(10);
        sourceAcks.advance(c10, catalog);
        verify(
            state, Map.of("P0", 2, "P1", 1),
            Map.of("BOOK", 120L, "PEN", 65L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "C10_CONFIRMED next="
                + sorted(c10.nextOffsets())
                + " totals=" + sorted(c10.totals()));

        // Process 3 more deliveries, C11 only PREPARED.
        apply(state, source, "P0", 2);
        apply(state, source, "P1", 1);
        apply(state, source, "P1", 2);
        Snapshot c11 = state.snapshot(
            11, jobId, inputSnapshot, rulesVersion);
        catalog.prepare(c11);
        catalog.ack(11, "P0");
        catalog.ack(11, "AGGREGATOR");

        boolean earlyConfirmRejected = false;
        try {
            catalog.confirm(11);
        } catch (IllegalStateException ex) {
            earlyConfirmRejected =
                "CHECKPOINT_NOT_FULLY_ACKED"
                    .equals(ex.getMessage());
        }
        boolean earlyAckRejected = false;
        try {
            sourceAcks.advance(c11, catalog);
        } catch (IllegalStateException ex) {
            earlyAckRejected =
                "ACK_REQUIRES_CONFIRMED_CHECKPOINT"
                    .equals(ex.getMessage());
        }
        if (!earlyConfirmRejected
            || !earlyAckRejected
            || catalog.latestConfirmed().generation() != 10
            || !sourceAcks.view().equals(
                Map.of("P0", 2, "P1", 1))) {
            throw new IllegalStateException(
                "UNCONFIRMED_C11_WAS_ACCEPTED");
        }
        System.out.printf(Locale.ROOT,
            "C11_PENDING acknowledgments=%d/3"
                + " next=%s%n",
            catalog.ackCount(11),
            sorted(c11.nextOffsets()));
        System.out.println("earlySourceAckRejected=true");
        System.out.println(
            "beforeCrash next="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // CRASH: in-memory working state is discarded.
        // Pick CONFIRMED point, NOT C11.
        Snapshot chosen = catalog.latestConfirmed();
        if (chosen.generation() != 10
            || !chosen.jobId().equals(jobId)
            || !chosen.inputSnapshot()
                .equals(inputSnapshot)
            || !chosen.rulesVersion()
                .equals(rulesVersion)) {
            throw new IllegalStateException(
                "RESTORE_METADATA_MISMATCH");
        }
        state = State.restore(chosen);
        verify(
            state, Map.of("P0", 2, "P1", 1),
            Map.of("BOOK", 120L, "PEN", 65L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "restoredFrom=C10 next="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // Consume records from EACH partition's safe nextOffset.
        for (String partition : List.of("P0", "P1")) {
            List<SourceRow> log = source.get(partition);
            int next = state.nextOffsets.get(partition);
            while (next < log.size()) {
                state.consume(partition, log.get(next));
                next++;
            }
        }
        verify(
            state, Map.of("P0", 4, "P1", 4),
            Map.of("BOOK", 230L, "PEN", 115L),
            8L, 6L, 1L, 1L);

        // Also test same-ID conflict; state must remain intact.
        State conflictProbe = State.restore(c10);
        boolean eventConflictRejected = false;
        try {
            conflictProbe.consume(
                "P0", row(2, "E-100", "BOOK", 999));
        } catch (IllegalStateException ex) {
            eventConflictRejected =
                "SAME_ID_PAYLOAD_CONFLICT"
                    .equals(ex.getMessage());
        }
        if (!eventConflictRejected) {
            throw new IllegalStateException(
                "EVENT_CONFLICT_NOT_REJECTED");
        }
        verify(
            conflictProbe, Map.of("P0", 2, "P1", 1),
            Map.of("BOOK", 120L, "PEN", 65L),
            3L, 3L, 0L, 0L);

        Snapshot c12 = state.snapshot(
            12, jobId, inputSnapshot, rulesVersion);
        catalog.prepare(c12);
        for (String participant :
                List.of("P0", "P1", "AGGREGATOR")) {
            catalog.ack(12, participant);
        }
        catalog.confirm(12);
        sourceAcks.advance(c12, catalog);
        if (catalog.latestConfirmed().generation() != 12
            || !sourceAcks.view().equals(
                Map.of("P0", 4, "P1", 4))) {
            throw new IllegalStateException(
                "C12_CONFIRMATION_FAILED");
        }
        System.out.println(
            "C12_CONFIRMED next="
                + sorted(c12.nextOffsets())
                + " totals=" + sorted(c12.totals()));

        // Oracle/source coverage for finite batch.
        long expectedDeliveries = source.values().stream()
            .mapToLong(List::size)
            .sum();
        long grandTotal = state.grandTotal();
        if (state.received != expectedDeliveries
            || state.seenEventIds.size() != 6
            || grandTotal != 345L) {
            throw new IllegalStateException(
                "SOURCE_COVERAGE_FAILED");
        }

        Report report = new Report(
            jobId, 1, inputSnapshot, rulesVersion,
            c12.nextOffsets(), c12.totals(),
            c12.received(), c12.accepted(),
            c12.duplicate(), c12.invalid(),
            grandTotal);

        InMemorySink sink = new InMemorySink();
        PublishResult first = sink.publish(report);
        // Simulate lost ACK on initial publish.
        PublishResult retry = sink.publish(report);

        boolean reportConflictRejected = false;
        try {
            sink.publish(new Report(
                jobId, 1, inputSnapshot, rulesVersion,
                c12.nextOffsets(),
                Map.of("BOOK", 231L, "PEN", 115L),
                c12.received(), c12.accepted(),
                c12.duplicate(), c12.invalid(), 346L));
        } catch (IllegalStateException ex) {
            reportConflictRejected =
                "REPORT_VERSION_CONFLICT"
                    .equals(ex.getMessage());
        }

        Report readback = sink.read(InMemorySink.key(report));
        if (first != PublishResult.STORED
            || retry != PublishResult.REPLAY_IGNORED
            || !reportConflictRejected
            || sink.reportCount() != 1
            || !report.equals(readback)) {
            throw new IllegalStateException(
                "SINK_IDEMPOTENCY_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
              + " invalid=%d grandTotal=%d%n",
            state.received, state.accepted,
            state.duplicate, state.invalid, grandTotal);
        System.out.println("eventConflictRejected=true");
        System.out.println("sinkFirst=" + first);
        System.out.println("sinkReplay=" + retry);
        System.out.println("sinkConflictRejected=true");
        System.out.println("sinkReadback=PASS");
        System.out.println("recovery=PASS");
    }
}
~~~

Compile and run in Java 17 or newer:

~~~bash
javac ConfirmedCheckpointRecoveryDemo.java
java ConfirmedCheckpointRecoveryDemo
~~~

### 9.2. Expected Output

~~~text
C10_CONFIRMED next={P0=2, P1=1} totals={BOOK=120, PEN=65}
C11_PENDING acknowledgments=2/3 next={P0=3, P1=3}
earlySourceAckRejected=true
beforeCrash next={P0=3, P1=3} totals={BOOK=150, PEN=65}
restoredFrom=C10 next={P0=2, P1=1} totals={BOOK=120, PEN=65}
C12_CONFIRMED next={P0=4, P1=4} totals={BOOK=230, PEN=115}
received=8 accepted=6 duplicate=1 invalid=1 grandTotal=345
eventConflictRejected=true
sinkFirst=STORED
sinkReplay=REPLAY_IGNORED
sinkConflictRejected=true
sinkReadback=PASS
recovery=PASS
~~~

### 9.3. Reconciling Three State Points

| Point | `nextOffsets` | `totals` | Classification Branch | Safe to Restore? |
| --- | --- | --- | --- | --- |
| **C10 confirmed** | `{P0:2,P1:1}` | `{BOOK:120,PEN:65}` | 3 accepted | **Yes** |
| **C11 staged** | `{P0:3,P1:3}` | `{BOOK:150,PEN:65}` | 4 accepted, 1 duplicate, 1 invalid | **No** |
| **Post-crash/restore** | `{P0:2,P1:1}` | `{BOOK:120,PEN:65}` | 3 accepted | **Yes**, from C10 |
| **C12 confirmed** | `{P0:4,P1:4}` | `{BOOK:230,PEN:115}` | 6 accepted, 1 duplicate, 1 invalid | **Yes** |

`C11_PENDING` is rejected even though its staged values **look plausible** and the source had read past six deliveries. Without a completion marker and ACKs from all required components, there is **no consistent recovery proof** under the simulated protocol.

### 9.4. Why Does the Program Separate `Catalog.confirm()`?

If `prepare()` automatically meant `confirm()`, any single worker finishing its snapshot could accidentally publish an incomplete recovery point.

Here:

- `Catalog.prepare` stores the **candidate**.
- `Catalog.ack` records each participant's ACK.
- `Catalog.confirm` accepts only candidates holding all `REQUIRED` participants.
- `Catalog.latestConfirmed` queries only the **confirmed** map, ignoring staged C11.
- `SourceAcks.advance` verifies the checkpoint is confirmed before advancing cursors.

This is a **logical simulation**, not a durable consensus protocol: `Catalog` resides in RAM and would not survive a coordinator crash. In production, completion markers and state artifacts must be durably persisted by the checkpointing backend.

### 9.5. Why Must Snapshots Capture `seenEventIds`?

Before C10, E-100 contributed `BOOK=120` from P0 offset 0. When replaying P1's suffix at offset 1, E-100 reappears with the exact same payload.

If you restore `totals` yet **forget `seenEventIds`**, E-100 gets treated as new, adding another 120 and producing **BOOK=350** instead of **230** at the end.

That is an *incomplete state rollback* bug: aggregates stay at generation C10 while dedup state resets to empty.

### 9.6. Why Not ACK the Source Using C11?

If you ACK `P0:3,P1:3` from C11 and crash before checkpoint confirmation, restarts may find the source no longer redelivers offsets between C10 and C11 while C11's state **is not guaranteed to exist**. Contributions from P0 offset 2 or duplicate/invalid classifications on P1 would be lost.

Thus `earlySourceAckRejected=true` is a **critical test**: proving the code blocks unconfirmed candidates from advancing source progress.

### 9.7. Technical Limitations to Keep in Mind

1. **No durability:** `Catalog`, `SourceAcks`, and `InMemorySink` use in-memory `Map`s wiped on power loss. Crashes are simulated merely by replacing `State`.
2. **No real transactions:** `confirm`, `advance`, and `publish` are not wrapped in a distributed protocol; production must handle crashes between them.
3. **Single-threaded:** `State`, `Catalog`, and sink are unsafe under concurrent writers; scaling requires proper state owners/locks/barriers/transactions.
4. **Contiguous offsets:** `SourceRow` assumes offsets match list indices. Real brokers may have gaps/compaction/resume tokens.
5. **No dedup TTL:** `seenEventIds` retains the entire finite job; unbounded streaming requires backed storage and valid replay horizons.
6. **Invalids only counted:** production may mandate durable quarantine and audits before advancing progress.
7. **No real window/join state:** discussed conceptually, yet the demo only sums by SKU.
8. **No disk/object-store reads:** `latestConfirmed` checks no checksums, source replayability, or compatibility beyond string metadata in `main`.
9. **No real broker ACKs/network timeouts:** `SourceAcks` only guards an in-memory map update, and `sink.publish` checks equality.
10. **Single immutable source snapshot:** excludes schema migration, rebalances, late events, or external side effects beyond report publication.

**Draw a sharp line:** the code demonstrates invariant-preserving structure; it **does not prove** a real deployment has end-to-end exactly-once.

## 10. What If Recovery Fails Mid-Way?

Never assume a restore always runs to completion. A checkpoint can hold numerous state handles, gigabytes of data, millions of keys, and many partitions.

### 10.1. Restores Need Their Own Commit Boundary

Suppose restoring C10:

~~~text
1. Read C10 metadata
2. Restore partition P0 state
3. Restore 30% of partition P1 state
4. Worker crashes again
~~~

On the next restart, **never stitch together P0's half-loaded state from the failed restore with a fresh load of P1** as a complete C10 without an integrity-verified restore protocol.

A safe design typically:

1. Selects the confirmed checkpoint generation.
2. Allocates a **dedicated** state/namespace/restore attempt area.
3. Loads all state, validating checksums and metadata.
4. Restores timers/pending/dedup/offsets/owner mappings.
5. Only once **every component is ready**, enables source intake and announces the new owner.
6. If restore fails, discards the incomplete attempt and retries within budget from the confirmed checkpoint.

Engines differ internally, yet share one rule: **a partial restore never becomes a valid checkpoint by guesswork**.

### 10.2. Recovery Can Repeat Multiple Times

A worker may crash again while replaying after C10. Then:

- If no newer checkpoint confirmed yet, restore **C10** again.
- Once C12 completes and is usable, future crashes can pick **C12** per retention/compatibility.
- If the sink already stored the report from an earlier replay, subsequent publishes must be **idempotent**.
- If the source no longer retains data past C10, **BLOCK or recover from another canonical source**; never pretend missing events still exist.

A confirmed recovery point is a **stable reference cut**, not a promise that recovery runs only once.

### 10.3. Fencing Old Owners

In distributed runs, a worker missing heartbeats may still be alive while the coordinator starts a new owner. Two workers writing the sink for the same key is dangerous:

~~~text
Old owner epoch=5: computes A version 100
New owner epoch=6: restores C10 and advances A version 101
Old owner wakes up: sends snapshot A version 100
~~~

If the sink simply applies "last request wins", stale version 100 overwrites 101. Enforce **leases/epochs/fencing tokens** plus monotonic output version checks to reject stale owners. Setting coordinator `status=RECOVERING` **does not automatically halt** in-flight network requests from an old owner.

## 11. Source ACK, Checkpoint Confirmation, and Sink Commit

### 11.1. One Viable Recovery Sequence

Logical sequence for stateful processing:

~~~mermaid
sequenceDiagram
    participant Src as Source
    participant W as Workers
    participant CP as Checkpoint coordinator
    participant Sink as Idempotent sink
    Src->>W: Records by offset
    W->>W: Dedup/aggregate/window state
    CP->>W: Trigger C12
    W-->>CP: State handles + positions + ACKs
    CP->>CP: Durable completion marker C12
    CP-->>W: C12 CONFIRMED
    W->>Src: Commit source progress (per protocol)
    W->>Sink: Publish versioned snapshot
    Sink-->>W: Stored / replay ignored
    W->>Sink: Readback if ACK unknown
~~~

**This is a conceptual diagram.** Some engines prepare/commit sink outputs **synchronously with checkpoints** in another order; others track source offsets inside checkpoints without a separate source ACK step. Do not turn this diagram into a rigid API call order for every system.

### 11.2. Why Not ACK Before Checkpoint Completes?

If ACKing allows the source to delete or refuse replaying a prefix, an unconfirmed `C11` does not protect state computed in that prefix:

~~~text
Working cursor P1=3
C11 unconfirmed
Source ACK P1=3
Crash → restore C10 with P1=1
Source can no longer replay P1 offsets 1,2
~~~

Deduplication info, invalid classifications, or valid records may vanish. Designs must know **how far back the source remains replayable**, not just which position a worker saw.

### 11.3. Source ACK Success Does Not Mean Sink Success

Even when C12 confirms and source ACKs succeed, if the sink sits in `PUBLISHING` uncommitted, the job must not report `SUCCEEDED`. Checkpoint state lets you **re-publish the report snapshot** without re-reading the entire source, provided proper transactions/idempotency exist.

### 11.4. Distinguishing Sink Snapshots from Sink Deltas

For a report snapshot:

~~~text
SNAPSHOT run=sales-recovery-01, version=1
BOOK=230, PEN=115
~~~

Resending the **same snapshot** returns idempotent success. Conversely:

~~~text
DELTA event=E-106, BOOK += 80
~~~

If the sink adds the delta twice due to a lost ACK, totals double. Use **per-event idempotency keys or transactions** for deltas; never key all distinct deltas in a job by `(jobId,version)` or valid deltas get misclassified as duplicates.

### 11.5. Exactly-Once Requires an Explicit Scope

| Claimed Scope | Must Prove |
| --- | --- |
| In-memory fold | Never applies the same logical event twice within current state |
| State checkpoint/replay | State and positions restore consistently, dedup covers horizon |
| State + source ACK | Never ACKs a prefix lacking recovery |
| State + external sink | Side effects have transactions/idempotency or commit protocols |
| End-to-end job | Source manifest complete, error policy, checkpoints, sink, and terminal status verified |

Never claim "end-to-end exactly-once" simply because the broker replays and the engine checkpoints. Report accuracy still depends on **IDs, rules, source errors, late events, source coverage, sink semantics**, and end-to-end consistency.

## 12. Checkpoints with Event Time, Windows, and Joins

### 12.1. Windows Have Multi-Stage Lifecycles

For tumbling window `[10:00,10:05)` with 2-minute allowed lateness:

~~~text
Watermark 10:05 → emit ON_TIME
Watermark 10:06 → still accepts valid late events
Watermark 10:07 → FINAL per illustrative policy
Watermark 10:08 → eligible for cleanup if retention/commit allow
~~~

A checkpoint at **watermark 10:06** may need to retain:

- Per-`(key,window)` sums, counts, min/max...
- Whether `ON_TIME` already emitted.
- Published output snapshot version.
- Dedup state of counted events.
- Watermark/timer metadata.
- Pending updates/retractions from late events.

Restoring **only the sum** without timers and output versions can emit a second `ON_TIME` that downstream sums as a delta, or finalize windows at the wrong time.

### 12.2. Watermarks Are Not Offsets

`watermark=10:06` tracks **event-time progress per engine contract**, whereas `P0.nextOffset=500` tracks checkpointed log position.

Both must stay aligned and **cannot substitute for each other**. Restoring a newer watermark alongside older offsets marks valid replayed events `TOO_LATE` even though they were never safely processed before the crash.

### 12.3. Two-Source Join State

Suppose:

~~~text
Stream A: PaymentReceived(orderId=O-01)
Stream B: OrderCreated(orderId=O-01)
~~~

`PaymentReceived` may have been read into **pending join state** awaiting its matching order. If source A's checkpoint advances without persisting pending join state, recovery **drops the payment from join outputs**.

Checkpoints must capture pending state from both streams alongside their respective `nextOffset` cursors, or support safe replay. One slow source is no excuse to equate offsets across independent sources.

### 12.4. Sessions and Window Cleanup

In session windows, a late event can **merge** two sessions; cleanup timers for old sessions must follow engine lifecycle rules. Restoring from a checkpoint must know **which sessions remain mutable**, which timers are registered, and which outputs need retractions/updates.

Never base state TTL on **crash or restart wall-clock time** if doing so alters the allowed-lateness contract. Restarting should not silently extend late-event acceptance across every window.

## 13. Batch, Micro-Batch, and Streaming Choose Different Recovery Points

| Aspect | Finite Batch | Micro-Batch | Continuous Streaming |
| --- | --- | --- | --- |
| **Input** | File/snapshot/range manifest | Offset ranges per epoch | Continuous log/stream |
| **Checkpoint** | Between stages or task groups | State and epoch progress | Periodic barriers/state backends |
| **Restore** | From completed checkpoint or job rerun | Restore prior committed epoch | From latest usable checkpoint |
| **Replay** | Rerun uncommitted ranges/tasks | Rerun unsafe epoch | Reconsume from recovery cursor |
| **Fan-in** | Wait for all logical tasks in manifest | Wait for all partitions in epoch | Per checkpoint/watermark/stage |
| **Output** | Versioned/atomic file/report publish | Idempotent per-epoch sink | Transactions/upserts/deltas with semantics |
| **End state** | `SUCCEEDED` after full source + sink commit | Per-epoch succeeded | No natural global final for unbounded stream |
| **Special risks** | Partial attempts/stragglers | Duplicate epoch output | Long-lived window state/timers/dedup |

### 13.1. Batch: Whole-Job Rerun from Source

If inputs are finite and immutable, instead of maintaining mid-job checkpoints, a job may **rerun from scratch** and atomically swap report versions. Recomputing costs more compute, yet protocols stay simpler.

Safe reruns require:

- Unchanged source manifest/snapshot.
- Pinned rules/schema versions.
- Consistent invalid/duplicate classification.
- Sink never appends new reports atop old ones additively.
- Publishing only when **all tasks/partitions finish**, never confusing task attempts with logical tasks.

### 13.2. Micro-Batch: Uncommitted Epochs Must Re-Execute

~~~text
epoch 40: COMPLETED, output version 40
epoch 41: state computed, checkpoint/output NOT COMMITTED
CRASH
restore epoch 40
replay epoch 41 input
commit epoch 41 output idempotently
~~~

Never jump from 40 to 42 just because epoch 42's input offsets were fetched. If epoch 41 output exists at the sink while its commit marker was lost, **reconcile by epoch/version** before writing again.

### 13.3. Streaming: Checkpoints Confirm While the Job Keeps Running

An event-stream job can have C100, C101, and C102 completed and keep running for years. Recovering from C102 merely returns to **a consistent processing point**, not proof that all sources or windows finished.

Track window completeness via watermarks/lateness/finalization, and remaining unconsumed data via per-partition source lag/positions. **Never treat high checkpoint IDs as proof that reports caught up with all sources.**

## 14. Checkpoints and Load Control During Recovery

### 14.1. Account for Recovery Costs Up Front

Recovery can simultaneously trigger:

- Reading large state snapshots from object storage.
- Decompressing/deserializing and rebuilding indices and timers.
- Replaying millions of events from brokers.
- Re-sending requests to DBs/sinks or rehydrating caches.
- Concentrating load onto a few hot partitions.
- Barrier alignment and re-checkpointing once caught up.

If all workers restart and replay at **full throttle**, downstream systems overload again, trapping the system in a crash-recovery loop.

### 14.2. Recovery Backpressure

A recovery strategy can include:

1. Capping worker/concurrency levels during restore.
2. Rate-limiting source replay if supported by the broker.
3. Bounding `in-flight` items, queue bytes, and sink requests.
4. Awaiting valid checkpoints/commits before ACKing new progress.
5. Monitoring gaps/backlogs, hot keys, and retry storms.
6. Gradually ramping up to normal throughput once caught up and reconciled.

**Backpressure must preserve correctness:** never evict uncheckpointed state or mark source offsets processed just to shrink queues.

### 14.3. Checkpoint Interval vs. Replay Cost

| Frequent Checkpoints | Infrequent Checkpoints |
| --- | --- |
| Higher ongoing CPU, I/O, network, and storage overhead | Lower steady-state checkpoint overhead |
| Shorter replays on recovery | Longer source replays on recovery |
| Requires safe cleanup of older checkpoints | Demands longer source log retention |
| May introduce backpressure at barriers | Longer recovery time and higher downstream replay burst |

There is no universal "checkpoint every 5 seconds" rule. Measure **state size, snapshot duration, throughput, RPO/RTO, source retention, sink limits, and real recovery time**.

### 14.4. Checkpoint Retention

Keeping only the single latest checkpoint is risky if it **confirmed yet holds corrupted artifacts**. Retaining multiple generations enables fallback, provided you watch out for:

- Shared base snapshots/incremental files: sloppy cleanup can break multiple generations.
- Older checkpoints becoming **unreplayable from source** due to log retention expiry.
- New rules/schemas/topologies turning older checkpoints incompatible.
- Storage cost and access-control policies.

**Design checkpoint retention and source log retention together**, not as two unrelated settings.

## 15. Test Matrix Before Trusting Recovery

A job running cleanly to `SUCCEEDED` **proves nothing** about recovery. Intentionally inject failures where state, source progress, and sink can diverge.

### 15.1. Checkpoint Selection Tests

| Situation | Coordinator State | Right Reaction |
| --- | --- | --- |
| C10 confirmed, C11 only prepared | C11 lacks full ACKs/marker | Select C10 |
| C11 has P0 and AGGREGATOR ACKs, missing P1 | 2/3 ACKs | Do not confirm C11 |
| C11 received all ACKs before marker commit | Completion not durable | Do not auto-select C11 |
| C11 confirmed yet P1 artifact missing | Unusable | Fall back to replayable usable point or BLOCK |
| C11 confirmed yet new serializer incompatible | Metadata mismatch | Controlled migration, fallback, or BLOCK |
| C10 confirmed yet source deleted replay suffix | Insufficient retention | BLOCK, recover from canonical snapshot if available |
| C10 confirmed, C11 aborted, no C12 | C10 remains last confirmed | Restore C10, never mix C11 |
| C10/C11 both confirmed and usable | Two valid cuts | Prefer newer compatible point per protocol |
| No confirmed checkpoints exist | No safe recovery point | Rerun from initial source/snapshot if available, else BLOCK |

### 15.2. Boundary Crash Tests

| Crash Point | What May Have Happened | Invariant to Assert |
| --- | --- | --- |
| Before fetch | No new record read | Do not advance state/progress |
| After fetch, before validate | Event in RAM | Replayable or durable pending |
| After validate/dedup, before mutate | Branch temporarily classified | Restore/replay loses no branch |
| After mutate, before checkpoint | New RAM state unpersisted | Restore last confirmed and replay |
| After worker snapshot, before coordinator marker | Incomplete candidate | Never select candidate |
| After coordinator marker, before source ACK | Source may redeliver | Restore confirmed and replay safely |
| After source ACK, before sink publish | Checkpoint retains state to regenerate report | Retry publish; don't mark SUCCEEDED early |
| After sink commit, before client ACK | Result may already be saved | Idempotent retry / readback |
| Mid-fallback to older checkpoint | Partial new state loaded | Discard partial restore and reload |
| During rebalance/handover | Two owners running concurrently | Fencing token/epoch blocks old owner |
| Right as source retention expires | Suffix unfetchable | Do not fake success or skip silently |
| After window FINAL, before checkpoint cleanup | Timers/state out of sync | No duplicate finals or duplicate deltas |

### 15.3. Reconciliation Invariants

For the 8-record sample batch upon completion:

\[
N_{\mathrm{read}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}=
6+1+1=8
\]

And:

\[
State_{\mathrm{BOOK}}=230,\quad
State_{\mathrm{PEN}}=115,\quad
Total=345
\]

**Compare per SKU**, not just one grand total: `BOOK=240,PEN=105` also totals 345 yet is wrong.

For a confirmed checkpoint, all components in the snapshot must belong to the same generation:

\[
Positions(C),\ Dedup(C),\ Aggregates(C),\
WindowState(C),\ OutputMetadata(C)
\]

If state captured only P1 offset 1 while manifest progress lists P1 offset 3, the checkpoint **does not represent a safe cut** under the prefix model.

### 15.4. Key Negative Tests

- Offset 3 arrives when offset 2 is expected: **never skip prefix** on contiguous-offset sources.
- Same `eventId` with differing amount: **CONFLICT**, never pick later arrival.
- Sink same `(jobId,version)` with differing payload: **CONFLICT**, never overwrite.
- Old worker sends lower report version after failover: sink rejects when protocol mandates latest version.
- Pending record exists yet job marks `SUCCEEDED`: test must **fail**.
- C11 lacks full ACKs yet source ACKs per C11: test must **fail**.
- Confirmed checkpoint artifact corrupted: restore must report **unusable**, never silently start from empty maps.
- Source lost data from `safeNextOffset`: must report **unrecoverable/fallback-needed**, never silently skip to newest offset.
- State restored without dedup history: replaying E-100 must catch **BOOK wrongly jumping to 350** in the example.

### 15.5. Differential and Fault-Injection Suite

General test harness:

~~~text
oracle = runSequentially(sourceSnapshot, rulesVersion)

for crashPoint in allRelevantBoundaries:
    runUntil(crashPoint)
    crashWorkersAndCoordinator()
    restoreLatestConfirmedUsableCheckpoint()
    replayFromRestoredPositions()
    finalizeWithIdempotentSink()
    assert perKeyState == oracle.perKeyState
    assert counters == oracle.counters
    assert sourceCoverage == manifest
    assert sinkReport == oracle.report
~~~

This is **test strategy pseudocode**, not a command to run in STEP 4. On real systems, include crashes while the coordinator writes markers, slow object storage, and lost network ACKs.

**Fault injection builds confidence without replacing protocol reasoning.** A hundred clean restarts do not prove distributed safety if consistent snapshots or idempotency are missing.

## 16. Observing Which Checkpoints Are Truly Safe

| Metric/Property | Role | Alert When |
| --- | --- | --- |
| `latest_requested_checkpoint_id` | Most recently requested checkpoint generation | Increases without completions |
| `latest_confirmed_checkpoint_id` | Last point confirmed by coordinator | Stagnates for long periods |
| `latest_usable_checkpoint_id` | Confirmed point with intact artifacts and compatibility | Trails confirmed or none exists |
| `checkpoint_age_seconds` | Age of usable recovery point | Exceeds recovery/SLO threshold |
| `checkpoint_duration_seconds` | Time to snapshot/confirm | Rises alongside backpressure |
| `checkpoint_failed_total` | Aborts/timeouts/failures | Trending upward |
| `checkpoint_ack_pending` | Components not yet ACKing current point | One partition lags chronically |
| `checkpoint_state_bytes` | State/in-flight size | Exceeds capacity |
| `source_fetched_position` | How far source has been read | Races far ahead of safe progress |
| `source_safe_next_position` | Per-partition recovery boundary | Stalled or disagrees with ACKs |
| `source_acked_position` | Source's recorded progress | Exceeds safe checkpoint against contract |
| `recovery_selected_generation` | Generation picked post-crash | Unexpected multi-generation fallback |
| `recovery_replay_records_total` | Records re-read on replay | Sudden spikes |
| `recovery_duration_seconds` | Time until serviceable again | Exceeds RTO |
| `recovery_attempts_total` | Restores/restarts | Retry storm |
| `source_retention_gap` | Source lacks logs needed for replay | Recovery potentially impossible |
| `dedup_conflict_total` | ID/payload conflicts | Needs source reconciliation |
| `sink_idempotent_replay_total` | Duplicate reports ignored | Rising retries |
| `sink_commit_unknown_total` | Timeouts with unknown commit outcome | Needs readback |
| `reconciliation_mismatch_total` | Output disagrees with source/oracle | **BLOCK publish** |

### 16.1. Measuring Gap Between Fetch and Checkpoint

Suppose:

~~~text
P0 fetchedNext=10000
P0 checkpointedNext=7000
~~~

The `3000` gap is in **offset units**, not automatically **3000 records** if logs have gaps/compaction/control records. Still, it signals workers will replay substantial recent work after a crash.

Track metrics **per stage/partition**, never collapsing to a single cluster-wide `maxOffset`.

### 16.2. Diagnosing Stalled Pending Checkpoints

A checkpoint requested 5 minutes ago still awaiting an ACK from a join operator can indicate:

- Backpressure on one input.
- Large state snapshots or slow storage I/O.
- Crashed operator or lost network link.
- Barrier delayed by partition lag.
- Pending async side effects not yet at a safe cut.

Never fix it by **marking the coordinator confirmed manually** while operators remain missing. Inspect missing ACKs, snapshot durations, and engine barrier alignment.

### 16.3. Avoid Metric Cardinality Explosions

Never attach millions of `eventId`s, `accountId`s, session IDs, or full file paths as metric labels; they overload observability storage and leak unnecessary data.

Use bounded labels like `job`, `stage`, `partition`, `result`, and store event-level audit trails in permissioned, retention-governed stores.

## 17. Runbook for Recovering from a Confirmed Checkpoint

### 17.1. Phase A: Halt Unsafe Mutations

1. Mark the failing run/operator `RECOVERING`; do not publish new outputs as final.
2. Fence old owners via epochs/leases or equivalents in distributed setups.
3. Prevent source ACKs from advancing past recoverable boundaries per protocol.
4. Record `jobId`, source snapshot, rules version, attempt/epoch, and incident source.
5. Preserve state artifacts and source logs referenced by recovery.

### 17.2. Phase B: Select Recovery Point

1. Query the **completed checkpoints list**, not newest directory entries.
2. Verify manifest, required operators, checksums, and state handles.
3. Verify serializer, rules, and topology/partition compatibility.
4. Confirm replayability from each source position.
5. Pick **newest confirmed usable**, documenting any fallback reason.
6. If none are usable, **BLOCK** and recover from canonical sources/snapshots per plan without inventing data.

### 17.3. Phase C: Consistent Restore

1. Allocate an isolated restore workspace; load state matching the generation.
2. Restore keyed/window/join/dedup state, pending items, timers, and source positions.
3. Reassign owners and fence old epochs.
4. Wait until every component is ready to serve.
5. If any component fails restore, discard the partial restore; never mix generations.

### 17.4. Phase D: Replay and Snapshot Next Cut

1. Resume from each partition's `safeNextOffset` per checkpoint.
2. Throttle replay rate to avoid overloading downstream.
3. Re-run validation/dedup/business rules at identical versions.
4. Monitor replay counts, conflicts, pending gaps, and window lateness.
5. Advance safe checkpointed source positions only once a new point **confirms**.
6. If replay exposes data conflicts, halt or quarantine per policy; never pick last-arrival-wins arbitrarily.

### 17.5. Phase E: Reconcile and Publish

1. Verify all required manifests/ranges/partitions or checkpoint/window boundaries.
2. Reconcile results **by key/window/version** against oracle/canonical snapshots.
3. Publish via idempotent/transactional sink protocols.
4. If an ACK is ambiguous, **read back before retrying mutating operations**.
5. Mark `SUCCEEDED` only after outputs and commits are verified.
6. Log recovery metadata: checkpoint used, replay ranges, corrections, errors, and metrics.

### 17.6. When the Runbook Must Stop

Report clear failure reasons:

- **`NO_CONFIRMED_CHECKPOINT`:** no confirmed cut exists.
- **`CHECKPOINT_ARTIFACT_MISSING`:** manifest exists yet state is unreadable.
- **`INCOMPATIBLE_STATE_VERSION`:** schema/rules cannot restore safely.
- **`SOURCE_REPLAY_UNAVAILABLE`:** logs since `safeNextOffset` are gone.
- **`DEDUP_SCOPE_UNKNOWN`:** cannot determine whether replay will duplicate.
- **`SINK_COMMIT_UNKNOWN`:** unclear whether sink committed.
- **`RECONCILIATION_FAILED`:** wrong totals or missing inputs/partitions.

Never resolve these by "skip record and continue" when contracts govern money, inventory, or official business reporting.

## 18. Misconceptions That Lose or Duplicate Data During Recovery

| Misconception | Risk | Correct Understanding |
| --- | --- | --- |
| "Newest checkpoint with highest ID is best." | Picks incomplete checkpoint | Pick **confirmed + usable + compatible + replayable** |
| "Worker saved snapshot means whole job checkpointed." | Missing other operators' state | Requires coordinator completion per protocol |
| "Some worker ACKs are enough." | Partial snapshot | Every mandatory participant must show completion proof |
| "All ACKs arrived, no completion marker needed." | Coordinator crash leaves no durable point | Requires durable completion metadata |
| "Checkpoint file on disk means restorable." | Orphan/corrupt/incomplete dependencies | Verify manifests, checksums, state handles |
| "CONFIRMED guarantees restorable." | Deleted artifacts or expired source retention | Check **usable**, fall back/BLOCK |
| "Higher offset means older events succeeded safely." | Fetched offset is not safe prefix | Use checkpointed source progress |
| "P0 offset > P1 offset means whole system is further." | Offsets across partitions are incomparable | Track per-partition vectors |
| "Restoring latest RAM state saves replay." | Unsnapshotted working state | Discard bad working state; restore confirmed checkpoint |
| "Restoring totals is enough; dedup state doesn't matter." | E-100 replay doubles BOOK | Restore dedup from same generation |
| "Adding post-crash RAM diff to C10 yields C11." | Double counts or miscomputes partials | Replay from source starting at C10 |
| "C11 unconfirmed yet ACKing source per C11 is safe." | Loses suffix replayability | ACK strictly per safe confirmed checkpoint |
| "Source ACK equals sink ACK." | External output uncommitted | Reconcile sink and source separately |
| "Sink timeout guarantees write failed." | Retry creates double effect | Query idempotency key/transaction status |
| "Resending snapshot report should add to totals." | Doubles reports | Upsert by version, never add snapshots |
| "Exactly-once state implies exactly-once external API." | Duplicate side effects | Requires end-to-end transactions/idempotency |
| "Restoring newer watermark with older offsets is fine." | Drops valid late events | Restore state/watermarks/timers consistently |
| "Session windows only need sums restored." | Loses merges/timers/retractions | Restore full window lifecycle |
| "Adding recovery workers needs no fencing." | Old owner overwrites new results | Epochs/leases/fencing |
| "Source log expired, just start from earliest available." | Silent data loss | BLOCK or snapshot/backfill with reconciliation |
| "Matching grand total is enough." | Per-key errors cancel out | Reconcile by key/window/version |
| "Successful checkpoint means batch SUCCEEDED." | Uncommitted inputs/tasks/sinks remain | Separate completion barrier/manifest |
| "Unlimited retries guarantee recovery succeeds." | Retry storms, sink overload, retention expiry | Budgets, backoff, backpressure, monitoring |
| "Adding more metrics never hurts pipelines." | Cardinality, logging overhead, data leaks | Bounded metrics and permissioned audits |

## 19. Scenario Exercises

### 19.1. Scenario A: Which Recovery Point Is Used?

A cluster records:

~~~text
C40: CONFIRMED, all state handles intact, compatible
C41: ABORTED due to operator P2 timeout
C42: PREPARED, P0/P1 ACKed, P2 un-ACKed
CRASH
~~~

**Task:** Pick the restore point; explain why C42 is rejected; list remaining verification checks.

**Guidance:** C40 is the latest confirmed **candidate**. Before restoring, verify artifacts, schemas/rules, and **source replay availability**. Reject C42 because P2 never ACKed; P0/P1 snapshots alone cannot form a cluster-wide cut.

### 19.2. Scenario B: Confirmed Checkpoint Yet Source Lacks Data

~~~text
C40 confirmed:
  P0.safeNext=500
Source P0 after retention:
  earliestReadable=650
~~~

**Task:** May we resume immediately from 650? What alternatives exist?

**Guidance:** **No**, offsets 500..649 would be lost in a contiguous-offset source. Keep job `BLOCKED/RECOVERING`; look for another **compatible replayable** checkpoint, or an authoritative canonical snapshot/backfill, and reconcile. A newer checkpoint helps only if **confirmed, usable, compatible, and replayable from its position**. Never fabricate lost data.

### 19.3. Scenario C: Sink Saved Result Yet Client Lost ACK

~~~text
Publish report run=J1/v3, sum=900
Sink STORED yet response lost
Client times out and wants to resend
~~~

**Task:** When is retrying safe?

**Guidance:** If the sink enforces idempotency key `(J1,v3)` with content equality, retrying the same report returns "already stored" without adding again. Same version with differing payload must raise conflict. If the sink lacks readback/transactions/idempotency, retrying cannot be assumed exactly-once.

### 19.4. Scenario D: Checkpoint Contains Pending Events

~~~text
Key A:
  lastAppliedVersion=5
  pending={version7: SET(100)}
Source offset of v7 already ACKed
~~~

**Task:** What must checkpoint state retain?

**Guidance:** If the source will no longer replay v7, the checkpoint must retain **pending event v7**, `lastAppliedVersion`, and current state value, plus gap metadata for v6 and dedup/offsets. Storing only `lastAppliedVersion=5` after ACKing v7 loses v7 on crash. Do not mark key `COMPLETED` while v6 remains missing.

### 19.5. Scenario E: Multi-Worker Recovery

~~~text
Old worker epoch=11 lost heartbeat
New worker epoch=12 restored and wrote A version=30
Old worker resumes and writes A version=29 after network heals
~~~

**Task:** Which safeguard prevents overwriting?

**Guidance:** Fencing tokens/epochs/leases at the sink, paired with monotonic output versioning and idempotency as appropriate. Never rely solely on the coordinator "marking the old worker offline".

### 19.6. Scenario F: Window and Checkpoint from Different Cuts

~~~text
State snapshot:
  window W0 still OPEN at watermark=10:04
Wrong resume metadata:
  watermark=10:08 (W0 past FINAL)
~~~

**Task:** What goes wrong?

**Guidance:** Replayed records for W0 may be misclassified as too late and dropped even though W0 was open pre-crash; timers/FINAL may misfire too. Watermarks, window state, timer metadata, and safe source positions must share one consistent recovery cut.

## 20. Self-Check

### Questions

1. How does an `IN_PROGRESS` checkpoint differ from a `CONFIRMED` checkpoint?
2. When P0 and aggregator ACKed while P1 did not, should that checkpoint be selected for restore? Why?
3. Does "all workers ACKed" always mean the completion marker is durable?
4. Why can a `CONFIRMED` checkpoint still be **unusable**?
5. Name four checks required before choosing a recovery point.
6. With C10 `{P0:2,P1:1}`, from which offsets will workers replay each partition?
7. C11 is newer than C10 yet unconfirmed. On crash, can we keep totals from C11 and positions from C10?
8. Why must source offsets travel with partition IDs and input snapshots?
9. Distinguish fetched position, applied position, checkpointed position, and source ACK.
10. When P0 offset 12 finished while offset 11 remains pending, why not use `maxSeenOffset+1=13` as safe cursor?
11. In the 8-record example, how many accepted, duplicate, and invalid records exist? What are BOOK and PEN totals?
12. If C10 totals restore without `seenEventIds`, what wrong value might BOOK reach after E-100 on P1?
13. When C11 is unconfirmed, how must a source ACK citing C11 be handled?
14. After crashing mid-restore of C10, may you mix half-restored state from the failed attempt with a new attempt?
15. If source retention expired past `safeNextOffset`, why can't you just resume from the earliest remaining offset?
16. What does at-least-once replay protect, and what risk does it pose to append sinks?
17. The sink STORED report v1 yet its ACK was lost; what outcome should retrying report v1 return?
18. What if the same report v1 arrives with a differing payload?
19. Why isn't `status=SUCCEEDED` emitted right after checkpoint C12 confirms?
20. When restoring an event-time window, what metadata besides sum should be recovered?
21. Why is an ACKed join pending event absent from the checkpoint a critical bug?
22. How does a checkpoint barrier differ from a completion barrier?
23. When two owners overlap during a rebalance, what prevents the old worker from overwriting?
24. What are the trade-offs between too-sparse and too-frequent checkpoints?
25. Name five crash-injection points to test before trusting pipeline recovery.
26. Which metrics separate requested, confirmed, and usable checkpoints?
27. A job's latest checkpoint is C105, yet source logs before its replay point are gone. What do you do?
28. Which properties did the lesson's Java program demonstrate, and which guarantees did it **not** prove?

### Reference Answers

1. `IN_PROGRESS` is an unfinished snapshot request; `CONFIRMED` is completed per coordinator protocol.
2. **No**, P1's ACK is missing, leaving no proof of a globally consistent checkpoint.
3. **No.** The coordinator may crash before persisting the durable completion marker.
4. Missing/corrupted artifacts, checksum failure, incompatible schema, or unreplayable source logs.
5. Confirmed status; intact manifest/artifacts; rules/serializer compatibility; source replay availability (plus epoch/fencing and sink compatibility as needed).
6. P0 starts at **offset 2**; P1 starts at **offset 1**.
7. **No**, state and positions come from different generations, causing double-counting or data loss.
8. Offsets only have meaning within a partition/stream; snapshots pin the replayable dataset.
9. Fetched = received; applied = working state; checkpointed = durable cut; source ACK = source-recorded progress per contract.
10. Because the prefix has an unsafe **gap at offset 11** that cannot be skipped without special in-flight snapshotting.
11. **8 = 6 accepted + 1 duplicate + 1 invalid**; BOOK=**230**, PEN=**115**, total=**345 VND**.
12. BOOK jumps wrongly to **350 VND** because E-100 adds 120 twice.
13. **Reject**, allowing ACKs only from confirmed/safe checkpoints.
14. **No**, discard the unconfirmed partial restore and reload a clean consistent cut.
15. Records between the replay point and earliest readable would be lost; BLOCK, use canonical backfill, or pick another valid checkpoint.
16. Protects unfinished inputs from being lost, yet append deltas risk **double-counting** without idempotency.
17. `REPLAY_IGNORED` or idempotent success; sink retains one valid report.
18. **CONFLICT**, never overwrite or duplicate.
19. You must still verify source coverage, business invariants, error policies, sink commit/readback, and terminal status.
20. Window state, watermark, timers, pending late events, dedup, output versions / ON_TIME / FINAL markers, and source positions.
21. ACK prevents source replay; losing the pending join drops valid outputs.
22. Checkpoint barriers establish **mid-run recovery points**; completion barriers certify all mandatory inputs/outputs finished.
23. Fencing tokens/epochs/leases plus output versions and idempotency.
24. Too sparse: slow replays / high RTO; too frequent: higher I/O, CPU, barrier, and storage overhead. Measure in practice.
25. E.g., after fetch, after mutate before checkpoint, after worker ACK before coordinator marker, after source ACK before sink, after sink commit before client ACK.
26. `requested_checkpoint_id`, `confirmed_checkpoint_id`, `usable_checkpoint_id`, checkpoint age, pending ACKs, and failure totals.
27. Never fake recovery. Check other confirmed/usable replayable checkpoints, or rebuild from canonical sources; otherwise BLOCK.
28. Simulated confirmed-vs-pending, per-partition replay, dedup, source-ACK guard, sink idempotency, and reconciliation; **did not prove** durability, checkpoint transactions, concurrency safety, or real exactly-once.

## Key Takeaways

- **Recovering from a confirmed checkpoint** never means "pick the snapshot with the highest ID". Use only cuts that are **confirmed, usable, compatible, and replayable**.
- **One worker's ACK does not confirm the whole checkpoint.** Require completion markers and full state handles per coordinator protocol.
- **State, dedup, pending items, watermarks/timers, and source positions must share the same cut.** Patching generations together drops or duplicates data.
- **Replay starts from each partition's safe next position**, not the latest fetched offset or global max offset.
- **Never ACK the source using an unconfirmed candidate** if doing so forfeits replayability of unsnapshotted events.
- **Sinks have their own commit boundary.** Lost ACKs do not prove failed writes; use idempotency/versioning and readbacks.
- **Recovery itself can fail and repeat**, requiring isolated partial restores, old-owner fencing, checkpoint retention, source log retention, and controlled backpressure.
- **Logical correctness requires reconciliation**: source coverage, counters, per-key/window outputs, and sink commits—never just one grand total.
- **Batch, micro-batch, streaming, and distributed pipelines** all require confirmed cuts, though with distinct source, checkpoint, window, and completion protocols.

In **DATA_PROCESSING**, recovery is more than restarting a Java Collections/Stream API pipeline. The goal is resuming from **a confirmed truth**, replaying only unpersisted steps, preserving normalization, filtering, joining, grouping, and aggregation state, and ensuring downstream consumers never receive incomplete or duplicated results. Before declaring recovery successful, answer: **"Which checkpoint truly completed and remains usable, where must sources replay from, which state was restored, and what evidence proves the sink received the exact right results?"**
