# Input Ports, Output Ports, and Connection Contracts in Dataflow Graphs

In **dataflow programming**, a task is triggered when the data it needs becomes ready; dependencies are represented by edges in the graph. For two tasks to coordinate properly, simply drawing an arrow from task A to task B is not enough. We also need to know what data A emits, what data B accepts, when B can execute—once or many times—and what to do if data arrives too fast or fails. That is the role of **input ports**, **output ports**, and **connection contracts**.

This lesson belongs to the **Dataflow Graphs** chapter of the **DATAFLOW_PROGRAMMING** module. The concepts below apply to pipelines, stream combining, dependency-based scheduling, and distributed processing; they are also illustrated using `CompletableFuture` and Reactive Streams in Java. Different frameworks implement ports differently: a port may be an explicit object, a function parameter, a `Future`, or an event subscription point.

## 1. Reading a Graph Through Its Ports

Consider an order-processing pipeline:

```mermaid
flowchart LR
    S["Order Source"] -->|"raw: RawOrder"| V["Validate Order"]
    V -->|"order: Order"| P["Calculate Price"]
    V -->|"order: Order"| R["Assess Risk"]
    P -->|"total: Money"| J["Join Results"]
    R -->|"risk: RiskResult"| J
    J -->|"receipt: Receipt"| W["Save Result"]
```

In this graph:

- A **node** is a processing unit, such as `Calculate Price`. A node executes a transformation or task when its input conditions are met.
- An **input port** is the location where a node receives a specified type of data, such as `total: Money` on the `Join Results` node.
- An **output port** is the location where a node publishes data it has produced, such as `risk: RiskResult` on the `Assess Risk` node.
- An **edge/channel** connects an output port to an input port and transports a value, signal, or stream of values.
- A **token/event** is the data unit traveling through a channel. In a one-shot graph, an edge may carry a single result; in a streaming graph, the same edge may carry many events over time.

The structure can be described as `G = (V, E)`, where `V` is the set of nodes and `E` is the set of directed connections. When more precision is needed, each edge is a tuple `(source_node, output_port, target_node, input_port, contract)`.

**Key distinction:** an arrow only states where data can flow. It does not guarantee compatibility between both ends, specify how many input ports a node must wait on, or decide the transport mechanism. Those details must be defined in the contract.

### Ports need not be separate objects in source code

In a graph library, you might declare `input<Order>` and `output<Receipt>` directly. In functional programming, the input may be an `Order` parameter and the output a returned `Receipt`. With `CompletableFuture<Order>`, the future represents a result available in the future. With Reactive Streams, an output port may be represented by `Publisher<T>` and the receiving end by `Subscriber<T>`. The design meaning of a port is the same, while runtime capabilities differ.

## 2. What Should a Connection Contract Specify?

A useful contract typically has multiple layers. The field names below are **illustrative design conventions**, not a universal YAML specification across all dataflow engines.

| Contract Layer | Questions to Answer | Example |
| --- | --- | --- |
| Direction and identity | Which port emits, which port receives? | `Price.total → Join.total` |
| Type and structure | What type, unit, and schema does the value have? | `Money { amountInCents: long, currency: String }` |
| Cardinality and optionality | One value, many values, optional, or full set required? | `exactly-one`, `optional`, `stream` |
| Readiness condition | When does the node run, and how are multiple inputs joined? | Wait for both `total` and `risk` of the same order |
| Time and ordering | In what order and under what time semantics do values arrive? | Keyed by `orderId`, within a 30-second window |
| Capacity and flow control | If the receiver is slow, how does the sender behave? | Request item-by-item, buffer at most 256 records |
| Completion and failure | What do completion, timeout, cancellation, and retry mean? | `InvalidOrder` error; 5-second timeout |
| Operational ownership | Who owns the data, and can the task be retried safely? | Immutable data, DB write via idempotency key |

Not every small pipeline needs to write all eight layers into a configuration file. However, every ambiguity in that table becomes a source of bugs when load increases or execution becomes asynchronous.

### Example contract declaration

```yaml
# Design example (not mandatory framework syntax)
node: JoinOrderResult
inputs:
  total:
    type: MoneyV1
    cardinality: exactly-one
    required: true
    nullable: false
  risk:
    type: RiskResultV1
    cardinality: exactly-one
    required: true
    nullable: false
join:
  strategy: all-required
  correlationKey: orderId
  timeout: 5s
outputs:
  receipt:
    type: ReceiptV1
    cardinality: exactly-one
failure:
  onTimeout: fail-order
  onInvalidInput: reject
```

`correlationKey: orderId` is especially important when each port receives multiple orders concurrently. Taking **whichever result arrives first** from each branch can accidentally pair order A's price with order B's risk result.

## 3. Input Ports: What Data Is Enough to Run a Node?

A node can have multiple input ports, and each port may have different conditions.

| Input Port Kind | Meaning | Example |
| --- | --- | --- |
| Required, single | Needs exactly one valid value before computing | `order: Order` |
| Optional | May be absent; must have a default or missing-value branch | `coupon: Coupon?` |
| Multi-value / stream | May receive many messages over time | `sensorEvents: stream<SensorReading>` |
| Control port | Signal allowing execution or completion, not necessarily business data | `start`, `cancel`, `barrier` |

Some runtimes distinguish **data ports** from **control ports**; others use the same event mechanism for both. When designing, clarify whether a control signal must arrive before data.

Suppose `JoinOrderResult` requires two values: `total` and `risk`. Under an *all-required* contract, it runs only after both ports are ready for the **same** `orderId`:

```text
orderId = A42
  total(A42) -----------┐
                        ├──> Join(A42) ──> Receipt(A42)
  risk(A42) ------------┘

orderId = B51
  total(B51) -----------┐
  risk(B51) (not yet)   └──> Join(B51) is not triggered yet
```

If `risk(B51)` never arrives, the runtime needs a concrete policy: time out and fail, proceed with a default value, or wait indefinitely. Waiting indefinitely without observability accumulates hanging state.

### Common input-combining patterns

**`zip` / positional pairing:** waits for one new item from each stream and emits a pair. Used when items correspond positionally and cannot skew or drop. If two streams differ in length, completion conditions and leftover items must be defined.

**`combineLatest`:** once every stream has emitted at least one item, each update on any stream produces a result from the *latest* values. Useful for dashboards or current-state computations; different from pairing exact records by transaction key.

**`merge`:** forwards events from multiple sources into a single stream as they arrive. Does not automatically pair an event from branch A with an event from branch B.

**Keyed / time-windowed `join`:** matches records by `orderId`, `deviceId`, or another correlation key and defines how late events are handled. This is the typical choice for distributed streams.

**Barrier / `allOf`:** for one-shot tasks, waits for all dependent tasks to complete before running the next step.

These are **different firing rules**. Two systems with identical-looking arrows entering a node can still produce completely different outcomes under different rules.

## 4. Output Ports: What Is Emitted, to Whom, and How Often?

An output port is a promise about what a node produces. It should answer:

1. Does each node execution emit exactly one result, possibly zero results, or multiple results?
2. Does the node emit a complete value or a stream of events over time?
3. Can one result go to multiple consumers, and does each consumer receive a **logical copy**?
4. How does the node signal completion or failure?

### Fan-out: one output port, multiple consuming branches

```mermaid
flowchart LR
    V["Validate"] -->|"Order"| P["Price"]
    V -->|"Order"| R["Risk"]
    V -->|"Order"| A["Audit"]
```

A single `Order` result can trigger three branches concurrently. In a one-shot graph, we usually want all three branches to see **the same order contents**. If they share a reference to a *mutable* Java object and each branch mutates fields, the outcome depends on scheduling order. Common solutions are immutable data (`record`, immutable collections) or controlled copying.

For event streams, **broadcast/multicast** (each subscriber receives events per contract) and **load balancing** (each event goes to one worker in a pool) are two distinct behaviors. You cannot infer distribution semantics solely from seeing multiple outgoing arrows.

### Fan-in: multiple output ports converging

When `Price.total` and `Risk.result` enter `Join`, the contract must specify both **data compatibility** and **how to match the right objects**. In practice, fan-in is harder than fan-out because it requires managing pending state, timeouts, delays, duplicates, and arrival order.

## 5. Checking Whether a Connection Is Valid

Suppose an output port publishes `MoneyV1` and an input port requires `MoneyV1`. We still cannot conclude the connection is valid without checking the remaining constraints:

1. **Correct direction:** source output connects to target input; never connect input to input.
2. **Type and schema compatibility:** type names may match while units differ. Is `amount = 1200` 1,200 VND or 1,200 cents? Is `currency` required?
3. **Nulls and missing fields:** ports requiring non-null values must define policies for `null`, missing payload fields, or invalid values.
4. **Cardinality compatibility:** a one-shot result is not automatically equivalent to an unbounded stream; an adapter is needed when bridging `Future<T>` and `Publisher<T>`.
5. **Firing rules:** connecting one output to a node with two required inputs is not sufficient for the node to run.
6. **Delivery guarantees:** in distributed systems, specify message loss, duplicates, ordering, and recovery mechanisms.
7. **Capacity:** can the receiver keep up, or does the system have throttling/backpressure?

Example of an invalid connection and its fix:

```text
Price.out: Money { amountInCents: long, currency: "VND" }
            │
            └──X──> Report.in: long  (expects amount in VND)

Price.out ──> ConvertMoneyToVnd ──> Report.in
               (explicitly checks currency and converts units)
```

Do not silently cast types or rename fields just to pass validation. An **adapter** should be a node with its own contract, explicitly stating the conversion, error possibilities, and whether information is lost.

### Static checks vs. runtime checks

**Static checks** can detect reversed connections, generic type mismatches, missing required ports, unsupported cycles, or incompatible schemas at graph construction time.

**Runtime checks** remain necessary for data arriving from the network or users: payloads can miss fields, use unsupported versions, have mismatched IDs, exceed size limits, or violate business constraints. Static checks do not prove every runtime value is valid.

For versioned schemas, define a compatibility policy. Adding an optional field with a default is usually easier to handle than changing the unit of an existing field; breaking contract changes should use an adapter or a new version such as `MoneyV2`.

## 6. Two Port Execution Modes: Single Result vs. Event Stream

| Characteristic | One-shot Dataflow | Streaming Dataflow |
| --- | --- | --- |
| Data across a port | Usually a single value or completion outcome | 0, 1, or many events over time |
| Readiness | Future completes; all required dependencies are ready | Event arrives, key/window batch completes, or state changes |
| Completion | Future success/failure/cancel | Stream may complete or run continuously |
| Flow control | Concurrency limits, queues, executors | Demand, buffers, bounded queues, overflow policies |
| Illustrative Java tools | `CompletableFuture<T>` | `Flow.Publisher<T>`, `Flow.Subscriber<T>` |

In Java, `CompletableFuture<T>` supports multiple ways of wiring ports without manually implementing a `Port` class:

- `thenApply(f)`: transforms `T → R` once the result is available; used for simple transform nodes.
- `thenCompose(f)`: chains `T → CompletableFuture<R>` and flattens nested futures; used for subsequent asynchronous tasks.
- `thenCombine(other, f)`: combines two futures when **both** complete successfully; equivalent to a node with two required input ports.
- `allOf(...)`: barrier waiting for multiple futures to finish; returns `CompletableFuture<Void>`, so values must be read from each future individually.
- `exceptionally(...)`, `handle(...)`, `whenComplete(...)`: handle or observe failure outcomes. Their semantics differ: `whenComplete` only observes if the callback does not throw, whereas `exceptionally` can provide a fallback value.

### Java 17 Example: Ports and Fan-In with `CompletableFuture`

The program below processes an order; the `price` and `risk` branches depend on `validated` and can run in parallel. `receipt` is constructed only once both branches finish.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class OrderDataflow {
    record Order(String id, int quantity) {}
    record Receipt(long amountInCents, String risk) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            // Output port of the source: CompletableFuture<Order>
            CompletableFuture<Order> source = CompletableFuture.supplyAsync(
                () -> new Order("A42", 3), pool
            );

            // Input: Order; output: validated Order.
            CompletableFuture<Order> validated = source.thenApply(order -> {
                if (order.quantity() <= 0) {
                    throw new IllegalArgumentException("Invalid quantity");
                }
                return order;
            });

            // Fan-out into two independent branches.
            CompletableFuture<Long> price = validated.thenApplyAsync(
                order -> order.quantity() * 1_500L, pool
            );
            CompletableFuture<String> risk = validated.thenApplyAsync(
                order -> order.quantity() > 10 ? "REVIEW" : "OK", pool
            );

            // Fan-in: wait for both amount and risk before creating Receipt.
            CompletableFuture<Receipt> receipt =
                price.thenCombine(risk, Receipt::new);

            // Next asynchronous I/O node.
            CompletableFuture<String> stored = receipt.thenCompose(value ->
                CompletableFuture.supplyAsync(
                    () -> "Saved: " + value, pool
                )
            );

            System.out.println(stored.orTimeout(5, TimeUnit.SECONDS).join());
        } finally {
            pool.shutdown();
        }
    }
}
```

Sample output:

```text
Saved: Receipt[amountInCents=4500, risk=OK]
```

**Contract read from the code:** `source` and `validated` emit `Order`; `price` emits `Long` representing cents; `risk` emits `String`; `receipt` requires both `Long` and `String`. In production code, use dedicated `Money` and `RiskResult` types to avoid accidentally connecting two `String` or `Long` values with different meanings.

If order validation throws an exception, `validated` completes exceptionally and dependent branches do not succeed; the final result also fails. `orTimeout` limits wait time but **does not automatically cancel running I/O tasks**. For real I/O, design explicit deadlines, cancellation handling, and retry policies at the proper task boundaries.

Regarding execution, `thenApply` may run on the thread that completed the prior future, whereas `thenApplyAsync` with `pool` submits the task to the specified executor. The graph describes data dependencies; actual parallelism also depends on the executor, resources, and blocking I/O.

## 7. Streaming Ports and Backpressure in Reactive Streams

In a continuous pipeline, the sender may be faster than the receiver. If `producer` generates 120 events/second while `consumer` processes only 80 events/second, the backlog grows by roughly `(120 - 80) × 60 = 2,400` events after one minute (assuming steady rates and no drops). The connection needs a **backpressure** contract to prevent unbounded queue and memory growth.

Reactive Streams defines four familiar roles, standardized in Java under the `java.util.concurrent.Flow` namespace:

| Component | Responsibility in Contract |
| --- | --- |
| `Publisher<T>` | Publishes a stream of `T` items; emits according to subscriber demand |
| `Subscriber<T>` | Receives `onSubscribe`, `onNext`, `onError`, `onComplete` |
| `Subscription` | Allows subscriber to call `request(n)` or `cancel()` |
| `Processor<T, R>` | Both a subscriber of `T` and a publisher of `R`; suited for representing a stream transform node |

When a subscriber calls `request(n)`, it signals readiness to receive **at most `n` additional items** against current demand; a compliant publisher must not emit `onNext` beyond requested demand. Calling `request(1)` after processing each item illustrates receiver-driven pacing, though it is not optimal for every workload. `onError` and `onComplete` are terminal signals; after either signal, no further `onNext` calls are valid on that subscription.

### Java 17 Example: Subscriber Requesting One Item at a Time

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowPorts {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> source =
                 new SubmissionPublisher<>()) {
            source.subscribe(new Flow.Subscriber<Integer>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1); // Initially receive one item.
                }

                @Override
                public void onNext(Integer value) {
                    System.out.println("Processed " + value);
                    subscription.request(1); // Request next only after finishing.
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    finished.countDown();
                }
            });

            for (int number = 1; number <= 3; number++) {
                source.submit(number);
            }
        } // close() signals completion after submitted items.

        if (!finished.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Subscriber did not finish");
        }
    }
}
```

In this example, the output port has type `Publisher<Integer>`, the receiving port accepts `Integer`, and the one-by-one request pattern is part of the operational contract. `SubmissionPublisher` has a bounded buffer per subscriber; `submit` may block when the buffer is full. Thus, **demand does not mean the producer will never generate data that needs buffering**. For unbounded sources, explicitly specify capacity, full-buffer policies, and close/cancel lifecycles.

This example uses Java `Flow` to clarify the base API. Operators like `zip`, `combineLatest`, `window`, `retry`, or `flatMap` do not appear automatically just by using `Flow.Publisher`; libraries like Project Reactor, RxJava, or a stream processing engine provide them with their own semantics.

### Options when the receiver is slow

| Approach | Trade-off | When to consider |
| --- | --- | --- |
| Demand-driven throttling | Source may have to pause/wait | Source can control its emission rate |
| Bounded buffer | Adds latency and uses bounded memory | Short bursts with predictable peak load |
| Drop oldest/newest | Intentional data loss by explicit policy | Telemetry/dashboards tolerating sampled loss |
| Coalesce or keep latest | Loses intermediate states | UI state updates |
| Decouple via queue/broker | Adds operational components and durable state | Producer/consumer need independent scaling |

Never apply drop policies to financial transactions or order recording if the business contract requires complete processing. When distributed delivery guarantees are needed, explicitly define the guarantee level (`at-most-once`, `at-least-once`, or scoped exactly-once processing), acknowledgment rules, and safe replay behavior.

## 8. Contracts for Ordering, Time, and Feedback Loops

For one-shot data, you usually only need to know which dependencies finish before the next node runs. For streams, the questions are harder:

- Must events preserve ordering **within the same key** (`orderId`)?
- Which timestamp defines windows: **event time** in the record or **processing time** when the system receives it?
- When late events arrive, do we update previous results, ignore them, or emit a corrective result?
- When multiple branches join, how long is waiting state retained and how is it evicted?

For example, the price and risk assessment share an `orderId`, but the risk branch is delayed by 40 seconds. If the join uses a 30-second window, the system might reject it or route the record to a late-event stream. This is a consequence of the **time contract**, not just the schema.

### Graphs with cycles

```mermaid
flowchart LR
    E["Receive event"] --> U["Update state"]
    U --> O["Emit new state"]
    O -->|"feedback"| U
```

A feedback loop can be valid for stateful processing or iterative computation, but it must define **initial values or a delay** and stopping/continuation rules. If a node only runs when it receives data from its own output, with no initial token or other trigger, the entire loop can enter an infinite wait. Not all dataflow runtimes allow cycles; many accept only DAGs or require dedicated delay/feedback operators.

## 9. Errors and Cancellation Are Part of the Contract

Suppose `Price` succeeds while `Risk` fails calling an external service. What should `Join` do with the `total` value it already received?

**Fail-fast:** fail the join node, propagate the error downstream, and release waiting state. This is usually correct when an order cannot be issued without a risk decision.

**Fallback:** use a business-approved substitute value, such as `risk = REVIEW` to route to manual review. Fallbacks must appear explicitly in the contract, never silently treating an error as `OK`.

**Retry:** retry the failing step with backoff and attempt limits. For operations with side effects (database writes, payments), an **idempotency key** and duplicate-prevention mechanism are required.

**Cancel:** when a customer cancels an order, do not merely stop creating new outputs; also define how in-flight subscriptions, futures, and I/O tasks are released. Cancelling a future in Java does not always immediately stop underlying low-level work.

**Timeout:** define waiting deadlines for joins or I/O. Timeouts should produce observable errors carrying the correlation key (`orderId`) for tracing.

A contract that describes only data types while ignoring errors often works fine in demos, yet breaks in production under slow networks, dead workers, late events, or interrupted sources.

## 10. Designing a Verifiable Connection

When adding the edge `Price.total → Join.total`, follow this sequence:

1. **Identify business requirements:** which result must `Join` wait for, for which order, and for how long.
2. **Define meaningful types:** use `Money(amountInCents, currency)` instead of raw `long` if units could be confused; mark required fields.
3. **Declare cardinality:** one-shot, stream, optional, or a bounded result set.
4. **Choose connection semantics:** direct, broadcast, zip, merge, keyed join, or barrier.
5. **Choose overload behavior:** demand, bounded queue, concurrency limit, or overflow policy.
6. **Choose error/completion behavior:** timeout, error propagation, retry, fallback, cancellation, state cleanup.
7. **Verify with edge cases:** invalid schema, missing branch, duplicate keys, out-of-order arrivals, bursty arrivals, early producer termination.

A concise contract table for the order pipeline might look like:

| Connection | Type | Receiving / Firing Rule | On Error or Missing |
| --- | --- | --- | --- |
| `Source.raw → Validate.raw` | `RawOrderV1` | Each order is one event | Invalid records go to error channel |
| `Validate.order → Price.order` | `OrderV1` | One valid event per order | Validation failure skips pricing branch |
| `Validate.order → Risk.order` | `OrderV1` | Fan-out, immutable data | Timeout on risk service call |
| `Price.total → Join.total` | `MoneyV1` | Keyed join by `orderId` | Wait until deadline, then report error |
| `Risk.result → Join.risk` | `RiskResultV1` | Keyed join by `orderId` | Never default errors to `OK` |
| `Join.receipt → Store.receipt` | `ReceiptV1` | One result per order | Idempotent write keyed by `orderId` |

### Production observability tips

Track event counts entering/leaving each port, queue depth, pending join records, per-key wait times, timeouts, retries, and schema rejections. Propagate a correlation ID to trace an item's path across multiple branches. This is also how you pinpoint a slow port causing backpressure across the entire pipeline.

## 11. Common Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Assuming two `long` types share meaning | Mixing up VND, cents, milliseconds, or bytes | Dedicated value types and unit checks |
| Defaulting fan-in to pair adjacent arrivals | Mismatching orders when branches run at different speeds | Correlate join by key |
| Neglecting optional input ports | Node hangs forever or hits unexpected `null` | Define defaults or missing-input branches |
| Sharing mutable objects across fan-out | Race conditions and schedule-dependent results | Immutable data or controlled copies |
| Turning every error into a success value | Hiding business failures and corrupting data | Distinguish `success`, `failure`, `cancel`, `timeout` |
| Unbounded buffering when consumer is slow | Growing RAM usage, latency, process crashes | Bounded buffers and rate throttling |
| Using `thenApply` for a `CompletableFuture`-returning function | Nested futures, awkward dependency composition | Use `thenCompose` |
| Leaving feedback loops without initial data | Deadlock or no node ever fires | Seed/delay token and explicit stop condition |

## 12. Self-Practice

**Exercise 1 — Spot the missing contract.** A `Shipping` node has inputs `payment: Boolean` and `stock: Boolean`, with both branches returning asynchronously. Is there enough information to ship the order?

*Suggested answer:* No. Must ensure both results belong to the same `orderId`; clarify what `true/false` mean, wait timeout, what happens if one branch fails, and whether shipping can be retried. Use richer domain result types instead of bare `Boolean`.

**Exercise 2 — Choose the combining operator.** A monitoring screen must update its summary whenever either temperature or humidity changes, using the latest value of both. Should you choose `zip`, `merge`, or `combineLatest`?

*Suggested answer:* `combineLatest`, once at least one value has arrived from each stream. `zip` waits for consecutive pairs; `merge` only interleaves events without retaining the latest value of the other port.

**Exercise 3 — Assess overload.** A publisher emits 500 events/second; a consumer processes 350 events/second. If the system neither throttles nor drops items, how much does the backlog grow after 20 seconds?

*Suggested answer:* `(500 − 350) × 20 = 3,000` events, assuming steady rates. You must slow the source, scale consumption, or provide a bounded buffer with a defined full-buffer policy.

**Exercise 4 — Rewrite with `CompletableFuture`.** Given `CompletableFuture<User> user` and `CompletableFuture<Profile> fetchProfile(User user)`, declare a future of `Profile`.

```java
CompletableFuture<Profile> profile = user.thenCompose(this::fetchProfile);
```

`thenCompose` expresses connecting the `User` result to the next asynchronous task and flattening into a single `CompletableFuture<Profile>`.

## Key Takeaways

**Input ports define data acceptance conditions; output ports define published data; connection contracts define how two ports coordinate properly.** Data types are only part of the contract. For graphs with branching, multi-input joins, or continuous execution, you must clearly design firing rules, correlation keys, completion, error handling, ordering, and backpressure. Only when those conditions are explicit can a dataflow graph be tested, optimized, and operated reliably.
