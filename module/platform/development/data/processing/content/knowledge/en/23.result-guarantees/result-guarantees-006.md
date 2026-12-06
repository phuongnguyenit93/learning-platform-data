# Role of Read Position, Checkpoint, and Processing State

> **Chapter:** Result Guarantees  
> **Module:** DATA_PROCESSING  
> **Focus:** Understanding the relationship between source read positions, processing-state snapshots/checkpoints, and result publication at the sink; designing recovery so business effects are never lost, skipped, or double-counted when a worker or coordinator fails.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **read position**, **processing started**, **applied to state**, **checkpointed**, **acknowledged to source**, **written to sink**, and **published complete**.
2. Define cursors/offsets clearly by **source and partition**; distinguish `lastProcessedOffset` from **`nextOffset` (the next position to read)** and know why offsets across two different partitions cannot be compared.
3. Explain what a checkpoint must capture: **keyed/window state, dedup, pending items, timers, rule versions, source progress, and output/commit metadata** per system guarantees.
4. Analyze failure windows **before/after state updates, before/after checkpoints, before/after sink commits, and on lost ACKs**; determine when replay is possible and idempotency is required.
5. Distinguish **at-most-once**, **at-least-once**, **exactly-once state processing**, and **end-to-end exactly-once effects** without inferring pipeline-wide guarantees from a single component.
6. Write a **Java 17 + Collections/Stream API** example for two partitions: storing checkpoints containing both state and read positions, simulating crash/restart, replaying, reconciling, and writing reports to an idempotent sink.
7. Plan failure testing, source/sink reconciliation, checkpoint freshness monitoring, and backpressure handling in **batch, streaming, and distributed systems**.

## 1. Problem: "Read Up to Here" Does Not Mean "Finished Up to Here"

Suppose a worker reads an event source from one partition:

~~~text
offset 100: E-100, ADD 10
offset 101: E-101, ADD 20
offset 102: E-102, ADD 30
~~~

The worker reads all three records, sums them in RAM to **60**, then crashes before saving processing state to a recoverable location.

If the system records that **offset 102 is done** and restarts from offset 103, all three contributions can **vanish from the result**: the cursor advanced while state 60 does not exist.

If the system **did not acknowledge read progress** and replays from offset 100, all three events arrive again. This allows **recomputing accurately**, yet if the sink already added 60 before the crash, adding 60 again turns the report into **120**.

Therefore, result guarantees do not rest on a single offset variable:

~~~mermaid
flowchart LR
    A["Replayable source"] --> B["Per-partition read position"]
    B --> C["Normalize / validate / dedup"]
    C --> D["Keyed state / window state"]
    D --> E["Checkpoint: state + cursor"]
    D --> F["Sink: snapshot / delta / transaction"]
    E --> G["Recovery / replay"]
    F --> H["Commit/readback + job status"]
    G --> B
~~~

**Core principle:** Source progress, computation state, and output effects must align under **a consistent recovery protocol**. Never label an offset "safely processed" without knowing where its corresponding state/output can recover from.

### 1.1. In DATA_PROCESSING, What Does a Checkpoint Protect?

A pipeline may go through:

~~~text
read → decode → normalize → filter → deduplicate
    → transform → join / group / aggregate → sink
~~~

An event might be:

- Decoded yet **not validated**.
- Validated yet **not deduplicated**.
- Added to a **window accumulator** yet **not emitted as a revision**.
- Held in a **pending buffer** waiting on a prior version.
- Sent to the sink without knowing **whether the sink commit succeeded**.

Hence each stage needs a defined **business completion milestone**. A checkpoint sufficient for a pure `map` is often insufficient for pipelines with state, joins, or external transactions.

## 2. Distinguishing Six Progress Milestones

An event passes through these milestones, **not necessarily recorded by the same system**:

| Milestone | Question Answered | What Remains Unproven? |
| --- | --- | --- |
| **Fetched/read** | Has the consumer seen the record? | State/side effects exist durably |
| **Dispatched/started** | Did a task pick up the work and start? | The task completed successfully |
| **Applied to working state** | Were computations in RAM/running backend updated? | State was durably checkpointed |
| **Checkpoint completed** | Was a consistent snapshot of state + source progress saved? | External sinks committed effects at that same point |
| **Source acknowledgment/commit** | Can the source consider that progress handled per protocol? | Outputs in other sinks have committed |
| **Sink committed/verified** | Did the sink persist verifiable results/versions? | All inputs/partitions are complete if no manifest exists |

**"Finished reading"**, **"checkpoint complete"**, and **"sink confirmed"** are different assertions. Even a job's `SUCCEEDED` status usually publishes only after required checks across all three pass per contract.

### 2.1. When Can a Record Be Called Completed?

No single definition fits every engine. State clearly in your design:

> A record is completed within processing scope X when its transformations and all mandatory side effects of X have been executed or are guaranteed recoverable by protocol, and acknowledging source progress cannot cause it to vanish after a crash.

If results must reach an external database, **updating an in-RAM `HashMap` is not end-to-end completed**.

## 3. Read Position: Offset, Cursor, Sequence, and Comparison Scope

### 3.1. `lastProcessedOffset` and `nextOffset`

In a log with sequential offsets 0, 1, 2, ...:

~~~text
safely processed: offsets 0, 1, 2
lastProcessedOffset = 2
nextOffset          = 3
~~~

This lesson uses the convention:

\[
nextOffset=\text{first position outside the safe prefix}
\]

Meaning checkpoint `nextOffset=3` represents **prefix [0,3)** already reflected in that checkpoint's state—not "skipped offset 3."

In real broker systems, APIs may call it "committed offset," "acknowledgment cursor," or "resume token" with their own semantics. Never apply this example's custom `nextOffset` blindly to every connector without reading its contract.

### 3.2. Per-Partition Position

A stream with two partitions:

~~~text
P0: offsets 0,1,2,3
P1: offsets 0,1,2,3
~~~

A checkpoint may hold:

~~~json
{
  "nextOffsets": {
    "P0": 2,
    "P1": 1
  }
}
~~~

Meaning **P0 [0,2)** and **P1 [0,1)** are captured in the accompanying state snapshot.

**Never compare `P0 offset 2` directly against `P1 offset 1` to decide which event happened earlier globally.** Offsets are meaningful **only within the log/partition they belong to**.

### 3.3. Source Offsets Are Not Business Sequences

| Field | Scope | Proper Use |
| --- | --- | --- |
| `brokerPartition+offset` | One log partition | Consumption/replay progress |
| `sourceLogPosition`/LSN | One source commit log | Tracking source change position |
| `resumeToken` | One connector/stream contract | Resuming at a replayable position |
| `eventId` | Event identity namespace | Scoped idempotency/dedup |
| `entityVersion` | One entity/key | Business update ordering if promised by source |
| `eventTime` | Business occurrence time | Window assignment, lateness |
| `checkpointId` | One processing snapshot/epoch | Recovery and progress reconciliation |

If `eventId=E-01` is read at P0 offset 0 and later **resent at P1 offset 1**, two different read positions still map to **one logical event**. Advancing offsets properly **does not eliminate the need for deduplication**.

### 3.4. Safe Prefix and Concurrent Processing Within One Partition

A worker might fetch offsets 10, 11, 12 and process them concurrently:

~~~text
offset 10: completed
offset 11: processing
offset 12: completed
~~~

**Never report checkpoint `nextOffset=13`** if recovery would replay only from 13 while offset 11's output is unpreserved.

A system can:

- Track a **contiguous prefix** cursor and advance only to 11.
- Capture additional in-flight state/metadata sufficient to recover overtaken/running records.
- Use an engine's checkpoint protocol coordinating barriers, inputs/outputs, and async tasks.

Never use `max(seenOffset)+1` as safe progress for every concurrent application.

## 4. What a Checkpoint Is and Is Not

A **checkpoint** is a recoverable state snapshot at **a consistent processing boundary**, per engine guarantees. For stateful pipelines, a useful checkpoint usually saves **multiple linked components**, not merely a single offset number.

Illustrative logical structure:

~~~yaml
checkpointId: 42
jobId: sales-2026-11-01
inputSnapshot: orders-v5
rulesVersion: normalize-v3
nextOffsets:
  P0: 2
  P1: 1
state:
  amountBySku:
    BOOK: 40000
    PEN: 120000
  seenEventIds:
    - E-001
    - E-002
    - E-003
watermark: "2026-11-01T10:05:00Z"
outputVersion: 7
~~~

This is an **illustrative example**, not a default format of any specific tool.

### 4.1. Components That May Need to Checkpoint Together

| Component | Why Needed? | Failure When Missing on Recovery |
| --- | --- | --- |
| **Per-partition source positions** | Know where to replay from | Input segment lost or repeated |
| **Keyed aggregates/state** | Retain computed results | Re-initializes at 0 while cursor advanced |
| **Dedup signatures/IDs** | Detect replays and conflicts | An event gets added twice |
| **Pending out-of-order state** | Hold received events awaiting prior versions | Post-ACK crash drops waiting events |
| **Window accumulators** | Emit accurate corrections for event-time windows | Late events reopen empty windows |
| **Watermark and timer state** | Restore on-time/final/cleanup triggers | Duplicate final emissions or premature eviction |
| **Join/reference state** | Recover records awaiting matches | Missing join outputs after restart |
| **Rules/schema/partition epoch** | Maintain uniform processing semantics | Mixing state from two rule versions |
| **Output version/commit metadata** | Retry sink writes safely | Duplicate appends or overwriting newer snapshots |

Not every application needs every field **inside a single checkpoint file**. Yet every still-needed state type must have a **consistent recovery path**.

### 4.2. Checkpoints and Savepoints

In some engines, **checkpoints** are taken automatically for failure recovery, while **savepoints** are triggered deliberately for job upgrades or migrations. Contracts, lifetimes, and portability vary by framework.

Do not swap the terms just because both are "state snapshots." This lesson focuses on **consistent recovery points** without assuming a specific framework API.

### 4.3. Checkpoints Consistent Across State and Position

If a checkpoint saves:

~~~text
nextOffset = 3
sum        = 10  (reflecting only offset 0)
~~~

then replaying from offset 3 skips offsets 1 and 2. This is an **inconsistent checkpoint**.

If a checkpoint saves:

~~~text
nextOffset = 1
sum        = 60  (already reflecting offsets 0,1,2)
~~~

then replaying from 1 re-adds offsets 1 and 2 unless dedup/idempotency exists; the checkpoint also fails to represent a clean prefix.

A valid logical snapshot binds:

\[
State(C)=
\operatorname{fold}(\text{input prefixes specified by }Positions(C))
\]

under defined rules, dedup scope, and classification branches. When an engine permits **in-flight** data or state beyond a simple prefix, the checkpoint must capture enough metadata to reconstruct those cases accurately.

## 5. Three Commonly Cited Guarantees

| Guarantee | Meaning Within Stated Scope | Risk to Understand |
| --- | --- | --- |
| **At-most-once** | A unit of work is applied no more than once under that protocol | Events may be **lost** on failure |
| **At-least-once** | When source and recovery meet the contract, valid events run at least once | May **repeat** due to replay/retry |
| **Exactly-once** | Logical effects are observed once within the committed scope | Must define scope: state, output, transaction, sink |

### 5.1. At-Most-Once: Advancing Progress Too Early

~~~mermaid
sequenceDiagram
    participant Src as Source
    participant W as Worker
    Src->>W: offset 10
    W->>Src: ACK offset 10
    Note over W: Crash before state/sink is safe
    Note over Src: Does not replay offset 10 per contract
~~~

If an ACKed offset is not redelivered while computation never committed, the event can be lost. In exchange, no replay avoids certain duplicate attempts.

### 5.2. At-Least-Once: Replay Increases Completion Reliability

~~~mermaid
sequenceDiagram
    participant Src as Source
    participant W as Worker
    participant Out as Sink
    Src->>W: offset 10
    W->>Out: Write result
    Out-->>W: Commit succeeded
    Note over W: Crash before ACK offset
    Src->>W: Replay offset 10
    W->>Out: Resend result
~~~

If the sink accepts `ADD amount=10` and increments on every request, replay double-counts. **At-least-once delivery does not mean at-least-once correctness** when the sink lacks idempotency/transactions.

### 5.3. Exactly-Once Must Always Carry a Scope

A system can guarantee **exactly-once state updates across checkpoints/replays** while still writing to an external HTTP endpoint or database with **at-least-once**. If that endpoint does not deduplicate, external effects can repeat.

You can achieve **effectively-once business effects** when:

- Events carry sufficiently stable idempotency keys.
- Sinks execute proper upserts/unique constraints/transactions.
- Retries of identical results produce no new effects.
- Conflicts with matching key/version and different payload are rejected.
- Source, state, and sink have a recovery protocol that never drops data.

**Never claim "system-wide exactly-once" just because you use Kafka, checkpoints, `ConcurrentHashMap`, single-DB transactions, or `parallelStream()`.** Specify **which source, which operators, which sinks, and which commit boundaries**.

## 6. Failure Windows: Where Can Crashes Strike?

Consider event `E-01` increasing revenue by 100 VND:

| Failure Point | Possible Remaining State | Recovery Action Needed |
| --- | --- | --- |
| Before reading | Nothing changed | Read from checkpoint position |
| Read, before state update | Event in RAM/in-flight | Replay or restore pending items |
| Updated RAM state, before checkpoint | New working state may vanish | Restore old checkpoint and replay exact prefix |
| Checkpointed state + cursor, before sink send | Restored state already includes event | Continue/retry publish by version |
| Sink committed, ACK lost | Sink may already hold effect | Query sink by idempotency key/transaction |
| Early source ACK, checkpoint unpersisted | Risk of unreplayable loss | **Data-loss window** that must be avoided |
| New checkpoint, sink still on old version | State and output temporarily diverge | Recovery publication/reconciliation protocol |
| Sink has final output, job status unwritten | Output may be right, status non-terminal | Read back sink, then publish `SUCCEEDED` |

### 6.1. "Checkpoint Succeeded" Does Not Alone Mean Sink Succeeded

When a checkpoint completes, it proves state and read positions **are recoverable** at a milestone. Yet:

- The sink may not have received that milestone's snapshot yet.
- The sink may be mid-way through multiple files/transactions.
- The ACK to the coordinator may have been lost.
- Downstream may still see an older output version.

Thus job states typically need to distinguish:

~~~text
PROCESSING
CHECKPOINTED
PUBLISHING
COMMIT_UNKNOWN / RECOVERING
SUCCEEDED
FAILED
~~~

**A checkpoint is part of a result-guarantee protocol, not the final result.**

### 6.2. Two Questions Before ACKing

1. If this ACK stops the source from **replaying** that input segment, is any data still unpersisted or unrecoverable?
2. If the ACK **fails to record** and the source replays, can state and sink handle the replay without doubling effects?

A design answering only question 1 and ignoring question 2 invites double counting; answering only question 2 and ignoring question 1 invites data loss.

## 7. Which Protocols Bind Positions, State, and Sinks?

### 7.1. State + Progress Checkpoint Protocol

One model:

~~~text
Process input prefix
  → update keyed/window/dedup state
  → checkpoint snapshot(state, nextOffsets, rulesVersion)
  → confirm durable checkpoint
  → ACK/commit source position per contract
~~~

This is a **conceptual pattern**, not a mandatory callback sequence for every stream engine. In frameworks using checkpoint barriers, input progress and state typically coordinate via dedicated engine mechanics.

**Never store new offsets in one place and old state in another non-transactionally** and call them a unified checkpoint.

### 7.2. Sink Transaction/Commit Protocol

A transactional-sink architecture:

~~~text
1. Write temporary outputs per checkpoint/epoch
2. Wait for barriers and consistent state snapshot
3. Commit or abort temporary outputs per protocol
4. Publish only committed versions
5. On retry, recognize old epochs/versions
~~~

Systems lacking distributed transactions can use **idempotent upserts** combined with readback and source replay, or the **outbox pattern** backed by a transactional source of truth. The choice depends on business guarantees and sink capabilities.

### 7.3. Never Append Report Snapshots

Suppose a final snapshot is:

~~~text
jobId=sales-01
reportVersion=2
amountBySku={PEN:100,BOOK:200}
~~~

On retrying the same snapshot, a sink keyed by `(jobId,reportVersion)` should:

- Return idempotent success if content is **identical**.
- Raise `CONFLICT` if the version key matches with different content.
- Never add another 300 to totals just because the client resent it.

Conversely, **delta appends** need per-delta idempotency keys ensuring each delta applies once. Snapshots and deltas **cannot share commit rules** if downstream cannot tell record types apart.

## 8. Checkpoints, State, and Outputs Must Align on Versions Too

A checkpoint cannot be restored arbitrarily under a new rule version without a migration plan:

~~~text
Checkpoint C17:
    rulesVersion = normalize-v1
    dedupKey = eventId
    amountBySku[PEN] = 100
    nextOffsets[P0] = 50

New job version:
    rulesVersion = normalize-v2
    dedupKey = (source,eventId)
~~~

If deduplication keys or valid/invalid classification rules changed, **old state may no longer be interpretable** under the new rules. Continuing to add to that state without recomputing makes results unverifiable.

### 8.1. Metadata Often Requiring Reconciliation

- `jobId`/`runId` and input snapshot.
- `schemaVersion`, `rulesVersion`, `serializationVersion`.
- Partition/ownership epoch.
- Dedup key namespace and retention.
- `checkpointId`, per-source/partition positions.
- Window definitions, timezone, watermark/allowed lateness.
- Sink output version, commit marker, or transaction ID.

When migrating:

1. Verify old-to-new state schema compatibility.
2. If changing partitioning, migrate keyed state, dedup history, and pending records together.
3. Use epochs/leases/fencing so old owners cannot write after new owners.
4. Compare results against an authoritative source at a reproducible point.
5. Publish the new version only after acceptance criteria pass.

### 8.2. Cursors Are Not Always Contiguous

A consumer might read offset 100 and then 105 due to compaction, filtering, or source traits. Never assume a record exists at every intermediate offset.

The Java example below uses **contiguous offsets 0,1,2,3** on a simulated immutable log. That is a **pedagogical simplification**, not a universal property of every source.

## 9. Hands-On Example: Two Partitions, Checkpoints, and Crash

We design a simulated batch job for **integer VND** revenue. Inputs are already decoded Java records, each having:

~~~text
SourceRecord(
    offset,                         // position within one partition
    Payload(eventId, sku, amount)   // business content
)
~~~

Each valid `eventId` is added **once across the entire job**, even when delivered on two partitions. `amount>0` and `sku∈{A,B}`; this simplified example omits other pricing/currency concerns. Invalid records still advance read progress once **classified and counted** per contract.

### 9.1. Frozen Input Source

| Partition | Offset | Event ID | SKU | Amount (VND) | Logical Outcome |
| --- | ---: | --- | --- | ---: | --- |
| P0 | 0 | E-01 | A | 100 | ACCEPTED |
| P0 | 1 | E-02 | B | 40 | ACCEPTED |
| P0 | 2 | E-03 | A | 30 | ACCEPTED |
| P0 | 3 | E-04 | B | 60 | ACCEPTED |
| P1 | 0 | E-05 | A | 20 | ACCEPTED |
| P1 | 1 | E-01 | A | 100 | **Cross-partition** DUPLICATE |
| P1 | 2 | E-06 | A | −7 | INVALID |
| P1 | 3 | E-07 | B | 10 | ACCEPTED |

Final answers when processed accurately:

\[
8_{\mathrm{read}}=
6_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+
1_{\mathrm{invalid}}
\]

\[
amount_A=100+30+20=150
\]

\[
amount_B=40+60+10=110
\]

\[
grandTotal=260\ \text{VND}
\]

Crucially, `P1 offset 1` carries E-01—**another delivery of the same logical event** seen at `P0 offset 0`. Therefore, the example's deduplication state requires **job-wide scope**, not a separate `HashSet` per partition.

### 9.2. Checkpoint C1

Under an illustrative schedule:

~~~text
P0 offset 0: E-01 A+100
P1 offset 0: E-05 A+20
P0 offset 1: E-02 B+40
CHECKPOINT C1
~~~

Valid snapshot:

~~~json
{
  "checkpointId": 1,
  "nextOffsets": {"P0": 2, "P1": 1},
  "totals": {"A": 120, "B": 40},
  "seenEventIds": ["E-01", "E-05", "E-02"],
  "received": 3,
  "accepted": 3,
  "duplicate": 0,
  "invalid": 0
}
~~~

**C1 is not the final result**: it reflects only **3/8 deliveries**, and both partitions still hold data.

### 9.3. Crash Before Next Checkpoint

After C1, the worker processes further:

~~~text
P0 offset 2: E-03 A+30
P1 offset 1: E-01 replay → DUPLICATE
P1 offset 2: E-06 amount -7 → INVALID
CRASH (before checkpoint C2 completes)
~~~

RAM state right before the crash may look like:

~~~text
nextOffsets={P0=3,P1=3}
totals={A=150,B=40}
received=6,accepted=4,duplicate=1,invalid=1
~~~

When recovering solely from checkpoint **C1**, the right step is **reverting to**:

~~~text
nextOffsets={P0=2,P1=1}
totals={A=120,B=40}
received=3,accepted=3,duplicate=0,invalid=0
~~~

The three events processed after C1 are **replayed from their log positions**. Never add pre-crash RAM `totals` onto C1's `totals`; old RAM is no longer a source of truth for recovery.

### 9.4. Resuming from C1 to Checkpoint C2

After restart, the program reads the exact **suffix of each partition**:

~~~text
P0: offsets 2,3
P1: offsets 1,2,3
~~~

State after processing:

~~~text
nextOffsets={P0=4,P1=4}
totals={A=150,B=110}
received=8,accepted=6,duplicate=1,invalid=1
~~~

Next, save checkpoint C2 with state and positions. Only after reconciling full manifest coverage does the program send **a versioned snapshot report by runId/version** to the idempotent sink.

### 9.5. Lost Sink ACK Still Must Not Double-Count

Suppose the sink stored `grandTotal=260`, yet the ACK to the coordinator got lost. The coordinator resends **the exact report version**:

~~~text
publish runId=sales-2026-11-01/v1 → STORED
ACK lost
publish runId=sales-2026-11-01/v1 → SAME_REPORT_REPLAY_IGNORED
readback → total=260, version=v1
mark job SUCCEEDED
~~~

This is an **in-RAM simulation of idempotency**. Production requires a durable sink and real commit/transaction/unique-key protocols; durability cannot be inferred from an illustrative `HashMap`.

## 10. Java 17: Checkpoints, Recovery, and Idempotent Result Writes

The program below demonstrates **consistency across three components**:

1. **Next read positions** for P0, P1 stored as `Map<String,Long>`.
2. **Processing state** holding SKU totals, payloads of seen IDs, and classification counters.
3. **Final result** written by `(jobId,reportVersion)` under an idempotent retry policy.

Technical design points:

- `nextOffsets[partition]` represents **the first position outside the checkpointed prefix**.
- `State.consume()` rejects out-of-order offsets to prevent skipping gaps.
- `Checkpoint` uses `Map.copyOf` so snapshots never share mutable maps with `State`.
- `State.restore(...)` allocates fresh maps, ensuring post-crash execution never mutates the old checkpoint.
- `seenEventIds` is **job-wide** to suppress E-01 reappearing across two partitions.
- `Math.addExact` guards against overflow instead of silent wraparound.
- `Report` carries source provenance and reconciliation counters.
- `InMemorySink` ignores repeated snapshots and raises a conflict if the same version key has differing content.

**Limitations:** Both the checkpoint store and sink here reside in RAM with no transaction spanning them; `crash` only simulates **discarding working state** and restoring the checkpoint. Never cite this example to claim real durability or exactly-once under power loss or network failures.

### 10.1. Complete Source Code

Save as **`CheckpointAndPositionDemo.java`**, requires JDK 17+:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class CheckpointAndPositionDemo {
    record Payload(String eventId, String sku, long amount) {}

    record SourceRecord(long offset, Payload payload) {}

    record Checkpoint(
        int generation,
        String jobId,
        String inputSnapshot,
        String rulesVersion,
        Map<String, Long> nextOffsets,
        Map<String, Long> totals,
        Map<String, Payload> seenEventIds,
        long received,
        long accepted,
        long duplicate,
        long invalid
    ) {
        Checkpoint {
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
            seenEventIds = Map.copyOf(seenEventIds);
        }
    }

    static final class State {
        final Map<String, Long> nextOffsets = new TreeMap<>();
        final Map<String, Long> totals = new TreeMap<>();
        final Map<String, Payload> seen = new HashMap<>();

        long received;
        long accepted;
        long duplicate;
        long invalid;

        State(Collection<String> partitionIds) {
            for (String partition : partitionIds) {
                nextOffsets.put(partition, 0L);
            }
        }

        static State restore(Checkpoint checkpoint) {
            State state = new State(
                checkpoint.nextOffsets().keySet());
            state.nextOffsets.clear();
            state.nextOffsets.putAll(checkpoint.nextOffsets());
            state.totals.putAll(checkpoint.totals());
            state.seen.putAll(checkpoint.seenEventIds());
            state.received = checkpoint.received();
            state.accepted = checkpoint.accepted();
            state.duplicate = checkpoint.duplicate();
            state.invalid = checkpoint.invalid();
            return state;
        }

        Checkpoint snapshot(
            int generation, String jobId,
            String inputSnapshot, String rulesVersion
        ) {
            return new Checkpoint(
                generation, jobId, inputSnapshot,
                rulesVersion, nextOffsets, totals, seen,
                received, accepted, duplicate, invalid);
        }

        void consume(String partition, SourceRecord record) {
            Long next = nextOffsets.get(partition);
            if (next == null || record == null
                || record.offset() != next.longValue()) {
                throw new IllegalStateException(
                    "SOURCE_POSITION_MISMATCH");
            }
            long advanced = Math.addExact(next, 1L);
            long nextReceived = Math.addExact(received, 1L);
            Payload payload = record.payload();

            if (payload == null
                || payload.eventId() == null
                || payload.eventId().isBlank()
                || payload.sku() == null
                || !Set.of("A", "B").contains(payload.sku())
                || payload.amount() <= 0L) {
                // Illustrates rule: count invalid then advance cursor.
                // Production needs an explicit quality/quarantine policy.
                long nextInvalid = Math.addExact(invalid, 1L);
                invalid = nextInvalid;
                received = nextReceived;
                nextOffsets.put(partition, advanced);
                return;
            }

            Payload prior = seen.get(payload.eventId());
            if (prior != null) {
                if (!prior.equals(payload)) {
                    // Detected same ID with different payload.
                    // Do NOT advance cursor or publish state.
                    throw new IllegalStateException(
                        "DUPLICATE_PAYLOAD_CONFLICT");
                }
                long nextDuplicate = Math.addExact(
                    duplicate, 1L);
                duplicate = nextDuplicate;
                received = nextReceived;
                nextOffsets.put(partition, advanced);
                return;
            }

            long nextAmount = Math.addExact(
                totals.getOrDefault(payload.sku(), 0L),
                payload.amount());
            long nextAccepted = Math.addExact(accepted, 1L);

            // All potentially failing checks completed
            // before mutating local state.
            totals.put(payload.sku(), nextAmount);
            seen.put(payload.eventId(), payload);
            accepted = nextAccepted;
            received = nextReceived;
            nextOffsets.put(partition, advanced);
        }

        long grandTotal() {
            return totals.values().stream()
                .mapToLong(Long::longValue)
                .reduce(0L, Math::addExact);
        }
    }

    static final class InMemoryCheckpointStore {
        private Checkpoint latest;

        void save(Checkpoint checkpoint) {
            if (latest != null
                && checkpoint.generation()
                    <= latest.generation()) {
                throw new IllegalStateException(
                    "STALE_CHECKPOINT_GENERATION");
            }
            latest = checkpoint;
        }

        Checkpoint readLatest() {
            if (latest == null) {
                throw new IllegalStateException(
                    "NO_CHECKPOINT_AVAILABLE");
            }
            return latest;
        }
    }

    record Report(
        String jobId,
        int reportVersion,
        String inputSnapshot,
        String rulesVersion,
        Map<String, Long> nextOffsets,
        Map<String, Long> totals,
        long received,
        long accepted,
        long duplicate,
        long invalid,
        long grandTotal
    ) {
        Report {
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
        }
    }

    enum PublishResult {
        STORED,
        SAME_REPORT_REPLAY_IGNORED
    }

    static final class InMemorySink {
        private final Map<String, Report> reports =
            new HashMap<>();

        static String key(Report report) {
            return report.jobId() + "/v"
                + report.reportVersion();
        }

        PublishResult publish(Report report) {
            String idempotencyKey = key(report);
            Report prior = reports.putIfAbsent(
                idempotencyKey, report);
            if (prior == null) {
                return PublishResult.STORED;
            }
            if (!prior.equals(report)) {
                throw new IllegalStateException(
                    "REPORT_VERSION_CONFLICT");
            }
            return PublishResult.SAME_REPORT_REPLAY_IGNORED;
        }

        Report read(String idempotencyKey) {
            return reports.get(idempotencyKey);
        }

        int count() {
            return reports.size();
        }
    }

    static SourceRecord row(
        long offset, String eventId,
        String sku, long amount
    ) {
        return new SourceRecord(
            offset, new Payload(eventId, sku, amount));
    }

    static void consumeAt(
        State state,
        Map<String, List<SourceRecord>> source,
        String partition, int index
    ) {
        state.consume(partition, source.get(partition).get(index));
    }

    static String sorted(Map<String, Long> map) {
        return new TreeMap<>(map).toString();
    }

    static void assertEqualState(
        State state, Map<String, Long> expectedPositions,
        Map<String, Long> expectedTotals,
        long received, long accepted,
        long duplicate, long invalid
    ) {
        if (!state.nextOffsets.equals(expectedPositions)
            || !state.totals.equals(expectedTotals)
            || state.received != received
            || state.accepted != accepted
            || state.duplicate != duplicate
            || state.invalid != invalid
            || state.received
                != state.accepted + state.duplicate
                    + state.invalid) {
            throw new IllegalStateException(
                "STATE_RECONCILIATION_FAILED");
        }
    }

    public static void main(String[] args) {
        String jobId = "sales-2026-11-01";
        String snapshotId = "snapshot-sales-v1";
        String rulesVersion = "normalize-v1";

        Map<String, List<SourceRecord>> source = Map.of(
            "P0", List.of(
                row(0, "E-01", "A", 100),
                row(1, "E-02", "B", 40),
                row(2, "E-03", "A", 30),
                row(3, "E-04", "B", 60)
            ),
            "P1", List.of(
                row(0, "E-05", "A", 20),
                row(1, "E-01", "A", 100),
                row(2, "E-06", "A", -7),
                row(3, "E-07", "B", 10)
            )
        );

        InMemoryCheckpointStore checkpoints =
            new InMemoryCheckpointStore();
        State state = new State(source.keySet());

        // Process 3 events and save C1:
        consumeAt(state, source, "P0", 0);
        consumeAt(state, source, "P1", 0);
        consumeAt(state, source, "P0", 1);

        Checkpoint c1 = state.snapshot(
            1, jobId, snapshotId, rulesVersion);
        checkpoints.save(c1);
        assertEqualState(
            state, Map.of("P0", 2L, "P1", 1L),
            Map.of("A", 120L, "B", 40L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "checkpoint1 positions="
                + sorted(c1.nextOffsets())
                + " totals=" + sorted(c1.totals()));

        // After C1, crash during work before C2.
        consumeAt(state, source, "P0", 2);
        consumeAt(state, source, "P1", 1);
        consumeAt(state, source, "P1", 2);
        System.out.println(
            "beforeCrash positions="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // Working state lost; recover solely from saved C1.
        Checkpoint durableReference =
            checkpoints.readLatest();
        if (durableReference.generation() != 1
            || !durableReference.jobId().equals(jobId)
            || !durableReference.inputSnapshot()
                .equals(snapshotId)
            || !durableReference.rulesVersion()
                .equals(rulesVersion)) {
            throw new IllegalStateException(
                "CHECKPOINT_METADATA_MISMATCH");
        }

        state = State.restore(durableReference);
        assertEqualState(
            state, Map.of("P0", 2L, "P1", 1L),
            Map.of("A", 120L, "B", 40L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "restored positions="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // Replay exact remaining suffix of EACH partition.
        for (String partition : List.of("P0", "P1")) {
            List<SourceRecord> log = source.get(partition);
            long next = state.nextOffsets.get(partition);
            while (next < log.size()) {
                state.consume(
                    partition, log.get(Math.toIntExact(next)));
                next++;
            }
        }

        assertEqualState(
            state, Map.of("P0", 4L, "P1", 4L),
            Map.of("A", 150L, "B", 110L),
            8L, 6L, 1L, 1L);

        // Same eventId with differing payload:
        // must fail-closed without advancing source cursor.
        State conflictProbe = State.restore(c1);
        boolean conflictRejected = false;
        try {
            conflictProbe.consume(
                "P0", row(2, "E-01", "A", 999));
        } catch (IllegalStateException ex) {
            conflictRejected =
                "DUPLICATE_PAYLOAD_CONFLICT"
                    .equals(ex.getMessage());
        }
        if (!conflictRejected) {
            throw new IllegalStateException(
                "CONFLICT_NOT_REJECTED");
        }
        assertEqualState(
            conflictProbe,
            Map.of("P0", 2L, "P1", 1L),
            Map.of("A", 120L, "B", 40L),
            3L, 3L, 0L, 0L);

        // C2: bind state AND read positions in same snapshot.
        Checkpoint c2 = state.snapshot(
            2, jobId, snapshotId, rulesVersion);
        checkpoints.save(c2);
        if (checkpoints.readLatest() != c2) {
            throw new IllegalStateException(
                "CHECKPOINT_READBACK_FAILED");
        }

        // Verify MANIFEST coverage and business result.
        long expectedDeliveries = source.values().stream()
            .mapToLong(List::size)
            .sum();
        long grandTotal = state.grandTotal();
        if (state.received != expectedDeliveries
            || state.seen.size() != 6
            || grandTotal != 260L) {
            throw new IllegalStateException(
                "FINAL_COVERAGE_FAILED");
        }

        Report report = new Report(
            jobId, 1, snapshotId, rulesVersion,
            c2.nextOffsets(), c2.totals(),
            c2.received(), c2.accepted(),
            c2.duplicate(), c2.invalid(), grandTotal);

        InMemorySink sink = new InMemorySink();
        PublishResult first = sink.publish(report);

        // Simulate lost ACK from first publish attempt.
        PublishResult replay = sink.publish(report);
        Report readback = sink.read(InMemorySink.key(report));

        // Same version key, different content: refuse overwrite.
        boolean reportConflictRejected = false;
        try {
            Report inconsistent = new Report(
                jobId, 1, snapshotId, rulesVersion,
                c2.nextOffsets(),
                Map.of("A", 151L, "B", 110L),
                c2.received(), c2.accepted(),
                c2.duplicate(), c2.invalid(), 261L);
            sink.publish(inconsistent);
        } catch (IllegalStateException ex) {
            reportConflictRejected =
                "REPORT_VERSION_CONFLICT"
                    .equals(ex.getMessage());
        }

        if (first != PublishResult.STORED
            || replay
                != PublishResult.SAME_REPORT_REPLAY_IGNORED
            || !reportConflictRejected
            || !report.equals(readback)
            || sink.count() != 1) {
            throw new IllegalStateException(
                "SINK_IDEMPOTENCY_FAILED");
        }

        System.out.println(
            "checkpoint2 positions="
                + sorted(c2.nextOffsets())
                + " totals=" + sorted(c2.totals()));
        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
                + " invalid=%d grandTotal=%d%n",
            state.received, state.accepted,
            state.duplicate, state.invalid, grandTotal);
        System.out.println("conflictRejected=true");
        System.out.println("publishFirst=" + first);
        System.out.println("publishReplay=" + replay);
        System.out.println("reportConflictRejected=true");
        System.out.println("sinkReadback=PASS");
        System.out.println("status=SUCCEEDED");
    }
}
~~~

Compile and run in a directory with JDK 17 or higher:

~~~bash
javac CheckpointAndPositionDemo.java
java CheckpointAndPositionDemo
~~~

Expected output:

~~~text
checkpoint1 positions={P0=2, P1=1} totals={A=120, B=40}
beforeCrash positions={P0=3, P1=3} totals={A=150, B=40}
restored positions={P0=2, P1=1} totals={A=120, B=40}
checkpoint2 positions={P0=4, P1=4} totals={A=150, B=110}
received=8 accepted=6 duplicate=1 invalid=1 grandTotal=260
conflictRejected=true
publishFirst=STORED
publishReplay=SAME_REPORT_REPLAY_IGNORED
reportConflictRejected=true
sinkReadback=PASS
status=SUCCEEDED
~~~

### 10.2. Verifying Milestones C1/C2

| Milestone | `nextOffsets` | A/B State | Counters | Meaning |
| --- | --- | --- | --- | --- |
| C1 | P0=2, P1=1 | A=120, B=40 | received=3, accepted=3 | First safe snapshot |
| Before crash | P0=3, P1=3 | A=150, B=40 | received=6, accepted=4, duplicate=1, invalid=1 | **Uncheckpointed** working state |
| After restoring C1 | P0=2, P1=1 | A=120, B=40 | received=3, accepted=3 | Discards RAM edits made post-checkpoint |
| C2 | P0=4, P1=4 | A=150, B=110 | received=8, accepted=6, duplicate=1, invalid=1 | Full source manifest and reconciliation |
| Sink after retry | Report v1 under 1 key | Total 260 | Same content published twice | Modeled idempotency |

**Never subtract C1's totals from pre-crash working state totals and treat the difference as a delta to add during recovery.** Recovery must replay the exact source slice omitted from the checkpoint.

### 10.3. Why Must `seen` Travel with the Checkpoint?

E-01 was applied when reading P0 offset 0. After C1, P1 offset 1 delivers E-01 again. If you restore `nextOffsets` and `totals` yet **omit `seenEventIds`**, that replay gets added another 100:

~~~text
Correct A = 150
Wrong A if dedup state lost = 250
~~~

Having accurate offsets without dedup state still produces wrong business results.

In production, keeping job-wide `seenEventIds` in memory can grow large. You can use a **durable idempotency store, partition by dedup key, or maintain a contracted retention horizon**, yet never switch to a per-partition local `Set` when E-01 can arrive across multiple partitions.

### 10.4. Why Does `Report` Embed Read Positions and Rules Version?

The final report needs more than monetary totals; it needs **provenance**:

~~~text
inputSnapshot = snapshot-sales-v1
rulesVersion  = normalize-v1
nextOffsets   = {P0:4,P1:4}
~~~

When reconciling against the source, you know the exact data and rule version that generated the output. If a report sharing the same job/version has different `nextOffsets` or payload, `InMemorySink` flags a **conflict** instead of silently overwriting.

### 10.5. Key Limitations of the Illustrative Code

1. `InMemoryCheckpointStore` is a single `latest` field; a real process restart wipes it. Production needs a **durable backend** with atomic snapshots/commits.
2. `InMemorySink` lacks transactions, disk, replication, and access control; it shows only **idempotency logic**.
3. `Checkpoint` snapshots maps at a point in a **sequential flow**. When multiple workers mutate state, you need barriers/consistent snapshots and proper synchronization—never call `Map.copyOf` mid-mutation across threads and assume a consistent checkpoint.
4. Contiguous offsets and an immutable source are **assumptions** of the mock source. Brokers can have gaps, transaction markers, or different position formats.
5. `seen` stores all historical IDs; unbounded streams must define horizons, stores, and replay mechanics.
6. INVALID records are **counted** and advance the cursor; if durable quarantine is required, persist to quarantine via transaction/idempotency before treating the invalid branch as done.
7. The code detects **same-ID conflicts** by throwing an exception without auto-fixing bad sources; operations must investigate or quarantine per contract.
8. The code omits concurrent updates, source rebalances, watermarks, session merging, and distributed sink commits.
9. `status=SUCCEEDED` prints after checking the in-RAM report; production must **persist job status durably** and support recovering status writes.
10. Do not assume **two partitions can execute independently in parallel** if global dedup spans both; use keyed routing, shared transactional dedup, or controlled fan-in.

This program illustrates **the relationship between read positions, checkpoints, and processing**, not a production engine implementation.

## 11. Taking Consistent Checkpoints Under Parallel Processing

In single-JVM batch jobs, tasks can pause at a **barrier**, collect results cleanly, and snapshot. In distributed streaming, multiple operators may still be receiving messages when a checkpoint begins.

### 11.1. The "New State, Old Input Cursor" Problem and Vice Versa

~~~mermaid
sequenceDiagram
    participant Src as Partition P0
    participant A as Operator A
    participant B as Operator B
    participant Cp as Checkpoint coordinator
    Src->>A: offset 10
    A->>B: transformed(10)
    Cp->>A: Checkpoint barrier C5
    A-->>Cp: State A + source position
    Note over B: In-flight input from A may remain
    Cp->>B: Checkpoint barrier C5
    B-->>Cp: State B / pending per protocol
    Note over Cp: Complete C5 only when all required parts finish
~~~

If a checkpoint captures upstream state already including offset 10 while downstream hasn't persisted the corresponding output/in-flight record, the system must ensure:

- Barriers are **aligned** to form a consistent protocol cut, or
- In-flight messages are **persisted into the checkpoint** when unaligned checkpointing is chosen, or
- Another snapshot protocol proves zero loss or double counting on recovery.

**Broadcasting `CHECKPOINT_NOW` to every worker is never sufficient on its own.** Timing and records in flight across network buffers affect consistency.

### 11.2. Checkpoint Barriers vs. Job Completion Barriers

| Criterion | Checkpoint Barrier | Completion Barrier |
| --- | --- | --- |
| Goal | Save a consistent recovery point while the job runs | Confirm required source/work scope finished |
| Typical occurrence | Periodically in streaming or per stage/epoch | End of batch, micro-batch, or window per contract |
| Requirements | Valid state, progress, in-flight, and sink protocol | Coverage, quality, merges, and output commit |
| Stops the job? | Not necessarily | May move finite jobs to terminal state |
| Risk if misunderstood | Loss/double counting on recovery | Publishing partial results as final |

An unbounded stream can finish **thousands of checkpoints** while the stream itself **never reaches `SUCCEEDED` for the entire source**.

### 11.3. Async I/O and In-Flight Work

A worker might issue async DB queries for offsets 10 and 11 and checkpoint while both Futures are still running.

If the checkpoint saves only `lastFetchedOffset=12` without preserving pending operations, a crash loses results for offsets 10 and 11. Options:

- Wait for all required in-flight work to finish at the barrier.
- Capture in-flight metadata for safe replay.
- Decouple source acknowledgement from fetching, advancing only the safe prefix.
- Rely on sink idempotency when DB operations may have committed before the crash.

Increasing concurrency without updating checkpoint semantics introduces **hard-to-reproduce bugs** that trigger only when crashes land inside narrow gaps.

## 12. Impact of Keyed State, Windows, and Dedup

### 12.1. Keyed State Must Align with Ownership and Source Progress

A record `orderId=O-01, version=7` updates `O-01`'s state. Scaling from 4 to 8 workers can reassign that key's owner.

Restore **together**:

- Applied value and version for `O-01`.
- Required dedup history/IDs.
- Higher-version events sitting in `PENDING` due to gaps.
- Matching source cursor/offsets and epochs.
- Current owner's sink write authority.

If an old worker still sends a retried `version=6` after the new worker committed `version=7`, the sink must enforce **fencing/version rules** so stale state never overwrites newer state.

**Proper checkpoints do more than snapshot Maps; they specify who owns the right to keep mutating those Maps after recovery/rebalance.**

### 12.2. Window State and Watermarks

For event-time window `[10:00,10:05)` allowing 2 minutes of lateness:

~~~text
W=10:05 → may emit ON_TIME
W=10:06 → a late event at 10:04 may update the window
W=10:07 → emit FINAL under illustrative late policy
W=10:08 → clean up state if retention/commit met
~~~

If a checkpoint saves only `windowSum=150` without **watermarks/timers, output versions, or FINAL flags**, a restart can:

- Re-emit ON_TIME as a new delta.
- Drop the FINAL timer.
- Evict state before a valid late event applies.
- Reopen a window after cleanup.

Window lifecycles and source replays must be co-designed. **Watermarks are not committed source offsets**, and advancing watermarks does not prove all source events required by business logic arrived.

### 12.3. Dedup TTL Is Part of the Recovery Contract

If the source can replay events after 24 hours while dedup IDs expire in 5 minutes, late replays can be double-counted while windows still permit updates or sinks accept deltas.

Conversely, if all events for finalized windows are **rejected** by contract with no online history modification path, some local dedup state may be cleared with the window. That depends on correction/backfill rules, not a universal formula.

Define:

\[
H_{\mathrm{dedup}}\ge
H_{\mathrm{replay\ can\ affect\ output}}
\]

as a **business design constraint**, not something always satisfied by a wall-clock TTL. When retaining every ID in RAM is infeasible, use disk-backed state, sink unique constraints, or snapshot recomputation from the source.

### 12.4. Join State

Suppose stream A carries `PaymentReceived(orderId)` and stream B carries `OrderCreated(orderId)`. A payment may be read, placed into pending join state, and ACKed at the source before its order arrives.

If pending joins are not checkpointed and the worker crashes, that payment can **disappear from join outputs**. Checkpoints must preserve pending records, timeout/late policies, and progress for **both sources** at a consistent boundary.

Under joins with retractions/updates, storing only joined counts is often insufficient to revise outputs when one source record changes.

## 13. Batch, Micro-Batch, and Streaming: Same Principles, Different Boundaries

| Aspect | Finite Batch | Micro-Batch | Continuous Streaming |
| --- | --- | --- | --- |
| Source | Frozen snapshot/file/range | Per-epoch offset/range | Continuous log/stream |
| Read position | Byte range/file manifest, row/partition progress | Start/end offsets per batch | Continuous offsets/checkpoints |
| State | Intra-job aggregates, staging | State retained across batches | Long-lived keyed/window/join state |
| Recovery point | Mid-stage checkpoints or task reruns | Epoch checkpoints | Periodic barriers/snapshots |
| Completion | Full manifest, quality checks, sink commit | Epoch completion and output commit | No whole-stream final unless intentionally stopped |
| Replay | Rerun range/task | Rerun uncommitted epoch | Reconsume from checkpoint |
| Output | Publish versioned snapshot | Idempotent epoch output | Upsert/delta/transaction per sink |
| Notable risk | Partial tasks or half-written sinks | Duplicate output on batch rerun | State retention, late events, prolonged failures |

### 13.1. Batch: Never Use Offsets Alone to Prove Completeness

With 10 input files, a job succeeds only if it processed the exact **set of files/ranges in the manifest**—not simply because a worker reached `nextOffset=1000`.

A file may mutate after another task reads it, or a range may be missed by bad partitioning. Bind checkpoints and outputs with:

- Immutable `inputSnapshot` or appropriate version/ETag.
- Expected list of ranges/partitions.
- Accepted task results, attempt identities, and checksums if needed.
- Policies for invalid/duplicate/conflict handling.
- Output staging and commit markers.

A batch job may skip intermediate checkpoints and **rerun the entire job** from the source snapshot, provided reruns **never duplicate sink outputs**.

### 13.2. Micro-Batch: Checkpointing by Epoch

Example:

~~~text
epoch 41: consume offsets [100,120), publish version 41, commit
epoch 42: consume offsets [120,150), sink timeout
restart : rerun epoch 42 or recover state/commit marker
epoch 43: advance only when protocol ensures 42 isn't skipped
~~~

To retry epoch 42:

- The epoch's source offset/range set must be frozen.
- Prior epoch state and epoch 42's changes must be reconstructible.
- The sink needs idempotency by `(jobId,epoch,outputKey)` or equivalent transactions.
- Never treat `batch #42 computation finished` as `epoch 42 output committed`.

If the same record gets assigned to **two epochs** due to overlap or faulty replay, explicit dedup/identity is needed rather than trusting epoch numbers alone.

### 13.3. Unbounded Streaming: Checkpoints Do Not Finalize the Stream

While a stream receives new data, `checkpointId=500` shows the system has a **recovery milestone**, not that "all data is finished." Continue monitoring:

- Source lag / per-partition offset progress.
- Watermark lag and unfinalized windows.
- Pending event gaps, join state, and dedup retention.
- Checkpoint duration/age/failures.
- Sink commits/backpressure and output freshness.

In distributed streaming, checkpoints **commit/ack across multiple components** via protocol. Never replace that with workers calling `commitOffset()` at arbitrary times.

## 14. Checkpoints and Backpressure

### 14.1. Checkpoints Consume Resources Too

Taking a checkpoint can incur:

- CPU for serializing/snapshotting state.
- Memory copies or copy-on-write overhead.
- I/O to state backends/object stores.
- Network traffic for barriers or incremental deltas.
- Wait time for slow tasks during aligned checkpoints.
- Storage for one or more recovery snapshot generations.

Checkpointing too frequently spends excessive capacity on overhead; checkpointing too rarely forces replaying huge amounts of data after crashes.

### 14.2. Frequency Trade-Offs

| Checkpointing Too Often | Checkpointing Too Rarely |
| --- | --- |
| Higher checkpoint CPU and I/O | Long input ranges must replay |
| More barriers/synchronization | Longer recovery times |
| More state snapshots or metadata | Fewer recent recovery points |
| Can induce operator backpressure | Source retention may expire before replay point |
| Closer recovery point | Higher likelihood of sink replays/retries |

Do not pick checkpoint intervals by seconds alone; measure **state size, update rate, snapshot duration, replay cost, target RPO/RTO, source retention, and sink guarantees**.

### 14.3. Backpressure and Checkpoint Alignment

If an operator takes two inputs:

~~~text
Input A: barrier C7 arrives early
Input B: barrier C7 arrives late due to congested queue
~~~

An aligned checkpoint may wait/coordinate across inputs to form a consistent snapshot, increasing queue waits and latency. Unaligned checkpoints capture in-flight buffers as well, trading larger checkpoint sizes or specific engine requirements.

**Never disable synchronization/checkpointing under high load** without proving safe recovery still holds. Buying throughput by breaking guarantees is a dangerous "optimization."

### 14.4. Must In-Flight Queues Be Saved in Checkpoints?

That depends on whether the upstream queue/broker is replayable and how source cursors advance:

- If the queue sits **behind a durable source** and the source cursor hasn't passed unpreserved items, restarts can replay.
- If the source was already ACKed while items remain only in RAM buffers, crashes drop events.
- If the engine captures **in-flight** data inside checkpoints, recovery avoids replaying that entire range.

Track **safe committed progress**, not just fetched counts, to gauge data-loss risk.

## 15. Testing Crash/Restart Across Every Failure Window

Running normally to `SUCCEEDED` is insufficient. Test **recoverability** using a deliberate fault matrix:

| Fault Injection Point | Scenario | Required Invariant |
| --- | --- | --- |
| Before fetch | No new record received | Do not increment outputs/counters |
| After fetch, before apply | RAM holds message, state unchanged | Replay or restore pending state |
| After apply, before checkpoint | New state only in RAM | Restore checkpoint and replay exact prefix |
| After checkpoint, before source ACK | Source may redeliver | Dedup/state recovery avoids double counting |
| After source ACK, before durable state | **Design flaw** if unreplayable | Never choose unsafe commit ordering |
| After sink staging, before commit | Incomplete output | Staging hidden from final readers |
| After sink commit, before client ACK | Same report resent | Idempotent sink; same version never doubles |
| After sink commit, before job terminal status | No durable SUCCEEDED yet | Read back then record terminal status |
| Mid-multi-input checkpoint barrier | In-flight messages present | Snapshot/replay follows protocol |
| Mid-owner rebalance | Stale and new attempts | Fencing stops stale owner overwrites |
| On source retention expiry | Old offsets unreplayable | Fail/recover from alternate snapshot; never fabricate data |
| After window reaches FINAL | Late events/old replays | Apply late policy or backfill; do not reopen silently |
| On sink timeout | Uncertain whether commit occurred | Query by idempotency key or transaction state |

### 15.1. Test the Same Input Across Schedules and Worker Counts

With two partitions, test:

1. Reading P0 before P1.
2. Interleaving P0/P1 across multiple schedules.
3. Deliberately replaying the same event ID across partitions.
4. Crashing at multiple points around C1/C2.
5. Restarting with different worker counts/partition owners while keeping **identical source snapshots/rules**.
6. Reconciling **state per SKU**, not merely the job grand total.

Comparing only `grandTotal=260` is insufficient: `A=200,B=60` also sums to 260 while per-SKU state is wrong.

### 15.2. Testing Checkpoint Consistency

A useful invariant:

\[
\forall p,\quad
positions(C)[p]=\text{safe replay boundary of }p
\]

and:

\[
State(C)=
Fold(\text{source prefixes before boundary in }C)
\]

When inputs do not overlap or dedup is properly defined, count reconciliation holds:

\[
N_{\mathrm{received}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}+
N_{\mathrm{pending}}
\]

Do not treat this formula as proof of complete source input if manifests/coverage fail. Independently verify **source snapshots, partitions, and ranges**.

### 15.3. Testing Payload Conflicts and Sink Idempotency

Minimum cases:

~~~text
eventId E-01, amount=100 → ACCEPTED
eventId E-01, amount=100 → DUPLICATE
eventId E-01, amount=999 → CONFLICT, not applied

report v1, total=260 → STORED
report v1, total=260 → REPLAY_IGNORED
report v1, total=261 → CONFLICT, no overwrite
report v2, total=261 → treated as new version per contract
~~~

**A new output version must not auto-publish.** It requires authority, provenance, and a valid backfill/correction reason.

## 16. Operational Observability: Do Not Report Only "Checkpoint OK"

| Metric | Scope | Operational Question |
| --- | --- | --- |
| `source_fetched_offset` | Per partition | How far has the consumer seen? |
| `safe_checkpointed_next_offset` | Per partition | Where can post-crash replay safely start? |
| `source_acknowledged_offset` | Per connector | What milestone does the source consider complete? |
| `checkpoint_age_seconds` | Job/operator | How old is the latest checkpoint? |
| `checkpoint_duration_seconds` | Job/operator | Is snapshotting/saving state taking too long? |
| `checkpoint_failed_total` | Job/operator | How many snapshots failed? |
| `state_bytes`, `dedup_entries` | Operator/partition | Are state and retention growing abnormally? |
| `replay_events_total` | Source/worker | How much did recovery replay? |
| `duplicate_events_total` | Per dedup logic | How many deliveries matched duplicates? |
| `conflicting_event_ids_total` | Data governance | Are IDs/payloads conflicting? |
| `pending_gap_count` | Keyed state | Are versions blocked awaiting gaps? |
| `window_final_pending_count` | Window/sink | Are computed windows awaiting output commits? |
| `sink_commit_latency_seconds` | Sink | Is output bottlenecked at writes? |
| `sink_replay_ignored_total` | Sink | Are idempotent retries occurring often? |
| `source_retention_remaining` | Source (if measurable) | Does enough data remain to replay from checkpoint? |
| `reconciliation_mismatch_total` | Job/partition | Do results diverge from source/oracle? |
| `job_finalization_pending_age` | Batch/micro-batch | How long since compute finished without publication? |

### 16.1. Monitoring the Gap Between Fetched and Checkpointed

Suppose:

~~~text
P0 fetchedNextOffset=10_000
P0 checkpointedNextOffset=7_000
~~~

There are **3,000 offset positions** between fetched and checkpointed progress. On a dense contiguous log, this signals **substantial replay needed after a crash**.

Yet never jump to "3,000 messages unsafe" if the log has gaps/compaction/control records or pending snapshots; understand offset semantics. Combine **checkpoint age, source lag, in-flight record counts, and retention**.

### 16.2. Watchdog for Stale Checkpoints

If the latest checkpoint is **45 minutes old** while the source retains replayable logs for only **30 minutes** at current throughput, recovery risks being unable to reread the needed segment.

These numbers are examples. Alert early using **actual retention, log rate, checkpoint duration, and estimated replay range** rather than picking arbitrary thresholds and calling guarantees safe.

### 16.3. Metric Labels Must Be Bounded

Never create labels like:

~~~text
checkpoint_received{eventId="E-00000001"}
checkpoint_received{eventId="E-00000002"}
... millions of event IDs
~~~

Putting `eventId`, account IDs, or sensitive data into high-cardinality metric labels overloads observability backends and leaks data. Label by `stage`, `partition`, `result`, or bounded owner/epoch sets; per-event investigations belong in an access-controlled store with clear retention.

## 17. Runbook When Checkpoints or Sinks Fail

### 17.1. When Checkpoints Repeatedly Fail

1. **Never artificially advance safe source progress** when state is not preserved per protocol.
2. Check state-backend capacity/errors, serialization/schemas, checkpoint timeouts, I/O pressure, barrier alignment, and state size.
3. Verify whether the source still holds enough retention to replay from the last successful checkpoint.
4. Throttle/backpressure upstream per contract; avoid dropping events without recovery paths.
5. Once stabilized, verify state and input progress belong to **the same checkpoint generation**.

If restoring from an older snapshot, account for replay costs and ensure **sink idempotency** or rollback/snapshot versioning so published results do not double.

### 17.2. When the Sink Times Out with Unknown Commit Status

1. Hold state `COMMIT_UNKNOWN`/`RECOVERING`.
2. Query by the submitted **idempotency key** and version; do not trust the timeout alone.
3. If the sink already has matching content, confirm idempotent success.
4. If the same key holds differing content, flag **CONFLICT** and halt automatic overwrites.
5. If absent and protocol allows, retry with backoff/budget.
6. Only once verified, update status to `SUCCEEDED` or equivalent.

Never treat a network **timeout** as proof that the transaction definitely rolled back.

### 17.3. When Dedup State Is Insufficient

If an old checkpoint and short dedup TTL leave you uncertain whether an event already applied:

- Never guess "probably unprocessed" and add money/inventory.
- Query snapshots, source transaction IDs, sink unique constraints, or audit logs.
- If unprovable, escalate to a **reconciliation/snapshot-replacement/backfill workflow** per contract instead of emitting uncontrolled effects.

### 17.4. When Rule Versions Change

Before resuming:

- Check state schemas and compatibility.
- If dedup keys, windows, pricing, or classification rules changed: design migrations or recomputations.
- Attach new output versions and provenance.
- Never resume old state into a new stream when semantics are incompatible.

## 18. Misconceptions That Lead to Lost or Duplicate Data

| Misconception | Reality |
| --- | --- |
| "Reading a record means it's processed." | Fetching does not ensure durable state or sink effects. |
| "The highest seen offset is safe to commit." | In-flight tasks/gaps may remain incomplete. |
| "Offset equals event ID." | Replays of one event can span multiple positions/partitions. |
| "P0 offset > P1 offset means P0 happened later." | Offsets are scoped strictly per partition. |
| "Saving `lastOffset` alone makes a complete checkpoint." | Keyed state, dedup, pending items, windows, and sinks may also need recovery. |
| "Saving state without dedup history is still exactly-once." | Replay can double-count contributions. |
| "Checkpointing newer state with an older cursor is always safe." | Unsafe without proper idempotency on replay. |
| "Calling `Map.copyOf` while workers mutate gives a consistent snapshot." | Requires proper barriers/synchronization/snapshot protocols. |
| "Broker ACK success means the sink committed." | Two systems have separate commit boundaries. |
| "Sink timeout means definitely unwritten." | Commit may have succeeded while ACK dropped. |
| "Retries only improve reliability without affecting results." | Retries without idempotency double-count. |
| "Exactly-once in one operator means pipeline-wide exactly-once." | Guarantees are scoped; must include sinks/side effects. |
| "Adding DB transactions solves every queue." | DB transactions do not commit source cursors on external brokers. |
| "Checkpoints in a stream mean the whole stream is finished." | Unbounded streams finalize by milestone/window, not whole-stream EOF. |
| "Watermarks equal checkpointed offsets." | One tracks event-time progress; the other tracks log position. |
| "Moving partition ownership only requires moving sums." | Requires versions/dedup/pending/timers/epochs/fencing. |
| "Checkpoint as frequently as possible." | Incurs CPU/I/O/barrier and storage costs. |
| "If RAM state is right, end-to-end is guaranteed." | Crashes, checkpoints, and sink semantics govern recoverability. |
| "Two outputs with equal totals prove correctness." | Per-SKU/key/window errors can cancel out. |
| "Counting and dropping invalid records works for all domains." | Quality/quarantine policies may require durable auditing. |

## 19. Self-Check

### Questions

1. Distinguish fetched position, applied state, checkpointed position, source ACK, and sink commit.
2. If offsets 0,1,2 were safely processed, what are `lastProcessedOffset` and `nextOffset` in the simulated log?
3. Why not take `maxSeenOffset+1` when offsets 10 and 12 finished while offset 11 is still pending?
4. A checkpoint stores `nextOffset=5` while state only covers up to offset 2. What risk arises when recovering from 5?
5. A checkpoint stores `nextOffset=2` while state already includes up to offset 5. What risk arises when replaying from 2?
6. Why must read positions accompany partition ID, input snapshot, and rules version?
7. For the P0/P1 source in Section 9, what offsets and SKU totals does checkpoint C1 save?
8. After C1, the worker processes P0 offset 2 and P1 offsets 1/2, then crashes. Which state is the source of truth on restart?
9. After replaying from C1, what are the counts of received/accepted/duplicate/invalid?
10. Why is E-01 appearing on two partitions not added twice?
11. If `seenEventIds` is dropped from C1 while totals restore, how wrong could A become in the sample dataset?
12. A sink writes report v1 and the ACK is lost. What is the safe retry procedure?
13. How should two writes sharing `jobId/reportVersion` with differing total payloads be handled?
14. What do at-most-once and at-least-once trade off?
15. Why does a framework with exactly-once checkpoints not imply an HTTP sink is also exactly-once?
16. How does a checkpoint barrier in distributed streaming differ from a batch completion barrier?
17. When a checkpoint is created while inputs are in-flight, what extra guarantees are needed?
18. What risk arises if dedup retention is shorter than source replay capability?
19. How do watermarks and offsets differ when a late event belongs to an already-emitted on-time window?
20. If checkpoints keep failing and source retention nears expiry, what must you do before pushing higher throughput?
21. When scaling workers and migrating keyed state, why are epochs/fencing needed?
22. List at least eight metrics for tracking source progress, checkpoint freshness, replay, and sink health.

### Suggested Answers

1. Fetched means seen; applied is working state; checkpoint is recovery point; source ACK confirms to source per contract; sink commit proves target output. Never conflate them.
2. `lastProcessedOffset=2`, `nextOffset=3`.
3. Offset 11 is unsafe; committing past it could skip replaying that record.
4. Skips offsets 3 and 4 on replay, **losing contributions**.
5. Risks **double counting** offsets 2..5 without matching idempotency/dedup.
6. Offsets across partitions cannot compare, source snapshots can change, and rules versions define state semantics.
7. C1: `nextOffsets={P0:2,P1:1}`, `totals={A:120,B:40}`.
8. **Saved C1**, not uncheckpointed RAM; replay the suffix from C1.
9. `received=8`, `accepted=6`, `duplicate=1`, `invalid=1`; A=150, B=110, grandTotal=260.
10. Same `eventId=E-01`/payload represents one logical event; **job-wide** dedup applies.
11. Could reach **A=250** as E-01 gets added again (+100).
12. Query sink by `(jobId,version)`, retry identical report if needed; verify readback before reporting success.
13. **Conflict**; never silently pick latest or sum both.
14. At-most-once avoids duplicates in scope yet risks loss; at-least-once recovers via replay yet risks repeats.
15. External sinks have separate commits/side effects outside the checkpoint transaction.
16. Checkpoint barriers create recovery points while jobs continue; completion barriers confirm scope completion and output commits.
17. Needs aligned consistent cuts, in-flight snapshotting, or protocols replaying without loss or duplication.
18. Old replays look like new events, causing double counting or undetected conflicts.
19. Offsets track source position; watermarks track event-time progress and govern window lifecycles per policy.
20. Inspect state backend/retention, throttle load or ensure source retention holds; never advance cursors if state is unsafe.
21. So stale owners cannot overwrite newer state/versions after failovers or migrations.
22. Examples: `fetched_offset`, `safe_next_offset`, `source_ack`, `checkpoint_age`, `checkpoint_duration`, `checkpoint_failed_total`, `replay_events_total`, `dedup_entries`, `pending_gap_count`, `sink_commit_latency`, `sink_replay_ignored_total`, `reconciliation_mismatch_total`.

## Takeaways

- **Read position**, **checkpoint**, and **processing state** are three views of the same logical progress, not automatically synonymous. Recovery avoids loss or double counting only when all three stay consistent.
- In partitioned logs, **`nextOffset` marks the safe prefix boundary** and must be stored **per partition**; highest fetched offsets cannot replace safe checkpointed positions.
- **Checkpoints must capture relevant state**: keyed/window aggregates, dedup, pending records, watermarks/timers, rule/partition epochs, and output metadata as needed—never just a lone offset number.
- **Crashes at each point carry distinct risks**: acking sources early loses inputs; replaying after sink commits doubles outputs without idempotency.
- **Exactly-once has a scope.** Engine-level exactly-once state updates do not guarantee exactly-once effects across external DBs, APIs, object stores, or side outputs.
- **Idempotent sinks** must separate replayed identical reports from same-version conflicts; report snapshots must never be summed like deltas.
- Across **batch, micro-batch, streaming, and distributed execution**, checkpoint barriers, completion barriers, source coverage, and sink commits must align around explicit boundaries and replay capabilities.
- **Deliberate failure testing** (crashes, timeouts, lost ACKs, rebalances, missing checkpoints, and replays) alongside key/period reconciliation is essential before claiming result guarantees.

In **DATA_PROCESSING**, pipelines can normalize, filter, transform, join, group, and aggregate very fast, yet remain trustworthy only when **every step forward in read position corresponds to recoverable state and failure-safe output write rules**. Checkpoints do more than let jobs restart—they prove **how far processing safely reached, where to re-read from, and how downstream still receives accurate results**.
