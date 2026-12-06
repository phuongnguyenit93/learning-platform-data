# Distinguishing Business State from Progress Position

> **Chapter:** Processing State  
> **Module:** DATA_PROCESSING  
> **Objective:** Distinguish an entity's business state from a pipeline's read/write progress position; understand versioning, event identity, source offsets, checkpoints, state stores, watermarks, and commit boundaries; and design correct processing for batch, streaming, and distributed execution—including retries and crash recovery.

A consumer receives **OrderCreated**, **OrderPaid**, and **OrderShipped** events from a partitioned log. It may have already read up to offset 1,000 while order O1 is still **CREATED**; conversely, order O1 may already be **SHIPPED** while the consumer lags many messages behind on other partitions.

Two completely different questions are being asked:

- **Business state:** What stage is an order or payment currently in? E.g., O1 = SHIPPED.
- **Progress position:** How far has the pipeline safely processed in each source? E.g., partition 0 has nextOffset = 105.

There is also a third category commonly called state: **operator processing state**, such as seen `eventId` sets, windowed aggregates, or pending JOIN buffers. All three kinds of data may be persisted together inside a checkpoint, yet they are not synonymous.

## 1. Three Types of State, Three Different Questions

| Type | Question | Example Key / Value | Who Defines Its Meaning? |
| --- | --- | --- | --- |
| Business state | Has order O1 been paid or shipped? | orderId → status, businessVersion | Business rules |
| Operator state | Has this event been processed? Which windows are accumulating? | eventId → fingerprint; window → sum | Processing contract |
| Progress position | Where can reading resume in the source? | (topic, partition) → nextOffset | Source + commit/checkpoint protocol |

**Business state** is governed by events and transition rules. For example, only CREATED → PAID → SHIPPED transitions are permitted.

**Operator state** supports algorithms: deduplication, `groupingBy`, pending joins, counts, sums, or windows. A business projection may physically live inside operator state, yet not all operator state represents business state.

**Progress position** marks processing boundaries at the source. For partitioned logs, a position is meaningful only alongside **topic + partition**; offsets from two partitions cannot be compared as a global business ordering.

A system should use distinct names such as **orderStatus**, **eventDedupState**, and **committedNextOffset**, rather than lumping everything into a single status field.

## 2. Sample Dataset: Seven Messages, Six Logical Events

Suppose the source has two partitions, each starting at offset 0 in this fixture. Every order consistently routes to one partition keyed by `orderId`. `eventId` is unique within the illustrative source, and a replay may appear at a new offset.

| Arrival Order | Partition | Offset | eventId | orderId | Version | Kind | Business Outcome |
| ---: | ---: | ---: | --- | --- | ---: | --- | --- |
| 1 | 0 | 0 | E01 | O1 | 1 | CREATE | O1 → CREATED |
| 2 | 1 | 0 | E02 | O3 | 1 | CREATE | O3 → CREATED |
| 3 | 0 | 1 | E03 | O2 | 1 | CREATE | O2 → CREATED |
| 4 | 0 | 2 | E04 | O1 | 2 | PAY | O1 → PAID |
| 5 | 1 | 1 | E05 | O3 | 2 | PAY | O3 → PAID |
| 6 | 0 | 3 | E04 | O1 | 2 | PAY | Replay E04; O1 unchanged |
| 7 | 0 | 4 | E06 | O1 | 3 | SHIP | O1 → SHIPPED |

After processing all data:

| Outcome | Value | Interpretation |
| --- | --- | --- |
| Order O1 | SHIPPED, version 3 | Shipped |
| Order O2 | CREATED, version 1 | No valid PAY yet |
| Order O3 | PAID, version 2 | Paid |
| Unique logical events | 6 | E01–E06 |
| Replays | 1 | E04 at offset 3 on partition 0 |
| Partition 0 | nextOffset = 5 | Offsets 0–4 processed per fixture |
| Partition 1 | nextOffset = 2 | Offsets 0–1 processed per fixture |

The replay **does not** transition O1 to PAID a second time, yet once safely recognized and recorded, it **still advances progress** on partition 0. Thus:

\[
\mathrm{businessVersion}(O1)=3
\]

has no fixed mathematical tie to:

\[
\mathrm{nextOffset}(partition0)=5.
\]

One counts logical events, one marks log position, and one tracks entity state—they cannot substitute for one another.

~~~mermaid
flowchart LR
    A["Log: topic + partition + offset"] --> B["Read / decode"]
    B --> C["Validate + dedup"]
    C --> D["Apply business transitions"]
    C --> E["Operator state: seen IDs"]
    D --> F["Business state by orderId"]
    F --> G["Serving sink"]
    B --> H["Source position per partition"]
    E --> I["Checkpoint"]
    F --> I
    H --> I
~~~

This diagram illustrates the related data pieces; bundling them in one checkpoint **does not automatically make external sink writes atomic**. An explicit commit/idempotency protocol is required.

## 3. Business State Follows Business Rules

An illustrative order state machine:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: CREATE v1
    CREATED --> PAID: PAY
    CREATED --> CANCELLED: CANCEL
    PAID --> SHIPPED: SHIP
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

Business rules dictate valid transitions:

- CREATE creates a new order at version 1.
- PAY is valid only while the order is CREATED, moving it to PAID.
- SHIP is valid only once the order is PAID.
- CANCEL in this example is valid only while the order is still CREATED.
- Version increments on each valid mutation of the same order; a new `eventId` distinguishes a fresh logical change from a redelivery.

**Never use offsets to validate business sequencing.** A SHIP command at a higher offset than CREATE does not prove PAY ever occurred. If business version v3 arrives when the projection only has v1, the pipeline may need to buffer v3, check source snapshots, or quarantine due to missing v2; it must never guess intermediate state.

This model represents **event-driven state transitions**. If a source sends **full after-images** with an authoritative version, the projection might adopt the latest version per contract; however, those are different semantics—not every update is a delta, and not every highest version suffices to prove earlier business steps occurred.

### Business State Exists Independently of the Consumer

An order can remain CREATED even after the entire log has been read. Conversely, a consumer may lag on another partition while O1 is already SHIPPED if all relevant events were processed consistently.

When viewing dashboards, **projection freshness** differs from **business state**. To claim "this is the latest status," you must check data boundaries and reflected source versions—not merely read the label SHIPPED.

## 4. Progress Position Describes Source Scope, Not Orders

| Source | Position Type | Meaning |
| --- | --- | --- |
| Partitioned log | topic, partition, offset | Message position inside one partition |
| File | fileId/checksum, byteOffset, or lineNumber | How far a specific file has been read/acknowledged |
| Database CDC | LSN/binlog position, transaction boundary | Progress consuming changes from the database log |
| API cursor | token/cursor plus query context | Page boundary received/committed |
| Batch | snapshotId, chunkId, and row bounds | Which chunks have been processed |
| Checkpoint | checkpointId with source positions/state | Consistent snapshot for recovery |

In Kafka-like systems, committed offset usually means **the offset of the next record**. For instance, after safely processing and committing offsets 0–4, `nextOffset` is 5. However, APIs may expose **last processed offset**, **last fetched offset**, or **log end**. Always state exact definitions when publishing metrics.

### Reading Does Not Mean Completed

A pipeline has at least four boundaries:

1. **Fetched:** messages pulled from the source into memory.
2. **Processed:** validation/transformation functions executed.
3. **Durably applied:** required decisions or state persisted to durable storage.
4. **Checkpointed/committed:** evidence exists to resume from the published position without losing committed effects.

These boundaries are not necessarily aligned. If a consumer **fetches** through offset 100 but safely checkpoints only through offset 90, a crash may replay 91–100.

**A high progress number does not prove business state was written to the database.** That holds only when source, state, and sink protocols coordinate to guarantee the effects of those messages.

### Offsets Are Neither Global Order Nor Event Time

Offset 50 on partition 0 does not mean it happened "before" offset 40 on partition 1. Offsets grow by write order within a single partition and do not guarantee monotonic `eventTime`. An event generated at 09:04 may appear after a 09:05 event due to network delays, retries, or batched uploads.

Thus, offsets cannot replace business versions, `eventTime`, or watermarks.

## 5. Operator State: Intermediate Algorithmic State

A DATA_PROCESSING module may maintain:

| Operator State | Key | Purpose |
| --- | --- | --- |
| Dedup | `(sourceId, eventId)` | Block redeliveries |
| Projection | `orderId → status/version` | Materialize business state |
| Grouping/aggregate | `(productId, windowId) → sum/count` | Compute grouped metrics |
| Join pending | `(tenantId, productId) → facts` | Wait for late reference data |
| Timer | `windowId / entityId` | Trigger window closure or timeouts |
| Retry | `(destination, eventId)` | Track incomplete sink writes |

Operator state grows with keys and windows, requiring TTL, compaction, and checkpoint management. Yet **an expired dedup TTL does not mean an order is automatically cancelled**. Likewise, evicting window state after publishing does not invalidate underlying business payments.

A snapshot can contain all three categories of information, yet their responsibilities remain distinct:

~~~text
ordersById:
  O1 = (status=SHIPPED, version=3)
  O2 = (status=CREATED, version=1)
  O3 = (status=PAID, version=2)

dedupSeenEventIds:
  E01, E02, E03, E04, E05, E06

nextOffsets:
  partition 0 -> 5
  partition 1 -> 2
~~~

**Rule of thumb:** Whenever reading a field, ask whether it answers **business state**, **algorithmic state**, or **source read position**. Avoid generic names like `stateOffset` or `currentStatus` when an object conflates multiple concepts.

## 6. Contracts Before Implementation

| Question | How to Define It | Example |
| --- | --- | --- |
| What is entity identity? | Uniqueness scope of the entity | `(tenantId, orderId)` |
| What is event identity? | Stable key across retries/replays | `(sourceId, eventId)` |
| Where does version come from? | Entity mutation sequence | O1 v1, v2, v3 |
| Where is progress measured? | Source/partition/cursor | topic + partition |
| When is an event considered applied? | Once state/sink reflects durable effects | Committed alongside transaction/checkpoint |
| When is the cursor advanced? | After processing decisions are safely recoverable | Avoid skipping unwritten events |
| How are data errors handled? | Quarantine/dead-letter or halt | Records reason, source, position |
| What about replays beyond dedup TTL? | Rebuild or durable idempotent sink | Never silently double-count |
| How is state snapshotted? | Schema/ruleVersion, state, positions | Checkpoint C17 |
| When are results published? | Quality gate, consistency, and cutoff | PublishedSnapshot D |

With multi-tenant sources, do not use `orderId` or `eventId` alone when they are unique only within each tenant. With two independent topics, track progress per topic rather than collapsing into a single number.

## 7. Java 17: Three Separate Maps for State and Progress

The Java 17 example below simulates the seven messages from section 2:

- **`orders`:** `orderId →` business state containing version and status.
- **`seenEvents`:** `eventId →` logical-change fingerprint used to detect replays.
- **`nextOffsets`:** `partition →` next source position.

For this demo, each partition starts at offset 0 with contiguous offsets; `eventId` is globally unique across the source; each order appears in only one partition; and versions advance sequentially. Real systems can have offset gaps (e.g., compacted logs), multiple namespaces, and out-of-order updates; do not copy these fixture assumptions blindly onto every broker.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class BusinessStateVsProgressDemo {
    enum Kind { CREATE, PAY, SHIP, CANCEL }
    enum Status { CREATED, PAID, SHIPPED, CANCELLED }
    enum Outcome { APPLIED, REPLAY }

    record InputEvent(
        int partition, long offset, String eventId,
        String orderId, long version, Kind kind
    ) {}

    record OrderState(long version, Status status) {}

    // Excludes offset: a replay may appear at a new offset.
    record EventFingerprint(
        String orderId, long version, Kind kind
    ) {}

    record Snapshot(
        Map<String, OrderState> orders,
        Map<String, EventFingerprint> seenEvents,
        Map<Integer, Long> nextOffsets
    ) {
        Snapshot {
            orders = Map.copyOf(orders);
            seenEvents = Map.copyOf(seenEvents);
            nextOffsets = Map.copyOf(nextOffsets);
        }
    }

    static final class Engine {
        private final Map<String, OrderState> orders =
            new HashMap<>();
        private final Map<String, EventFingerprint> seen =
            new HashMap<>();
        private final Map<Integer, Long> nextOffsets =
            new HashMap<>();

        Engine() {}

        Engine(Snapshot checkpoint) {
            orders.putAll(checkpoint.orders());
            seen.putAll(checkpoint.seenEvents());
            nextOffsets.putAll(checkpoint.nextOffsets());
        }

        static String required(String value, String field) {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException("Missing " + field);
            }
            return value.trim();
        }

        static OrderState nextBusinessState(
                OrderState current, InputEvent event) {
            if (current == null) {
                if (event.kind() != Kind.CREATE
                        || event.version() != 1) {
                    throw new IllegalStateException(
                        "Expected CREATE v1 for new order"
                    );
                }
                return new OrderState(1, Status.CREATED);
            }

            if (event.version() != current.version() + 1) {
                throw new IllegalStateException(
                    "Missing or stale order version: "
                    + event.orderId()
                );
            }

            if (current.status() == Status.CREATED
                    && event.kind() == Kind.PAY) {
                return new OrderState(
                    event.version(), Status.PAID
                );
            }
            if (current.status() == Status.PAID
                    && event.kind() == Kind.SHIP) {
                return new OrderState(
                    event.version(), Status.SHIPPED
                );
            }
            if (current.status() == Status.CREATED
                    && event.kind() == Kind.CANCEL) {
                return new OrderState(
                    event.version(), Status.CANCELLED
                );
            }
            throw new IllegalStateException(
                "Invalid business transition: "
                + event.orderId()
            );
        }

        Outcome handle(InputEvent event) {
            Objects.requireNonNull(event);
            String eventId = required(event.eventId(), "eventId");
            String orderId = required(event.orderId(), "orderId");
            Objects.requireNonNull(event.kind(), "kind");

            if (event.partition() < 0 || event.offset() < 0) {
                throw new IllegalArgumentException(
                    "Negative source position"
                );
            }

            long expected = nextOffsets.getOrDefault(
                event.partition(), 0L
            );
            if (event.offset() != expected) {
                throw new IllegalStateException(
                    "Expected offset " + expected
                    + " on partition " + event.partition()
                );
            }

            EventFingerprint fingerprint =
                new EventFingerprint(
                    orderId, event.version(), event.kind()
                );
            EventFingerprint old = seen.get(eventId);

            if (old != null) {
                if (!old.equals(fingerprint)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + eventId
                    );
                }

                // Confirmed replay: only progress position advances.
                nextOffsets.put(
                    event.partition(), event.offset() + 1
                );
                return Outcome.REPLAY;
            }

            OrderState before = orders.get(orderId);
            OrderState after = nextBusinessState(before, event);

            // Sequential in-RAM updates together.
            // Not yet a durable/transactional commit.
            orders.put(orderId, after);
            seen.put(eventId, fingerprint);
            nextOffsets.put(
                event.partition(), event.offset() + 1
            );
            return Outcome.APPLIED;
        }

        Snapshot snapshot() {
            return new Snapshot(orders, seen, nextOffsets);
        }
    }

    static InputEvent e(
        int partition, long offset, String eventId,
        String orderId, long version, Kind kind
    ) {
        return new InputEvent(
            partition, offset, eventId,
            orderId, version, kind
        );
    }

    public static void main(String[] args) {
        List<InputEvent> input = List.of(
            e(0, 0, "E01", "O1", 1, Kind.CREATE),
            e(1, 0, "E02", "O3", 1, Kind.CREATE),
            e(0, 1, "E03", "O2", 1, Kind.CREATE),
            e(0, 2, "E04", "O1", 2, Kind.PAY),
            e(1, 1, "E05", "O3", 2, Kind.PAY),
            e(0, 3, "E04", "O1", 2, Kind.PAY), // replay
            e(0, 4, "E06", "O1", 3, Kind.SHIP)
        );

        Engine firstRun = new Engine();
        for (int i = 0; i < 4; i++) {
            firstRun.handle(input.get(i));
        }

        // Consistent in-RAM snapshot, not a real checkpoint.
        Snapshot checkpoint = firstRun.snapshot();

        int replayCount = 0;
        for (int i = 4; i < input.size(); i++) {
            if (firstRun.handle(input.get(i)) == Outcome.REPLAY) {
                replayCount++;
            }
        }
        Snapshot finalState = firstRun.snapshot();

        // Simulate crash: discard post-checkpoint updates,
        // restore snapshot, and replay remaining log segment.
        Engine recovered = new Engine(checkpoint);
        for (int i = 4; i < input.size(); i++) {
            recovered.handle(input.get(i));
        }
        if (!finalState.equals(recovered.snapshot())) {
            throw new AssertionError("Recovery mismatch");
        }

        System.out.println(
            "checkpointOffsets="
            + new TreeMap<>(checkpoint.nextOffsets())
        );
        System.out.println(
            "finalOffsets="
            + new TreeMap<>(finalState.nextOffsets())
        );
        System.out.println(
            "uniqueEvents=" + finalState.seenEvents().size()
            + ", replayAfterCheckpoint=" + replayCount
        );

        finalState.orders().entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.println(
                entry.getKey() + "="
                + entry.getValue().status()
                + " v" + entry.getValue().version()
            ));

        Map<Status, Long> counts =
            finalState.orders().values().stream()
                .collect(Collectors.groupingBy(
                    OrderState::status,
                    () -> new EnumMap<Status, Long>(
                        Status.class
                    ),
                    Collectors.counting()
                ));
        System.out.println("statusCounts=" + counts);
        System.out.println("recoveryMatches=true");
    }
}
~~~

Key output lines:

~~~text
checkpointOffsets={0=3, 1=1}
finalOffsets={0=5, 1=2}
uniqueEvents=6, replayAfterCheckpoint=1
O1=SHIPPED v3
O2=CREATED v1
O3=PAID v2
statusCounts={CREATED=1, PAID=1, SHIPPED=1}
recoveryMatches=true
~~~

### Code Breakdown

1. **`nextBusinessState`** checks the order's status and version, ignoring partition or offset.
2. **`EventFingerprint`** omits offset from identity because replays can land at different offsets; across multiple sources, namespace `eventId`.
3. **`nextOffsets`** holds one value per partition. Replaying E04 leaves O1 unchanged while advancing progress from offset 3 to 4.
4. **`Snapshot`** copies all three Maps into unmodifiable Maps; all data is captured at the same logical boundary.
5. **`Recovery`** restores from the checkpoint before re-processing remaining events and verifies identical final state in simulation.
6. **The Stream API** is used only to summarize statuses on a stable snapshot—never using `parallelStream` to mutate shared Maps directly.

**Limitations:** The demo runs purely in RAM with no real broker, database, or sink; `Snapshot` is not inherently durable, and updating three Maps is not an atomic transaction with external systems. Upon encountering unexpected offsets, missing versions, invalid data, or conflicts, the method throws **before advancing progress** for that event. Real systems require retries, pending queues, quarantine, or appropriate commit decisions.

## 8. Consistent Checkpoints Must Couple State with Positions

Suppose a worker must:

1. Apply PAY v2 transitioning O1 CREATED → PAID.
2. Acknowledge to the source that the corresponding offset was processed.

When crashing between these two steps, four cases arise:

| Business State Durable | Position Committed | Risk |
| --- | --- | --- |
| No | No | Can re-read and reprocess |
| Yes | No | Re-reads and may apply the same PAY twice |
| No | Yes | **Lost PAY** because the unapplied message is skipped |
| Yes | Yes | Valid if aligned on the same boundary and outputs are guaranteed |

Especially dangerous is **committing offsets before persisting state/sink**, which causes lost business effects. Persisting state before offsets can cause duplicate effects on retry without dedup/idempotency.

A checkpoint can be expressed as:

\[
C_k = (P_k,\ S_k,\ V_k)
\]

where:

- \(P_k\): Source positions of partitions/cursors at the recovery boundary.
- \(S_k\): Business projections and operator state (dedup, windows, pending joins, etc.).
- \(V_k\): Schema, `ruleVersion`, and metadata required to reproduce transformations.

When restoring, use **components belonging to the same checkpoint**. Never take the latest business state from one store and unrelated old source offsets from another and assume they match.

### Coordinating with External Sinks

Internal checkpoints alone are insufficient when writing to external databases, queues, or APIs. Depending on the platform, use one of:

- Coordinated transactions spanning state, offsets, and sink if supported.
- Idempotent upserts keyed by entity key + version; replays leave the final result unchanged.
- Transactional outbox/inbox: write business updates and idempotency markers in the same transaction.
- Write to staging, then atomically replace/merge batch outputs after validation.
- Changelogs/revisions with clear logical keys where consumers process retractions once.

Never claim "end-to-end exactly-once" just because a framework exposes a checkpoint flag. Guarantees depend on actual sources, state, sinks, side outputs, and commit boundaries.

## 9. Completion Status Differs from Finished Processing Position

| Scenario | Business State | Progress | Conclusion |
| --- | --- | --- | --- |
| O1 is SHIPPED; another worker lags | SHIPPED | Has not caught up across all sources | O1 may be accurate; overall dashboard may not be fresh |
| O2 lacks PAY; log read completely | CREATED | Caught up with snapshot | Do not auto-promote O2 to PAID |
| PAY fetched; state not committed | Not confirmed PAID | Read cursor advanced, durable cursor did not | Not yet published as PAID |
| Worker restores old checkpoint | State as of checkpoint | Replays from matching position | Must catch up before claiming latest |
| Window emitted provisional | Interim metrics | Source offset may be high | Window is not yet final |

Therefore, dashboards should display **`businessStatus + businessVersion`**, alongside **`source snapshot/cutoff`, `commit status`, and `processing lag`** whenever data freshness matters.

## 10. Version, Replay, and Out-of-Order Are Independent Concepts

- **Event identity:** Is this message a previously seen logical event or a new change? Use `eventId` within its uniqueness scope.
- **Entity version:** Which sequential mutation of the entity is this? Use a trustworthy version/sequence.
- **Source progress:** Where does the message sit in the log? Use `topic + partition + offset/cursor`.

A PAY v2 event may arrive after SHIP v3 in arrival order without ever having been processed before; it is **late/out-of-order**, not automatically a replay. If v2 is missing, a state machine must buffer or query the source before applying SHIP. Only receiving the same `eventId` v2 a second time is an identity-based replay.

With **full after-image** processing, a projection may select the highest version if the contract permits; with **delta/patch/command** events, strict ordering with underlying state may be mandatory. Never force one strategy onto every event type.

**Likewise, never use processing time as business order** when the source provides guaranteed versions or effective timestamps. Increasing source offsets reflect log order within one partition—not necessarily event time or global order across partitions.

## 11. Batch: File Progress Differs from Result State

A batch job reading a 1-million-row file might report:

~~~text
inputSnapshot = file-2026-11-29.csv, checksum X
lastParsedRow = 650000
lastCommittedChunkEndRow = 600000
batchJobStatus = RUNNING
~~~

If only cursor **650,000** is saved while the target table safely persisted only through row **600,000**, restarting at 650,001 loses the effect of 50,000 rows. Being **parsed** does not mean **committed**.

A batch pipeline should have:

1. **Pinned input snapshot:** file ID, checksum, schema/ruleVersion, reference list.
2. **Chunk identification:** `batchId`, `chunkId`, row range or offset span.
3. **Result state:** normalized orders, summary tables, or records from accepted rows.
4. **Explicit commit:** write staging and confirm chunk success, or write output plus processing markers in one transaction.
5. **Replayability:** if crashing after writing yet before confirmation, rerunning the chunk never double-adds results.
6. **Publish gate:** mark batch complete only when row-count and result reconciliation invariants PASS.

**`batchId`** is not each order's `businessStatus`. **Chunk completion** also does not mean every order in that chunk is SHIPPED. Properly processed records may remain CREATED simply because no PAY event exists.

### When Data Errors Appear Mid-Batch

Suppose row 605,000 has a malformed amount. The job must not simply bump `lastCommittedRow` to skip it without recording why. If the contract permits skipping bad records, persist the **`INVALID_AMOUNT`** decision to quarantine with metadata (`file`, `row`, `batchId`, `ruleVersion`) before declaring that row handled per policy.

Conversely, transient errors like database timeouts must trigger retry/backoff rather than being recorded as customer data errors.

## 12. Streaming: Offsets, Event Time, Watermarks, and Window State

A pipeline summing PAID payments in 5-minute event-time windows might track simultaneously:

| Information | Example | Meaning |
| --- | --- | --- |
| Business state | Payment P01 = PAID | Business truth of the payment |
| Operator window state | `(SP1, [09:00,09:05)) → sum=120.00` | Sum of accepted events in that window |
| Event time | 09:04:50 | When transaction occurred per source |
| Watermark | 09:06:00 | Configured event-time progress signal |
| Source nextOffset | partition 0 → 105 | Next position upon resume |

An event **occurring at 09:04:50** yet received at **09:06:10** still belongs to **[09:00,09:05)** under event-time semantics. It may sit at a higher offset than an event occurring at 09:05:30; offsets do not determine windows.

### Watermark Is Not Committed Offset

A **watermark** gauges event-time progress and drives window triggers/finalization per policy. It **never proves absolutely** that the source has delivered every prior event. **Committed offset** records read progress on a specific source, yet does not prove every event-time window is complete.

A consumer may advance offsets rapidly while the watermark crawls because another partition or source is slow. Conversely, an engine may advance watermarks past idle sources per policy without corresponding record count growth.

**Allowed lateness** dictates how long late events can amend results. **State TTL** dictates how long state is retained. Neither parameter necessarily equals window length or dedup duration.

### Provisional/Final Is Not CREATED/SHIPPED

- **Business finality:** A state such as SHIPPED or CANCELLED under business rules.
- **Window finality:** An aggregate output finalized per watermarks, allowed lateness, and correction policy.
- **Progress completeness:** The consumer reached a target source/snapshot boundary with committed outputs.

A payment may already be PAID while its window report remains provisional. A finalized window may still contain CREATED orders if the metric counts newly created orders rather than payments.

## 13. Grouping, Joins, and Aggregates Depend on Correctly Applied Data

In DATA_PROCESSING, a pipeline commonly runs:

~~~mermaid
flowchart LR
    A["Input events"] --> B["Normalize + validate"]
    B --> C["Dedup + business transition"]
    C --> D["Join reference data"]
    D --> E["Group by product/window"]
    E --> F["Sum/count state"]
    F --> G["Upsert/publish"]
~~~

Even though **sum** is associative, it still goes wrong if the source contains replays. For example:

1. E01 records a 100.00 payment; total rises by 100.00.
2. Worker crashes after writing total but before committing offset.
3. E01 is re-read; if it blindly runs `total = total + amount`, the total jumps to 200.00.

**Event-identity deduplication** and **idempotent sink writes** are guarantees separate from merge associativity. `groupingBy(productId)` does not replace deduplication.

A clear key model:

~~~text
EventKey:      (sourceId, eventId)         -> dedup identity
BusinessKey:   (tenantId, paymentId)       -> business entity
AggregateKey:  (productId, windowId)       -> window state
ProgressKey:   (topic, partition)          -> source position
~~~

### Handling Corrections

If payment P01 changes from 100.00 to 90.00 under a valid version, the total change is:

\[
\Delta = 90-100=-10.
\]

Business state/amount can **decrease**, while source progress still advances forward on the new correction event. Never decrement offsets to represent a refund or amount adjustment.

If a temporal JOIN's dimension arrives late, an amount may need to be retracted from an old category group and added to a new category group, while **event identity and progress** stay intact. That is a **projection/aggregate** correction—not a brand-new source that must be re-read from offset 0.

## 14. Distributed: Source Partitions and Keyed State May Not Coincide

In multi-worker systems:

~~~mermaid
flowchart TB
    A["Log source partitions"] --> B["Read stage"]
    B --> C["Shuffle by orderId"]
    C --> D["Keyed order state"]
    C --> E["Dedup/operator state"]
    D --> F["Sink"]
    B --> G["Progress per source partition"]
    D --> H["Checkpoint"]
    E --> H
    G --> H
~~~

- **Source partition:** determines offsets, local log write order, and how records are read.
- **Keyed state partition:** determines where events sharing an `orderId` or window key are processed.
- **Worker:** a process currently owning a slice of work; ownership can change on rebalance.
- **Checkpoint:** captures consistent mapping of operator state and source progress for restart recovery.

After repartitioning, the worker processing O1 may differ from the worker reading the original source partition. A rebalance **is not a business transition**; O1 must never flip from PAID back to CREATED merely because its worker changed.

### Hot Keys and Backpressure

If one order receives millions of updates, its keyed state can become a **hot key**, overloading one worker. If downstream sinks slow down, queues grow; backpressure throttles the source to protect memory while increasing lag.

Measure separately:

- Source lag per partition.
- Input/output throughput and queue depth.
- State size per key/window.
- Checkpoint duration and failure counts.
- Sink delivery latency and retries.
- Business transition failures.

**Rising lag is not proof an order has a business error.** It only signals the pipeline is falling behind; judging order-status accuracy requires knowing source versions and completeness of applied inputs.

### Multiple Sources and Joins

A system joining Payment and Inventory may hold two distinct offset sets. When Payment reaches a new version while Inventory lags, the join remains pending. "Payment topic caught up" cannot prove both sides are complete.

When materializing state by event time, track reference versions, watermarks, and late-dimension policies separately. One source's progress position does not substitute for another source's completeness criteria.

## 15. Error Classification: Never Advance Progress Just to Bypass Errors

| Situation | Business State | Progress | Action |
| --- | --- | --- | --- |
| Valid event | Apply transition | Advance after safe commit | Persist state/output |
| Exact replay | Unchanged | May advance after confirmation | Increment duplicate counter |
| Missing required field | Do not apply | Advance only after durable quarantine per policy | `INVALID_SCHEMA` |
| Missing business version | Hold v3 if v2 is needed | Pause/wait per policy | Pending or repair |
| Invalid transition | Do not force state | Halt/quarantine with reason | `REJECTED_TRANSITION` |
| Transient sink error | Effect unconfirmed | Never commit past safe boundary | Retry/backoff |
| Worker crash | Restore checkpoint state | Resume from aligned source position | Replay and reconcile |
| Dedup state past TTL | Risk of double-counting | Progress may still advance | Rebuild or durable idempotency |

Distinguish **data errors** from **infrastructure errors**. Type mismatches may be quarantined; database timeouts require retries rather than mislabeling as `INVALID_AMOUNT`.

**Skip decisions must also be durably recorded.** If a command is rejected per policy, persist the reason, source position, and event identity to a dead-letter/quarantine store before advancing progress; otherwise the system may report completion with zero trace of dropped records.

## 16. Invariants Verifying Both Business State and Progress

### 16.1. Counting Messages vs. Logical Events

The fixture contains 7 messages, where E04 was replayed once:

\[
N_{\mathrm{messages}} =
N_{\mathrm{logicalEvents}}+N_{\mathrm{replays}} = 6+1=7.
\]

Reconciling logical events is not subtracting offsets; it must rely on identity and pinned data scope.

### 16.2. Counting Current Business States

~~~text
O1 = SHIPPED, version=3
O2 = CREATED, version=1
O3 = PAID, version=2

ordersTotal = 3
CREATED = 1
PAID = 1
SHIPPED = 1
CANCELLED = 0
~~~

\[
N_{\mathrm{orders}} = \sum_{status}N_{\mathrm{ordersInStatus}} = 3.
\]

Replays must never increase the order count. PAY v2 moves O1 CREATED → PAID without creating a second order. SHIP v3 advances from PAID → SHIPPED without erasing v2 history.

### 16.3. Per-Partition Progress

~~~text
partition 0: offsets 0,1,2,3,4 => nextOffset=5
partition 1: offsets 0,1     => nextOffset=2
~~~

For **this specific contiguous fixture starting at offset 0**, there are 5 + 2 = 7 messages. Do not generalize "sum of committed offsets equals message count" onto real logs where offsets start above 0, compaction occurs, retention expires, gaps exist, or unrelated partitions are present.

### 16.4. Replay/Checkpoint Recovery Must Match

For a checkpoint **C** containing state, positions, and `ruleVersion`, given intact logs and proper sink semantics:

\[
\mathrm{apply}(\mathrm{restore}(C),\mathrm{eventsAfter}(C))
=
\mathrm{expectedFinalState}.
\]

Tests must verify all three: business state, operator/dedup state, and source progress. Testing an in-RAM Java snapshot proves **simulated logic**, not that a production sink is transactional.

### 16.5. One-Sided Reconciliation Failures

A system might report O1=SHIPPED accurately before a crash yet commit the wrong offset, dropping O2's events. Conversely, log offsets might be spotless while business state is wrong due to dropped transitions or stale reference joins. Thus **two independent assertion sets** are needed, not a single check.

## 17. Failure and Consistency Test Suite

| Test Case | Expected Result |
| --- | --- |
| CREATE O1 v1 | CREATED v1 |
| PAY O1 v2 | PAID v2 |
| SHIP O1 v3 | SHIPPED v3 |
| Replay PAY E04 at new offset | O1 unchanged; progress advances if safely confirmed |
| Same eventId, differing payload | CONFLICT, never applied blindly |
| SHIP v3 arrives before PAY v2 | Blocked/buffered/repaired per contract |
| Version v1 arrives after v3 | Does not overwrite newer state |
| O2 lacks PAY after reading entire snapshot | O2 remains CREATED |
| Two partitions both at offset 0 | Never conflated as one message |
| Checkpoint after four events | Source positions `{0=3, 1=1}` |
| All seven events processed | Source positions `{0=5, 1=2}` |
| Crash after state write, before offset commit | Replay causes no second business effect |
| Commit offset before sink write | Test catches risk of lost output |
| Quarantine bad event then skip | Durable reason/source position persisted |
| Late event for old window | Window handled per policy, not by offset |
| Dedup TTL expired | Backfill/rebuild process or other idempotency exists |
| Worker rebalance | Business state unchanged upon recovery |
| High source lag | Progress alert fires; `orderStatus` unchanged |
| Empty batch | Generates zero spurious transitions |
| Rerun under new ruleVersion | Versioned/rebuilt without mixing snapshots |

**Do not test only the happy path.** The most critical spots are windows between state writes and offset commits, post-restart replays, missing versions, late reference updates, and sink write rejections.

## 18. Separate Metrics and Dashboards by Responsibility

| Metric | What It Measures | Do Not Confuse With |
| --- | --- | --- |
| `order_status_count{status}` | Orders in each status per snapshot | Received events of that kind |
| `source_next_offset{partition}` | Source position per specific semantics | Order business version |
| `source_lag{partition}` | Distance to log end per partition | Event-time latency |
| `processed_attempts_total` | Processing attempts including retries | Unique logical events |
| `applied_business_events_total` | Business events applied within commit scope | Raw source messages |
| `replay_events_total` | Redelivered messages | Order count |
| `invalid_transitions_total` | Invalid state transitions | Network or sink failures |
| `checkpoint_completed_total` | Completed checkpoints | Paid orders |
| `checkpoint_duration_seconds` | Checkpoint duration | Event-time window |
| `sink_delivery_failures_total` | Failed sink writes | Business errors |
| `watermark_lag_seconds` | Event-time progress | Offset lag |
| `pending_windows` | Unfinalized windows | Unpaid orders |

Metric labels should have bounded cardinality—such as status, stage, partition, and reasonCode; never put per-transaction `eventId` or `orderId` into metric labels, causing cardinality explosions. Per-entity details belong in access-controlled tables/logs with proper retention.

If many orders sit in CREATED while consumer lag is near 0, those orders may genuinely remain unpaid. If lag is huge yet one order is already SHIPPED, that order may be valid while overall dashboards remain stale. Compare **source business versions**, **source snapshots/cutoffs**, **committed outputs**, and lag before drawing conclusions.

## 19. Progressive Hands-On Exercises

### Exercise 1 — Trace the Three State Tables

From the 7 rows in section 2, trace step-by-step: `ordersById`, `seenEventIds`, and `nextOffsets`. Explain why a replay still receives a new source position without triggering a business transition.

**Pass when:** Final state shows O1=SHIPPED, O2=CREATED, O3=PAID; 6 logical events, 1 replay, progress `{0=5,1=2}`.

### Exercise 2 — Experiment with the Java Code

Run the example and print snapshots after every event. Insert a second E04 with the same `eventId` but a different `kind`/`version` at the next offset.

**Pass when:** A conflict is raised; orders are not updated and progress does not skip past the error unless handled per policy.

### Exercise 3 — Missing Business Version

Feed SHIP v3 before PAY v2. Experiment with a version-buffering model, or an authoritative after-image snapshot under an alternate contract. Compare the approaches.

**Pass when:** Source offsets are never used to patch or guess business versions.

### Exercise 4 — Batch with Chunk Checkpointing

Generate 1,000 rows split into 10 chunks. Simulate a worker crash after writing a chunk yet before marking it complete. Use idempotent keys / chunk replacement to rerun safely.

**Pass when:** Zero omissions or double-counts; committed progress reflects only chunks with confirmed outputs.

### Exercise 5 — Streaming with EventTime vs. Offset

Send an event occurring at 09:04 arriving after a 09:05 event. Design a 5-minute window, watermark, allowed lateness, and deduplication for a replay.

**Pass when:** The event lands in the right window, the replay adds nothing, and business status is never conflated with window finality.

### Exercise 6 — Distribution and Recovery

Partition by `orderId`, simulate a post-checkpoint rebalance, a slow sink, and a worker crash. Verify state ownership, backpressure, per-partition progress, and idempotent output.

**Pass when:** Final state matches uninterrupted execution with evidence of durable commit locations, not merely a RAM snapshot.

## 20. Pre-Production Checklist

- [ ] Distinguished **business state**, **operator state**, and **source progress**.
- [ ] Defined separate scopes for entity keys, event keys, and progress keys.
- [ ] Never used source offsets in place of business versions or `eventTime`.
- [ ] Never used `businessStatus` to infer resume positions.
- [ ] Exact semantics of fetched / processed / committed `nextOffset` documented.
- [ ] Transition rules handle missing versions, stale events, and replays.
- [ ] Snapshots store state and source positions alongside `ruleVersion`/metadata.
- [ ] Sinks implement idempotent upserts or checkpoint-compatible transactions.
- [ ] Data errors quarantine with reasons before advancing cursors per policy.
- [ ] Batches enforce snapshot/checksums, chunk commits, publish gates, and safe replays.
- [ ] Streaming defines event time, windows, watermarks, TTL, and allowed lateness clearly.
- [ ] Dedup state lasts long enough or pairs with another mechanism for replays/backfills.
- [ ] Distributed rebalances transfer key-aligned state and enforce ownership.
- [ ] Backpressure protects state/buffers, and lag is tracked per source.
- [ ] Dashboards separate `businessStatus` from lag, checkpoints, and processing attempts.
- [ ] Tested crashes before/after state writes, before/after offset commits, and sink failures.
- [ ] Reconciled logical event counts, entity counts, status counts, and progress separately.
- [ ] Never claim end-to-end exactly-once if sinks lack guarantees.
- [ ] Rebuild procedures exist when `ruleVersion` or reference data changes.
- [ ] Every "completed" claim specifies the boundary at which it completed.

**Core Point:** **Business state** tells where an entity stands in its business workflow; **progress position** tells how far the pipeline has processed and where reading can resume; **operator state** holds intermediate data powering dedup, joins, grouping, windows, and aggregations. In DATA_PROCESSING, Java Collections and the Stream API illustrate the transformations; when running batch, streaming, and distributed workloads, coordinating business versions, state, offsets, checkpoints, backpressure, and sinks ensures **accurate business results** while **neither losing nor double-counting data during recovery**.
