# Source, Transform, and Sink Nodes in Dataflow Graphs

## Lesson Objectives

In **Dataflow Programming**, a program is described as a graph of tasks and data dependencies. A task can execute when its required input data is ready, rather than strictly following the order of statements in source code. The three fundamental node types in the graph are **source nodes**, **transform/operator nodes**, and **sink nodes**.

After this lesson, you will be able to:

- Distinguish the responsibilities, input/output data, and activation conditions of each node type.
- Draw a pipeline with branching (fan-out) and merging points (fan-in), and identify execution dependencies.
- Choose appropriate transformations for individual records, datasets, or event streams.
- Explain why the speeds of sources, processing nodes, and sinks must be coordinated using queues, demand signals, or backpressure.
- Implement a simple graph using Java `CompletableFuture`; recognize when to use the Reactive Streams model for continuous streams.
- Design error paths, deduplication rules, and observability mechanisms per node.

## 1. Three Roles That Form a Dataflow Graph

A **dataflow graph** consists of a set of nodes (vertices) and directed edges. A node represents a computation or an I/O task; an edge represents data transferred from the output of one node to the input of another. When data on an edge is not yet ready, the node depending on that edge cannot perform the corresponding work yet.

| Node Type | Inputs from Graph | Primary Responsibility | Outputs to Graph | Examples |
|---|---|---|---|---|
| **Source** | Usually none | Read, receive, or generate data | One or more streams/datasets | Reading CSV, querying a database, receiving messages |
| **Transform** | One or more | Transform, filter, combine, aggregate | Zero, one, or more streams/datasets depending on the operator | map, filter, join, aggregate |
| **Sink** | One or more | Consume data, produce final outputs or external side effects | Usually no pipeline data output | Writing to a database, calling an API, sending alerts |

Simple diagram:

~~~mermaid
flowchart LR
    S["Source: read orders"] --> V["Transform: validate data"]
    V --> N["Transform: normalize"]
    N --> A["Transform: compute revenue"]
    A --> K["Sink: write summary table"]
    N --> L["Sink: store valid records"]
~~~

Here, the normalization node has **two output edges**: one branch computes revenue and another branch stores records. The two branches only need to wait for the normalization result; they do not necessarily need to wait for each other. The scheduler can process them concurrently if resources and execution semantics allow.

Notes:

- A **node** is a logical unit in the graph, not synonymous with an OS thread, a server, or a single function call. A system may run multiple replicas of the same node or fuse multiple nodes into a single physical task.
- An **edge** can carry a single value, a batch, a future, a stream, or a control notification. The graph must clearly define the data type and when data is considered ready.
- The same source can emit multiple items. The same transform can be triggered multiple times—for example, per record, per batch, or per time window.
- For acyclic graphs (**DAGs**), dependencies can be arranged in a topological order. Some dataflow systems allow loops/feedback, but must enforce clear rules to avoid infinite waiting.

### Data dependency differs from statement order

Suppose two independent computations both receive from a single source:

~~~mermaid
flowchart LR
    S["Source: transaction list"] --> C["Transform: count transactions"]
    S --> T["Transform: sum total amount"]
    C --> M["Transform: combine statistics"]
    T --> M
    M --> O["Sink: export report"]
~~~

The combine-statistics node needs **both the count and the total amount**, so it must wait for both input edges. Conversely, the count and sum nodes can become ready at the same time. That is how a graph represents dependencies explicitly.

## 2. Source Nodes: Where Does Data Enter?

A **source node** sits at the input boundary of a pipeline. It initializes data for downstream edges from an external system, stored state, or a data generator. A source typically has no incoming data edges, though it may depend on configuration, schedules, trigger signals, or downstream demand control.

### Common source types

| Classification | Characteristics | Examples | Design Considerations |
|---|---|---|---|
| **Bounded** | Has a defined end | CSV file, a SQL query, a list of orders | End-of-stream marker, batch size, read errors |
| **Unbounded** | Can continue emitting events indefinitely | Kafka topic, WebSocket, sensors | Rate, offset, watermark, stopping and recovery |
| **Pull** | Downstream actively requests data | Reading an iterator, API pagination | Read batch size, rate limits |
| **Push** | Producer proactively pushes data in | Webhook, network events | Buffering, load limits, backpressure |

The terms **hot/cold** also frequently appear in reactive systems: a *cold* source typically re-initializes data emission for each new subscription; a *hot* source can emit independently of individual subscribers. This is a behavior of **how the source is organized**, not an inherent property of every source.

### Source contract

When designing a source, be able to answer these questions:

1. **Data type:** what schema does each item have, which fields are required, and what units are used? For instance, `amountCents` as an integer in the smallest currency unit rather than floating-point numbers prone to rounding errors.
2. **Identity:** does each record have a unique `orderId`/`eventId` so downstream stages can trace and deduplicate it?
3. **Time:** does an event carry an event time (when it occurred) or only processing/ingestion time (when the system received/processed it)?
4. **Ordering:** does the source preserve global order or only per-partition order? When parallelized, is ordering still guaranteed?
5. **Errors and recovery:** can reads be retried; is there an offset/checkpoint to resume from a previous position; might retries replay records?
6. **Pressure:** can the source pause, slow down, or emit only when there is demand?

For example, a source reading `orders.csv` must clarify UTF-8 encoding, delimiter, handling malformed rows, file size, and when to emit the completion signal. A source receiving events from a broker needs partition, offset, and acknowledgment timing details.

> **Principle:** the source is responsible for bringing data into the graph with a clear contract. Business-rule validation is usually separated into its own transform for easier observability, reuse, and testing.

## 3. Transform Nodes: How Is Data Processed?

A **transform** reads data from upstream and emits data for downstream. A transform can change values, cardinality, structure, or how items are grouped. In real pipeline implementations, this is usually where most business logic resides.

### Classification by effect on item cardinality

| Operator | Input → Output Ratio | Purpose | Example |
|---|---|---|---|
| **map** | 1 → 1 | Transform each item | Convert currency from major unit to minor unit |
| **filter** | 1 → 0 or 1 | Keep/drop items by condition | Keep paid orders |
| **flatMap** | 1 → 0..n | Expand one item into multiple items | One invoice into line items |
| **reduce/aggregate** | n → 1 (per group/window) | Aggregate | Compute daily total revenue |
| **groupBy/keyBy** | n → keyed groups | Partition stream for keyed stateful processing | Group by `storeId` |
| **join** | Multiple inputs → combined result | Correlate datasets/streams | Join orders with customer info |
| **merge/union** | Multiple inputs → one stream | Combine streams | Merge events from two regions |
| **window** | Unbounded stream → bounded groups | Aggregate by time or count | Revenue every 5 minutes |

The number of items changes depending on the operator; for instance, `filter` drops invalid records, `flatMap` generates multiple rows, and `aggregate` emits one result per group. **Never assume every input produces exactly one output.**

### Stateless vs. stateful transforms

A **stateless transform** computes its output solely from the current record and immutable configuration. Examples: normalizing emails, type conversion, multiplying values, format validation. This type is easy to distribute because records can be processed independently.

A **stateful transform** needs to remember previously arrived data: counting, deduplicating by `eventId`, joins, time windows, or sequence-based anomaly detection. State may live in memory or a state store; you must specify:

- **Partition key:** is customer A's state independent of customer B's?
- **State lifecycle:** when to evict old data, expire windows, or expire TTL?
- **Recovery:** are checkpoints/snapshots and replay from the source required after a crash?
- **Distribution:** if a key must be processed sequentially, how do you avoid concurrent updates causing race conditions?

Example with payment events:

~~~text
Input:
  {eventId: "e1", storeId: "HN", amount: 120000, paid: true}
  {eventId: "e2", storeId: "HN", amount:  50000, paid: false}
  {eventId: "e3", storeId: "HCM", amount: 80000, paid: true}

filter(paid == true)          -> e1, e3
keyBy(storeId)                -> groups HN and HCM
sum(amount) per group         -> {HN: 120000, HCM: 80000}
~~~

If the stream continues indefinitely, a keyed `sum` also keeps updating; to produce a "daily" result, you must define a **window** and late-event handling rules rather than using a generic sum.

### Pure transforms and side effects

A **pure** transform produces the same output for the same input and does not write to databases, send emails, or mutate external resources. This property makes replay, retry, and testing much easier. Conversely, a transform calling an external API can introduce side effects, latency, and failures independent of data content.

Not every transform can be pure: looking up profiles, enriching data from another service, or updating state may require I/O. In such cases, document side-effect points, timeouts, retries, caching, and deduplication. Whenever side effects can be isolated into a sink, the boundary between processing logic and I/O becomes easier to control.

### When there are multiple inputs

For a two-input transform, the activation condition depends on **operator semantics**; not every multi-input node waits for the entire stream to end:

- **zip:** pairs corresponding items from each source, usually waiting for one item from each side.
- **combineLatest:** emits results from the latest values once all sides have produced their required initial values.
- **keyed/time-windowed join:** waits for matching records within a key scope and defined time window; may retain state while waiting.
- **merge:** can emit a record as soon as any upstream delivers data.
- **`CompletableFuture.thenCombine`:** waits for **both futures** to complete successfully and then combines their results.

Choosing the wrong operator can cause the graph to hold data too long, increase memory usage, alter ordering, or miss results.

## 4. Sink Nodes: Where Do Results Go?

A **sink** is the boundary where the pipeline consumes results. A sink typically does not emit further items to downstream nodes of the current graph, though it may return **completion status, acknowledgments, written record counts, or errors**. Do not confuse completion status with a business data edge.

Common sinks include writing to database tables, object storage, search indexes, another message broker, alerting systems, output files, or monitoring dashboards. In demos, printing to the console is also a sink, though the console **lacks durability** for persistence guarantees.

### Designing a reliable sink

| Question | Why it matters | Approach |
|---|---|---|
| Does the sink write per record or in batches? | Determines throughput and latency | Bounded-size and bounded-time batching |
| If a write fails, will the record be replayed? | Retries can cause duplicates | Idempotency key, upsert, unique constraint |
| When is data acknowledged as processed? | Early ack can lose data on crash | Ack only after required durable persistence conditions are met |
| What if the destination is slow/unresponsive? | Upstream memory can grow unboundedly | Timeouts, concurrency limits, backpressure |
| What if the write succeeded but the response was lost? | Producer doesn't know if transaction committed | Safe retry via key, state verification |
| Must multiple destinations succeed together? | Easily leads to inconsistent state | Define transaction boundaries, outbox, or compensation |

**Idempotency** means re-executing the same operation with the same identifier produces no unintended extra effects. For example, writing revenue for `reportDate` using an upsert keyed by `(storeId, reportDate)` can be safer than blindly incrementing on every retry. Even so, upserts still need to handle late data and concurrent updates.

Distinguishing processing guarantees:

- **At-most-once:** no active replay; records may be lost on failure.
- **At-least-once:** replays to reduce record loss; **duplicates may occur**.
- **Exactly-once effect:** the observable final outcome is equivalent to each event being applied exactly once. Requires coordinating source offsets/checkpoints, transform state, and sink write mechanisms; a single operator or API name alone does not guarantee this end-to-end.

## 5. Designing a Pipeline with All Three Node Types

Consider the requirement: each batch receives orders, processes only paid orders, aggregates revenue, and also stores the list of valid orders.

~~~mermaid
flowchart TD
    S["S1 · Source: read orders"] --> V["T1 · Transform: validate schema"]
    V -->|valid| F["T2 · Transform: filter paid"]
    V -->|invalid| E["K1 · Sink: store rejected records"]
    F --> C["T3 · Transform: normalize currency/key"]
    C --> A["T4 · Transform: aggregate by store"]
    C --> D["K2 · Sink: store valid orders"]
    A --> R["K3 · Sink: write revenue report"]
~~~

Each edge should have a clear contract:

| Edge | Expected Data Type | Rules |
|---|---|---|
| S1 → T1 | `RawOrder` | Raw data containing `eventId`, `storeId`, `amount`, `paid` |
| T1 → T2 | `ValidatedOrder` | Parsed and verified required fields |
| T1 → K1 | `RejectedOrder` | Contains `eventId`, error reason, and data suitable for investigation |
| T2 → T3 | `PaidOrder` | Only paid orders remain |
| T3 → T4 / K2 | `NormalizedOrder` | Monetary values as integers in a unified unit |
| T4 → K3 | `RevenueSummary` | Contains store key, aggregation period, and total amount |

Several technical decisions need to be finalized before implementation:

1. **Definition of a valid order:** must `amount` be positive? Can `storeId` be empty? Where are duplicate `eventId` records handled?
2. **Definition of revenue:** only paid orders, how are refunds handled, grouped by order date or payment date?
3. **Invalid outputs:** do failed records go to a dead-letter sink, logs, or get dropped? Is there sensitive data that must be masked in logs?
4. **Completion condition:** for batch, finish only after required sinks acknowledge. For streams, there may be no natural end.
5. **Ordering:** if an account balance requires strict event order, ordering must be preserved within each key; if only computing a commutative sum, more parallelism is possible.

**Fan-out** at T3 allows reusing one normalized result for two purposes. **Fan-in** can be added if a report needs to combine total revenue and order count; the fan-in node must wait for the exact results it needs. The error branch at T1 serves observability and handling invalid data rather than silently dropping information.

## 6. Implementing the Graph with `CompletableFuture` (Java 17+)

The following example uses an in-memory batch of data to focus on **dependency relationships**. It has a source fetching data, a filter/normalize transform, two independent computation transforms, a combining transform, and a sink outputting statistics.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowNodesDemo {
    record RawOrder(String id, long amountCents, boolean paid) {}
    record PaidOrder(String id, long amountCents) {}
    record Summary(long paidCount, long totalCents) {}

    // Source: provides input batch.
    static List<RawOrder> readOrders() {
        return List.of(
            new RawOrder("o-01", 120_000, true),
            new RawOrder("o-02",  50_000, false),
            new RawOrder("o-03",  80_000, true)
        );
    }

    // Transform: filters by business rules and maps to a more meaningful type.
    static List<PaidOrder> keepPaidOrders(List<RawOrder> orders) {
        return orders.stream()
            .filter(order -> order.paid() && order.amountCents() > 0)
            .map(order -> new PaidOrder(order.id(), order.amountCents()))
            .toList();
    }

    // Sink: console demo; production would replace this with durable writes.
    static CompletableFuture<Void> writeSummary(
            Summary summary, ExecutorService ioPool) {
        return CompletableFuture.runAsync(
            () -> System.out.printf(
                "Paid orders: %d, total cents: %d%n",
                summary.paidCount(), summary.totalCents()),
            ioPool
        );
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(2);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<List<RawOrder>> source =
                CompletableFuture.supplyAsync(
                    DataflowNodesDemo::readOrders, ioPool);

            CompletableFuture<List<PaidOrder>> valid =
                source.thenApplyAsync(
                    DataflowNodesDemo::keepPaidOrders, cpuPool);

            // Fan-out: two tasks read the same result from the valid node.
            CompletableFuture<Long> count =
                valid.thenApplyAsync(orders -> (long) orders.size(), cpuPool);
            CompletableFuture<Long> total =
                valid.thenApplyAsync(
                    orders -> orders.stream()
                        .mapToLong(PaidOrder::amountCents).sum(),
                    cpuPool);

            // Fan-in: Summary is only produced when both count and total complete.
            CompletableFuture<Summary> summary =
                count.thenCombine(total, Summary::new);

            // thenCompose chains an async task without creating nested futures.
            CompletableFuture<Void> sink =
                summary.thenCompose(result -> writeSummary(result, ioPool));

            sink.join(); // Wait for sink completion; errors are thrown as CompletionException.
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
~~~

Expected output:

~~~text
Paid orders: 2, total cents: 200000
~~~

Mapping source code to the graph:

~~~mermaid
flowchart LR
    A["supplyAsync · source"] --> B["thenApplyAsync · filter/map"]
    B --> C["thenApplyAsync · count"]
    B --> D["thenApplyAsync · sum"]
    C --> E["thenCombine · summary"]
    D --> E
    E --> F["thenCompose · sink"]
~~~

**Key observations from the example:**

- Only once `source` completes does the `valid` transform have data. The `count` and `total` branches can be scheduled independently; their results must exist before `summary`.
- `thenCombine` accurately expresses **waiting for two results**. `thenCompose` is used because the sink returns a `CompletableFuture`; using `thenApply` here would yield `CompletableFuture<CompletableFuture<Void>>`, and awaiting the outer layer would not guarantee the sink finished.
- Separate executors help allocate I/O and CPU tasks. This example is not performance-tuned; for tiny map/filter workloads, thread-switching overhead can exceed the computation cost.
- `CompletableFuture` propagates completion/failure state down the dependency chain. If the source or a transform fails, the success sink at the end of the chain will not execute. In real applications, define logging policies, bounded retries, and error reporting.
- Here **each future carries an entire batch**, so although `count` and `total` can run concurrently, this code is not an unbounded per-record stream processor and **does not have automatic backpressure**.

To verify error propagation, try making `readOrders` throw a `RuntimeException` and observe `sink.join()` failing; avoid catching and returning fake results unless that is an explicitly defined fallback policy.

## 7. When Data Arrives Continuously: Reactive Streams and Backpressure

In a continuously running pipeline, the issue is not merely which node finishes first. If a source emits 10,000 events/second while the sink writes only 1,000 events/second, unprocessed data will accumulate. Without bounds, buffers can run out of memory; dropping data arbitrarily produces wrong results.

**Backpressure** is the mechanism by which a receiver signals its consumption capacity to the sender. In the Reactive Streams specification, a subscriber calls `request(n)` to ask for up to `n` items from its subscription (outstanding demand accumulates according to protocol rules). A compliant publisher emits only within the received demand.

~~~mermaid
flowchart LR
    S["Publisher / Source"] -->|"onNext(data)"| T["Processor / Transform"]
    T -->|"onNext(result)"| K["Subscriber / Sink"]
    K -.->|"request(n)"| T
    T -.->|"request(n)"| S
~~~

In the standard Java Flow API (`java.util.concurrent.Flow`), the three core interfaces are `Publisher`, `Processor`, and `Subscriber`. They align closely with source, transform, and sink, though **graph roles are design concepts** while these interfaces are communication contracts. A `Publisher` emits data upon demand; a `Processor` simultaneously consumes upstream and publishes downstream; a `Subscriber` handles the terminal stage.

Example using Project Reactor (requires the `reactor-core` dependency in the project):

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

public class ReactiveDataflowDemo {
    public static void main(String[] args) {
        Flux<Integer> source = Flux.range(1, 5); // Source

        Flux<Integer> transformed = source
            .filter(n -> n % 2 != 0) // Transform: keep odd numbers only
            .map(n -> n * 10);        // Transform: multiply by 10

        transformed.subscribe(new BaseSubscriber<Integer>() {
            @Override
            protected void hookOnSubscribe(Subscription subscription) {
                request(1); // Sink requests the first item.
            }

            @Override
            protected void hookOnNext(Integer value) {
                System.out.println("Stored: " + value);
                request(1); // Request the next item only after processing finishes.
            }

            @Override
            protected void hookOnError(Throwable error) {
                System.err.println("Pipeline failed: " + error);
            }
        });
    }
}
~~~

Output: three lines `Stored: 10`, `Stored: 30`, `Stored: 50`. This example only illustrates item-by-item requesting; a real database sink must handle **asynchronous writes and completion acknowledgments**, avoiding requesting the next item prematurely if buffers or concurrency are uncontrolled. Notably, calling `subscribe()` with default callbacks typically requests a very large number of items, so you cannot assume every Reactor snippet automatically throttles throughput as desired.

### Choosing rate-coordination strategies

| Strategy | When appropriate | Risks or limitations |
|---|---|---|
| **Demand/backpressure** | Publisher and stages support the protocol | External push sources might not be pausable |
| **Bounded queues** | Decoupling producer/consumer rates | Must define behavior when full |
| **Batching** | Sink writes more efficiently in batches | Increases latency and requires batch limits |
| **Concurrency limits** | Calling APIs or writing to databases | Must be tuned to downstream capacity |
| **Buffer + overflow policy** | Short-term bursts are acceptable | Dropping items may be unacceptable for business data |
| **Durable intermediate storage** | Handling traffic spikes and recovery | Increases operational complexity, latency, and cost |

Operators like `buffer`, `window`, `throttle`, and `debounce` have different semantics. For example, `debounce` keeps only an event after a quiet period, **intentionally discarding intermediate updates**; it should not be used for financial data where every transaction must be persisted.

## 8. Errors, Cancellation, Replay, and Per-Node Observability

A graph that is type-safe can still fail in production. Error paths should be defined alongside data paths:

| Error Location | Examples | Common Handling |
|---|---|---|
| Source | API timeout, unreadable file, broker disconnect | Bounded retry, checkpoint/offset, system alert |
| Transform | Parse failure, validation rule failure | Distinguish invalid data from technical errors; optionally route to a rejected branch |
| Stateful transform | Lost state, checkpoint error, partition rebalance | Recover state and replay consistently |
| Sink | Database timeout, duplicate write, quota exceeded | Safe retry, idempotency, concurrency limits, dead-letter when needed |

Three outcomes must be distinguished: **success**, **business-rejected data** (e.g., negative amount), and **processing failure** (e.g., database unreachable). Never use a blanket catch block that swallows exceptions and reports success. In streams, errors normally terminate a subscription; if you want to continue processing around individual failed records, you must design suitable operators or error branches.

In addition:

- **Cancellation:** when downstream no longer needs results, upstream should stop cancellable tasks to avoid wasting resources.
- **Timeouts:** apply to I/O and awaiting tasks; do not wait indefinitely at a fan-in point.
- **Retries:** place at appropriate boundaries with max attempts/backoff; avoid cascading multi-layer retries causing request storms.
- **Metrics:** track per-node input/output rates, error rates, latency, queue depth, backlog/lag, retry counts, and sink wait times.
- **Tracing:** propagate `correlationId`/`eventId` across nodes to trace a record from source to sink; be careful with sensitive data in logs.
- **Completion paths:** batches need completion signals; streams need graceful shutdown and flushing of in-flight records.

In parallel branches, one sink reporting success **does not prove the entire pipeline succeeded**. If both a reporting sink and a raw-storage sink must finish, a status-aggregation point for both is required. With `CompletableFuture`, `allOf(...)` can wait on multiple futures; when atomicity across independent systems is needed, `allOf` is only a **waiting mechanism**, not a distributed transaction.

## 9. Common Misconceptions

1. **Treating the source as the entire pipeline:** the source only supplies data; cleaning, normalization, and business rules should have clear boundaries for step-by-step testing.
2. **Assuming all transforms run in parallel:** only dependency-free work granted resources by the scheduler can run in parallel. A stateful key often must be processed sequentially.
3. **Confusing fan-out with replicated persistence:** two branches sharing logical data do not guarantee both persisted it durably; each sink's ack must be checked.
4. **Confusing dataflow with a one-shot DAG:** DAGs are useful, yet a graph can process many events, batches, and windows; some systems also support conditional feedback.
5. **Using `merge` when `join` is needed:** `merge` only combines streams; `join` requires key/time correlation logic and typically maintains state.
6. **Assuming `CompletableFuture` provides backpressure:** futures model task completion; creating unbounded futures without concurrency and buffer limits still grows memory.
7. **Claiming "exactly once" just because retries exist:** retries increase replay likelihood; exactly-once effects require end-to-end coordination from source to sink.
8. **Ignoring auditability:** without `eventId`, metrics, and error paths, it is very hard to explain where a record was dropped.

## 10. Practice Exercises

**Exercise 1 — Identify nodes.** An application reads sensor temperatures every second, converts °C to °F, drops out-of-range readings, computes a per-minute average, and stores it in a database. Classify the nodes, name the operators needed, and identify which node requires state. *Hint:* source reads sensor; `map` converts units; `filter` drops values; `window` + average holds state; sink persists results.

**Exercise 2 — Draw fan-out/fan-in.** A source emits orders. After validation, the pipeline needs to (a) count valid orders, (b) sum total amounts, and (c) separately record malformed orders. Draw the graph and mark the node that can only run after both (a) and (b) are available. *Hint:* two independent transforms feed into one combining node; the error branch leads to a separate sink.

**Exercise 3 — Design for errors.** A database sink can time out after the transaction has actually committed. If the entire batch is retried, which results could be duplicated? Propose an idempotency key, an appropriate upsert/unique constraint, and when to ack the source.

**Exercise 4 — Load control.** A source receives 5,000 events/second, while the sink handles at most 800 events/second over 30 seconds. Without throttling or dropping, the backlog grows by roughly **126,000 events** (difference of 4,200 × 30). Propose load-limiting solutions and describe what happens when an external source cannot be paused.

### Design self-check

Before implementing a new graph, answer: where does data originate; what are the schema and identifiers; how does each transform change cardinality; which nodes wait on which; which nodes hold state; where does data accumulate when output is slow; where do invalid data and technical errors route; on retry, can the sink write duplicates; when is the entire job considered complete?

Once these answers are clear, translating the design into a pipeline using `CompletableFuture`, Reactive Streams, or a distributed processing engine becomes significantly easier to test and operate.
