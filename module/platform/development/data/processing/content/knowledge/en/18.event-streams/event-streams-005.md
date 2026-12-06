# Per-Event Processing and Micro-Batch Processing

> **Chapter:** Event Streams  
> **Module:** DATA_PROCESSING — Designing data pipelines across normalization, filtering, transformation, grouping, joins, and aggregation using Java Collections and Stream API. Learners distinguish batch, streaming, and distributed processing while addressing state, time windows, load regulation, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **per-event (record-at-a-time) processing** and **micro-batch processing**, identifying similarities and differences in scheduling units, emission timing, and progress recording.
2. Distinguish **event**, **delivery**, **execution micro-batch**, **finite data batch**, **event-time window**, and **transaction batch** without conflating these boundaries.
3. Design a pipeline ingesting normalized events, filtering, deduplicating, aggregating by key, and handling late events with **state persisting across micro-batches**.
4. Write a **Java 17 example using Collections/Stream API** simulating per-event and chunked execution over the same data to yield **logically equivalent outcomes**.
5. Evaluate trade-offs across **latency, throughput, overhead, memory, micro-batch size, and queued event count**; apply backpressure when load exceeds capacity.
6. Describe **offsets, checkpoints, commits, idempotency, replay, and end-to-end exactly-once**, distinguishing internal engine guarantees from sink guarantees.
7. Define **event-time, watermark, allowed lateness, window state, revision, and correction** policies for both execution models.
8. Test record counts, monetary sums, cross-batch state, duplicates, out-of-order arrivals, crashes/restarts, worker scaling, and reference data.

## 2. Running Example: Payment Event Stream

A payment service emits events over time. The DATA_PROCESSING consumer must:

- Validate and normalize records into typed models.
- Keep only `CAPTURED` in `VND` for collected revenue; `FAILED` is not collected money.
- Recognize replayed `eventId` values so they are not summed twice.
- Aggregate by `(accountId, minuteStartUtc)` based on **business occurrence time**.
- Emit result updates and persist state for recovery.

Records arrive in **consumer receipt order**, not necessarily `occurredAt` order:

| Receipt Order | eventId | accountId | eventType | occurredAt (UTC) | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 1 | EVT-01 | A | CAPTURED | 10:00:05 | 100000 |
| 2 | EVT-02 | A | CAPTURED | 10:00:40 | 50000 |
| 3 | EVT-03 | B | CAPTURED | 10:00:55 | 70000 |
| 4 | EVT-02 | A | CAPTURED | 10:00:40 | 50000 |
| 5 | EVT-04 | A | FAILED | 10:01:10 | 25000 |
| 6 | EVT-05 | A | CAPTURED | 10:01:02 | 30000 |
| 7 | EVT-06 | B | CAPTURED | 10:00:58 | 20000 |
| 8 | EVT-07 | B | CAPTURED | 10:01:15 | 40000 |

All timestamps belong to **November 29, 2026 UTC** in the example. Record 4 is a **duplicate delivery** of EVT-02, not a new transaction. EVT-06 arrives after a 10:01 record yet actually occurred in **minute 10:00**.

If the dedup rule is **each CAPTURED eventId contributes once**, expected results are:

| Group Key | Distinct CAPTURED Events | Total VND |
| --- | ---: | ---: |
| A / 10:00 | 2 | 150000 |
| A / 10:01 | 1 | 30000 |
| B / 10:00 | 2 | 90000 |
| B / 10:01 | 1 | 40000 |
| **Total** | **6** | **310000** |

Reconciliation:

\[
100000+50000+70000+30000+20000+40000
=310000\ \text{VND}.
\]

The source contains **8 deliveries**: **7 CAPTURED deliveries**, **1 FAILED**, and **1 duplicate CAPTURED delivery**. Any execution mode following the same contract must produce six CAPTURED contributions totaling **310000 VND**, regardless of scheduling or sink writing style.

**Core question:** should the consumer process **each event immediately**, or group multiple events into **micro-batches** before execution? That choice **must not change the meaning of the data**.

## 3. What Is Per-Event Processing?

### 3.1. Processing Unit

In **per-event processing**, as soon as an event arrives or is polled from the source, the system can apply steps right away:

~~~text
Receive 1 event
  -> parse/validate
  -> normalize
  -> filter/routing
  -> dedup by eventId
  -> update keyed state
  -> emit update or mark ready for output
~~~

A stateless transformation like `normalize(event)` typically yields an output immediately after that record. A stateful operation like `sumByAccountAndMinute` can emit the group's **new running total** upon receiving the event, or hold it until another trigger.

**Per-event processing does not necessarily mean one database request per event.** A pipeline can process record-by-record yet **batch I/O**, commit checkpoints periodically, or coalesce sink writes to reduce overhead. "Logical processing unit" and "physical write unit" are two separate choices.

### 3.2. Advantages

- Enables **fast reaction** to events: fraud alerts, order status updates, IoT devices, near-real-time dashboards.
- Pure `map`/`filter` steps execute immediately without waiting for a batch to fill or the next tick.
- Stateful processing updates affected keys right on valid arrivals; suits timers/CEP or low-latency joins.
- Can enforce backpressure per **record/partition**, depending on engine and source.

### 3.3. Trade-offs

- Performing an RPC, transaction, and flush for **every event** incurs high CPU/network/disk overhead.
- Continuous frequent updates can overload sinks and downstream consumers.
- State and timers still need durable management; per-event **does not mean stateless**.
- When consumers lag behind sources, queues still grow; "immediate" processing helps only with **sufficient capacity and stable latency**.

For instance, A/10:00 has a provisional sum of **100000 VND** after EVT-01, then **150000 VND** after EVT-02. If both emit, consumers must treat them as **two versions of the same key's total**, never summing `100000+150000` as independent transactions.

## 4. What Is Micro-Batch Processing?

### 4.1. Gathering a Small Set Before Execution

In **micro-batch processing**, the source is read continuously, yet the system forms **small batches** by time, record count, or other thresholds. Each batch runs one execution pass, optionally emitting output/commits afterward.

~~~text
Continuous poll / read new data range
  -> form micro-batch B1
  -> transform / join / aggregate with current state
  -> write output and mark B1 progress

  -> form micro-batch B2
  -> continue using state after B1
  -> write output and B2 progress
~~~

Micro-batches can be triggered by:

- **Time:** e.g., attempting to schedule every 200 ms or 2 seconds, depending on the engine.
- **Count:** e.g., once 1,000 events accumulate.
- **Byte/resource limit:** stop pulling more once the buffer hits capacity.
- **Combined thresholds:** reaching count **or** timeout, preventing small batches from stalling under low traffic.

**Not every engine implements every trigger type; check exact syntax and commit semantics on the target system.**

### 4.2. Splitting the Example into Micro-Batches of Max Size 3

With the eight deliveries in Section 2, we can simulate:

| Micro-batch | Deliveries | New CAPTURED | Duplicate CAPTURED | FAILED |
| --- | --- | ---: | ---: | ---: |
| B1 | EVT-01, EVT-02, EVT-03 | 3 | 0 | 0 |
| B2 | EVT-02 (dup), EVT-04, EVT-05 | 1 | 1 | 1 |
| B3 | EVT-06, EVT-07 | 2 | 0 | 0 |
| **Total** | **8** | **6** | **1** | **1** |

New contribution totals per micro-batch:

~~~text
B1: 100000 + 50000 + 70000 = 220000
B2: 30000                    =  30000
B3: 20000 + 40000            =  60000
--------------------------------------
Whole run                        310000 VND
~~~

**Important:** this is a **count-based micro-batch** for learning purposes. In real systems, time triggers may produce varying B1/B2/B3 sizes. KPI numbers **must not depend** on which batch an event fell into.

### 4.3. A Group Can Span Multiple Micro-Batches

Key `(B,10:00)` receives EVT-03 in **B1** (+70000), then EVT-06 in **B3** (+20000). The final sum is **90000**.

If each micro-batch runs `GROUP BY` and publishes **70000** and **20000** while consumers treat both as independent final totals, reports break. Outputs must explicitly be:

- **Delta**: add 70000 then +20000, with IDs to prevent double-adding.
- **Upsert total**: B1 publishes 70000; B3 **replaces** it with 90000.
- **Finalized window**: wait for the window to close under event-time policy before emitting one final result, if business allows.

These are three **distinct output modes**; never mix them.

## 5. Distinguishing Commonly Confused Boundary Types

| Concept | Definition | Impact |
| --- | --- | --- |
| **Event** | A business change/notification with ID/type/timestamp | Logical data unit |
| **Delivery** | One delivery attempt of an event to a consumer | One event may be delivered multiple times |
| **Per-event operation** | One processing invocation on one delivery | May update state and produce output |
| **Micro-batch** | A group of deliveries executed in one tick/run | Scheduling/resource/progress unit |
| **Event-time window** | Events belonging to a business time interval | Unit for time-based KPIs/aggregations |
| **Finite batch** | Fixed data scope with an end point | Can be fully re-read/recomputed |
| **In-memory chunk** | At most C records held simultaneously for memory control | Does not govern commits/windows |
| **Transaction batch** | Multiple sink writes committed in one transaction | Atomicity depends on sink/protocol |

**A micro-batch is not an event-time window.**

For example, B3 contains EVT-06 at 10:00 and EVT-07 at 10:01—**same micro-batch, different business windows**. Conversely, EVT-03 in B1 and EVT-06 in B3 belong to **the same window B/10:00**.

Using "micro-batch start time" instead of `occurredAt` for grouping makes KPIs depend on scheduler jitter or busy periods instead of "minute payment occurred."

## 6. Architecture and Scheduling Models

### 6.1. Two Execution Branches Sharing One Contract

~~~mermaid
flowchart TB
    S["Broker / event log"] --> N["Parse + validate + normalize"]
    N --> X{"Execution strategy"}
    X --> E["Per-event: process each delivery"]
    X --> B["Micro-batch: take bounded batch"]
    E --> K["Keyed dedup + window aggregate state"]
    B --> K
    K --> W["Output delta / upsert / finalized"]
    W --> C["Sink + commit/checkpoint"]
    N --> Q["Quarantine invalid data per contract"]
~~~

Both branches **must share key normalization, filter rules, dedup, event time, and business revisions** to yield comparable outputs. Differences appear primarily in **execution unit, emission schedule, overhead, and latency**.

### 6.2. Per-Event Does Not Preclude Sink Batching

A per-event engine can update keyed state while batching sink writes:

~~~text
E1 -> update state -> enqueue upsert
E2 -> update state -> enqueue upsert
E3 -> update state -> enqueue upsert
                         |
                         v
                 write 3 upserts once
~~~

If three upserts share one key, the sink might only need the **final version** per policy, though care is needed for consumers expecting every transition or side effect. Emitting "new total = 150000" can replace "old total = 100000," yet must not drop raw events if downstream is a per-item audit log.

### 6.3. Micro-Batch Does Not Preclude Per-Record Processing Inside

A micro-batch still typically executes `map`, `filter`, and `flatMap` **on individual records** within the batch. It can use vectorization, batch I/O, or partition parallelism for efficiency. Hence the two approaches are not absolute opposites at every layer.

The **commit/checkpoint unit** also need not match the micro-batch 1:1: it depends on the engine, source, target infrastructure, and transaction config.

## 7. Event and State Contracts

### 7.1. Canonical Schema

An event entering business steps should carry at minimum:

| Field | Meaning | Validation |
| --- | --- | --- |
| `eventId` | Event identity, not delivery attempt | Non-blank; uniqueness within source scope |
| `accountId` | Account key | Valid within namespace/tenant |
| `eventType` | `CAPTURED`, `FAILED`, or defined types | Never accept unknown values silently |
| `occurredAt` | Source event time | Parse with explicit timezone/offset |
| `amountVnd` | Integer VND amount within contract bounds | Check overflow/range |
| `sourcePartition`/`sourceOffset` | Broker delivery position | Follow source ordering rules |
| `schemaVersion` | Event structure/semantic version | Convert cleanly to canonical form |

For example, only `CAPTURED` feeds revenue KPIs; `FAILED` may still route to a monitoring branch. **Never equate eventId with offset**: one business event can be redelivered or arrive across sources, while offset locates a **physical record in a log partition**.

### 7.2. State for Dedup and Aggregation

A pipeline may maintain:

~~~text
dedupState[eventId] = normalized event fingerprint / revision
aggregateState[(accountId, minuteStartUtc)] =
    (count, totalVnd, outputRevision)
~~~

Upon receiving a valid CAPTURED event:

1. Check whether the event ID exists in dedup state.
2. If same ID and same content, treat as duplicate delivery and **do not add again**.
3. If same ID with conflicting content, raise conflict; never treat silently as a valid UPDATE.
4. If new, compute key from `eventTime`, update count/sum, and record the applied ID **within the same recovery boundary**.
5. Emit output in delta/upsert/final format understood by consumers.

Handling **UPDATE/DELETE/compensating events** requires separating `eventId` from `paymentId/revision`, plus before/after images or prior contributions. The rule "every new CAPTURED eventId adds money" holds only under a **verified append-only assumption**.

### 7.3. State Across Micro-Batches

A common bug:

~~~text
B1 has EVT-03: B/10:00 += 70000
B2 has no B/10:00
B3 has EVT-06: B/10:00 += 20000

WRONG: create empty map per batch and treat each map as final totals.
RIGHT: persist/restore state of B/10:00 and update it to 90000,
       or merge partial aggregates per contract.
~~~

In the Java example in Section 8, `Processor` persists across all micro-batches. Outside a single JVM, state must be durable and partitioned/restored consistently with source progress.

## 8. Java 17: Comparing Both Modes on the Same Delivery Set

### 8.1. Demo Scope

The Java 17 program below intentionally **uses no broker or streaming framework**. It takes a finite `List<Event>` simulating identical delivery order and applies both approaches:

- **Per-event:** calls `accept(event)` separately for each delivery.
- **Micro-batch:** splits deliveries into chunks of up to size 3, calling `accept` per event **inside each batch** while reusing the same `Processor` across batches.
- Finally compares **all groups**, counts, sums, and duplicates, separating emission schedule from result semantics.

Assumptions: all records are normalized to `Instant`; `eventId` is unique among CAPTURED events except redeliveries; no updates/deletes/chargebacks; no window closure/state eviction; sequential execution. The example **does not implement broker/sink checkpoints, watermarks, or exactly-once**.

### 8.2. Complete Java 17 Code

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class PerEventVsMicroBatchExample {

    enum EventType { CAPTURED, FAILED }

    enum Outcome { ACCEPTED, DUPLICATE, FILTERED }

    record Event(
        String eventId,
        String accountId,
        EventType type,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || type == null || occurredAt == null
                    || amountVnd < 0
                    || (type == EventType.CAPTURED && amountVnd == 0)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record GroupKey(
        String accountId,
        Instant minuteStartUtc
    ) {}

    record Aggregate(long count, long totalVnd) {}

    static final class Processor {
        private final Map<String, Event> seenCaptured =
            new HashMap<>();

        private final Map<GroupKey, Aggregate> groups =
            new HashMap<>();

        Outcome accept(Event event) {
            if (event.type() != EventType.CAPTURED) {
                return Outcome.FILTERED;
            }

            Event previous = seenCaptured.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + event.eventId()
                    );
                }
                return Outcome.DUPLICATE;
            }

            GroupKey key = new GroupKey(
                event.accountId(),
                event.occurredAt().truncatedTo(ChronoUnit.MINUTES)
            );

            Aggregate before = groups.getOrDefault(
                key, new Aggregate(0L, 0L)
            );

            Aggregate after = new Aggregate(
                Math.addExact(before.count(), 1L),
                Math.addExact(before.totalVnd(), event.amountVnd())
            );

            // Illustrates single JVM, single thread only.
            seenCaptured.put(event.eventId(), event);
            groups.put(key, after);
            return Outcome.ACCEPTED;
        }

        Map<GroupKey, Aggregate> snapshot() {
            return Map.copyOf(groups);
        }

        long uniqueCaptured() {
            return seenCaptured.size();
        }

        long totalVnd() {
            return groups.values().stream()
                .mapToLong(Aggregate::totalVnd)
                .reduce(0L, Math::addExact);
        }

        String display() {
            return groups.entrySet().stream()
                .sorted(
                    Comparator.comparing(
                        (Map.Entry<GroupKey, Aggregate> e) ->
                            e.getKey().accountId()
                    ).thenComparing(
                        e -> e.getKey().minuteStartUtc()
                    )
                )
                .map(e ->
                    e.getKey().accountId() + "@"
                    + e.getKey().minuteStartUtc()
                    + "=" + e.getValue().count()
                    + "/" + e.getValue().totalVnd()
                )
                .collect(Collectors.joining(", "));
        }
    }

    static List<Event> deliveries() {
        return List.of(
            new Event(
                "EVT-01", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 100_000L
            ),
            new Event(
                "EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"), 50_000L
            ),
            new Event(
                "EVT-03", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:55Z"), 70_000L
            ),
            // Duplicate delivery of EVT-02.
            new Event(
                "EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"), 50_000L
            ),
            new Event(
                "EVT-04", "A", EventType.FAILED,
                Instant.parse("2026-11-29T10:01:10Z"), 25_000L
            ),
            new Event(
                "EVT-05", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:01:02Z"), 30_000L
            ),
            // Event time in minute 10:00, arriving after 10:01 record.
            new Event(
                "EVT-06", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:58Z"), 20_000L
            ),
            new Event(
                "EVT-07", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:01:15Z"), 40_000L
            )
        );
    }

    public static void main(String[] args) {
        List<Event> source = deliveries();

        // Option 1: per-delivery processing.
        Processor perEvent = new Processor();
        long perEventDuplicates = 0L;
        long perEventFiltered = 0L;

        for (Event event : source) {
            Outcome result = perEvent.accept(event);
            if (result == Outcome.DUPLICATE) {
                perEventDuplicates++;
            } else if (result == Outcome.FILTERED) {
                perEventFiltered++;
            }
        }

        // Option 2: micro-batch of up to 3 deliveries.
        Processor microBatch = new Processor();
        final int batchSize = 3;

        int batchNumber = 0;
        long totalDuplicates = 0L;
        long totalFiltered = 0L;

        for (int from = 0; from < source.size();
                from += batchSize) {
            int to = Math.min(from + batchSize, source.size());
            List<Event> batch = source.subList(from, to);

            long accepted = 0L;
            long duplicate = 0L;
            long filtered = 0L;

            for (Event event : batch) {
                Outcome result = microBatch.accept(event);
                switch (result) {
                    case ACCEPTED -> accepted++;
                    case DUPLICATE -> duplicate++;
                    case FILTERED -> filtered++;
                }
            }

            totalDuplicates += duplicate;
            totalFiltered += filtered;
            batchNumber++;

            System.out.printf(
                "B%d size=%d accepted=%d duplicate=%d filtered=%d%n",
                batchNumber, batch.size(),
                accepted, duplicate, filtered
            );
        }

        if (!perEvent.snapshot().equals(microBatch.snapshot())
                || perEvent.uniqueCaptured()
                   != microBatch.uniqueCaptured()
                || perEventDuplicates != totalDuplicates
                || perEventFiltered != totalFiltered) {
            throw new AssertionError(
                "Per-event and micro-batch results differ"
            );
        }

        System.out.println(
            "Deliveries=" + source.size()
                + ", uniqueCaptured=" + microBatch.uniqueCaptured()
                + ", duplicate=" + totalDuplicates
                + ", filtered=" + totalFiltered
        );
        System.out.println(
            "Groups: " + microBatch.display()
        );
        System.out.println(
            "TotalVnd=" + microBatch.totalVnd()
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Expected output:

~~~text
B1 size=3 accepted=3 duplicate=0 filtered=0
B2 size=3 accepted=1 duplicate=1 filtered=1
B3 size=2 accepted=2 duplicate=0 filtered=0
Deliveries=8, uniqueCaptured=6, duplicate=1, filtered=1
Groups: A@2026-11-29T10:00:00Z=2/150000, A@2026-11-29T10:01:00Z=1/30000, B@2026-11-29T10:00:00Z=2/90000, B@2026-11-29T10:01:00Z=1/40000
TotalVnd=310000
RECONCILIATION=PASS
~~~

### 8.3. Lessons from the Code

- `Processor.accept` maintains **per-eventId state** and **per-GroupKey state**, not a pure `map`.
- Running per-event updates state after **every delivery**.
- Running micro-batch reuses the same `Processor` across B1, B2, and B3. Thus group B/10:00 receives contributions from **two different micro-batches**.
- Duplicate EVT-02 in B2 is deduplicated using state recorded in B1: **dedup cannot live solely within one micro-batch** if replays cross batches.
- EVT-06 in B3 still belongs to minute 10:00 by `occurredAt`; it is not moved into 10:01 merely for arriving after another record.
- `Map.copyOf(groups)` provides a logical view for comparison; **not a durable checkpoint**.
- A finite `List<Event>` is used for **simulation** and verification. Real streaming systems must not load an entire topic/log into a `List`.
- `Math.addExact` catches integer overflow; sources must enforce currency units and value ranges.
- There are no multi-threaded producers/consumers or offset commits in the demo. Matching maps prove **logical equivalence on sample data**, not production exactly-once.

### 8.4. Count-Based Chunks Differ from Time-Triggered Micro-Batches

Looping `from += batchSize` over a list simulates **grouping up to three deliveries**, not an engine scheduling every 200 ms. Real engines may behave like:

~~~text
batchMaxEvents = 1000
triggerInterval = 200 milliseconds

If batch hits 1000 before deadline:
    dispatch or continue per defined scheduler
If deadline expires with only 12 events:
    dispatch 12 events if policy allows
If no events arrived:
    run empty batch or skip trigger depending on engine
~~~

**This is policy pseudocode, not a standard API.** Actual batch sizes and commit timings also depend on backlog, source limits, partition counts, and engine behavior.

## 9. Comparing Latency, Throughput, and Resources

### 9.1. End-to-End Latency

Latency from event occurrence until consumers observe the output can be decomposed:

\[
L_{\text{e2e}}
=L_{\text{source}}+L_{\text{queue}}
+L_{\text{scheduler}}+L_{\text{compute}}
+L_{\text{sink/visibility}}.
\]

Not every system exhibits all components identically; this is a measurement model.

With per-event, there is usually no wait for **a micro-batch collection trigger**, yet you still wait for queues, CPU scheduling, checkpoints/output, and sink latency.

With micro-batches at an idealized **200 ms** tick, a random event within a cycle waits **between ~0 and ~200 ms** before the batch starts; under uniform arrival and zero backlog, mean trigger wait is around **100 ms**. This is **an idealized example**, not an SLA or real latency across all engines. Batches taking longer than the interval, slow sinks, or window watermarks increase latency far beyond this.

### 9.2. Throughput and Overhead

Suppose a sink write incurs fixed overhead `h` plus per-record time. Writing one request per event pays `h` **N times**. Writing in batches of B records reduces fixed overhead roughly to \(N/B\), provided the sink supports batching efficiently.

However:

- Overly large micro-batches raise **peak memory and GC**, delaying output emission.
- Some per-event engines also **batch network/storage I/O** for high throughput.
- Overly tiny micro-batches spend excessive **scheduling/checkpoint/transaction metadata** overhead.
- With large keyed state or heavy joins, computation and state storage can dominate scheduling cost.
- Larger batches do not fix **hot keys, partition skew, sink quotas, or network bottlenecks**.

### 9.3. Practical Comparison Table

| Criterion | Per-Event | Micro-Batch |
| --- | --- | --- |
| **Primary scheduling unit** | Single event pushed through operators | Group of events per tick/execution |
| **Batch-accumulation wait** | Usually none | May add trigger delay |
| **Per-event overhead** | Can be high if doing per-event I/O/commit | Amortized across batch |
| **I/O batching** | Still possible | Typically an explicit design lever |
| **Keyed state** | Yes | Yes, persists across micro-batches |
| **Event-time windows** | Supported on capable engines | Supported on capable engines |
| **Checkpoints/transactions** | Engine- and sink-dependent | Engine- and sink-dependent; not automatically atomic |
| **Late events** | Needs policy | Needs similar policy |
| **Peak memory** | Depends on queues/state/engine | Depends on queues/state + in-flight batch |
| **Traffic spikes** | Needs backpressure/scaling | Needs batch limits/backpressure/scaling |
| **Reproducibility** | Depends on source, state, rule version | Depends on the same factors |

**Neither wins universally.** For low-latency alerts and stateful per-key tracking, per-event often holds a latency edge. For high-volume workloads amortizing I/O where tick-level delay is acceptable, micro-batch is a strong candidate. Benchmark **end-to-end**, not just `map` speed.

## 10. Event Time, Watermarks, and Late Data Handling

### 10.1. Three Different Clocks

- **Event time:** business occurrence time in the payload, e.g., EVT-06 at **10:00:58 UTC**.
- **Ingestion time:** when the broker/system received the event.
- **Processing time:** when the operator actually processed the event.

For KPI "total payments in each minute they occurred," use **event time** for `minuteStartUtc`. For KPI "messages processed by the consumer this minute," processing time fits. Never swap one clock for another without redefining requirements.

### 10.2. Why Can EVT-06 Revise an Old Window?

Suppose `B/10:00` held 70000 VND after EVT-03. EVT-06 arrives later yet has `occurredAt=10:00:58Z`, so the true total is **90000 VND**.

If the engine already emitted provisional 70000, it can:

1. **Upsert** new record 90000 with an incremented output revision.
2. Emit a **delta +20000** carrying an idempotency key.
3. Withhold final emission pending the **event-time window** policy.
4. If the window closed past deadline, route to **correction/backfill/quarantine** per contract.

Never place EVT-06 into minute 10:01 simply because it arrived in B3 after a 10:01 event.

### 10.3. Watermarks Are Not Micro-Batch Boundaries

A watermark estimates **event-time** progress so the engine manages timers/windows and state retention. An engine may update watermarks after multiple events, across micro-batches, or via its own mechanism. **A watermark is not absolute proof that no older events will arrive.**

A micro-batch ending **does not** mean that minute's window ended. Subsequent micro-batches can still contain events from earlier minutes.

### 10.4. Allowed Lateness and State Lifecycle

Define explicitly:

- Are windows **tumbling/sliding/session** or custom boundaries?
- Which partitions drive watermarks, and how are **idle partitions** handled?
- Are outputs **early/provisional**, **updated**, or **final**?
- How late may events arrive, and measured against what?
- When can keyed/window state be evicted?
- Once state is evicted, is correction/backfill supported?
- Is the dedup horizon long enough for possible replays?

If aggregate state is retained **2 hours** yet event-ID dedup lasts only **10 minutes**, a redelivery after 30 minutes can **double-add** into the surviving total. Retention of both state types must align with the replay contract.

## 11. Offsets, Checkpoints, Commits, and Replay

### 11.1. Processing Success Is Not Commit

An event-streaming system tracks at least three state streams:

~~~text
(1) Which source partition/offset has the consumer read up to?
(2) Up to which point have keyed/dedup states been applied?
(3) Which output version has the sink published?
~~~

In both per-event and micro-batch, if these three lack **a consistent recovery boundary**, events can be dropped or double-counted.

Example:

~~~text
Read EVT-02
Apply to total: +50000
Write output
Crash before committing offset
Restart: broker redelivers EVT-02
~~~

If dedup state is unrecovered and the sink merely appends "+50000," totals break.

### 11.2. Micro-Batches Can Track Batch-Level Progress

A micro-batch often records:

~~~text
run/epoch = 42
sourceOffsets = {partition-0: 100..125, partition-1: 70..81}
stateVersion = 42
outputCommit = 42
~~~

This is **conceptual**, not a standard schema. Replaying epoch 42 requires knowing which outputs already committed and avoiding reapplying the same contributions. Offsets **make sense only alongside partition, snapshot/epoch, and source progress semantics**.

A micro-batch whose compute succeeded yet whose **sink did not commit** must not be marked complete if end-to-end consistency is required.

### 11.3. Exactly-Once Does Not Come Automatically from "Micro-Batching"

| Guarantee | What Must Be Verified |
| --- | --- |
| **At-most-once** | Events may be lost on failure; generally unsuitable for revenue KPIs |
| **At-least-once** | Events may be redelivered; must handle replay |
| **Idempotent effect** | Reapplying the same event/commit leaves the final result unchanged |
| **Exactly-once state processing** | State and source progress recover consistently within the engine |
| **Exactly-once end-to-end** | Sink/output visibility also prevents duplicating or losing effects |

Engines provide specific guarantees for state and sources, yet sink databases, HTTP APIs, or file outputs may require **transactions, upserts, idempotency keys, outboxes, or dedicated commit protocols**. Never conflate one component's "exactly-once" marketing claim with guarantees across the whole pipeline.

### 11.4. Designing Replayable Outputs

For **per-key total** outputs:

~~~text
Key   = (accountId, minuteStartUtc)
Value = (count, totalVnd, revision, sourceCut)
Mode  = UPSERT
~~~

After a crash, replaying an already-written revision must be handled **idempotently** by the sink, never creating two parallel totals summed by consumers. When a new revision is a replacement total, consumers must **replace**, not **sum** with the prior revision.

If outputs are **+amount deltas**, each delta needs an **immutable ID** so retries do not add twice. For corrections/retractions, negative deltas or compensating events must have explicit semantics rather than treating any negative number from a source as a valid refund.

## 12. Updates, Deletes, and Reference Data

### 12.1. Event ID Differs from Business Entity ID

A payment `paymentId=P1` can have multiple events:

~~~text
eventId=E1, paymentId=P1, revision=1, status=CAPTURED, amount=100000
eventId=E2, paymentId=P1, revision=2, status=CORRECTED, amount=80000
~~~

If E2 is a **replacement snapshot**, never add 100000 + 80000. **Retract old 100000** then add 80000, or recompute from valid revisions. If E2 is a **-20000 delta**, rules differ; the source contract must clarify.

Changing account or event time also requires shifting contributions from the **old GroupKey to the new GroupKey**. Choosing per-event vs. micro-batch does not solve this in place of revision logic.

### 12.2. Stream–Table Enrichment

When attaching customer segment to events, dimensions can be looked up as:

- **Pinned snapshot** for the whole run/epoch.
- **Temporal/as-of** at event time.
- **Latest** at lookup time if business wants current state.

If each micro-batch picks `latest` while references evolve, events in one period can see different versions. Unless explicitly approved, pin snapshots/reference versions in manifests/checkpoints. Dimension changes may require **re-enrichment** even without new fact events.

### 12.3. Stream–Stream Joins

Joining `OrderCreated` and `PaymentCaptured` on `orderId` requires **waiting state on one or both sides**, time bounds, and unmatched policies. An order arriving in B1 and payment in B4 can still match if the **event-time join window** permits; micro-batch boundaries do not disqualify matches.

Without bounded state retention or late handling, join state grows indefinitely. When workers change, keyed join state must migrate/restore alongside sources.

## 13. Backpressure, Memory, and Load Regulation

### 13.1. Example: Incoming Rate Exceeds Processing Rate

Suppose the source produces **12000 events/s** while the sink durably commits only **9000 events/s**. Sustained, the backlog grows roughly by:

\[
12000-9000=3000\ \text{events/s}.
\]

After 60 seconds, backlog grows by ~**180000 deliveries**, aside from keyed state. Increasing micro-batch size trims fixed overhead yet **cannot eliminate a persistent deficit** if the sink hits the same ceiling.

### 13.2. Bounded Micro-Batches Do Not Automatically Bound Total RAM

A micro-batch of 1000 events with **20 in-flight micro-batches** holds **20000 events**, plus:

- Per-key dedup/window/join state.
- Records fanned out or serialized across stages.
- Queues between operators.
- Buffers in networking, file writers, and sink clients.
- Snapshot/checkpoint, heap/off-heap, and GC overhead.

Conceptual memory budget:

\[
M \approx M_{\text{runtime}} +
M_{\text{in-flight events}} +
M_{\text{keyed/window state}} +
M_{\text{queues}} +
M_{\text{I/O/checkpoint}}.
\]

Measure **RSS and heap**, not just event counts. With variable-sized records, cap **bytes/record**, not count alone.

### 13.3. Throttling Techniques

- Cap **events/bytes per micro-batch** and **concurrent batches**.
- Use **bounded queues** and pause/pull controls from brokers when downstream lags.
- Bound in-flight requests to DBs/lookup APIs with sensible retries/backoff.
- Keep backlogs in **durable brokers/spools** instead of RAM if the source cannot pause.
- Scale by partition while monitoring **hot keys, skew, and sink bottlenecks**.
- Under overload, follow approved degradation policies; never **silently drop valid financial events** to save RAM.

Micro-batches can be a good throttling mechanism, yet monitor **batch execution duration vs. trigger interval**. If a batch averages 800 ms while triggering every 200 ms, backlog grows or the scheduler must adapt.

## 14. Partitioning, Ordering, and Distributed Processing

### 14.1. In-Partition Order Differs from Global Order

A broker may guarantee **per-partition** order, not order across all partitions. If events for the same `paymentId` or `GroupKey` land on different partitions, **versioning and merging rules** are needed so older revisions do not overwrite newer ones.

A micro-batch gathering records from multiple partitions **does not create global business order**. Still use event time per contract rather than scheduler-chosen list position.

### 14.2. Keyed State and Shuffling

For totals by `(accountId, minuteStartUtc)`, contributions for the same key must meet where aggregation merges them accurately:

~~~text
Partition P0 -> local aggregate -> shuffle by GroupKey
Partition P1 -> local aggregate -> shuffle by GroupKey
Partition P2 -> local aggregate -> shuffle by GroupKey
                                  -> merge state
                                  -> publish versioned total
~~~

Local combining saves network bandwidth when keys repeat often. Yet with `eventId` dedup or key-changing UPDATEs, coordinate **event-ID/business-ID state** with group-by state to avoid double-adding across partitions.

### 14.3. Hot Keys and Rebalancing

One account generating 80% of traffic can bottleneck one worker. Two-stage aggregation or subkey salting followed by a final merge helps when the operation allows. Check:

- Could the same eventId hit multiple branches and double-count?
- Do batch/epoch boundaries shift state ownership?
- When scaling from 2 to 8 workers, how does keyed state redistribute?
- Are checkpoints compatible with new serializers/state versions?
- Can a new worker's micro-batch see state already committed by the old worker?

Adding workers does not guarantee throughput if the bottleneck is **one hot key or a serial sink**.

## 15. Choosing an Approach by Requirement

| Problem | Primary Consideration | Direction Worth Testing |
| --- | --- | --- |
| Near-instant alerts on risky events | Very low tail latency, timers/CEP | Per-event |
| KPI dashboard refreshing every few seconds | Throughput and refresh cadence | Micro-batch or event-driven + batched sink |
| Writing 100000 events/s to batch-friendly DB | Amortize RPCs/transactions | Micro-batch or per-event + batch writer |
| Event-time window totals with many late events | State, watermarks, corrections | Both can work |
| Continuously changing reference tables | Version consistency/as-of policy | Both, with snapshots/temporal joins |
| Sink with low QPS limit | Cap in-flight, batch I/O | SLA-dependent; measure end-to-end |
| Systems with frequent business updates/deletes | Revisions, before/after, retracts | Both, requiring proper update logic |
| Sparse events needing fast response | Avoid waiting to fill batches | Per-event or short batch timeout |
| Huge post-outage source backlog | Catch-up throughput and idempotent replay | Engine-dependent; benchmark both |
| Results requiring exact audit and replay | Snapshot/offset/state/sink commits | Both, with clear recovery protocols |

**Selection rule:** start from **latency SLAs and business correctness**, then benchmark throughput, resources, and recovery. Never pick micro-batches merely believing "exactly-once is easier," nor pick per-event merely assuming "always faster."

## 16. Testing and Reconciliation

### 16.1. Key Invariants

**Invariant 1 — Logic independent of micro-batch boundaries.** Given identical data, contract, valid order/versions, and state, splitting 8 deliveries into `[3,3,2]`, `[1,1,1,1,1,1,1,1]`, or `[5,3]` must yield the same **final group results**.

**Invariant 2 — Count conservation after filter/dedup.** For the sample dataset:

\[
8 = 1_{\text{FAILED}} + 1_{\text{duplicate}}
+ 6_{\text{accepted CAPTURED}}.
\]

**Invariant 3 — Monetary conservation.** Total across six distinct CAPTURED events is **310000 VND** and equals the sum across all `GroupKey` entries.

**Invariant 4 — Accurate event time.** EVT-06 still belongs to B/10:00 even when received after EVT-05 from minute 10:01.

**Invariant 5 — Each business record contributes per contract.** Redelivering EVT-02 must not add 50000; same eventId with a different payload must raise conflict.

**Invariant 6 — State persists across boundaries.** B/10:00 must total 90000 after B3, not 20000 or two separate totals.

**Invariant 7 — Safe replay.** Crashing after sink write yet before checkpointing must not unintentionally inflate published results on recovery/replay.

**Invariant 8 — Clear output semantics.** Deltas, upsert totals, and finalized window outputs must never be mixed by consumers.

### 16.2. Test Matrix

| Scenario | Expectation | Bug to Catch |
| --- | --- | --- |
| 8 sample deliveries | 6 distinct CAPTURED, total 310000 | Dropped or duplicated events |
| EVT-02 redelivered in later batch | Added once only | Dedup resetting each batch |
| Same EVT-02 with different amount | Conflict, never silently ignored | Conflating updates and duplicates |
| EVT-04 FAILED | Filtered from revenue KPI | Adding wrong event type |
| EVT-06 event time 10:00 after 10:01 event | B/10:00 becomes 90000 | Assigning by processing time |
| Micro-batch sizes 1, 3, 5 | Equivalent final summaries | State tied to batch boundaries |
| Empty micro-batch | Produces no phantom contributions | Incrementing count with zero data |
| Key spanning multiple batches | Properly merged/upserted per group | Publishing multiple final totals |
| Different timezone offsets for same instant | Same UTC group key | Comparing timestamp strings |
| One partition idle, another advancing fast | Windows close per watermark policy | Evicting state too early |
| Dedup TTL shorter than replay horizon | Extra safeguard or explicit policy | Re-adding after TTL expires |
| Offset commit before durable sink write | No lost events on crash | Skipping unwritten records |
| Sink written, checkpoint uncommitted | Idempotent replay | Multiplied outputs/deltas |
| UPDATE changing amount/account | Retract old, add new | Summing both revisions |
| Dimension upgraded mid-run | Follows pinned/latest/as-of policy | Mixing reference versions |
| Multiple partitions sharing a key | Accurate post-shuffle aggregation | Split independent states |
| Worker scaling with live state | Proper restore/redistribution | Lost groups or double counts |
| Producer faster than sink | Backpressure, bounded queues | Backlog-induced OOM |
| Trigger interval shorter than batch runtime | Limits/anti-pileup mechanisms active | Unbounded queued micro-batches |
| Correction output for emitted window | Explicit revision/retraction | Consumer summing old and new totals |

### 16.3. Reconciliation on Sample Data

~~~text
Deliveries:             8
FAILED:                 1 (EVT-04)
Duplicated CAPTURED:    1 (EVT-02)
Accepted CAPTURED:      6

Micro-batch B1: 3 accepted, 0 duplicate, 0 filtered
Micro-batch B2: 1 accepted, 1 duplicate, 1 filtered
Micro-batch B3: 2 accepted, 0 duplicate, 0 filtered

By GroupKey:
  A / 10:00: count=2, sum=150000
  A / 10:01: count=1, sum=30000
  B / 10:00: count=2, sum=90000
  B / 10:01: count=1, sum=40000

Reconcile:
  count = 2+1+2+1 = 6
  sum   = 150000+30000+90000+40000
        = 310000 VND
~~~

Beyond grand totals, **compare per key, counts, revisions, unmatched/errors, offsets, and emission times**. Two pipelines can produce identical grand totals while misallocating money across minutes or accounts.

### 16.4. Metrics to Monitor

| Group | Metrics |
| --- | --- |
| Input | `recordsIn`, input bytes, source lag, partition offsets |
| Filter/dedup | `filteredEvents`, `duplicateEvents`, conflict count |
| Quality | Invalid schema, wrong currency, late-event rate |
| Per-event | Per-event processing latency, operator queue time |
| Micro-batch | Batch size, duration, trigger delay, empty batch ratio |
| State | Active keys/windows, dedup entries, state bytes, TTL evictions |
| Recovery | Checkpoint duration/size, restore time, replay count |
| Sink | Upsert count, commit latency, retries/timeouts, output revisions |
| Resources | Heap/RSS, GC pause, in-flight records, queue depth |
| Correctness | Count/sum reconciliation, per-GroupKey mismatch, watermark lag |

Never log sensitive financial payloads or PII carelessly. Use protected event IDs, partition/offset, run/epoch IDs, snapshot versions, and error codes for traceability.

## 17. Pre-Implementation Design Checklist

When deciding between per-event and micro-batch, answer:

1. **What is the KPI/SLA?** Reaction needed in milliseconds, seconds, or minutes? Is it event-to-output or scheduler-to-output latency?
2. **Can source events be redelivered?** What are the ID, partition/offset, and dedup horizon?
3. **What state is required?** Dedup, aggregates, joins, windows, output revisions?
4. **What are the business boundaries?** Are GroupKey, event-time windows, and reference validity independent of triggers?
5. **What is the output format?** Deltas, upsert totals, or finalized windows, and how do consumers interpret it?
6. **When is an event/epoch committed?** How do source progress, state, and sink synchronize?
7. **Load and resources?** Peak event rate, max batch bytes, queues, heap/RSS, hot keys, sink QPS?
8. **Late/revision handling?** When does state finalize, and how do post-cutoff corrections work?
9. **On crash or scaling?** Checkpoint recovery, rebalance, replay, and idempotent sinks?
10. **Independent reconciliation?** Can outputs be verified against properly scoped batch snapshots by count/sum/version?

Short specification example:

> "The pipeline adds only validated VND CAPTURED events, deduplicated by eventId over the approved replay horizon. GroupKey is (accountId, UTC minute from occurredAt). Micro-batches cap at B events or T time per config; dedup and aggregate state persist across epochs. Outputs write as key+revision UPSERTs, checkpoints/source progress align with the sink, and a correction policy handles late data. Monitor batch duration, lag, active state, duplicate count, output totals, and end-to-end latency."

A per-event design can preserve the exact same business contract while differing in scheduling and I/O batching.

## 18. Practice Exercises

**Exercise 1 — Distinguish boundaries.** One micro-batch contains an event at 10:00:58 and one at 10:01:03. Do both necessarily belong to the same business minute window?

**Answer:** No. Same execution micro-batch yet different **event-time windows** when grouping by UTC minute.

**Exercise 2 — Cross-batch dedup.** EVT-02 appears in B1 and repeats in B2. Why is creating an empty `HashSet` per micro-batch insufficient?

**Answer:** B2 wouldn't know EVT-02 applied in B1; dedup state must **persist across micro-batches**, or source/sink must enforce equivalent idempotency.

**Exercise 3 — Summing provisional totals.** KPI B/10:00 was upserted as 70000, then the next batch upserts 90000. Should the consumer sum both values?

**Answer:** No, if both are **replacement totals**. Consumers retain the latest revision: 90000. If producers emit deltas, each delta requires idempotency.

**Exercise 4 — Trigger delay.** A micro-batch uses an idealized 200 ms trigger. Assuming uniform arrivals and zero backlog, roughly what is the average tick-wait latency?

**Answer:** Around 100 ms solely for **trigger wait**, excluding source, queue, processing, and sink; real latency varies.

**Exercise 5 — Backpressure.** Source emits 12000 events/s while sink handles 9000 events/s. Without throttling, roughly how much does backlog grow in 60 seconds?

**Answer:** \((12000-9000)\times60=180000\) deliveries. Needs bounded queues, pause/pull, durable brokers, or higher sink capacity.

**Exercise 6 — Late event.** EVT-06 is processed after a 10:01 event yet has event time 10:00:58. Which group does it join?

**Answer:** **B/10:00**, by event time. If already finalized/evicted, follow the late-event/correction policy.

**Exercise 7 — Offsets and sink.** Batch B2 writes output successfully yet the consumer crashes before committing source offsets. Why can B2 be reprocessed?

**Answer:** The source has no committed progress record and may redeliver it. State and sink must support recovery/idempotent replay without reapplying effects.

**Exercise 8 — State and micro-batches.** B1 yields `A@10:00=100000` and B2 yields `A@10:00=50000`. Can both rows be published as two final totals?

**Answer:** No, unless they are explicit deltas. The final total must be 150000 or a new UPSERT version replacing the earlier one.

**Exercise 9 — Changing reference versions.** Micro-batch B1 uses customer segments v1 and B2 uses v2 inside a report requiring a fixed snapshot. What went wrong?

**Answer:** **Version drift**. Pin reference versions per run/epoch/reporting contract, or apply temporal joins per business requirements.

**Exercise 10 — Payment UPDATE.** Payment P1 rev1 has amount=100000; rev2 changes it to 80000. Why is eventId dedup alone insufficient?

**Answer:** Two revisions can carry **distinct eventIds** and both pass dedup. If rev2 replaces rev1, retract 100000 and add 80000 by business key/revision.

**Exercise 11 — Is micro-batch always faster than per-event?** If a per-event engine batches 1000 writes before committing a transaction while a 1000-record micro-batch waits for a tick, can you conclude micro-batch is always faster?

**Answer:** No. Both can batch I/O; throughput and latency depend on compute overhead, scheduling, state backends, sinks, and tuning. Measure end-to-end.

**Exercise 12 — Multi-partition semantics.** A key appears across multiple partitions and multiple micro-batches. What is required for accurate final results?

**Answer:** Consistent partitioning/shuffling or keyed state merging, valid dedup/versioning, checkpoints, rescaling support, and a single final output per key/version.

---

**Key takeaway:** **Per-event processing** can update results right as each event arrives; **micro-batch processing** groups a small batch of events for one execution pass, typically to amortize overhead and manage progress. Both can produce **identical business results** given proper contracts, deduplication, keys, event times, and state. **Micro-batch boundaries are not window boundaries**, and batching does not automatically provide exactly-once. Reliable DATA_PROCESSING systems measure real latency/throughput and design **backpressure, checkpoints, replay, idempotent sinks, late-data handling, and reconciliation** end-to-end.
