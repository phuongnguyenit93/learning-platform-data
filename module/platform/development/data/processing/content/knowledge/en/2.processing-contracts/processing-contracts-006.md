# Defining Data Ordering and Freshness Requirements

> **Chapter:** Processing Contracts  
> **Module:** DATA_PROCESSING  
> **Focus:** Explicitly specify the order in which data must be applied, how late results may be, and how to handle out-of-order, missing, or redelivered records.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **event occurrence order**, **arrival order**, **processing order**, and **publication/commit order**.
2. Choose the right ordering guarantee: unordered, per-key, per-partition, or global ordering; state the cost of each choice.
3. Explicitly specify **ordering keys, sequence numbers, and mechanisms for out-of-order, duplicate, and missing events** in a processing contract.
4. Distinguish **latency**, **output freshness**, **source lag**, and **event-time completion (watermark)**.
5. Write measurable, verifiable requirements for batch or streaming; practice verifying ordering with Java Collections and the Stream API.

## 1. Why Are Ordering and Freshness Part of the Processing Contract?

In **DATA_PROCESSING**, pipelines normalize, filter, transform, group, join, and aggregate data. Before choosing Java Collections, Stream API operations, or streaming/distributed engines, you must know the **output semantics**:

- When two events arrive out of order, is the result allowed to differ?
- Which report does a late event belong to, and does it revise already published figures?
- Within how long must the dashboard reflect a valid record?
- When no new output appears, is the source simply idle or is the pipeline stuck?
- If an intermediate event is missing, should the pipeline wait, report a gap, or publish a provisional state?

For example, current stock for item `PEN` is **10**. The source emits two operations in business order:

| Sequence | Operation | Meaning |
| ---: | --- | --- |
| 101 | `SET(20)` | Stocktake resets inventory to 20 |
| 102 | `ADD(-3)` | Sold 3 units after the stocktake |

Applying them in order yields **17**. If `ADD(-3)` arrives first and `SET(20)` arrives second and the system processes immediately in arrival order, the result becomes **20**. **Both individual operations are valid, yet processing order determines correctness.**

Furthermore, if a dashboard supports restocking decisions within seconds, computing the right number too late also fails the requirement. Therefore, a processing contract must define **ordering, freshness, exceptions, and verifiability** together.

~~~mermaid
flowchart TD
    A["Event source"] --> B["Read and extract key"]
    B --> C["Check sequence / duplicates"]
    C --> D{"Ready to process in order?"}
    D -->|Yes| E["Transform, join, aggregate"]
    D -->|No| F["Bounded buffer + mark pending"]
    F -->|Missing record arrives| D
    F -->|Timed out / limit exceeded| G["Report gap, quarantine, or repair source"]
    E --> H["Write output with processed marker"]
    H --> I["Measure latency and freshness"]
~~~

## 2. Types of Ordering to Distinguish

An event stream does not inherently possess a single order suitable for every purpose. These timelines often differ:

| Concept | Question | Example |
| --- | --- | --- |
| **Business / logical order** | Which operation must occur before another? | Stocktake `SET` before sale `ADD(-3)` |
| **Event time** | When was the event recorded as occurring? | `SET` at 10:00:01, `ADD` at 10:00:02 |
| **Ingestion / arrival order** | Which record did the system receive first? | Due to network, `ADD` arrives at 10:00:03, `SET` at 10:00:05 |
| **Processing order** | In what order does a stage execute records? | Worker receives `ADD` first but can wait for `SET` |
| **Commit / publication order** | Which result is written or displayed first? | Sink must prevent stale updates from overwriting newer ones |

**Event time is not automatically a reliable ordering key for every operation.** Machine clocks can drift; multiple events can share the same timestamp; redelivered records retain old timestamps. For non-commutative updates like `SET` and `ADD`, you typically need **authoritative version/sequence numbers**, or an explicit logical ordering rule.

### 2.1. At What Scope Must Ordering Be Guaranteed?

| Guarantee level | Meaning | Suitable when | Notes |
| --- | --- | --- | --- |
| **Unordered** | Records processed independently; result does not depend on order | Code normalization, per-record format validation | Must still handle duplicates, errors, and completeness |
| **Per-key ordering** | All events with the same `productId`/`orderId` are applied in order | Inventory updates, order state machines | Different keys can run in parallel |
| **Per-partition ordering** | Order preserved within each data partition | Source and consumer share the same partitioning rule | Never infer ordering across partitions |
| **Total / global ordering** | All events form one unified sequence | Workflows requiring system-wide serialization | High synchronization cost; easy bottleneck |
| **Partial ordering** | Only causally dependent events preserve order | Multi-entity workflows or causal relationships | Dependency rules must be stated explicitly |

Do not demand **global order** merely because you need correct ordering **within each order**. Keyed by `orderId`, order A and order B can run in parallel; per-order ordering satisfies business semantics while preserving throughput.

**Critical condition:** Per-partition ordering suffices for per-key ordering only if the producer guarantees events for the same key land in the same partition and consumption is sequential/consistent. Repartitioning or scaling workers without proper state migration can break that assumption.

### 2.2. When Can Aggregation Be Order-Independent?

Addition over valid values is generally commutative:

\[
a+b=b+a
\]

Hence, summing event quantities **can** be independent of application order. However, that **does not allow** ignoring other rules: duplicate events double-count; missing data undercounts; negative-stock checks or intermediate threshold alerts may depend on order; time-effective joins can also depend on timing.

An order-independent final formula **does not mean the entire pipeline can process arbitrarily and still remain correct**.

## 3. Defining a Verifiable Ordering Contract

For an inventory update stream, a contract might specify:

| Clause to clarify | Example specification |
| --- | --- |
| **Processing unit** | Each record is an inventory update for one product |
| **Ordering key** | `productId` |
| **Sequence source** | Authoritative source assigns positive integers, contiguous **per `productId`** |
| **Starting point** | For illustrative data, sequence starts at 1; production systems must persist initial version/checkpoint |
| **Operations** | `SET(quantity)` or `ADD(delta)`; must apply in exact sequence order |
| **Replay / duplicate** | Same key and sequence, same payload: apply once; different payload: flag conflict |
| **Out-of-order arrival** | Buffer records with sequence > `nextExpected`; do not apply early |
| **Missing sequence** | After timeout or buffer limit: mark **INCOMPLETE**, alert for recovery; never silently skip versions |
| **Output** | Attach `lastAppliedSequence` alongside stock level; sink rejects older versions |
| **Recovery** | Persist state/checkpoint and sink outputs consistently so retries do not corrupt values |

The **contiguous sequence** clause applies only when the source strictly commits to **no skipped numbers**. Some systems provide **monotonically increasing sequences with gaps**; there, a missing number does not necessarily mean a lost event. Base your rule on actual source capabilities, never guessing from the field name `sequence`.

### 3.1. Out-of-Order Arrival Scenario

Suppose the example rule requires **contiguous** sequences starting at 1, applied per product:

| Arrival order | Key | Sequence | Operation | Correct handling |
| ---: | --- | ---: | --- | --- |
| 1 | PEN | 1 | `SET(20)` | Apply: PEN stock = 20; `nextExpected = 2` |
| 2 | PEN | 3 | `ADD(+5)` | Buffer waiting for sequence 2 |
| 3 | BOOK | 1 | `SET(7)` | Apply independently: BOOK = 7 |
| 4 | PEN | 2 | `ADD(-3)` | Apply seq 2: PEN = 17, then seq 3: PEN = 22 |
| 5 | PEN | 2 | `ADD(-3)` redelivery | Recognize duplicate; do not apply again |

Final results: **PEN = 22**, **BOOK = 7**. When PEN sequence 3 arrives before sequence 2, PEN's current output may only claim **applied up to sequence 1**; never publish it as a complete latest state.

### 3.2. Sorting Windows and Buffering

Bounded batches can collect, group by key, and sort before applying. Streaming is an unbounded source, so **you cannot wait until the entire stream ends to sort**.

A streaming pipeline typically needs to:

1. Maintain `nextExpectedSequence` per key.
2. Apply immediately when sequence equals expected, then drain contiguous buffered records.
3. Check duplicates and conflicts against previously seen sequences.
4. Track gap age, bound buffered records/bytes, and provide a repair path for missing data.
5. Mark output incomplete while a gap remains unresolved; never arbitrarily advance `nextExpected`.

For example, a 10,000-record buffer does not ensure correctness if an event is permanently lost; it merely delays handling the **gap**. Buffer limits must tie to latency budgets and memory constraints.

## 4. Data Freshness Must Be Defined from the Consumer's Perspective

**Freshness** expresses how recent the data reflected in results is and how far behind the source the current output stands. Do not equate freshness with the execution time of a single `map()` or `filter()` call.

### 4.1. Fundamental Timestamps

| Timestamp | Description |
| --- | --- |
| `eventTime` | Time the event occurred per the source |
| `ingestedAt` | Time the pipeline received the event |
| `processedAt` | Time processing completed for the record |
| `publishedAt` | Time the result became readable at the sink |
| `observedAt` | Time a user or monitor inspects the result |

Store timestamps using explicit instant types (such as `Instant`/UTC), with synchronized clocks and monitored clock skew. If a source timestamp lies in the future due to clock drift, naive subtraction can produce negative latency.

### 4.2. How Latency and Freshness Differ

| Metric | Example definition | What does it answer? |
| --- | --- | --- |
| **Ingest-to-publish latency** | `publishedAt - ingestedAt` per eligible record | How long does the pipeline take from intake to visible output? |
| **Event-to-publish latency** | `publishedAt - eventTime` when timestamps are trustworthy | How long from business occurrence until output appears? |
| **Update age** | `observedAt - lastPublishedAt` | How long since the output was last updated? |
| **Event-time age** | `observedAt - max(eventTime of reflected records)` | How far behind now is the newest covered event? |
| **Sequence lag** | `sourceLatestSequence - lastAppliedSequence` for the same key | How many steps behind the source's latest version is the pipeline? |
| **Queue/consumer lag** | Pending records/offsets or time lag behind source | Is data piling up at the intake channel? |
| **Batch freshness** | Timestamp of newest included data and batch completion time | Up to which business period is the report current? |

**Important note:** `update age` and `event-time age` grow even when the pipeline is healthy if the **source simply emits no new events**. To tell a *quiet source* apart from a *stalled pipeline*, combine **source heartbeats, watermarks, source high-water marks, offset lag, arrival rate, and processing health**.

### 4.3. Freshness and Completeness Example

At 10:00:10:

- Source PEN has emitted up to **sequence 3**.
- Sink publishes `stock=20, lastAppliedSequence=1` because **sequence 2 is missing**; sequence 3 has arrived and sits in the buffer.
- `lastPublishedAt=10:00:02`, so **update age = 8 seconds**.
- **Sequence lag = 3 - 1 = 2**; this is unapplied version steps, not necessarily equal to queued record count.

Looking only at `lastPublishedAt` without knowing the source sequence might falsely suggest there are simply no new orders. Together, both metrics reveal **the current output is incomplete due to a sequence gap**.

### 4.4. Freshness SLA/SLO: Requires Boundaries, Percentiles, and Exceptions

A statement like *“Data must be near real-time”* is untestable. Example of a measurable contract:

> For valid events arriving with contiguous sequences and no missing source dependencies, **p95 ingest-to-publish latency ≤ 2 seconds** over a rolling 15-minute window; report counts of gap-blocked events, errors, and on-time publication rates separately. Keys with missing sequences must surface status `INCOMPLETE`, with `lastAppliedSequence` and `gapAge`.

This is a **lesson assumption**, not a universal benchmark. Exclusions must be explicit and **never used to hide** hard-to-process events: measure gap rate, malformed data, late events, and recovery times separately. An SLO computed only over “successful events” can look pristine while many valid records sit stalled in buffers.

If the business requires **every** valid event published within 2 seconds, you either need a source commitment on **delivery/sequence latency** or an explicit policy for missing source data. You cannot simultaneously require strict gap-free sequential application and a hard bounded deadline regardless of whether the source loses messages.

## 5. Event Time, Watermarks, and Late Events

Keep two distinct problems separate:

1. **Keyed state update ordering**, typically governed by sequences/versions or causal order.
2. **Assigning events to time-based aggregation windows**, typically governed by event time, watermarks, and late-data policies.

A **watermark** represents the system's estimated progress of event time to decide when windows may emit results. Watermarks depend on source and engine strategies and **never strictly prove no older events remain**.

Example **[10:00, 10:05)** revenue aggregation window by event time:

| Record | Event time | Ingestion time | Event-time window |
| --- | --- | --- | --- |
| A | 10:02 | 10:02:03 | [10:00, 10:05) |
| B | 10:04 | 10:08 | [10:00, 10:05) |
| C | 10:06 | 10:06:01 | [10:05, 10:10) |

B arrives after C yet belongs to the earlier window. If `[10:00, 10:05)` was already published, the contract must define whether to **recompute/upsert**, **emit a correction**, **route to a late channel**, or **freeze output at a deadline**.

Do not use raw timestamps to replace inventory sequences, nor use inventory sequences to infer which event-time window events fall into: **they are two independent dimensions**.

### 5.1. Rules to Specify Explicitly

| Rule | Question |
| --- | --- |
| **Window type** | 5-minute tumbling, 5-minute sliding with 1-minute slide, or session window? |
| **Time basis** | Event time or processing time? Time zone and window boundaries? |
| **Watermark** | How is it generated? What about idle partitions or slow shards? |
| **Allowed lateness** | How long after initial emission are late events accepted? |
| **Output** | Emit provisional, final, upsert, or revision records? |
| **Too-late events** | Quarantine, store for batch recomputation, drop per contract, or emit exception report? |
| **Traceability** | Which window, version, watermark, and publish timestamp tag each result? |

**Boundary convention:** in the example, `[10:00, 10:05)` includes `10:00` and excludes `10:05`. Stating this prevents boundary double-counting across reports.

## 6. Java 17 Example: Checking Ordering in a Bounded Batch

The code below simulates a batch of inventory events received out of order. It uses **Java Collections and the Stream API** to group events by product, detect duplicate/conflicting sequences, sort by sequence, and verify no sequence numbers are missing. It then applies `SET`/`ADD` in exact order.

**Example contract:** the source guarantees sequences are **contiguous starting at 1 per product**, and the batch contains all records up to the final sequence considered. If a number is missing, the program throws rather than guessing. This is a teaching assumption, not a universal default for every source.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class OrderingAndFreshnessDemo {
    enum Operation { SET, ADD }

    record StockEvent(
        String eventId,
        String productId,
        long sequence,
        Instant eventTime,
        Instant receivedAt,
        Operation operation,
        int amount
    ) {}

    // Check logical event identity, ignoring redelivery timestamp.
    static boolean sameEvent(StockEvent a, StockEvent b) {
        return a.eventId().equals(b.eventId())
            && a.productId().equals(b.productId())
            && a.sequence() == b.sequence()
            && a.eventTime().equals(b.eventTime())
            && a.operation() == b.operation()
            && a.amount() == b.amount();
    }

    public static void main(String[] args) {
        Instant observedAt = Instant.parse("2026-11-01T10:00:10Z");

        // Input ordered by arrival order, not sequence order.
        List<StockEvent> input = List.of(
            new StockEvent("E-1", "PEN", 1,
                Instant.parse("2026-11-01T10:00:01Z"),
                Instant.parse("2026-11-01T10:00:02Z"), Operation.SET, 20),
            new StockEvent("E-3", "PEN", 3,
                Instant.parse("2026-11-01T10:00:03Z"),
                Instant.parse("2026-11-01T10:00:04Z"), Operation.ADD, 5),
            new StockEvent("E-4", "BOOK", 1,
                Instant.parse("2026-11-01T10:00:04Z"),
                Instant.parse("2026-11-01T10:00:05Z"), Operation.SET, 7),
            new StockEvent("E-2", "PEN", 2,
                Instant.parse("2026-11-01T10:00:02Z"),
                Instant.parse("2026-11-01T10:00:06Z"), Operation.ADD, -3),
            new StockEvent("E-2", "PEN", 2,
                Instant.parse("2026-11-01T10:00:02Z"),
                Instant.parse("2026-11-01T10:00:07Z"), Operation.ADD, -3)
        );

        Map<String, List<StockEvent>> byProduct = input.stream()
            .collect(Collectors.groupingBy(
                StockEvent::productId,
                TreeMap::new,
                Collectors.toList()
            ));

        int uniqueCount = 0;
        for (var entry : byProduct.entrySet()) {
            String productId = entry.getKey();
            NavigableMap<Long, StockEvent> ordered = new TreeMap<>();

            // Detect duplicate and conflicting records sharing the same sequence.
            for (StockEvent e : entry.getValue()) {
                if (e.sequence() < 1) {
                    throw new IllegalArgumentException("Invalid sequence");
                }
                StockEvent previous = ordered.putIfAbsent(e.sequence(), e);
                if (previous != null && !sameEvent(previous, e)) {
                    throw new IllegalStateException(
                        "Conflicting sequence: " + productId + "/" + e.sequence());
                }
            }

            // Apply in exact order; never silently skip missing sequences.
            long expectedSequence = 1;
            int stock = 0;
            Instant latestEventTime = Instant.MIN;
            for (StockEvent e : ordered.values()) {
                if (e.sequence() != expectedSequence) {
                    throw new IllegalStateException(
                        "Missing sequence " + productId + "/" + expectedSequence);
                }
                stock = e.operation() == Operation.SET
                    ? e.amount()
                    : Math.addExact(stock, e.amount());
                if (e.eventTime().isAfter(latestEventTime)) {
                    latestEventTime = e.eventTime();
                }
                expectedSequence++;
            }

            uniqueCount += ordered.size();
            long eventAgeSeconds =
                Duration.between(latestEventTime, observedAt).getSeconds();
            System.out.printf(Locale.ROOT,
                "%s stock=%d lastSeq=%d eventAge=%ds%n",
                productId, stock, expectedSequence - 1, eventAgeSeconds);
        }

        System.out.println("Duplicates: " + (input.size() - uniqueCount));
    }
}
~~~

Run (Java 17 or newer):

~~~bash
javac OrderingAndFreshnessDemo.java
java OrderingAndFreshnessDemo
~~~

Output for the illustrative dataset:

~~~text
BOOK stock=7 lastSeq=1 eventAge=6s
PEN stock=22 lastSeq=3 eventAge=7s
Duplicates: 1
~~~

### Explanation of Output and Limitations

- `groupingBy` collects events by `productId`; `TreeMap` maintains ascending sequence order. `BOOK` does not wait for `PEN`.
- `putIfAbsent` catches redeliveries. If the key/sequence matches with different content, the program **throws a conflict error** rather than picking arbitrarily.
- `expectedSequence` requires contiguous numbers starting from 1; if sequence 2 is missing, the batch fails. When resuming from historical checkpoints, the initial value must come from `lastAppliedSequence + 1`, not default to 1.
- `SET` and `ADD` do not commute; applying in exact sequence makes `PEN` equal **20 - 3 + 5 = 22**, independent of arrival order.
- `eventAge` is measured from an assumed `observedAt` to the **latest applied event time**. This is an **illustrative event-age metric**, insufficient on its own to conclude the pipeline is slow: a product with no activity can have a large `eventAge` even when the pipeline is completely caught up.

**Technical limitations:** The example assumes `eventId`, `productId`, `eventTime`, `receivedAt`, and `operation` are non-null; production code must validate nulls, future timestamps, business-invalid negative stock, sequence source consistency, and integer overflow. An in-memory `TreeMap` works only for a bounded batch and cannot replace streaming state management, checkpoints, buffer limits, or backpressure.

### 6.1. What Else Must Streaming Do?

In streaming, you cannot wait for the source to end and sort as above. Per-key logic can be sketched as:

~~~text
onEvent(e):
  state = loadState(e.productId)
  if e.sequence < state.nextExpected:
      verifyDuplicateOrConflict(e)
  else if e.sequence > state.nextExpected:
      bufferWithLimit(e)
      markIncomplete(e.productId)
  else:
      applyAtomically(e)
      state.nextExpected += 1
      while buffer contains state.nextExpected:
          applyAtomically(buffer.remove(state.nextExpected))
          state.nextExpected += 1
      publishStateWithLastAppliedSequence()

onGapTimeout(productId):
  markIncompleteAndAlert(productId)
  requestReplayOrReconciliation(productId)
~~~

This is **pseudocode** and does not yet show durable transactions. `applyAtomically` and publication must coordinate with checkpoints, state backends, and sinks so failure recovery neither double-applies nor overwrites newer versions with older ones. If a source permits **valid gaps** or guarantees only monotonic growth, adjust validation rules accordingly.

## 7. How Ordering and Freshness Impact Throughput, Latency, and Resources

In DATA_PROCESSING, a processing contract balances **correctness, latency, throughput, and resources**. Strict ordering rules carry real costs:

| Decision | Benefit | Cost or risk | How to verify |
| --- | --- | --- | --- |
| **Per-key ordering** | Correct per-entity state | Hot keys become bottlenecks | Monitor per-key load and latency |
| **Global ordering** | Single unified processing sequence | Reduces parallelism, increases synchronization | Measure throughput, p95, and contention |
| **Buffer many out-of-order events** | Higher chance of completing sequences | Consumes RAM/disk, increases wait time | Buffer size, gap age, OOM risk |
| **Wait longer for late events** | Higher event-time window completeness | Final results published later | Window completeness, publish lag |
| **Emit provisional results early** | Dashboard updates fast | Requires revisions; downstream must handle updates | Revision count, eventual correctness |
| **Increase workers / partitions** | Higher throughput for independent keys | Repartitioning, key skew, state migration | Per-key order, lag, recovery tests |
| **Retry on failure** | Higher completion reliability | Can cause duplicates or late arrivals | Idempotency, duplicate rate, sink version |

### Scenario 1: Prioritizing Strict State Correctness

For inventory `SET`/`ADD`, you cannot publish the “latest” state when sequence 3 arrives while sequence 2 is missing, unless the business defines **provisional outputs** and correction workflows. You may choose to display **stock confirmed through seq 1** with an `INCOMPLETE` flag rather than publishing an incorrect seq 3 value.

### Scenario 2: Prioritizing Early Dashboard Updates

An operational dashboard tracking events per minute may show **estimated/provisional** counts and update as late events arrive, if consumers accept that behavior. Closed-period accounting reports typically require formal adjustments or restatements rather than silently mutating old numbers.

### Scenario 3: Hot Keys Increasing Lag

If 80% of events belong to one `productId`, adding more workers helps little when every update for that key must apply sequentially. Measure per-key load, optimize operations, or revisit the data/state model rather than merely adding machines. Repartitioning must preserve the exact same business sequence.

## 8. Processing Contract Template for Design

A strong contract turns vague phrases like “in order” or “near real-time” into **testable** terms.

| Group | What to specify | Inventory stream example |
| --- | --- | --- |
| **Source & schema** | Producer, required fields, schema version | `eventId`, `productId`, `sequence`, `eventTime`, `operation`, `amount` |
| **Ordering rules** | Key, scope, sequence issuer, contiguity | Per-`productId`; contiguous sequence from checkpoint |
| **Duplicates** | Idempotency key and payload conflict handling | Same `productId+sequence` and payload: replay; different payload: conflict |
| **Out-of-order events** | Buffer duration, capacity limit, timeout behavior | Bounded buffer, mark `INCOMPLETE`, request replay |
| **Late data** | Event time, windows, watermarks, correction policy | UTC event time; late records recomputed per policy |
| **Publication semantics** | Which version sink writes, provisional vs. final | Output carries `lastAppliedSequence`; prevents older overwrites |
| **Freshness SLO** | Start/end markers, percentile, threshold, window | p95 ingest-to-publish ≤ 2s for complete sequences |
| **Exceptions & health** | How gaps, idleness, errors, retries are measured | `gapAge`, `sourceLag`, `retryCount`, `lastSuccessfulCommit` |
| **Recovery** | Checkpoints, replay, sink failure handling | Replay does not double-apply results |
| **Verification** | Test scenarios and invariants | Duplicates, reordered, gaps, conflicts, late, restarts |

Threshold numbers should reflect **business needs, source limits, and measured benchmarks**; a sample contract does not guarantee feasibility in every environment.

### Implementation Verification Checklist

1. **Out-of-order:** emit sequences 1, 3, 2; final state must match emitting 1, 2, 3.
2. **Replay:** resend same sequence/payload; state and aggregates reflect it exactly once.
3. **Conflict:** same key/sequence with different payload; pipeline does not silently pick one.
4. **Missing sequence:** emit 1, 3 without 2; state is marked incomplete with alert and bounded buffer.
5. **Multiple keys:** two keys run in parallel while each preserves its own order.
6. **Late data:** event at 10:04 arriving at 10:08 lands in the right window and follows update/final policy.
7. **Restart:** retrying after checkpoint/sink commit neither duplicates nor regresses versions.
8. **Freshness:** measure p50/p95/p99 across exact boundaries; distinguish idle sources from backlogs.
9. **High load:** track queue depth, gap age, consumer lag, RAM/state size, and throughput under sustained load.
10. **Reconciliation:** verify `received = unique valid + duplicates + errors` per non-overlapping scope and definition.

## 9. Common Misconceptions

| Statement | Accurate understanding |
| --- | --- |
| “Events with earlier timestamps must always process first.” | Depends on business rules; timestamps can collide, suffer clock skew, or reflect ingestion time. |
| “The source emits in order so the consumer always receives in order.” | Networks, retries, partitioning, multiple consumers, and reprocessing can alter observed order. |
| “Per-partition ordering gives the whole system global order.” | No cross-partition ordering can be inferred without extra coordination. |
| “Addition commutes so all ordering can be ignored.” | Duplicates, gaps, temporal joins, and intermediate state checks still affect results. |
| “Watermarks guarantee no older events will ever arrive.” | Watermarks track policy-based progress; extremely late events can still appear. |
| “No updates for 10 minutes means the pipeline is lagging.” | The source may be idle; use heartbeats or source high-water marks. |
| “Just increase buffer size to preserve exact order.” | Permanently lost records grow buffers endlessly; an expiration policy is mandatory. |
| “p95 under 2 seconds means every event finishes under 2 seconds.” | Up to 5% of observations can exceed the threshold; monitor tail latency and exceptions too. |
| “In-RAM deduplication makes restart retries safe.” | Recovery requires consistent state and sink commits or idempotent writes. |
| “Freshness is simply `now - max(eventTime)`.” | Must account for idle sources, clock skew, missing data, and lag behind source progress. |

## 10. Self-Check Exercises

### Questions

1. A source emits `SET(50)` at sequence 21 and `ADD(-5)` at sequence 22 for the same product, but `ADD` arrives first. What is the correct final state after both are processed, and why?
2. Order A's sequence 4 is waiting for sequence 3, while Order B just received sequence 8 cleanly. Should B be blocked waiting for A if the contract only mandates per-order ordering?
3. The pipeline published `lastAppliedSequence=10`, and the source reports `sourceLatestSequence=14`. What is the sequence lag? Can you deduce the exact number of queued records from this number alone?
4. An event occurs at 10:04 and arrives at 10:08; the report uses `[10:00, 10:05)` event-time windows. Which window does it belong to, and what policy must be clarified if the window was already published?
5. A dashboard has shown no new updates for 15 minutes. Which metrics help distinguish an idle source from a stalled pipeline?
6. Why might a contract demanding both zero skipped sequences ever and 1-second publication for every event regardless of source drops be infeasible?
7. If increasing parallelism raises throughput yet state is occasionally overwritten by stale versions, what must be fixed beyond measuring CPU and throughput?

### Suggested Answers

1. **45**: `SET(50)` must apply before `ADD(-5)` by sequence. Processing in arrival order could leave the final state erroneously at 50.
2. **No.** Different keys process independently unless the contract declares global dependencies.
3. **4 sequence steps**. Not necessarily equal to queued record count, since gaps, duplicates, or undelivered records may exist.
4. Belongs to **[10:00, 10:05)**. Clarify allowed lateness, revisions/upserts, cutoff time, and handling of excessively late events.
5. Check source heartbeats/activity, high-water mark or offsets, arrival/completion rates, queue/consumer lag, gap age, checkpoints, and last successful commit.
6. If a missing sequence never arrives, the pipeline lacks data to advance in order yet cannot meet deadlines for subsequent events; bounded wait/exception handling or source guarantees are needed.
7. Ensure consistent per-key processing, versioned outputs, and guards against stale overwrites; audit checkpoints, retries, partitioning, and idempotency rules.

## Key Takeaways

- **Ordering needs explicit scope and criteria:** per-key, per-partition, global, or dependency-based; event time does not automatically substitute for business sequences.
- **Out-of-order, duplicate, and missing events** require explicit policies; never silently skip gaps or pick arbitrarily among conflicts.
- **Freshness is a measurable contract:** state start/end markers, thresholds, percentiles, load conditions, source state, and exception reporting.
- **Watermarks/windows** govern event-time progress and windowing; **sequences/versions** typically govern ordered state updates. The two mechanisms solve different problems.
- **Freshness, correctness, latency, throughput, and resources are tightly coupled:** waiting for missing data protects correctness but increases lag; buffering/reprocessing consumes resources; parallelism must still respect per-key constraints.

In **DATA_PROCESSING**, before implementing **normalization, filtering, transformation, joining, grouping, and aggregation** pipelines with **Java Collections and the Stream API** or deploying **batch, streaming, or distributed processing**, clearly state **“In what order must data be right?”**, **“How fresh must results be?”**, and **“When both cannot hold simultaneously, how must the system report and handle it?”**.
