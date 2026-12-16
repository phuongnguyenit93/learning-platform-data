# Stream Composition and Preserving Data Provenance

In **dataflow programming**, a pipeline often has multiple data sources feeding inputs into a single processing branch. For example, an e-commerce system receives order events from one service, payment events from a broker, and customer information from an API. To process them uniformly, we need to **compose/merge the streams**. When composing them, each element still needs to carry enough information to know where it came from, which partition it belongs to, when it was created, and which original record it can be traced back to.

That information is called **data provenance** or **lineage**. If you only combine the payload and discard metadata, the system can lose the ability to verify per-source ordering, detect duplicates, reconcile records, investigate failures, and explain aggregated results.

This lesson covers common ways to compose streams, the differences between merge/concat/zip/join, how to design provenance metadata, and how to preserve lineage across transformations. We also examine ordering, event time, backpressure, retries, and distributed execution, along with Java `Flow` examples on JDK 17+.

## 1. Why Do We Need to Compose Multiple Streams?

Suppose an order-processing system has three sources:

- **Orders:** orders created or updated.
- **Payments:** payment transactions that succeeded, failed, or were refunded.
- **Customers:** customer profile changes.

Each source has a different rate, schema, arrival time, and delivery mechanism. The pipeline needs to combine them to produce order state and reports:

```mermaid
flowchart LR
    O["Orders stream"] --> M["Merge / Compose"]
    P["Payments stream"] --> M
    C["Customer updates"] --> M
    M --> N["Normalize + Tag"]
    N --> R["Route by event type"]
    R --> A["Update order state"]
    A --> S["Dashboard / Sink"]
```

The graph above represents a **fan-in**: multiple input streams converge into one branch. After composition, the pipeline must distinguish the event type, emitting source, and identifier of each record. If metadata is dropped, a `PAYMENT_REFUNDED` event may no longer have the information needed to trace back to the original payment transaction.

Stream composition is not merely concatenating elements into a list. It must also specify:

1. By what rule are elements admitted into the shared branch?
2. Is per-source ordering or global ordering required?
3. Are duplicate records kept, dropped, or merged?
4. When one source completes or errors, how are the remaining sources handled?
5. What metadata must travel with the payload for traceability and recovery?

## 2. Stream Composition Operations Are Not Identical

Different APIs and frameworks may use slightly different operator names. Always read the contract for element count, ordering, errors, and completion rather than relying solely on the name.

| Composition operation | Meaning | Typical condition / result |
| --- | --- | --- |
| **Merge** | Combines elements from multiple sources into one stream | An element is emitted when the corresponding source has data; ordering across sources usually depends on arrival time |
| **Concat** | Joins sources sequentially | A subsequent source begins being consumed only after the previous source completes |
| **Zip** | Pairs elements by position | The 1st element of A is paired with the 1st element of B, the 2nd with the 2nd; usually stops when one source has no more pairs |
| **Join** | Pairs by key or correlation condition | Requires key rules, window/time, waiting state, and handling of unmatched elements |
| **Union** | Combines sets or streams according to API semantics | May keep duplicates or deduplicate; semantics must be explicitly defined |

### 2.1. Merge: Combining as Data Becomes Ready

Given two sources A and B:

```text
A: A1 ---- A2 -------- A3
B: ---- B1 ---- B2 -------- B3

Merge may produce:
   A1, B1, A2, B2, A3, B3
```

This is just one possible arrival order. If B is faster than A, B may emit multiple elements before A. **Merge does not automatically guarantee global ordering by timestamp or business order.** Some frameworks preserve ordering within each upstream, while interleaving across upstreams depends on execution scheduling and emission timing.

Merge fits when downstream can process each event independently or classify events via metadata. If an order must be paired with its corresponding payment, merging the two streams alone is not enough; a join step by `orderId` is required.

### 2.2. Concat: Sequential Joining

```text
Source A: A1 -- A2 -- A3 -- complete
Source B:                         B1 -- B2 -- complete

Concat:    A1 -- A2 -- A3 -- B1 -- B2 -- complete
```

Concat is useful when sources must be processed in priority order or multiple segments must be read sequentially. In return, B must wait for A to finish; if A is an unbounded source, B may **never be consumed**. Concat is unsuitable when both sources are expected to make progress together.

### 2.3. Zip: Pairing by Position

```text
A: A1 ----- A2 ----- A3
B: --- B1 ----- B2

Zip: (A1,B1) -- (A2,B2)
```

Zip is appropriate when two streams share the same logical cadence, such as pairing a sequence of values with a sequence of labels generated in exact positional correspondence. If one source is faster, the operator needs to buffer waiting elements; if one source finishes early, excess elements from the other source cannot form pairs. Zip **does not replace a keyed join**.

### 2.4. Join: Pairing by Key or Time

With orders and payments:

```text
Orders:   (O1, orderId=101), (O2, orderId=102)
Payments: (P2, orderId=102), (P1, orderId=101)

Join by orderId:
  (O1, P1), (O2, P2)
```

Two sources arriving out of order can still be paired correctly using a correlation key. However, streaming joins typically need to retain waiting state, timeouts/TTLs, or windows to avoid unbounded memory growth. For time-based joins, event time, watermarks, and late-event handling must be specified.

### 2.5. Union and Duplicate Records

In some APIs, `union` simply merges multiple sources while retaining duplicates. In set semantics, union may deduplicate by equality. Therefore, do not assume `union` is synonymous with `distinct`. If business logic requires deduplication, you must define the comparison key, state retention duration, and behavior when data is replayed.

## 3. What Is Data Provenance?

**Provenance** is metadata describing the origin, history, or creation relationships of a data element. A basic structure may include:

| Field | Example | Purpose |
| --- | --- | --- |
| `sourceId` | `orders-service` | Identifies the logical source |
| `partition` | `orders-03` | Identifies the emitting partition or shard |
| `offset` / `sequence` | `84512` | Locates the record within the source |
| `eventId` | `evt-7f2a` | Identifies the event for tracing or deduplication |
| `eventTime` | `2026-12-06T10:15:30Z` | When the event occurred according to the source |
| `ingestTime` | `2026-12-06T10:15:32Z` | When the system received the data |
| `schemaVersion` | `v3` | Identifies the payload structure |
| `traceId` | `trace-91ac` | Links to cross-service traces |

Not every pipeline needs all of these fields. Choose metadata based on traceability, auditing, replay, time processing, and operational requirements. For partitioned, offset-based sources, the tuple `(sourceId, partition, offset)` is often useful to pinpoint the read position; `eventId` can represent a more stable business identifier.

**Event ID and provenance are not the same.** An ID identifies an event; provenance describes where the event came from and/or which inputs produced it. Two events can have identical payload content but come from different sources or different offsets.

### 3.1. Wrapping the Payload in an Envelope

A common approach is placing business data inside an immutable **envelope**:

```text
Envelope<T> {
    provenance: {
        sourceId,
        partition,
        offset,
        eventId,
        eventTime,
        schemaVersion,
        traceId
    },
    payload: T
}
```

This keeps metadata out of the business schema. An `Order` still only describes the order; `Envelope<Order>` describes where that order came from and how it was observed.

Example:

```json
{
  "provenance": {
    "sourceId": "orders-service",
    "partition": "orders-03",
    "offset": 84512,
    "eventId": "evt-7f2a",
    "eventTime": "2026-12-06T10:15:30Z",
    "schemaVersion": "v3",
    "traceId": "trace-91ac"
  },
  "payload": {
    "orderId": "ORD-101",
    "customerId": "CUS-8",
    "amount": 250000
  }
}
```

The JSON above is an illustrative example. A production schema must specify timestamp formats, whether each field is required, and how to handle cases where metadata is unavailable from the source.

## 4. Preserving Provenance Across Transformations

A common mistake is reading an envelope, extracting only the payload for processing, and emitting a new payload while forgetting to reattach the metadata. Downstream then loses track of which source event produced the new record.

| Transformation | How to preserve lineage |
| --- | --- |
| `map` | Keep original provenance when only changing payload representation |
| `filter` | Retained elements keep their provenance; dropped elements may need metrics/auditing or a rejection reason |
| `flatMap` | Each child element retains a link to the parent element; `childIndex` or a derived ID can be added |
| `merge` | Each element keeps its own provenance from its emitting source |
| `join` | The result records provenance from **both sides** along with the join key |
| `aggregate` | Store summary lineage or a set of input references, without necessarily copying every metadata item into the payload |
| `window` | Record the window key, start/end times, and relevant watermark/trigger information |

### 4.1. Map and Filter

When only changing the amount representation:

```text
Envelope<OrderEvent>(provenance=P, payload=Order(amount=100))
    -- map -->
Envelope<OrderSummary>(provenance=P, payload=Summary(amount=100))
```

Provenance remains `P` because this is another representation of the same source event. If `filter` drops an element, it does not travel down the main branch; however, if auditing is required, a separate record such as `RejectedRecord(provenance=P, reason="BELOW_THRESHOLD")` can be emitted.

### 4.2. FlatMap

An order has multiple line items. `flatMap` turns one input envelope into multiple output envelopes. Child elements must preserve their relationship to the original event:

```text
parent eventId = evt-100
  -> child evt-100/line-0
  -> child evt-100/line-1
  -> child evt-100/line-2
```

Do not reuse the exact same `eventId` for all child elements if downstream uses the ID to deduplicate each output record. A deterministic derived ID from `parentEventId + childKey` can be used while also storing `parentEventId` for backward tracing.

### 4.3. Joining Two Streams

A joined result is produced from **two parent events**:

```text
Order envelope:   provenance = P_order
Payment envelope: provenance = P_payment

Joined envelope:
  lineage = [P_order, P_payment]
  payload = PaidOrder(order, payment)
```

If only the order-side provenance is kept, we lose the trail to the payment source that confirmed the transaction. For many-to-many joins, one result may depend on multiple events; lineage storage should support a set of references rather than limiting to a single source.

### 4.4. Aggregate

An aggregation can depend on millions of events. Attaching full detailed provenance to every result would blow up metadata size. Instead, you can store:

- Group key and window.
- Input element count.
- Min/max event time or source time range.
- Per-partition offset list/bitmap, or a reference to a lineage store.
- Checkpoint/commit ID used to identify finalized state.

The level of granularity must match traceability needs. Operational reports may only need the window and count; auditing systems may require tracing back to individual source events.

## 5. Defining an Envelope in Java

A simple model using Java records keeps metadata immutable and separated from the payload:

```java
import java.time.Instant;

record Provenance(
        String sourceId,
        String partition,
        long offset,
        String eventId,
        Instant eventTime,
        String schemaVersion,
        String traceId
) {}

record Envelope<T>(
        Provenance provenance,
        T payload
) {}

record OrderEvent(String orderId, String customerId, long amount) {}

record OrderSummary(String orderId, long amount, boolean highValue) {}
```

A map operation that preserves provenance:

```java
static Envelope<OrderSummary> summarize(Envelope<OrderEvent> input) {
    OrderEvent order = input.payload();
    OrderSummary summary = new OrderSummary(
            order.orderId(),
            order.amount(),
            order.amount() >= 100_000
    );
    return new Envelope<>(input.provenance(), summary);
}
```

A filter operation that inspects only the payload without losing the envelope:

```java
static boolean isHighValue(Envelope<OrderSummary> item) {
    return item.payload().highValue();
}

// Usage with Stream:
List<Envelope<OrderSummary>> highValue = items.stream()
        .filter(MyPipeline::isHighValue)
        .toList();
```

The snippets above are components that can be placed inside an application class; `items` is a previously constructed list of envelopes. The key point is filtering over the **envelope** rather than extracting the payload and losing where to reattach provenance.

## 6. Java Example: Two-Source Fan-In Preserving Provenance

The following example uses Java 17+ `SubmissionPublisher` and `Flow.Subscriber`. Two sources—orders and payments—both submit envelopes into a single output publisher. The subscriber receives the merged stream and prints `sourceId`, `partition`, `offset`, `eventId`, and the payload.

To make the demo output easy to read, the example submits one element from each source alternately on the calling thread. In a real application, the two producers may run concurrently; interleaving between sources will depend on emission timing and the scheduler.

```java
import java.time.Instant;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class StreamMergeProvenanceDemo {
    record Provenance(
            String sourceId,
            String partition,
            long offset,
            String eventId,
            Instant eventTime
    ) {}

    record Event(String key, String type, long amount) {}

    record Envelope<T>(Provenance provenance, T payload) {}

    static Envelope<Event> envelope(
            String source, String partition, long offset,
            String id, String time, Event event) {
        return new Envelope<>(
                new Provenance(source, partition, offset, id,
                        Instant.parse(time)),
                event);
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<Envelope<Event>> merged =
                     new SubmissionPublisher<>()) {
            merged.subscribe(new Flow.Subscriber<Envelope<Event>>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1);
                }

                @Override
                public void onNext(Envelope<Event> item) {
                    Provenance p = item.provenance();
                    System.out.printf(
                            "source=%s partition=%s offset=%d eventId=%s payload=%s%n",
                            p.sourceId(), p.partition(), p.offset(),
                            p.eventId(), item.payload());
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("merged stream completed");
                    completed.countDown();
                }
            });

            // Fan-in: two sources publish into a single output channel.
            merged.submit(envelope(
                    "orders", "orders-0", 10, "ord-10",
                    "2026-12-06T10:00:01Z",
                    new Event("ORD-10", "ORDER_CREATED", 250_000)));

            merged.submit(envelope(
                    "payments", "payments-1", 31, "pay-31",
                    "2026-12-06T10:00:02Z",
                    new Event("ORD-10", "PAYMENT_CONFIRMED", 250_000)));

            merged.submit(envelope(
                    "orders", "orders-0", 11, "ord-11",
                    "2026-12-06T10:00:03Z",
                    new Event("ORD-11", "ORDER_CREATED", 90_000)));

            merged.submit(envelope(
                    "payments", "payments-1", 32, "pay-32",
                    "2026-12-06T10:00:04Z",
                    new Event("ORD-11", "PAYMENT_FAILED", 90_000)));

            merged.close();
            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out");
            }
        }
    }
}
```

Save the code as `StreamMergeProvenanceDemo.java`, then run:

```text
javac StreamMergeProvenanceDemo.java
java StreamMergeProvenanceDemo
```

Sample output:

```text
source=orders partition=orders-0 offset=10 eventId=ord-10 payload=Event[key=ORD-10, type=ORDER_CREATED, amount=250000]
source=payments partition=payments-1 offset=31 eventId=pay-31 payload=Event[key=ORD-10, type=PAYMENT_CONFIRMED, amount=250000]
source=orders partition=orders-0 offset=11 eventId=ord-11 payload=Event[key=ORD-11, type=ORDER_CREATED, amount=90000]
source=payments partition=payments-1 offset=32 eventId=pay-32 payload=Event[key=ORD-11, type=PAYMENT_FAILED, amount=90000]
merged stream completed
```

### Example Analysis

- **Fan-in:** both event types enter the same publisher; the subscriber has a single receiving point.
- **Provenance:** every envelope carries `sourceId`, `partition`, `offset`, `eventId`, and `eventTime`, so downstream knows which source each event came from.
- **Demand:** the subscriber requests one element, processes it, and then requests one more element.
- **Completion:** `close()` signals normal completion after all submitted elements; `onComplete()` is used to conclude the demo.
- **Ordering:** the order shown above reflects the submission order in this demo program. If two producers run on different threads, do not infer global ordering from this example.

`SubmissionPublisher` is a buffered publisher with asynchronous execution, not a distributed broker. This example illustrates producer-side fan-in and metadata preservation; it does **not** yet perform keyed joins, deduplication, checkpointing, or exactly-once processing.

## 7. Joins and Multi-Source Lineage

After merging, a pipeline can route events by type and then join an order with its payment:

```mermaid
flowchart LR
    O["Order envelope"] --> M["Merge"]
    P["Payment envelope"] --> M
    M --> R["Route by type"]
    R --> J["Join by orderId"]
    J --> I["Invoice event"]
    I --> S["Invoice sink"]
```

A joined result must retain **both provenances**:

```text
JoinedEvent {
  lineage: [
    { sourceId: "orders",   partition: "orders-0",   offset: 10, eventId: "ord-10" },
    { sourceId: "payments", partition: "payments-1", offset: 31, eventId: "pay-31" }
  ],
  payload: { orderId: "ORD-10", paymentStatus: "CONFIRMED" }
}
```

This is a simplified example. If an order is updated multiple times or has multiple payment attempts, the join must clearly specify **which version** to pair with: the latest payment, the first successful payment, or all payments within a time range. Using `orderId` alone may not be sufficient.

### Unmatched Joins

In long-running streams, an order may arrive before its payment, or a payment may arrive while the order is lost or delayed. A join must specify:

- **Timeout/TTL:** how long at most should waiting records be retained?
- **Window:** within what time interval must two events fall to be paired?
- **Late event:** how are events handled if they arrive after state has expired?
- **Unmatched output:** route to a pending/dead-letter branch, drop, or emit a one-sided result?
- **State cleanup:** when is it safe to delete waiting data?

Without a TTL/window or termination condition, the waiting state table can grow without bound.

## 8. Time, Watermarks, and Cross-Source Ordering

When composing multiple streams, **emission time** does not necessarily equal **event occurrence time**. A payment with event time `10:00:02` may arrive at the runtime after an order with event time `10:00:05` due to network delay or retries.

| Time concept | Interpretation |
| --- | --- |
| Event time | Timestamp attached to the event where it occurred |
| Ingest time | Time when the system received the event |
| Processing time | Time when the operator actually processes the event |
| Watermark | Estimate of event-time progress per the source/runtime contract |

When merging multiple sources, the combined watermark typically must account for the **slowest active source** or have a dedicated policy for idle sources. Taking only the fast source's watermark can cause the pipeline to close windows before events from the slow source arrive. Waiting forever for an idle source can prevent windows from ever firing.

Streaming engines may use the minimum watermark across inputs, idle timeouts, or mechanisms to detect temporarily quiet sources. Exact details vary across frameworks. Regardless of the choice, late events must be explicitly defined: drop, update results, emit corrections, or route to a dedicated branch.

**Global ordering** also requires separate consideration. Monotonically increasing offsets in an orders partition only indicate ordering within that partition; they cannot be compared directly with offsets in a payments partition. If business logic requires a unified order, an ordering key or timestamp plus a tie-breaking rule must be defined.

## 9. Duplicates, Retries, and Identity Preservation

When a source or worker replays data, the same logical event may appear multiple times. We can distinguish:

- **Source-induced duplicates:** a producer resends the same event because it did not receive an ACK.
- **Processing-induced duplicates:** a task retries after performing a side effect but before saving a checkpoint.
- **Two distinct business events with identical payloads:** not necessarily duplicates.

Therefore, comparing full payloads for deduplication can mistakenly drop valid events. Use an event ID or identifier guaranteed stable by the source, while also specifying the **retention duration for deduplication state**.

| Case | Handling to consider |
| --- | --- |
| Same event ID and same content | Ignore or record as a replay |
| Same event ID but different payload | Raise a data-quality error or check versions |
| Different IDs but identical payload | May be two valid events; do not auto-deduplicate |
| Retry after sink timeout | Use an idempotency key or reconcile before writing again |

**Provenance assists deduplication but does not perform it automatically.** Offsets and event IDs help detect and locate records; the pipeline still needs an explicit state and action policy.

Do not claim **end-to-end exactly-once** merely because a broker has ACKs or an engine has checkpoints. You must evaluate consistency across source offsets, operator state, and sink transactions; if an external sink does not participate in transactions, idempotency or reconciliation mechanisms are usually required.

## 10. Backpressure When Merging Multiple Sources

Suppose the orders source emits 700 events/sec and payments emits 500 events/sec, while downstream can only process 900 events/sec. Total input rate is 1,200 events/sec, exceeding processing capacity by 300 events/sec. Without throttling, the queue grows by roughly 18,000 events in one minute.

Questions to answer:

1. How is downstream demand distributed across upstreams?
2. Can an overly fast source occupy the entire buffer?
3. Is there fairness so slower sources continue to be consumed?
4. If one source is backpressured, do the other sources continue?
5. When queues fill up, can sources pause, retry, or spill to a durable buffer?

### Common Strategies

| Strategy | Effect | Trade-off |
| --- | --- | --- |
| Separate bounded buffer per source | Prevents one source from exhausting all memory | Must choose capacity and full-buffer policy |
| Demand propagation | Downstream signals consumption capacity back upstream | Requires support across every layer or an adapter |
| Fair merge | Alternates or caps the number of elements taken per source | May be suboptimal when one source has little data |
| Rate limit | Caps the rate of each upstream | May increase latency or slow down sources |
| Durable queue | Stores traffic spikes for later processing | Costs storage, adds latency, and requires retention management |
| Scale out | Adds consumers/partitions when work is parallelizable | Does not solve hot keys or sequential bottlenecks |

Merge is not inherently fair. A continuously emitting source may starve another depending on implementation. If downstream must meet an SLA for payments, dedicated priority or quotas may be needed—while avoiding starvation of orders and customer updates.

## 11. Stream Composition in Distributed Systems

When upstreams reside across multiple machines, fan-in typically flows through a broker, partitioned log, or network exchange. Every envelope should retain enough metadata to identify source position and support replay:

```text
sourceId + partition + offset + eventId + eventTime
```

Design concerns to address:

- **Serialization/schema evolution:** envelopes and payloads must remain compatible across producer/consumer versions.
- **Partitioning:** choose keys so related events reach the same worker when joins or per-key ordering are needed.
- **Rebalancing:** when partitions move between workers, state and offsets must be transferred/restored consistently.
- **Network failures:** timeouts and retries can introduce duplicates; idempotency is required.
- **Ordering:** ordering within a single partition does not establish global ordering across partitions.
- **Observability:** trace IDs and lineage link logs, metrics, and spans across services.

### Correlation ID vs. Trace ID

`eventId` identifies a single event; `correlationId` groups events belonging to the same business workflow, such as all events for `orderId=ORD-10`; `traceId` links a single cross-service execution. The three IDs may be related, but they should not be used interchangeably.

For example, a single order may generate multiple traces: order creation, payment attempt, and refund. All share the same correlation ID, while each processing attempt may have its own trace ID. This metadata helps locate the corresponding **source event**, **business workflow**, and **technical execution**.

## 12. Testing Stream Composition and Provenance

Test not only payloads, but also metadata and time semantics:

| Test case | What to verify |
| --- | --- |
| Two sources emitting interleaved | Every element is received and preserves the correct `sourceId` |
| One source emitting faster | The other source is not starved beyond the contract |
| Increasing offsets per partition | No out-of-order delivery if the source guarantees FIFO |
| Payload through map/filter | Provenance is preserved for retained elements |
| FlatMap producing multiple elements | Each child element traces back to its parent |
| Two-source join | Result stores provenance from both sides |
| Late-arriving events | Windows/watermarks and late-event policy work as expected |
| Source replays an event ID | Deduplication/idempotency follows policy |
| One source errors or completes | Other sources and the overall pipeline follow defined behavior |
| Buffer full | Backpressure, pausing, or rejection behaves per contract |

Useful metrics:

- `input_rate{sourceId}`, `output_rate`, `merge_queue_depth{sourceId}`.
- `source_lag`, `event_time_lag`, `watermark_delay`.
- `duplicate_event_count`, `unmatched_join_count`, `late_event_count`.
- `backpressure_duration`, `retry_count`, `sink_commit_failure`.
- Lineage/state size, pending join record count, and state retention age.

Avoid attaching high-cardinality labels like `eventId`, `orderId`, or `traceId` to metrics if your metrics system is not designed for them. Use logs/traces or a lineage store to look up detailed identifiers; keep metric labels to bounded-value sets such as `sourceId`, `partitionGroup`, and `operator`.

## 13. Practice Exercises

### Exercise 1 — Choosing the Composition Operation

Two sources A and B both emit temperature measurements every second. Each pair `A[i]` and `B[i]` is recorded at the same measurement instant and their difference needs to be compared.

**Hint:** `zip` is appropriate only if both sources guarantee identical cadence, positional alignment, and a clear policy for missing elements. If timestamps or sample IDs exist, joining by key or timestamp is usually safer.

### Exercise 2 — Preserving Provenance After a Join

An order `ORD-10` from `orders-0/offset=10` is joined with a payment from `payments-1/offset=31`. What metadata must the result store?

**Hint:** Provenance from both the order and the payment, the join key `ORD-10`, the event time or window used for pairing, and a derived result ID if deduplication is needed.

### Exercise 3 — Distinguishing Merge and Concat

Source A is an unbounded event stream; source B is a configuration file that must be read after A. If `concat(A, B)` is used, will B ever be read?

**Hint:** No, if A never completes. Read the configuration first and then merge/compose it with the event stream, or use another suitable composition mechanism.

### Exercise 4 — Aggregate Lineage

A window contains 1 million events from 24 partitions. Should all 1 million provenance records be copied directly into the aggregated result?

**Hint:** Usually not. Store the window, count, time range, checkpoint, and per-partition references/offset ranges; retain detailed lineage only where auditing requirements demand it.

### Exercise 5 — Global Ordering

Orders partition 0 has offsets 10, 11; payments partition 1 has offsets 31, 32. Can offset 11 be compared with 31 to decide which event happened first?

**Hint:** No. An offset only has meaning within its own source/partition. Event time, a shared sequence, or another synchronization rule is needed if business logic requires global ordering.

## 14. Design Checklist

Before composing multiple sources into a pipeline, define:

1. **Choose the right operator:** merge, concat, zip, join, or union; what are the completion conditions of each source?
2. **Define ordering:** FIFO per source, per partition, per key, or by event time?
3. **Design the envelope:** source ID, partition, offset, event ID, event time, schema version, and required trace/correlation IDs.
4. **Preserve lineage:** map/filter/flatMap/join/aggregate must have rules to retain or derive metadata.
5. **Handle duplicates:** which identifier is used for deduplication, how long is state kept, and is the sink idempotent?
6. **Handle time:** how are windows, watermarks, and late events defined?
7. **Bound throughput:** what are the bounded queues, demand propagation, fairness, and full-buffer behavior?
8. **Recoverability:** how do offsets, state, checkpoints, retries, and sink commits coordinate?
9. **Traceability:** can you trace backward from results to parent events and emitting sources?
10. **Verification:** test data, metadata, ordering, duplicates, failures, and backpressure.

**Core takeaway:** stream composition lets multiple sources contribute data to a single processing graph; provenance preserves the evidence of origin and relationships behind every result. A pipeline is truly reliable only when it explicitly defines composition semantics, ordering, duplicate handling, state, and lineage metadata end-to-end from source to sink.
