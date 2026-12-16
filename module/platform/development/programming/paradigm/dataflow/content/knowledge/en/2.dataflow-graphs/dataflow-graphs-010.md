# Subgraphs, Reusable Components, and Program Boundaries

## 1. Why Split a Dataflow Graph into Multiple Parts?

A **Dataflow Programming** program expresses work as a **graph**: nodes are transformations or tasks; edges express whether a node receives data or must wait for another node's result. Each node executes when its required inputs are ready. For small programs, a handful of nodes and edges is easy to follow; however, a pipeline with dozens of stages, branches, and input streams quickly becomes hard to maintain.

A **subgraph** is a collection of nodes and edges inside a larger graph that can be named and wrapped by an interface. When designed as a **reusable component**, a subgraph accepts data through defined input ports, executes internal logic, and emits results through output ports. Conceptually, the entire subgraph can be viewed as **a composite node** in the parent graph.

For example, multiple pipelines need to read orders, validate format, and normalize product codes. We can package those three steps into a `NormalizeOrder` component and reuse it across both online processing and data replay flows.

```mermaid
flowchart TB
    live["Online order stream"] --> n1in
    replay["Replay order stream"] --> n2in
    subgraph one["NormalizeOrder — instance in online flow"]
        direction LR
        n1in["RawOrder"] --> p1["Parse"] --> v1["Validate"] --> m1["Normalize"] --> n1out["NormalizedOrder"]
    end
    subgraph two["NormalizeOrder — same definition reused"]
        direction LR
        n2in["RawOrder"] --> p2["Parse"] --> v2["Validate"] --> m2["Normalize"] --> n2out["NormalizedOrder"]
    end
    n1out --> fulfill["Process online order"]
    n2out --> warehouse["Load into warehouse"]
```

Both boxes share the **same logical definition**, yet are **two usages** of the component with potentially distinct inputs, contexts, and runtime state. Never automatically assume they share the same queue, processor instance, memory, or internal state.

The goal of graph decomposition is to clarify:

1. **Responsibility:** which part ingests, validates, enriches, joins, or aggregates data.
2. **Dependencies:** which data must be ready before a part can produce results.
3. **Interface:** what a component accepts, emits, and how errors are surfaced.
4. **Reusability:** the same transformation can be plugged into multiple pipelines without duplicating logic.
5. **Operability:** configuring, measuring, and rate-controlling execution at sensible boundaries.

Crucially: **drawing a box around nodes does not automatically create a module with a clear contract**. Reusability comes from explicitly defining ports, data types, errors, state, and dependencies.

## 2. Three Concepts Often Confused

| Concept | Meaning | Example |
| --- | --- | --- |
| **Subgraph** | A portion of a graph consisting of nodes and edges, possibly containing multiple branches or join nodes. | `Parse → Validate → Normalize`. |
| **Reusable component** | A subgraph or transformation encapsulated behind a stable interface for use in multiple places. | `normalizeOrder(RawOrder) → NormalizedOrder`. |
| **Program boundary** | A point where data, ownership, errors, or control pass from one component/runtime to another. | A component's input port, a queue between two processes, or an API between two services. |

**A logical boundary is not necessarily a process boundary.** Two subgraphs may live inside the same JVM and be scheduled by the runtime on the same executor. Conversely, a single subgraph may span multiple machines. Likewise, a node appearing as a single transformation may be realized by an engine as many tasks or partitions.

Separate three layers when designing:

- **Logical graph:** which data and dependencies produce the result.
- **Execution graph:** which tasks run on which threads, executors, workers, or machines; how they are partitioned and scheduled.
- **Deployment boundary:** where APIs, queues, networks, transactions, security zones, and deployment ownership sit.

Changing deployment or execution placement can preserve the logical graph, but only if data contracts and processing semantics are preserved.

## 3. Designing a Subgraph's Contract

Suppose we want to build an `EnrichOrder` component taking a stream of validated orders as input and outputting orders enriched with pricing and stock availability.

```mermaid
flowchart LR
    source["ValidatedOrder"] --> portIn(("input"))
    subgraph enrich["EnrichOrder"]
        direction LR
        portIn --> split["Fork"]
        split --> price["Fetch price"]
        split --> stock["Fetch stock"]
        price --> join["Join"]
        stock --> join
        join --> portOut(("output"))
    end
    portOut --> sink["EnrichedOrder"]
```

To reuse this component safely, a minimal contract must clarify the following aspects.

### 3.1. Input and output ports

The **input port** describes acceptance conditions: data type, identifier keys, required fields, missing-value handling, and data ownership. The **output port** describes result type, guaranteed fields, and when the result is considered complete.

Example contract:

```text
EnrichOrder
  input : ValidatedOrder { orderId, sku, quantity }
  output: EnrichedOrder  { orderId, sku, quantity, unitPrice, available }

  precondition: quantity > 0, orderId != null, sku != null
  behavior: emit output only once both unitPrice and available are present
  error: emit failure if required lookup data cannot be retrieved
```

Simply having the name `EnrichOrder` or a connecting arrow **is not enough** to guarantee schema compatibility. Specify type representations, units of measure, schema versions, and compatibility policies for structural changes.

### 3.2. Output cardinality per input

In streaming data models, a component may behave as:

| Transformation | Outputs per Input | Example |
| --- | --- | --- |
| **Map** | Usually 1 → 1 | Convert unit price from cents to major units. |
| **Filter** | 1 → 0 or 1 | Keep only valid events. |
| **Flat-map** | 1 → 0..N | Split an order into multiple line items. |
| **Aggregate/window** | N → 1 or N → windowed results | Aggregate visits per minute. |
| **Join** | Depends on two or more sources | Pair orders with payment transactions. |

Output cardinality and ordering strongly affect downstream logic: if a component silently changes from `map` to `filter`, a parent graph expecting exactly one output can hang or require separate completion handling.

### 3.3. Waiting, joining, and error semantics

**There are multiple ways to combine streams**, even when diagrams look identical with two arrows entering one node:

- **Zip:** pairs items one-to-one by emission order across two sources; usually waits on both sides.
- **Merge:** interleaves items arriving from multiple sources; does not pair items belonging to the same entity.
- **Keyed join:** pairs by a key like `orderId`, often needing state, time windows, or policies when one side arrives late.
- **Barrier/all-of:** waits for a finite set of results to complete before continuing.

Similarly, behavior when **one branch fails** must be designed: fail the whole component, drop the item, return a partial result, emit to an **error port**, or route to a **dead-letter queue**? The component should specify **the impact on sibling running branches**, timeouts, and retries—never simply write "handles errors" vaguely.

### 3.4. Ordering, time, and state

For continuous streams, add constraints such as:

- **Ordering:** preserve global order, per-partition/key order, or allow out-of-order results?
- **Time semantics:** window by *event time* or *processing time*; late-event handling, watermarks, state retention?
- **State ownership:** is state per invocation, per partition, or shared? When is state initialized and evicted?
- **Delivery semantics:** can items be redelivered; does the sink tolerate duplicates?
- **Rate/demand:** does the sender respect backpressure signals and buffer limits?

With `CompletableFuture<T>`, there is normally **one result or one error** when the future finishes. With `Flow.Publisher<T>` or Reactive Streams, there can be **many items over time** with `request(n)` demand signals, completion, or error. Hence, these two interface styles are not directly interchangeable.

## 4. What Must Be Controlled at Graph Boundaries?

### 4.1. Data types and validity

Validate inputs as they enter the component, convert them to a uniform internal representation, and clarify **who is responsible** for invalid data. If a component relies on global variables or secretly reads external configuration, the visible dependency graph misses a hidden edge.

### 4.2. Side effects and consistency

A pure transformation like `normalize(sku)` is usually safe to re-run. A node debiting money or writing to a database has **side effects**: retrying after a timeout may duplicate a transaction even though the previous write succeeded. When a component has side effects, its contract must specify **idempotency**, retry limits, and what is persisted before/after emitting output.

**Never implicitly assume completing a subgraph is an atomic transaction.** Atomicity, isolation, or end-to-end exactly-once requires support from datastores, the engine, and the design of each involved step.

### 4.3. Backpressure and buffer capacity

A subgraph might parse very quickly yet be slow in its persistence branch; if it accepts unbounded incoming data, queues ahead of the slow branch can still grow out of control.

For a steady stream, suppose arrival rate is `λ = 1,000` items/second and the component's sustained processing capacity is `μ = 700` items/second. Without bounds or throttling, after 10 seconds the backlog grows by roughly:

```text
backlog growth ≈ (λ − μ) × t = (1,000 − 700) × 10 = 3,000 items
```

When composing components, specify **what happens when output is slower than input**: pause the source, demand-based backpressure, bounded queues, durable broker buffering, intentional sampling/dropping, or scaling partitions. Using Reactive Streams inside a subgraph does not automatically mean queues at every system boundary are bounded.

### 4.4. Fault isolation and resource scope

A component may need its own executor, connection pool, quota, or concurrency cap to avoid starving sibling branches. On the graph, express this boundary via configuration or documentation; a composite node **does not isolate threads, memory, or faults** by default.

In distributed graphs, a physical boundary can add serialization/deserialization, network calls, shuffles, checkpoints, and state distribution. Evaluate costs before splitting a small subgraph into a separate network service.

### 4.5. Observability and tracing

Every important subgraph should have a stable name and metrics for processing time, throughput, queue depth, error rate, and retries. Traces should carry a correlation ID from input across internal branches to output. Measuring only at the "parent graph" level can hide a slow branch and obscure the **critical path**.

## 5. Three Common Subgraph Composition Patterns

### 5.1. Sequential composition

```text
RawEvent -> [ParseAndValidate] -> ValidatedEvent
                                  |
                                  v
                            [EnrichEvent] -> EnrichedEvent
```

The output of the first subgraph becomes the input of the second. Composition is valid only when data types and output semantics satisfy the downstream preconditions. A streaming pipeline can process **multiple events** concurrently across stages in pipelined fashion, even though each individual event still follows its dependency chain.

### 5.2. Parallel composition and joining (fan-out/fan-in)

```mermaid
flowchart LR
    input["Order"] --> split["Fan-out"]
    split --> P["Subgraph: Pricing"]
    split --> I["Subgraph: Inventory"]
    P --> J["Join results by orderId"]
    I --> J
    J --> out["OrderDecision"]
```

Appropriate when two branches execute independently. Joining conditions must be explicit: which `orderId` the two results belong to, how long to wait at most, and what to do if one result is missing. For finite tasks, `CompletableFuture.thenCombine` works well; for multi-item streams, keyed/windowed joins and state management are a separate problem.

### 5.3. Conditional routing or multi-stream branching (route/branch)

```text
ValidatedEvent
    |
    v
  [Router] -- type=payment --> [PaymentGraph]
    |
    +------ type=shipment --> [ShipmentGraph]
    |
    +------ unknown ------> [DeadLetterGraph]
```

Unlike fan-out, a router can choose **one branch** or multiple branches by condition. Precisely define condition coverage, unmatched cases, and whether one branch failing affects others.

## 6. Java Example: Turning Dependencies into a Reusable Subgraph

Suppose a system needs to **compute a quote** for an order. The subgraph accepts an `Order`, looks up price and shipping fee independently, computes a discount once subtotal is known, and returns a `Quote`. External code can use this subgraph directly for display or as input to another workflow.

Dependency graph:

```mermaid
flowchart LR
    input["Order"] --> subtotal["Look up price → Subtotal"]
    input --> shipping["Look up shipping fee"]
    subtotal --> discount["Calculate discount"]
    subtotal --> join["Create Quote"]
    shipping --> join
    discount --> join
    join --> output["Quote"]
```

This is a **Java 17+** example runnable via `QuoteSubgraphDemo.java`. Lookups are simulated; in real systems they would be API/database clients with timeouts, connection pools, and dedicated error rules.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class QuoteSubgraphDemo {
    record Order(String orderId, String sku, int quantity) {}
    record Parts(int subtotal, int shipping) {}
    record Quote(
            String orderId,
            int subtotal,
            int shipping,
            int discount,
            int total) {}

    // Price lookup node; runs on an externally supplied executor.
    static CompletableFuture<Integer> lookupPrice(String sku, Executor executor) {
        return CompletableFuture.supplyAsync(() -> switch (sku) {
            case "SKU-A" -> 120;
            case "SKU-B" -> 80;
            default -> throw new IllegalArgumentException("Unknown SKU: " + sku);
        }, executor);
    }

    static CompletableFuture<Integer> lookupShipping(Executor executor) {
        return CompletableFuture.supplyAsync(() -> 15, executor);
    }

    static CompletableFuture<Integer> calculateDiscount(
            int subtotal, Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> subtotal >= 200 ? 20 : 0, executor);
    }

    // Subgraph with a clear interface: Order -> CompletionStage<Quote>.
    // Invoked whenever an independent execution instance is needed.
    static CompletionStage<Quote> quoteSubgraph(Order order, Executor executor) {
        if (order == null || order.orderId() == null
                || order.sku() == null || order.quantity() <= 0) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Invalid order"));
        }

        CompletionStage<Integer> subtotal =
                lookupPrice(order.sku(), executor)
                        .thenApply(price -> price * order.quantity());

        // Independent of subtotal; can run concurrently.
        CompletionStage<Integer> shipping = lookupShipping(executor);

        // Depends on subtotal; thenCompose chains the async stage.
        CompletionStage<Integer> discount = subtotal.thenCompose(
                amount -> calculateDiscount(amount, executor));

        CompletionStage<Parts> parts = subtotal.thenCombine(
                shipping, Parts::new);

        // Fan-in: completes only after both parts and discount finish.
        return parts.thenCombine(discount, (p, d) ->
                new Quote(
                        order.orderId(),
                        p.subtotal(),
                        p.shipping(),
                        d,
                        p.subtotal() + p.shipping() - d));
    }

    // Parent graph composes a presentation step, reusing quoteSubgraph.
    static CompletionStage<String> displayGraph(
            Order order, Executor executor) {
        return quoteSubgraph(order, executor).thenApply(
                quote -> quote.orderId() + ": total=" + quote.total());
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            CompletionStage<Quote> first =
                    quoteSubgraph(new Order("O-1", "SKU-A", 2), pool);
            CompletionStage<String> second =
                    displayGraph(new Order("O-2", "SKU-B", 1), pool);

            // Wait only at the console program boundary; never block inside the graph.
            System.out.println(first.toCompletableFuture()
                    .get(2, TimeUnit.SECONDS));
            System.out.println(second.toCompletableFuture()
                    .get(2, TimeUnit.SECONDS));
        } finally {
            pool.shutdown();
        }
    }
}
```

Expected output (record field order as declared):

```text
Quote[orderId=O-1, subtotal=240, shipping=15, discount=20, total=235]
O-2: total=95
```

**Why is this a reusable subgraph?**

- `quoteSubgraph(Order, Executor)` has an **explicit input/output interface**; internal branching logic is hidden from callers.
- `displayGraph` depends only on the `Quote` result, without knowing how prices are looked up, discounts computed, or parts joined.
- The same function can be invoked repeatedly for different orders. Each call builds **its own stages**; passing the executor lets callers manage execution resources.
- `thenCompose` expresses a sequential asynchronous task, while `thenCombine` expresses a join point. There is no `join()` between steps, avoiding blocking threads mid-graph.

**Limitations of this example:** `CompletionStage` does not natively provide multi-item stream backpressure, distributed transactions, checkpoints, or cascading cancellation across all subtasks. `get(timeout)` at the boundary only bounds how long the caller waits; background tasks may continue running after timeout. For real I/O, add client timeouts, quota protection, and exception handling; for side effects, add idempotency strategies. This example illustrates graph organization only, not a complete production system.

## 7. Subgraphs in Reactive Streams and Distributed Pipelines

For continuous event streams, a component interface often takes an abstract form:

```text
normalize : Publisher<RawEvent> -> Publisher<NormalizedEvent>
enrich    : Publisher<NormalizedEvent> -> Publisher<EnrichedEvent>
aggregate : Publisher<EnrichedEvent> -> Publisher<Metric>
```

This is **logical contract notation**, not directly valid Java declarations. In Java, real Reactive Streams chains typically use library `Processor`s/operators to manage subscriptions, cancellation, and demand propagation. Never assume any arbitrary function taking/returning a `Publisher` automatically wires `request(n)` properly.

When composing two components `A -> B`, verify the demand propagation path:

```mermaid
flowchart LR
    src["Source Publisher"] -->|"onNext"| A["Subgraph A"]
    A -->|"onNext"| B["Subgraph B"]
    B -->|"onNext"| sink["Target Subscriber"]
    sink -. "request(n)" .-> B
    B -. "appropriate demand" .-> A
    A -. "appropriate demand" .-> src
```

If B is slow, A must **respect demand**, buffer with bounds, or offload to durable persistence depending on design. With multiple branches (`broadcast`), one slow subscriber can affect the entire fan-out if all branches must acknowledge together; libraries offer multiple strategies, so select one explicitly instead of assuming identical default behavior.

At distributed scale, deployment might look like:

```text
[Ingest & Validate] -- partition by deviceId --> [Window Aggregate]
                                                  |
                                                  v
                                            [Store Metrics]
```

Boundaries between subgraphs may require **keyed shuffle**, serialization, state persistence, checkpoints, and recovery. If `Window Aggregate` keeps per-device state, changing partition counts requires migrating state accordingly. That is why **reusing a subgraph's logic** does not mean copying the exact same runtime configuration from one cluster to another.

## 8. Decomposing a Graph While Preserving Dependencies

### 8.1. A subgraph must not drop dependency edges

Suppose A fetches customer info, B checks credit limits, and C decides shipping. If C needs both B's result and A's customer info, wrapping A→B inside a subgraph must not accidentally hide A from C. Either expose the needed fields on the subgraph's output or redraw the boundary appropriately.

```text
Before encapsulation:
  A (Customer) ----> B (Credit) ----> C (Decision)
       |                               ^
       +-------------------------------+

After encapsulation:
  [CustomerAssessment: A -> B]
        output: { customer, creditResult }
                              |
                              v
                      C (Decision)
```

If the output only exposes `creditResult` while C still needs `customer`, the interface is missing required data. Another option is letting C read customer data from another source, in which case the new dependency must be recorded explicitly in the graph.

### 8.2. Check dependencies across boundaries

Splitting a graph into individually acyclic subgraphs **is not enough** to ensure the entire graph is acyclic: edges between subgraphs can still form a cycle `A -> B -> A`. For pure DAGs, ensure the **high-level graph after contracting subgraphs is also acyclic**. In intentional feedback dataflow, the runtime needs loop semantics: initial tokens/values, state, delay, and termination conditions.

### 8.3. Do not lose parallelism

Grouping independent nodes into a composite node executed **sequentially inside** can increase total latency:

```text
Design A: [Lookup price 40 ms] ─┐
                                ├─> [Join 5 ms]  ~ 65 ms
          [Lookup stock 60 ms] ─┘

Design B: [Lookup price 40 ms -> Lookup stock 60 ms -> Join 5 ms]
                                             ~ 105 ms
```

Numbers are illustrative, ignoring overhead and contention. A well-designed subgraph should **preserve true dependency edges** so the scheduler can run independent branches concurrently; hiding internal details behind an interface need not eliminate internal parallelism.

## 9. Principles for Defining Component Boundaries

There is no fixed node count that fits every subgraph. Use these questions to decide:

1. **Does it have a clear, nameable responsibility?** For instance, `ValidatePayment` or `EnrichShipment` is clearer than `ProcessEverything`.
2. **Are inputs and outputs stable?** An API continually adding flags for every caller becomes hard to reuse.
3. **Do internal nodes share error-handling and state policies?** Steps with different transactional, retry, or reliability needs may warrant separate boundaries.
4. **Does the boundary add significant overhead?** In-process encapsulation is cheap; putting every tiny transform behind a network hop is not.
5. **Can it be tested independently?** Sample inputs, exceptions, missing fields, timeouts, and arrival orders should have clear expectations.
6. **Does it aid versioning?** Shared components should maintain contracts stable enough for callers to upgrade cleanly.

A useful rule of thumb is to **encapsulate around a meaningful business capability or data transformation**, and then select the execution mode (inline, executor, worker, or service) based on operational metrics.

### Common mistakes

| Design Mistake | Consequence | Fix |
| --- | --- | --- |
| Subgraph uses global variables or hidden databases | Dependency graph misses edges; hard to test and retry. | Pass inputs, dependencies, and config through an explicit interface. |
| One subgraph handles too many unrelated concerns | Hard to reuse, hard to isolate faults. | Split by responsibility and data contracts. |
| Splitting into tiny subgraphs called over the network | Serialization and scheduling overhead outweighs benefits. | Co-locate small tasks; consider locality/batching. |
| Assuming every node produces exactly one output | Filter, flat-map, or join alters item counts. | Declare cardinality, completion, and timeouts. |
| Retrying an entire subgraph containing side effects | Can duplicate writes or charges. | Separate pure steps, use idempotency, transactions/compensation. |
| Calling `get()`/`join()` on futures mid-pipeline | Blocks threads, cuts concurrency, or deadlocks small pools. | Use `thenCompose`, `thenCombine`, and async chaining. |
| Not propagating backpressure across stream boundaries | Growing buffers, rising latency, risk of OOM. | Demand signals, bounded queues, quotas, overflow policies. |
| Omitting correlation IDs across tracing | Hard to pinpoint which branch failed or lagged. | Instrument input/output, traces, and per-subgraph metrics. |

## 10. Practice Exercise: Designing a Reusable Data Pipeline

**Scenario.** An application receives shipment tracking events from an API and from a replay warehouse. Both sources include `trackingId`, `deviceId`, `eventTime`, and location, though field formats may differ. After normalization, the system must raise anomaly alerts and persist journey history.

**Design requirements:**

1. Define a shared `NormalizeTrackingEvent` subgraph for both sources. Specify inputs, outputs, required fields, and error port.
2. Draw the parent graph with **two parallel branches**: anomaly detection and history persistence. Mark where fan-out occurs and where both branches must be awaited (if needed).
3. Choose how to handle an `eventTime` arriving 2 minutes late; if an event repeats `trackingId + eventTime`, which component handles deduplication?
4. Suppose the system receives 2,000 events/second while history persistence can durably write only 1,500 events/second; how much does the backlog grow after 20 seconds without backpressure? Propose capacity-control measures.
5. Describe safe retry scope, per-event tracing, and how to replay the subgraph on failed records.

**Suggested architecture answer:**

```mermaid
flowchart TB
    online["API input"] --> convert1["API Adapter"]
    replay["Replay input"] --> convert2["Replay Adapter"]
    convert1 --> merge["Merge two event sources"]
    convert2 --> merge
    merge --> normal["NormalizeTrackingEvent"]
    normal --> dedup["Deduplicate by key"]
    dedup --> alert["DetectAnomaly"]
    dedup --> store["PersistHistory"]
    normal -. "Invalid schema" .-> err["Error / Dead-letter"]
```

Place two adapters at the source boundaries to translate formats into one shared contract; **Merge** combines events arriving from both sources without waiting to pair them. `NormalizeTrackingEvent` focuses on normalization and validation, while `Deduplicate` is stateful and must specify key retention duration. With a `2,000 − 1,500 = 500` events/second gap, the backlog grows by roughly **10,000 events** after 20 seconds, assuming steady rates and no load shedding. Alerting and history-storage branches need separate error policies; if completion acknowledgment requires both to finish, add an explicitly defined barrier/ack point.

## 11. Key Takeaways

A **subgraph** breaks down dependency structure; a **reusable component** adds stable input/output contracts and execution semantics; a **program boundary** marks where data, errors, state, and resource ownership change hands. Good design makes pipelines easier to compose, scale, and observe while preserving **accurate dependencies, parallelism, backpressure, and failure correctness**.
