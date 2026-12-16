# Data Ownership and Using Immutable Objects in Dataflow

## 1. Why Is Data Ownership Part of the Contract?

In **Dataflow Programming**, tasks are represented by processing nodes and data moves along graph edges. A node may run only when its required inputs are ready; independent branches can run concurrently or across multiple workers. Consequently, the same input value is often delivered to multiple different nodes—for instance, an order event forwarded to pricing, inventory checking, and fraud detection.

If that data is a **mutable object** and branches share references to the same object, a mutation in one branch can silently affect other branches. The true dependency between nodes is then **no longer fully visible in the graph**: a hidden write into shared memory can determine the result of another node.

Therefore, a **data contract** must specify not only data types and field meanings, but also:

- **Who owns the data**: which component is responsible for creating, managing, and ending the data's lifecycle?
- **Who may read and who may mutate**: after emitting a value along an edge, may the emitter still modify it?
- **Is the data a snapshot**: does the receiver see the value at emission time, or might it observe subsequent edits?
- **How is it shared**: passing a reference, copying, transferring ownership, or serializing to another process?
- **Scope of validity**: how long does the value remain valid, and may it be retained after a callback ends?

An easily verifiable starting rule for asynchronous pipelines is: **every emitted message is treated as an immutable value; to change it, create a new message**. This rule improves graph readability, unit-testability of nodes, and safe concurrency. Nevertheless, stateful actors can still use internal mutable memory under controlled ownership.

> In this lesson, "ownership" refers to a **contract of responsibility and data access rights**. Java does not enforce a Rust-style ownership system: the Java examples use API design, immutable data, and access conventions to uphold that contract.

## 2. Problems That Arise When Two Branches Share a Mutable Object

Suppose an order-reading node emits the same `OrderMutable` reference to two branches. The pricing branch might normalize quantity; the inventory branch wants to check the original quantity.

```mermaid
flowchart LR
    source["Source: OrderMutable"] --> fan["Fan-out same reference"]
    fan --> price["Branch A: price & mutate quantity"]
    fan --> inventory["Branch B: check inventory"]
    price --> join["Join"]
    inventory --> join
    join --> output["Decision"]
```

If A and B run on different threads, B may read the data before, during, or after A mutates it. Execution scheduling becomes a **hidden dependency**, even though the diagram shows two independent branches.

Abbreviated Java example:

```java
final class MutableOrder {
    String id;
    int quantity;

    MutableOrder(String id, int quantity) {
        this.id = id;
        this.quantity = quantity;
    }
}

MutableOrder shared = new MutableOrder("O-1", 3);

// Two branches may run concurrently; this pattern is UNSAFE.
// Suppose branch A enforces a limit of 1 unit and mutates the payload in place.
CompletableFuture<Void> normalize = CompletableFuture.runAsync(() -> {
    shared.quantity = Math.min(shared.quantity, 1);
});
CompletableFuture<Boolean> checkStock =
        CompletableFuture.supplyAsync(() -> shared.quantity <= 2);
```

This sketch assumes supporting imports/context exist. The issue is that reading and writing `shared.quantity` are uncoordinated; this is a **data race**, producing unstable results. Even if synchronized with a lock to avoid a data race, the logic remains **coupled through shared state**: branch A's edit can cause branch B to operate on a version of the data different from the original intent.

If A changes quantity from 3 to 1 via a real normalization rule, B can reach a different decision depending on execution order. Common failures include:

1. **Race condition:** branches read/write the same state without coordination.
2. **Aliasing:** multiple variables point to one object; mutating through one changes what is observed through another.
3. **Temporal coupling:** results depend on when a branch reads the data.
4. **Non-repeatable retries:** reprocessing the same event after its payload was mutated yields a different result.
5. **Inconsistent snapshots:** a branch reads part of the data before an update and part after.

These risks occur even inside **a single JVM**, before distributed processing is even involved.

### Redesigning the Graph with Immutable Messages

```mermaid
flowchart LR
    source["Source: OrderSnapshot"] --> fan["Fan-out immutable value"]
    fan --> price["Branch A: PriceResult"]
    fan --> inventory["Branch B: StockResult"]
    price --> join["Join by orderId"]
    inventory --> join
    join --> output["New OrderDecision"]
```

Both branches read the same `OrderSnapshot` and produce **new output values**. Branch A does not mutate `OrderSnapshot` to communicate with B; the join step receives both results along explicit dependency edges.

## 3. Four Ways to Organize Ownership in a Pipeline

| Organization | Core contract | Suitable when | Risks to control |
| --- | --- | --- | --- |
| **Shared immutable value** | Branches may read the same value; no one may mutate it. | Fan-out, result caching, parallel computation. | Are nested fields truly immutable? |
| **Single mutable owner** | Only one actor/component may mutate state; external parties communicate via messages. | Counters, state tables, keyed processing. | Message routing, ordering, state lifecycle. |
| **Ownership transfer** | Sender stops reading/writing after handing data to receiver. | Large buffers, pipeline chunk passing aiming to reduce copies. | Java cannot stop the sender from accidentally retaining an alias. |
| **Copy at boundary** | Receiver gets an independent copy it may mutate privately. | Third-party components, mutable APIs, backward compatibility. | Shallow copy is insufficient; deep copy can cost CPU/memory. |

A single program can combine these patterns. For example, a source produces an **immutable snapshot**, multiple branches read it, a single actor owns per-`customerId` aggregation state, and a network encoder transfers a buffer with clear ownership to the transport layer.

What must be avoided is letting each component guess what "receiving a reference" means. A method accepting `List<Event>` does not tell the caller whether it will only read it, mutate it in place, retain the reference for later, or copy it before processing. The API contract must make one of these behaviors explicit.

## 4. Shallow Immutability, Deep Immutability, and Defending Against Aliases

### 4.1. `final` Does Not Make an Object Immutable

In Java, `final` prevents **reassigning a variable or reference field**, not mutating the contents of the referenced object.

```java
final List<String> events = new ArrayList<>();
events.add("order-created"); // Valid: the list is still mutable.
```

Similarly, `record` makes record fields `private final` and provides a concise data API; however, it **does not automatically provide deep immutability** for objects nested inside.

```java
record Batch(List<String> items) {}

List<String> original = new ArrayList<>(List.of("A"));
Batch batch = new Batch(original);
original.add("B");

System.out.println(batch.items()); // [A, B]: record still observes the change.
```

Here, the record's `items` reference field did not change, yet the list it points to was modified externally.

### 4.2. Defensive Copying on Ingress

With immutable `String` elements, `List.copyOf` creates a snapshot that cannot be modified through the list API:

```java
import java.util.List;
import java.util.Objects;

record ImmutableBatch(List<String> items) {
    ImmutableBatch {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
    }
}
```

`List.copyOf` returns an unmodifiable list, ensuring the list itself is insulated from structural changes to the input list. It **does not deep-copy elements**; if elements are mutable objects such as `byte[]` or `MutableEvent`, those elements can still be modified through aliases.

**Practical guidelines:**

- Prefer primitives or immutable types like `String`, `LocalDateTime` (when timezone semantics are fixed), and `BigDecimal`.
- For collections, snapshot with `List.copyOf`, `Set.copyOf`, or `Map.copyOf`; these are **shallow copies of elements/values**.
- For `byte[]` or other arrays, clone on **input** and when **returning outward** if callers must be prevented from mutating internal elements.
- Do not expose a `StringBuilder`, mutable `Date`, or mutable collection as part of a value object.
- For nested object trees, specify the level of **deep immutability** required by the contract; copy recursively or convert to immutable value objects when needed.

Example defending a byte array at both boundaries:

```java
final class BytePayload {
    private final byte[] bytes;

    BytePayload(byte[] input) {
        this.bytes = input.clone(); // Input snapshot.
    }

    byte[] bytes() {
        return bytes.clone(); // Do not expose internal array.
    }
}
```

In return, this copying costs memory and CPU proportional to array size. For large frames, consider ownership transfer or read-only buffers with explicit lifecycles rather than copying blindly.

### 4.3. Payload Immutability Differs from Whole-Pipeline Thread Safety

Immutable payloads eliminate **one class of bugs caused by branches mutating shared data**. They do not automatically make every component thread-safe. An actor can still hold a mutable `HashMap`, an unsynchronized cache, or a client that is unsafe under concurrent calls. Record ordering, transactions, retries, queues, and side effects still require dedicated design.

## 5. Data Contracts at Nodes and Edges

A contract for a fan-out edge should document at least:

| Attribute | Example agreement | Why needed? |
| --- | --- | --- |
| **Schema** | `OrderSnapshot {orderId, lines, currency}` | Both branches agree on structure. |
| **Validity** | Non-empty `orderId`, `quantity > 0` | Avoids processing invalid data states. |
| **Mutability** | Payload is a snapshot; all nested fields are immutable | Prevents alias mutation after fan-out. |
| **Ownership/lifetime** | Producer does not mutate/reclaim buffer while consumer reads | Prevents mid-flight data "expiration". |
| **Cardinality** | 1 input event yields 1 or 0 results depending on actor | Downstream knows wait/completion conditions. |
| **Ordering** | Preserve order by `orderId` or allow reordering | Affects correctness of stateful consumers. |
| **Error semantics** | Validation errors emit to error port; network errors fail stage | Avoids silent data drops. |
| **Versioning** | `schemaVersion=2`, compatibility rules | Allows updating actors independently. |

Continuous streams also require specifications for `eventTime`, allowed latency, **backpressure**, redelivery, and completion status. In particular, ownership contracts should be tested at every **boundary that can retain references**: async API calls, queues, multi-subscriber broadcasts, caches, or handoffs to external libraries.

## 6. Java 17 Example: Fan-Out/Fan-In with Immutable Values

Let us build part of a program matching this graph:

```mermaid
flowchart LR
    input["Immutable Order"] --> price["calculatePrice"]
    input --> stock["checkStock"]
    price --> combine["thenCombine"]
    stock --> combine
    combine --> result["Immutable OrderDecision"]
```

Requirements:

1. `Order` holds an immutable list of `LineItem`. After creating `Order`, mutating the caller's original list does not alter the processed data.
2. Pricing and stock-checking branches execute independently without mutating `Order` or shared variables.
3. The combine node runs only after both branches finish.
4. Each call creates its own stages; the result is a new value object.

Self-contained example, saveable as `ImmutableDataflowDemo.java` and compilable with **Java 17+**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ImmutableDataflowDemo {
    record LineItem(String sku, int quantity) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }
    }

    record Order(String orderId, List<LineItem> items) {
        Order {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(items, "items");
            if (orderId.isBlank() || items.isEmpty()) {
                throw new IllegalArgumentException("Invalid order");
            }
            // Each LineItem is also immutable, so this snapshot suffices
            // to prevent mutating the graph's payload via external aliases.
            items = List.copyOf(items);
        }
    }

    record PriceResult(String orderId, long subtotalCents) {}
    record StockResult(String orderId, boolean available) {}
    record OrderDecision(
            String orderId, long subtotalCents, boolean available) {}

    private static long unitPriceCents(String sku) {
        return switch (sku) {
            case "SKU-A" -> 400L;
            case "SKU-B" -> 250L;
            default -> throw new IllegalArgumentException("Unknown SKU: " + sku);
        };
    }

    // Pure calculation: reads Order, returns new result, does not mutate input.
    private static PriceResult calculatePrice(Order order) {
        long subtotal = 0;
        for (LineItem item : order.items()) {
            long line = Math.multiplyExact(
                    unitPriceCents(item.sku()), item.quantity());
            subtotal = Math.addExact(subtotal, line);
        }
        return new PriceResult(order.orderId(), subtotal);
    }

    private static StockResult checkStock(Order order) {
        // Simulated inventory: all known SKUs are in stock.
        boolean available = order.items().stream()
                .allMatch(item -> item.sku().equals("SKU-A")
                        || item.sku().equals("SKU-B"));
        return new StockResult(order.orderId(), available);
    }

    static CompletionStage<OrderDecision> decide(
            Order order, ExecutorService executor) {
        CompletableFuture<PriceResult> price =
                CompletableFuture.supplyAsync(
                        () -> calculatePrice(order), executor);
        CompletableFuture<StockResult> stock =
                CompletableFuture.supplyAsync(
                        () -> checkStock(order), executor);

        // Fan-in: emits result only after both price and stock complete.
        return price.thenCombine(stock, (p, s) -> {
            if (!p.orderId().equals(s.orderId())) {
                throw new IllegalStateException("Mismatched orderId");
            }
            return new OrderDecision(
                    p.orderId(), p.subtotalCents(), s.available());
        });
    }

    public static void main(String[] args) throws Exception {
        List<LineItem> original = new ArrayList<>();
        original.add(new LineItem("SKU-A", 2));
        original.add(new LineItem("SKU-B", 1));

        Order snapshot = new Order("O-100", original);
        original.clear(); // Does not affect snapshot.

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            OrderDecision decision = decide(snapshot, pool)
                    .toCompletableFuture()
                    .get(2, TimeUnit.SECONDS);
            System.out.println(decision);
            System.out.println("items=" + snapshot.items().size());
        } finally {
            pool.shutdown();
        }
    }
}
```

Expected output:

```text
OrderDecision[orderId=O-100, subtotalCents=1050, available=true]
items=2
```

Explanation: `SKU-A` has a unit price of 400 cents and quantity 2; `SKU-B` costs 250 cents and quantity 1, totaling `2 × 400 + 1 × 250 = 1050` cents. Even though `original.clear()` cleared the caller's list, `Order` still retains two `LineItem`s because the constructor created a snapshot.

**What is guaranteed in this example?** Both branches only read the same immutable graph input; they do not contend over writes to the payload. Results from `calculatePrice` and `checkStock` travel across explicit result edges, and `thenCombine` builds a new `OrderDecision`.

**What is not guaranteed?** `CompletableFuture` does not provide backpressure for an unbounded stream, manage transactions/distributed state, or guarantee cancellation of background tasks when a caller stops waiting. `get(timeout)` in `main` only bounds how long the caller waits; real I/O still requires dedicated timeouts, error handling, concurrency limits, and resource monitoring. Data immutability also does not replace event-ordering rules.

## 7. Payload Ownership in Reactive Streams

In **Reactive Streams**, a `Publisher` can emit many elements via `onNext`; a `Subscriber` requests more elements via `request(n)`. The number of in-flight elements permitted is regulated by **demand** and protocol rules. However, the protocol **does not guarantee payload contents are immutable**.

For example, suppose a publisher emits the same `MutableEvent` object to multiple subscribers:

```mermaid
flowchart LR
    src["Publisher"] -->|"onNext(event)"| left["Subscriber A"]
    src -->|"onNext(event)"| right["Subscriber B"]
    left -. "May mutate event?" .-> conflict["Conflict / unintended mutation"]
    right -. "Reads event" .-> conflict
```

If A mutates the payload before B reads it or retains a reference for asynchronous processing, we face the same aliasing risk as with `CompletableFuture`. Calling `request(1)` **does not mean** a subscriber has exclusive ownership of that message.

In Reactor/Rx pipelines or other Reactive Streams libraries, prefer transform patterns that produce new data:

```text
Publisher<RawEvent>
    -> map(raw -> new ValidatedEvent(...))
    -> flatMap(validated -> asyncEnrich(validated))
    -> fanOut(...) // branches receive immutable payloads
```

This is **flow-describing pseudocode**, not Java code using `Flow.Publisher` directly. Depending on the library, `map`, `flatMap`, `publish`, or `share` have different subscription, concurrency, replay, and buffering semantics; always read the contract of the operator in use.

### 7.1. Backpressure and Ownership Address Different Concerns

| Mechanism | Question addressed |
| --- | --- |
| **Backpressure / `request(n)`** | How many more elements can the receiver accept? |
| **Immutability** | After emission, can the element's value be altered through an alias? |
| **Ownership transfer** | Who may continue accessing or freeing the memory holding the element? |
| **Ordering** | In what order are elements processed per key? |
| **Retry/idempotency** | If an element is re-emitted, do side effects stay correct? |

A pipeline can respect backpressure yet still fail because of mutable payloads; conversely, it can use immutable payloads while queues still grow if the source outpaces processing capacity.

### 7.2. Do Not Retain References to Pooled/Reused Buffers

Some I/O layers, codecs, or networking libraries allocate a buffer from a **pool** and reuse it after the callback returns. If a consumer retains a reference to that buffer and processes it on another thread after it has been reclaimed/reused, the data may change or become invalid.

For such data types, follow the library's documentation: **copy before long retention**, or **retain/take ownership** and **release exactly once** when processing completes. Never apply retain/release rules arbitrarily to a buffer that lacks a matching ownership protocol.

## 8. When Is Mutation Needed? The Single-State-Owner Model

Copying on every calculation is not always efficient, especially for **per-device counters, time windows, or large aggregation tables**. One solution is to keep mutable state **inside an actor with clear ownership**, while payloads flowing between actors remain immutable values.

Example architecture:

```mermaid
flowchart LR
    ev["Immutable Measurement"] --> router["Partition by deviceId"]
    router --> p1["Worker 1: state for key group A"]
    router --> p2["Worker 2: state for key group B"]
    p1 --> s["Immutable MetricSnapshot"]
    p2 --> s
    s --> sink["Dashboard / Storage"]
```

Each worker can hold a mutable `Map<deviceId, RunningStat>` if **every update for a key is serialized on its exact owner**. For instance, in a per-device event stream, a common implementation routes the same `deviceId` to the same partition and updates state strictly within that partition's processing loop.

The following conditions must be specified explicitly:

1. **Key ownership:** which partition/worker owns a key at any given time?
2. **Ordering:** are events for the same key executed sequentially?
3. **Lifecycle:** when is state initialized, checkpointed, expired, and deleted?
4. **Migration:** when scaling workers or changing partitions, how is keyed state moved?
5. **Snapshot:** when emitting results, is a new value object copied so downstream never reads state currently being mutated?
6. **Recovery:** on retry or replay, could the same event be applied twice?

In Java, a **single-threaded actor per partition** pattern can reduce locking; however, if multiple tasks write concurrently to a partition's `HashMap` without synchronization, races still occur. "An actor owns its state" is **an implementation invariant that must actually be upheld**, not something guaranteed merely by naming a component an actor.

### State Snapshots and Side Effects Are Two Separate Contracts

Emitting an immutable `MetricSnapshot` gives downstream a stable value. It **does not** tell you whether writing that metric to a database succeeded, nor does it automatically deliver end-to-end exactly-once. Ensuring single business-level writes may require idempotency keys, transactions, and suitable checkpoint/sink coordination.

## 9. Copy Overhead, Zero-Copy, and Performance Optimization

Immutable designs can sometimes cause excessive copying. With an `8 MiB` data frame traversing 5 nodes, if each node copies the entire frame, total copied memory can reach roughly `5 × 8 = 40 MiB` per frame, not counting the original frame and object overhead. In high-rate streaming, this cost can be substantial.

Available techniques include:

| Technique | Purpose | Safety condition |
| --- | --- | --- |
| **Immutable value object** | Share read-only references across branches, avoiding copies. | Every shared field is contractually immutable. |
| **Copy-on-write** | Copy only when modification is needed. | Must control aliases and collection/library behavior. |
| **Ownership transfer** | Hand buffer to consumer without copying. | Producer stops reading/writing or freeing early. |
| **Read-only view** | Restrict writes through a wrapper interface. | No other alias may exist that mutates underlying memory. |
| **Buffer pool + retain/release** | Reuse memory regions and reduce GC pressure. | Strict adherence to lifecycle, reference counts, and sharing policy. |
| **Serialization at boundary** | Send data to another process/machine, producing a byte snapshot. | Schema/version and snapshot timing are controlled. |

**A read-only view is not equivalent to a deep immutable snapshot.** For instance, `Collections.unmodifiableList(source)` only blocks mutation through that view; if `source` remains mutable and another alias mutates it, changes appear through the view. With `ByteBuffer.asReadOnlyBuffer()`, the underlying data can still change via another buffer sharing the same memory region.

Optimization should be driven by measurements: throughput, p95/p99 latency, allocation rate, GC pauses, copy bandwidth, queue depth, and payload size. Choose an easily verifiable ownership strategy first, then optimize only the boundaries where copy overhead is genuinely significant.

## 10. Data Contracts When Streams Cross Distributed Boundaries

Between two processes, normal Java object references cannot be shared directly. The producer **serializes** data into bytes across the network/broker; the consumer **deserializes** them into its own objects or structures. Consequently, a consumer mutating its local object does not mutate objects in the producer's memory, yet that is **still not the entire ownership problem**.

You must still answer:

- **When is the snapshot taken?** If the producer mutates the payload while the serializer is reading it, the transmitted content can be inconsistent.
- **Who owns the message in the broker?** If a consumer receives a message without committing/acking yet, the data may be redelivered.
- **How does the schema evolve?** New fields, required fields, defaults, and enums may prevent older consumers from reading it.
- **Must sensitive data be protected?** Apply appropriate access controls and restrict fields crossing boundaries.
- **What are delivery ordering guarantees?** Ordering within a partition does not imply global system-wide ordering.
- **Who cleans up/traces?** Each message should carry an identifying key and necessary trace/correlation IDs.

Example message contract:

```json
{
  "schemaVersion": 2,
  "eventId": "evt-202",
  "orderId": "O-100",
  "eventType": "ORDER_VALIDATED",
  "eventTime": "2026-12-06T10:00:00Z",
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1}
  ]
}
```

`eventId` can serve as a deduplication key if the source contract guarantees stable identifiers; `orderId` correlates results belonging to the same order. Define message replay behavior, schema versioning, and timestamps in UTC or under a uniform timezone policy.

**Note:** the JSON here is a message snapshot and does not express in-memory ownership rules inside the producer. Ownership contracts must be enforced **before serialization**.

## 11. Testing Immutability and Ownership Boundaries

A component can be verified with the following scenarios:

1. **Mutation after construction:** caller builds a snapshot, then mutates the input list/array; downstream results must retain the original snapshot.
2. **Mutation through getter:** caller tries adding an element to a returned list; an immutable API must reject it or return an independent copy.
3. **Nested mutation:** the list is unmodifiable, yet a mutable element inside is mutated; tests should flag this as an alias violating the contract.
4. **Concurrent fan-out:** two branches running under different schedules produce deterministic results given identical inputs and dependencies.
5. **Invalid inputs:** null, missing fields, negative quantities, or incompatible schemas produce identifiable errors.
6. **Retry/replay:** re-running the same event does not carry over mutations from a prior attempt; test side-effect idempotency separately.
7. **Buffer lifecycle:** messages keeping references beyond callbacks hold valid access rights or private snapshots.
8. **Stateful actor:** verify the same key is never updated concurrently; emitted snapshots do not change as internal state advances.

You do not have to turn every problem into a deep copy. What matters is a **consistent contract and test suite**: receivers know what they are allowed to do with the data, and tools/runtimes enforce or detect contract violations.

### Strategy Selection Table by Data Kind

| Data / task kind | Ownership recommendation | Notes |
| --- | --- | --- |
| Small DTO read by multiple branches | Immutable; defensive copy on input if needed. | Prefer Java records whose elements are also immutable. |
| List of mutable objects from another library | Snapshot and convert elements into value objects. | `List.copyOf` on the list alone is usually not enough. |
| Large frame processed sequentially across stages | Ownership transfer or shared read-only memory with clear lifetime. | Do not reuse buffers before consumers finish. |
| Multiple branches reading a large frame | Shared read-only data + lifetime management. | Eliminate all aliases that can write to backing memory. |
| Per-key aggregator | Single owner of mutable state; emit immutable snapshots. | Ensure per-key serialization and checkpointing. |
| Sending across services | Serialize snapshot with schema/version. | Retries, acks, delivery guarantees, and idempotency are separate contracts. |
| Reactive Streams pipeline | Immutable payloads or explicit ownership transfer; demand per protocol. | Backpressure does not fix aliasing bugs. |

## 12. Practical Exercise: Protecting a Sensor Processing Pipeline

**Context:** a service reads data from temperature sensors. To reduce GC, the network layer allocates `byte[] buffer` arrays from a pool. After decoding, the system fans out data to (A) history persistence, (B) 1-minute averaging, and (C) alerting. Data may be replayed from the broker when a consumer fails.

**Requirements:**

1. Draw a graph with `Decode`, `Validate`, and fan-out to the three branches.
2. Identify who owns the pooled buffer and when it can be returned to the pool.
3. Design an immutable `TemperatureEvent` with `eventId`, `deviceId`, `eventTime`, and temperature value; state whether raw bytes must be retained.
4. Explain why `Flow.Subscription.request(1)` does not guarantee the `byte[]` array will not be mutated.
5. State which component should own the mutable state of the 1-minute window, and how to prevent two workers from updating the same `deviceId` out of order.
6. If the broker redelivers the same `eventId`, what must the persistence branch guarantee to avoid duplicate records?

**Reference Solution:**

```mermaid
flowchart TB
    raw["Network buffer (pool-owned)"] --> decode["Decode & validate"]
    decode --> immutable["Immutable TemperatureEvent"]
    immutable --> persist["Persist with idempotent key"]
    immutable --> aggregate["Aggregate state by deviceId"]
    immutable --> alert["Evaluate alert"]
    aggregate --> snapshot["Immutable WindowMetric"]
    persist --> ack["Delivery/ack policy"]
    snapshot --> downstream["Metrics sink"]
    alert --> alertSink["Alert sink"]
```

`Decode` should construct a value object holding the decoded values; if raw bytes are not needed downstream, the buffer can be released back to the pool per pool rules **once decoding finishes**. If downstream requires raw bytes, copy or transfer/retain the buffer until all consumers complete. `TemperatureEvent` contains only immutable types; the aggregate branch owns mutable state keyed by `deviceId` and emits new `WindowMetric` values per window. The history persistence branch uses `eventId` and idempotent write rules to handle redelivered messages; ack and retry policies must be designed alongside the actual broker and datastore.

One architectural self-check: **does every edge in the graph indicate who may mutate the payload?** If not, add a contract or redesign so data dependencies are never obscured by shared mutable state.

## 13. Key Takeaways

**Data ownership** defines who manages, may modify, and may retain a value and for how long. **Immutable objects** allow multiple dataflow branches to share reads without introducing dependencies through payload mutations. Java `record`s, collection snapshots, and defensive copies can implement that contract, provided you watch for **deep immutability**, nested objects, arrays, and pooled buffers.

Not all state has to be immutable: aggregating actors can own internal mutable state as long as **exclusive write ownership, per-key ordering, and output snapshots** are clear. When implementing with **CompletableFuture**, **Reactive Streams**, or distributed execution, ownership must be paired with other contracts such as backpressure, ordering, timeouts, idempotency, checkpoints, and resource management. A verifiable graph is one whose data edges fully describe how nodes exchange values, free of hidden external state mutations.
