# Relationships with Event-Driven, Reactive Processing, and Declarative Queries

Dataflow, event-driven, reactive, and declarative query approaches often appear together in the same system, yet they answer different questions. Dataflow describes how data and dependency relationships govern execution. Event-driven describes how an event triggers an action or notifies interested components. Reactive describes how a system responds to data or changes over time, typically combining asynchronous processing and backpressure. Declarative query describes the desired result; the engine decides the execution plan to produce that result.

Treating them as four mutually exclusive options causes designs to miss where they intersect. A system can receive events from a broker, process them with Reactive Streams, represent dependent steps as a dataflow graph, and run a declarative query at a stage. What matters is choosing models according to the problem to solve and defining clear boundaries between them.

This lesson belongs to the **Model Selection** chapter of the DATAFLOW_PROGRAMMING module. It explains the differences, relationships, strengths, and limitations of these four approaches; provides selection criteria; and presents combined examples in Java, Reactive Streams, and SQL.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain dataflow through graphs, nodes, edges, and dependencies.
2. Distinguish event-driven architecture from the dataflow execution model.
3. Distinguish reactive programming from Reactive Streams and backpressure.
4. Explain declarative queries and the role of a query optimizer.
5. Identify points of intersection across the four models.
6. Select models based on triggers, dependencies, latency, throughput, state, and consistency.
7. Use `CompletableFuture` to represent asynchronous dependencies.
8. Use `Flow`/`SubmissionPublisher` to demonstrate demand and backpressure.
9. Read an SQL query as a declarative specification and relate it to a physical execution plan.
10. Design an architecture combining event-driven, reactive, dataflow, and query processing.
11. Avoid misconceptions such as assuming event-driven is always reactive or declarative queries always run distributed.
12. Evaluate trade-offs in operations, testing, failures, and scalability.

## 2. Four Different Design Questions

| Approach | Primary Question | Focus |
| --- | --- | --- |
| Dataflow | Which tasks depend on which data or results? | Dependency graph and data flow |
| Event-driven | What happened and which components need to react? | Events, producers, consumers, handlers |
| Reactive | How to react continuously while controlling flow and resources? | Async propagation, streams, demand, backpressure |
| Declarative query | What result is needed from the data? | Query logic and execution plan optimization |

These are design axes that can work together. Dataflow typically addresses execution structure; event-driven addresses what triggers work; reactive addresses how signals/data are propagated and regulated; declarative query addresses how users specify computations.

~~~mermaid
flowchart TD
    E["Event occurs"] --> R["Reactive ingestion"]
    R --> D["Dataflow graph"]
    D --> Q["Declarative query / operator"]
    Q --> O["Result or side effect"]
    O --> N["Publish next event"]
~~~

The diagram is one example of a combined architecture. Not every pipeline needs all four layers; select layers based on actual requirements.

## 3. Dataflow: Execution Driven by Dependencies

Dataflow represents computations as nodes and data edges:
- Nodes perform transformations, aggregations, joins, or side effects.
- Edges carry data or results from one node to another.
- Dependencies determine which node needs inputs from which other nodes.
- The scheduler selects tasks that have sufficient inputs or conditions to run.
- The runtime manages parallelism, buffering, state, failures, and recovery according to the engine's model.

~~~mermaid
flowchart LR
    A["Read customer"] --> C["Build quote"]
    B["Read cart"] --> C
    C --> D["Calculate price"]
    E["Read promotion"] --> D
    D --> F["Persist quote"]
~~~

Read customer, read cart, and read promotion can run independently. Build quote requires customer and cart. Calculate price requires the quote and promotion. Persist quote runs only after the price has been calculated.

### 3.1. Dependencies Determine Parallelism Potential

Independent nodes can run concurrently if the runtime and resources permit. When a node requires results from multiple upstream nodes, it must wait for sufficient inputs per the combination semantics.

Dataflow makes visible:
- Which parts can run in parallel.
- Which parts are fan-out or fan-in.
- Where bottlenecks may form.
- Which data must be buffered or shuffled.
- How a failure in one node impacts downstream nodes.

### 3.2. Dataflow Does Not Define Business Triggers by Itself

A graph can run in batch, micro-batch, continuous stream, or per-request mode. The graph only describes dependencies and data processing; triggers that start the graph or feed new inputs can come from a scheduler, event broker, API, or timer.

## 4. Event-Driven: Events Trigger Actions

Event-driven architecture organizes a system around events representing something that has happened, such as:
- `OrderCreated`.
- `PaymentAuthorized`.
- `DeviceTemperatureChanged`.
- `CustomerRegistered`.
- `InventoryReserved`.

Producers emit events; a broker or event bus transports events; consumers subscribe or route them to appropriate handlers.

~~~mermaid
flowchart LR
    P["Order service"] --> B["Event broker"]
    B --> I["Inventory handler"]
    B --> M["Email handler"]
    B --> A["Analytics handler"]
    I --> E["Inventory service"]
    M --> S["Notification service"]
    A --> D["Analytics pipeline"]
~~~

### 4.1. Events and Commands

An event describes something that already happened, usually in past tense: `OrderCreated`. A command requests an action: `ReserveInventory`. Distinguishing the two prevents consumers from interpreting an event notification as a mandatory order that must be executed.

Events are usually immutable once published; schemas require versioning and compatibility policies.

### 4.2. Event-Driven Does Not Guarantee Asynchrony or Parallelism

A handler might process events sequentially on one thread. An event bus might invoke handlers synchronously. A consumer might process multiple events in parallel. Those choices are implementation details.

Event-driven also does not inherently provide backpressure. If producers emit faster than consumers process, broker backlog can grow. Admission limits, flow control, consumer concurrency, or corresponding broker mechanisms are required.

### 4.3. When Event-Driven Fits Well

- Multiple bounded contexts need to react to the same event.
- Components need to be decoupled in deployment and operations.
- Work begins when a business change occurs.
- Events need to fan out to multiple independent consumers.
- Events must be stored for replay or auditing per contract.

## 5. Reactive: Responding to Changes and Regulating Flow

Reactive programming is a way of structuring logic that reacts when data, events, or state changes. Reactive Streams is a standard for asynchronous communication between a publisher and subscriber, with a demand mechanism allowing the subscriber to regulate how many elements it wants to receive.

Key concepts to distinguish:
- `Publisher` emits data.
- `Subscriber` receives and processes data.
- `Subscription` manages `request`/`cancel`.
- `Demand` indicates how many elements the subscriber requests.
- `Backpressure` prevents upstream from overwhelming downstream under a supported protocol.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    Note over P: Demand reaches zero
    S->>P: request(1)
    P-->>S: onNext(item 3)
    S->>P: cancel()
~~~

### 5.1. Backpressure Differs from Bounded Queue Blocking

A bounded `BlockingQueue` can block the producer thread on a `put` operation. Reactive Streams propagates demand via `Subscription` so the publisher knows how many items the subscriber is ready to receive.

Both help regulate flow, but their mechanisms and consequences differ:
- Blocking can tie up a thread while waiting.
- Reactive demand generally allows asynchronous processing without blocking the producer thread.
- Queue capacity bounds the number of items buffered at a boundary.
- Demand bounds the number of items the publisher is permitted to emit per subscription.

A reactive system may still need internal bounded buffers. Backpressure does not automatically bound every queue across the entire application if operators or adapters maintain separate buffers.

### 5.2. Reactive Does Not Mean Event-Driven

A UI can be reactive to state changes without using a message broker. A file data stream can be processed reactively without business events. Conversely, an event-driven consumer can process each event using synchronous code.

### 5.3. Reactive Does Not Decide the Computation

Reactive Streams specifies how items and demand are exchanged. It does not define which business rules govern joining customers with orders. Computation lives in the application's operators or business logic.

## 6. Declarative Query: Describing the Desired Result

In the declarative model, the author states conditions and desired results, while the query engine decides how to execute.

Example:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

The query specifies:
- Select paid orders.
- Group by `customer_id`.
- Compute count and sum of `amount`.

The author does not specify which file to scan first, whether to use hash aggregation or sort aggregation, how many tasks to run, or how to shuffle. The optimizer uses schemas, statistics, partition metadata, and a cost model to select a physical plan.

### 6.1. Logical Plan and Physical Plan

A logical plan describes the computation at the relational level:
1. Scan `orders`.
2. Filter `status = PAID`.
3. Group by `customer_id`.
4. Aggregate count and sum.

A physical plan describes how the engine executes it:
- Read partitions/files.
- Push the filter down to the source if possible.
- Partial aggregate on workers.
- Exchange/shuffle by `customer_id`.
- Final aggregate.
- Return results.

~~~mermaid
flowchart TD
    S["Scan orders"] --> F["Filter: status = PAID"]
    F --> P["Partial aggregate by customer"]
    P --> X["Exchange / shuffle by customer_id"]
    X --> A["Final aggregate"]
    A --> R["Result"]
~~~

This is a typical physical plan, not a mandatory plan for every SQL engine.

### 6.2. Declarative Does Not Mean the Runtime Optimizes Perfectly

The optimizer depends on statistics, cost models, connector pushdown, and configuration. Stale statistics or skewed data can lead to poor plans. Operators still need to inspect `EXPLAIN` and monitor shuffle, scanned bytes, spills, and task durations.

### 6.3. Declarative Queries Are Not Just SQL

Certain DataFrame APIs, relational DSLs, rule engines, or workflow specifications are also declarative. The degree of declarativeness varies by API: if the user controls fine-grained execution order, the API may lean more imperative.

## 7. Comparing the Four Models

| Criterion | Dataflow | Event-driven | Reactive | Declarative query |
| --- | --- | --- | --- | --- |
| Organizing unit | Nodes and dependencies | Events and handlers | Publishers/subscribers, signals | Relations, expressions, queries |
| Activation mechanism | Ready inputs/dependencies or scheduler | Event occurrence | Items/changes/demand | Query submitted or evaluated |
| Focus | Dependency order and graph execution | Decoupling producers/consumers | Async propagation and flow control | Result specification |
| Parallelism | By dependencies and partitions | By consumers/handlers | By schedulers/operators | Chosen by optimizer/runtime |
| Backpressure | Per runtime, buffers, or edges | Requires broker/admission policies | Core part of Reactive Streams | Not a property of the query language |
| State | Operator/task state | Event store/consumer state | Stream/operator state | Tables/materialized views/query state |
| Example | Data processing DAG | `OrderCreated` handler | Flow Publisher/Subscriber | SQL `GROUP BY` |
| Main risks | Dependency bottlenecks, shuffle, skew | Event ordering, duplicates, schema coupling | Buffering, demand, cancellation | Poor plans, heavy scans/shuffles |

No model wins on every criterion. Selection depends on the system's primary question.

## 8. The Models Can Be Combined

A real-world pipeline can combine these models across boundaries:

1. Event-driven receives `OrderCreated` from a broker.
2. Reactive adapter regulates ingestion and processing rate.
3. Dataflow graph parses, validates, enriches, and aggregates.
4. Declarative query calculates revenue by store.
5. Sink writes results or emits subsequent events.

~~~mermaid
flowchart LR
    E["OrderCreated event"] --> B["Broker"]
    B --> R["Reactive consumer"]
    R --> D["Dataflow transforms"]
    D --> Q["Declarative aggregate"]
    Q --> S["Database / warehouse"]
    S --> N["Publish result event"]
~~~

In this design:
- Event-driven decides when work starts and who receives events.
- Reactive decides how data streams are allocated and regulated.
- Dataflow decides how transformations depend on one another.
- Declarative query specifies the aggregations to compute.

Avoid overlapping responsibilities. For example, do not have two independent retry layers both retrying the same side effect without an idempotency contract.

## 9. One Problem, Four Perspectives

Consider the requirement: when `OrderCreated` arrives, compute total revenue per store each minute and emit an alert if a threshold is exceeded.

### 9.1. Event-Driven Perspective

- Order service emits `OrderCreated`.
- Analytics consumer receives the event.
- Alert service receives `RevenueThresholdExceeded`.
- Services communicate via event schemas.

Primary question: who needs to know which event occurred?

### 9.2. Reactive Perspective

- Consumer requests an appropriate batch/number of events from the broker.
- Operators process the continuous stream.
- A slow sink or alert stage can reduce demand.
- Cancellation stops the subscription and releases resources.

Primary question: how is the data stream transmitted and regulated?

### 9.3. Dataflow Perspective

- Parse and validate the event.
- Extract `storeId`, `eventTime`, and `amount`.
- Assign an event-time window.
- Aggregate by `storeId`/window.
- Compare against threshold.
- Emit alert.

Primary question: which transform depends on which result, and which parts run in parallel?

### 9.4. Declarative Query Perspective

Windowed aggregation can be expressed in SQL if the engine supports event-time window syntax:

~~~sql
SELECT
    store_id,
    TUMBLE_START(event_time, INTERVAL '1' MINUTE) AS window_start,
    SUM(amount) AS revenue
FROM orders
GROUP BY
    store_id,
    TUMBLE(event_time, INTERVAL '1' MINUTE);
~~~

Window function syntax varies across engines; this is a streaming SQL-style example that must be adapted to the target dialect.

Primary question: what aggregate result is needed?

## 10. When to Prioritize Event-Driven?

Choose event-driven when the system needs to react to business changes and multiple components must be decoupled.

Good fits:
- Order lifecycle.
- Notifications.
- Audit events.
- Domain integration.
- Multi-service workflows.
- Fan-out to multiple consumers.

Additional design requirements:
- Event schema/versioning.
- Ordering scope.
- Delivery guarantees.
- Duplicate handling.
- Retries and DLQs.
- Event retention/replay.
- Consumer idempotency.

Do not pick event-driven merely to use a broker. If a request needs an immediate synchronous response, a direct service call may be simpler; events can handle subsequent side effects or notifications.

## 11. When to Prioritize Reactive?

Choose reactive when data arrives continuously or downstream throughput varies, and flow must be regulated without blocking many threads.

Good fits:
- Streaming APIs.
- High-concurrency gateways.
- UIs or state streams.
- Pipelines with async I/O stages.
- Multiple producers/consumers with varying demand.
- Combining network streams and processing operators.

Additional design requirements:
- Buffer policies.
- Demand propagation.
- Cancellation.
- Error signals and retries.
- Schedulers/executors.
- Context propagation.
- Resource lifecycles.

Do not pick reactive just to be faster. Reactive does not make a CPU-bound algorithm inherently faster; parallelism, allocations, scheduler overhead, and blocking calls still need measurement.

## 12. When to Prioritize Dataflow?

Choose dataflow when a problem has multiple interdependent transformations, parallel execution opportunities, or needs execution graph observability.

Good fits:
- ETL/ELT.
- Stream processing.
- Computation DAGs.
- Asynchronous fan-out/fan-in.
- Image processing, telemetry, or feature pipelines.
- Jobs with multiple stages, partitions, and aggregations.

Additional design requirements:
- Dependency graphs.
- Partitioning and shuffling.
- Scheduling.
- Buffers/backpressure.
- State/checkpoints.
- Failure/recovery.
- Per-stage observability.

If a workflow has only a few sequential steps and little data, an imperative function may be easier to understand with less overhead than a graph engine.

## 13. When to Prioritize Declarative Query?

Choose declarative query when requirements primarily involve filtering, joining, aggregating, sorting, or analyzing relational data.

Good fits:
- Analytics and reporting.
- Data warehouses.
- Batch transformations.
- Materialized views.
- Ad-hoc queries.
- Optimizer-backed relational processing.

Additional design requirements:
- Schemas and types.
- Statistics.
- Partitioning.
- Indexing or clustering.
- Query plans.
- Transactions/isolation.
- Data freshness and update semantics.

If logic involves complex side effects, per-record API calls, or device control, pure SQL queries are not the right abstraction for the whole workflow. Use queries for the relational computation part and hand results to handlers.

## 14. Selection Matrix by Requirement

| Prominent Requirement | Model to Consider First | Rationale |
| --- | --- | --- |
| A business change triggers multiple services | Event-driven | Event fan-out and loose coupling |
| Continuous stream with variable consumer speed | Reactive | Demand and backpressure |
| Multiple computations with clear dependencies | Dataflow | Graph structure and scheduling |
| Filtering/joining/grouping/aggregating relational data | Declarative query | Optimizer selects physical plan |
| ETL triggered by events from a broker | Event-driven + dataflow | Event trigger and graph processing |
| Streaming API with slow downstream | Reactive + dataflow | Flow control and transformation graph |
| Analytics over event data | Declarative query + dataflow | Query semantics and distributed execution |
| Microservice emitting events then updating warehouse | Event-driven + reactive/dataflow/query | Separates domain integration from analytics |

This table is only a starting point. A single workload may require multiple models at different boundaries.

## 15. Java: Expressing Dependencies with CompletableFuture

`CompletableFuture` helps express an asynchronous graph within one process. Two independent tasks can run concurrently; the combining task waits for both results.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Customer(String id) {}
record Cart(int itemCount) {}
record Quote(String customerId, int itemCount, long amount) {}

final class QuoteService {
    private final Executor ioExecutor;

    QuoteService(Executor ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    CompletableFuture<Customer> loadCustomer(String customerId) {
        return CompletableFuture.supplyAsync(
            () -> new Customer(customerId),
            ioExecutor
        );
    }

    CompletableFuture<Cart> loadCart(String customerId) {
        return CompletableFuture.supplyAsync(
            () -> new Cart(3),
            ioExecutor
        );
    }

    CompletableFuture<Quote> createQuote(String customerId) {
        CompletableFuture<Customer> customer =
            loadCustomer(customerId);

        CompletableFuture<Cart> cart =
            loadCart(customerId);

        return customer.thenCombine(
            cart,
            (c, cartData) -> new Quote(
                c.id(),
                cartData.itemCount(),
                cartData.itemCount() * 100L
            )
        );
    }
}
~~~

Customer and cart are loaded independently. `thenCombine` expresses the fan-in: creating a `Quote` depends on both results.

This is an application-scoped dataflow graph. It is not yet a distributed dataflow engine: it does not automatically provide partitioning, durable checkpoints, replay, pipeline-wide backpressure, or distributed state management.

### 15.1. When Using CompletableFuture

Good fits:
- A request calling multiple independent services.
- Fan-out/fan-in with a finite number of branches.
- Async I/O within one JVM.
- Composition of steps with well-defined results.

Watch out for:
- Use an appropriate executor; avoid blocking on the common pool.
- Handle exceptions and timeouts.
- Cancellation does not necessarily abort already-dispatched I/O.
- Do not spawn unbounded futures for unbounded data sources.
- Manage executor lifecycle.

## 16. Java Flow: Demand and Backpressure

The Java `Flow` API provides interfaces corresponding to Reactive Streams: `Publisher`, `Subscriber`, `Subscription`, and `Processor`. `SubmissionPublisher` is a convenient JDK implementation.

Example of a subscriber requesting one item at a time:

~~~java
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class FlowExample {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<String> publisher =
                 new SubmissionPublisher<>()) {

            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription value) {
                    subscription = value;
                    subscription.request(1);
                }

                @Override
                public void onNext(String item) {
                    try {
                        System.out.println("received: " + item);
                    } finally {
                        subscription.request(1);
                    }
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    completed.countDown();
                }
            });

            publisher.submit("event-1");
            publisher.submit("event-2");
            publisher.submit("event-3");
            publisher.close();

            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Subscriber did not complete in time"
                );
            }
        }
    }
}
~~~

The subscriber initially requests one item. After processing each item, it requests one more. This demonstrates step-by-step demand.

`SubmissionPublisher` has an internal buffer, and `submit` behavior depends on buffer/demand. This does not imply every publisher in every library shares the same policy. In production, configure the executor, capacity, drop/offer policies, and handle cancellation/errors appropriately.

## 17. SQL: Declarative Queries and Physical Execution

SQL lets you specify results without forcing the author to control individual tasks. Example:

~~~sql
SELECT
    store_id,
    COUNT(*) AS order_count,
    SUM(amount) AS revenue
FROM orders
WHERE order_status = 'PAID'
GROUP BY store_id;
~~~

To understand how the engine executes it, use `EXPLAIN` or the database engine's equivalent tool. The plan may include scans, filter pushdown, partial aggregation, exchange/shuffle, and final aggregation.

Do not assume the optimizer always picks the best plan. Inspect:
- Scanned bytes and partition counts.
- Filter pushdown.
- Join strategies.
- Shuffle read/write.
- Spills.
- Cardinality estimates.
- Skew and task durations.

Declarative queries focus on result semantics; execution plans show which physical steps the engine turns those semantics into.

## 18. Combining Models in a System

Example clickstream analytics platform:

1. Web service emits `ClickEvent`.
2. Broker stores and distributes events.
3. Reactive consumer pulls events based on demand.
4. Dataflow graph parses, validates, enriches, and windows events.
5. Declarative query or relational operator aggregates by campaign.
6. Sink persists aggregates.
7. When a campaign exceeds a threshold, the system emits `AlertTriggered`.

Each layer has its own contract:
- Event schemas and delivery guarantees.
- Reactive demand and cancellation.
- Dataflow dependencies, state, and recovery.
- Query semantics, watermarks/windows, and updates.
- Sink idempotency and transactions.

Do not extrapolate one layer's guarantee across another layer. For example, backpressure in a subscriber does not ensure the broker avoids accumulating backlog; exactly-once state in dataflow does not ensure an alert API receives only a single request.

## 19. Intersections and Boundaries

| Model Pair | Intersection | Boundary to Remember |
| --- | --- | --- |
| Dataflow + event-driven | Events can feed graph inputs | Events are triggers/messages; the graph defines dependencies |
| Dataflow + reactive | Stream edges can carry dataflow | Reactive protocol regulates items; the graph defines transforms |
| Dataflow + declarative | Query optimizer generates a physical DAG | Query is specification; DAG is execution plan |
| Event-driven + reactive | Consumers process events with stream operators | Events do not inherently have demand/backpressure |
| Event-driven + declarative | Events trigger queries or view updates | Events do not replace query semantics |
| Reactive + declarative | Query results can be emitted as a stream | Query describes results; reactive protocol delivers them |

### 19.1. A Dataflow Graph Can Be Generated from a Query

An optimizer can turn a logical query into a physical operator graph. Here declarative query and dataflow do not compete: the query is the high-level input, and the graph is the execution mechanism.

### 19.2. Events Can Flow Through a Reactive Stream

A broker consumer can wrap events into a `Publisher` for operators to process. Event-driven describes the trigger source and service boundaries; reactive describes flow control inside the consumer.

### 19.3. Reactive Operators Can Run on a Dataflow Runtime

A streaming engine can represent source, map, keyBy, window, and sink as a graph. Reactive Streams can serve as an API boundary or inter-operator protocol, though not all dataflow engines follow the `Flow` API.

## 20. Common Model Selection Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling any system with a broker "reactive" | Ignores demand and backpressure | Check actual flow control |
| Assuming event-driven is always asynchronous | Handlers may still block | Measure execution and design executors |
| Using reactive for CPU-bound work without measuring | Higher scheduler overhead with no throughput gain | Profile and pick appropriate parallelism |
| Using `CompletableFuture` for unbounded streams | Creates excessive futures and backlog | Use a demand-driven stream protocol |
| Using SQL for arbitrary side effects | Hard to manage retries and transactions | Separate queries from commands/handlers |
| Writing all analytics imperatively | Misses optimizer and relational plans | Use queries/DataFrames where appropriate |
| Treating a dataflow graph as an exactly-once guarantee | External side effects can still repeat | Define transaction/idempotency boundaries |
| Assuming backpressure stops all buffers | Adapters or brokers can still accumulate backlog | Measure every buffer boundary |
| Using one model for every layer | Contracts become muddled | Pick abstractions per boundary |
| Optimizing the graph before defining semantics | May alter ordering or results | Lock down correctness first, then benchmark |

## 21. Model Selection Process

When starting a design, follow these steps:

1. Identify triggers: requests, events, timers, queries, or continuous streams.
2. Identify outputs: synchronous responses, events, streams, tables, or side effects.
3. List dependencies between computations.
4. Determine whether data needs per-key, per-partition, windowed, or ordered processing.
5. Evaluate producer and consumer rates; where is demand/backpressure required?
6. Determine whether queries are relational and delegable to an optimizer.
7. Identify state, checkpoints, retries, and external effects.
8. Choose abstractions per boundary, not necessarily just one model.
9. Write contracts for ordering, delivery, cancellation, errors, and consistency.
10. Measure latency, throughput, memory, shuffle, queues, and operations after deployment.

~~~mermaid
flowchart TD
    A["Define workload and output"] --> B{"Triggered by business event?"}
    B -->|Yes| C["Consider event-driven boundary"]
    B -->|No| D["Choose request, schedule or stream trigger"]
    C --> E{"Continuous flow with variable demand?"}
    D --> E
    E -->|Yes| F["Consider reactive flow control"]
    E -->|No| G["Use suitable synchronous or batch flow"]
    F --> H{"Many data dependencies / stages?"}
    G --> H
    H -->|Yes| I["Model as dataflow graph"]
    H -->|No| J["Keep simpler orchestration"]
    I --> K{"Relational filter/join/aggregate?"}
    J --> K
    K -->|Yes| L["Use declarative query for that part"]
    K -->|No| M["Use explicit operator logic"]
~~~

## 22. Practice Exercise

A retail platform needs to process `OrderCreated`, update inventory, compute revenue per store, and send alerts when one-minute revenue exceeds a threshold.

The system includes:
- A broker emitting `OrderCreated`.
- An Inventory service handling reserve/release.
- Analytics processing millions of events per hour.
- A dashboard querying aggregates by store and window.
- An Alert service sending notifications.
- Downstream systems with variable processing speeds.

Requirements:

1. Choose the model for the boundary between Order service and Inventory service.
2. Explain why event-driven is or is not suitable for inventory commands.
3. Choose how to regulate events from the broker into the analytics consumer.
4. Draw a dataflow graph for parse, validate, enrich, window, and aggregate.
5. Identify which computations can run in parallel.
6. Write an SQL or relational query for revenue by store/window.
7. Explain how a query optimizer might construct a physical plan.
8. Identify where backpressure is needed and where bounded queues are needed.
9. Define delivery, processing, and external effect guarantees.
10. Design idempotency for inventory updates and alert requests.
11. Define semantics for late events and window result updates.
12. Propose metrics to monitor broker lag, demand, queues, stage latency, and query shuffle.
13. Explain when `CompletableFuture` fits better than a stream engine.
14. Draw an architecture combining the models and document the contract at each boundary.

### Reference Hints

- `OrderCreated` is an event; `ReserveInventory` is a command if requiring the consumer to perform an action.
- Inventory updates typically need an idempotency key or transaction keyed by order/line identity.
- A reactive consumer can regulate in-flight events received; broker lag must still be monitored separately.
- A dataflow graph describes analytics processing steps and dependencies between them.
- SQL/DataFrames fit relational aggregations by store and window if the engine supports event-time semantics.
- Late events can produce new panes/updates; sinks must support upserts or revisions.
- The Alert API requires idempotency because retries can send duplicate notifications.
- `CompletableFuture` fits finite fan-out/fan-in within a single request; a stream engine fits large continuous streams with state/windows.
- The hybrid architecture must specify where events are emitted, where demand is controlled, how the graph executes, and how queries are optimized.

## 23. Key Takeaways

- Dataflow describes the graph and dependency relationships between computations.
- Event-driven describes events that trigger actions and inter-component communication.
- Reactive describes responding to changes and regulating flow; Reactive Streams adds demand/backpressure.
- Declarative queries describe desired results; optimizers choose physical plans.
- Event-driven does not automatically guarantee async, parallelism, or backpressure.
- Reactive does not define business computations and does not speed up CPU-bound algorithms.
- A dataflow graph can be generated from a query plan or accept events as inputs.
- SQL/queries can act as an operator within a dataflow pipeline.
- One system can combine all four models across different boundaries.
- Choose based on triggers, dependencies, data shape, latency, throughput, state, consistency, and operability.
- Write clear contracts for ordering, retries, cancellation, backpressure, and external effects before optimizing.
- Use the simplest model that meets requirements; add abstractions only when they solve a concrete problem.

Dataflow, event-driven, reactive, and declarative queries complement one another when placed at the right boundaries. Start from triggers and desired outcomes, identify dependencies and data flow, and then select delivery, regulation, and computation-specification mechanisms for each part. This keeps system semantics clear while leveraging parallelism, streaming, and query optimization.
