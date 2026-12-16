# Equating Dataflow with Reactive, Event-Driven, or Data-Oriented

> **Main idea:** Dataflow, reactive programming, event-driven architecture, and data-oriented design can appear together, yet they describe different aspects. Dataflow focuses on dependency relationships between computations through data; reactive focuses on reacting to changes and propagating signals; event-driven focuses on events triggering handlers; data-oriented focuses on how data is represented, laid out, and transformed. Reactive Streams is also a communication specification with demand and backpressure, not another name for the entire dataflow paradigm. Confusing these concepts easily leads to graphs with unclear dependencies, using queues in place of backpressure, or choosing the wrong abstraction for the problem.

This lesson belongs to the **Common Pitfalls** chapter of the **DATAFLOW_PROGRAMMING** module. The module studies the dataflow programming paradigm, where tasks execute according to data flow and dependency relationships are represented as graphs; it also covers pipelines, stream joining, scheduling, backpressure, distributed processing, and implementations using CompletableFuture or Reactive Streams. This lesson clarifies conceptual boundaries so you can choose the right model, and then shows how to combine them in one system.

## 1. Misconception: Any Asynchronous Data Processing Is Dataflow

A program can be asynchronous without representing a dependency graph. A system can receive events and invoke handlers without a dataflow scheduler. A pipeline can process streams without using Reactive Streams.

The defining feature of dataflow is dependencies expressed via data: a computation can produce a result only when its required inputs are ready. A runtime or scheduler can use that graph to determine which work is eligible to run.

~~~mermaid
flowchart LR
    A["Load customer"] --> C["Build invoice"]
    B["Load orders"] --> C
    C --> D["Persist invoice"]
    C --> E["Send notification"]
~~~

In the graph above, Build invoice depends on both Load customer and Load orders. Persist invoice and Send notification both depend on Build invoice's result, yet can run independently once that result is ready.

A program using callbacks or thread pools does not necessarily have an explicit dependency graph. Conversely, dataflow can be executed synchronously, in batches, as streams, push, or pull. Asynchrony is an execution choice, not the definition of dataflow.

### Learning objectives

After this lesson, you can:

1. Explain dataflow in terms of a dependency graph and data flowing between nodes.
2. Distinguish dataflow from reactive programming and Reactive Streams.
3. Distinguish dataflow from event-driven architecture.
4. Distinguish dataflow from data-oriented design and data-driven behavior.
5. Identify areas of overlap among these models.
6. Choose appropriate abstractions for dependencies, events, streams, and data layout.
7. Avoid treating queues, callbacks, or message brokers as sole proof that a system is dataflow.
8. Combine models while preserving clear semantics and ownership.

## 2. Four Concepts Answer Four Different Questions

| Concept | Primary question | Core abstraction |
| --- | --- | --- |
| **Dataflow programming** | Which data does work depend on, and when are inputs ready to run? | Graph of compute nodes and data edges |
| **Reactive programming** | How does the system react to and propagate changes? | Signals, observables, streams, and operators |
| **Event-driven architecture** | Which events trigger which components? | Events, producers, brokers, and handlers |
| **Data-oriented design** | How should data be represented and laid out for efficient processing? | Schemas, memory layout, batches, and transformations |

These concepts are not mutually exclusive. An event-driven system can process events with a reactive stream; operators in the stream can be scheduled as a dataflow graph; individual operators can use a data-oriented layout to improve cache locality.

The mistake lies in treating a shared trait—such as asynchrony, messages, streams, or data processing—as sufficient to equate all of these models.

## 3. Dataflow: Computation Dependencies Expressed Through Data

In dataflow programming, nodes represent computations or tasks, and edges represent output data used as input to other tasks.

A node can run when:
- All required inputs are ready.
- The node's execution conditions are satisfied.
- Resources and concurrency limits permit.
- The runtime determines the node is eligible under the graph's semantics.

A dataflow graph typically has these characteristics:
- Explicit dependencies between producers and consumers.
- One result can feed multiple downstream nodes.
- Independent branches can run in parallel.
- The runtime can schedule based on readiness and capacity.
- The graph can be static or dynamically expanded depending on the system.

~~~mermaid
flowchart TD
    S["Source"] --> P["Parse"]
    P --> V["Validate"]
    V --> N["Normalize"]
    N --> A["Aggregate"]
    N --> E["Enrich"]
    A --> J["Join results"]
    E --> J
    J --> K["Sink"]
~~~

The graph indicates that Join results needs both Aggregate and Enrich. This is a data dependency, not merely two handlers happening to call each other.

### 3.1. Dataflow does not have to be streaming

A graph can process:
- A finite batch.
- A single request composed of multiple asynchronous tasks.
- A continuous stream.
- A scientific computation graph.
- A distributed pipeline.

Batch vs. streaming describes the form and lifecycle of data. Dataflow describes dependencies between computations via data.

### 3.2. Dataflow does not have to be push

In a push model, the producer pushes data when results are available. In a pull model, the consumer requests data when ready. A runtime can combine both.

Backpressure is often important in streaming or asynchronous pipelines, yet a dependency graph and backpressure are separate concepts: the graph describes computation relationships; backpressure controls the rate or amount of work delivered downstream.

## 4. Reactive Programming: Reacting to Changes

Reactive programming organizes a program around changes to values or sequences of signals. When a source emits a new value, downstream operators can map, filter, combine, or react.

Examples:
- UI updating when state changes.
- Stock tickers emitting new prices.
- Search results updating as a user types.
- An event stream being transformed and combined.
- A service reacting to asynchronous results.

Reactive programming often uses abstractions such as Observable, Publisher, Flux, Mono, or Signal. Specific API names depend on the library.

A reactive pipeline can be represented as an operator graph, so it overlaps with dataflow. Even so, reactive emphasizes change propagation and how subscribers observe sequences of values; dataflow emphasizes computation dependencies and data-readiness conditions.

### 4.1. Reactive does not mean asynchronous

A reactive API can execute synchronously or asynchronously depending on implementation and scheduler. Using callbacks does not automatically make a program reactive; using a reactive API does not guarantee every operation runs on a different thread.

Distinguish clearly:
- **Reactive:** a way to express and propagate changes.
- **Asynchronous:** the caller does not have to wait for the operation to finish on the current call stack.
- **Concurrent:** multiple operations have overlapping execution periods.
- **Parallel:** multiple operations actually execute simultaneously on multiple execution resources.

These concepts are related, not synonymous.

## 5. Reactive Streams Is a Protocol, Not All of Reactive Programming

Reactive Streams defines a contract for asynchronous item transmission with demand control. In Java, the corresponding interfaces live in `java.util.concurrent.Flow` since JDK 9.

Four core interfaces:
- Publisher emits items.
- Subscriber receives items.
- Subscription enables `request(n)` and `cancel()`.
- Processor is both a Subscriber and a Publisher.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(8)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    P-->>S: ... up to demand
    S->>P: request(8)
~~~

Demand tells the Publisher how many items the Subscriber is ready to receive. The Publisher must honor demand per the protocol. This is a backpressure mechanism at the data-transfer boundary.

Reactive Streams does not by itself define an entire reactive architecture, state management, persistence, business event semantics, or graph scheduler. It is a protocol that reactive libraries and dataflow pipelines can use.

### 5.1. Flow API and SubmissionPublisher

Flow is the interface API in the JDK. SubmissionPublisher is an asynchronous publisher implementation with per-subscriber buffers. Reactor and RxJava provide richer abstractions and operators, with their own semantics by API and version.

You should not claim that every reactive library is just a wrapper around SubmissionPublisher, or that every stream shares the same semantics for errors, schedulers, fusion, and backpressure.

## 6. Event-Driven Architecture: Events Trigger Handlers

In event-driven architecture, a producer emits an event to announce that something happened. Consumers subscribe to events and run corresponding handlers.

Examples:
- OrderPlaced triggers reserving inventory.
- PaymentCaptured triggers issuing a receipt.
- ShipmentDispatched triggers sending a notification.
- CustomerUpdated triggers updating a search index.

~~~mermaid
flowchart LR
    O["Order service"] --> B["Event broker"]
    B --> I["Inventory handler"]
    B --> N["Notification handler"]
    B --> A["Analytics handler"]
~~~

An event broker distributes events to consumers. Each consumer can process independently, per the platform's subscription or consumer group model.

### 6.1. Event-driven does not automatically describe the full dependency graph

The OrderPlaced event can trigger multiple handlers, yet the dependency graph behind each handler may remain implicit. One handler might sequentially call three services, or build an internal dataflow graph.

Event-driven answers "what happened and who reacts?". Dataflow answers "which task needs which task's result?".

### 6.2. An event is not necessarily a command

- **Event:** announces a fact that already occurred, usually phrased in the past tense such as OrderPlaced.
- **Command:** requests an action such as ReserveInventory.
- **Message:** an umbrella term for data sent between components.

Confusing events with commands can blur ownership and cause consumers to treat a message as a mandatory instruction when its actual semantics are merely informational.

### 6.3. Event-driven does not guarantee ordering or exactly-once

Ordering, delivery guarantees, replay, and deduplication depend on the broker, partition keys, consumers, and sinks. Do not infer exactly-once simply from using an event broker.

Consumers need idempotency, retry policies, and duplicate handling according to the system contract.

## 7. Data-Oriented Design: Prioritizing How Data Is Organized

Data-oriented design focuses on data structures and access patterns to suit workloads and hardware. Typical goals are improving locality, reducing allocations, increasing cache efficiency, and processing in batches.

For instance, instead of building a large object graph with many pointers and calling methods on each object, a workload might use compact structures, primitive arrays, or columnar layouts to process one field across many records.

~~~java
record OrderLine(
    int productCode,
    int quantity,
    long unitPriceCents
) {}

long totalCents(List<OrderLine> lines) {
    long total = 0L;

    for (OrderLine line : lines) {
        total += (long) line.quantity() * line.unitPriceCents();
    }

    return total;
}
~~~

This example can still sit inside a dataflow node, a reactive operator, or an event handler. How data is organized does not by itself decide the dependency graph or how events trigger the program.

### 7.1. Data-oriented does not mean dataflow

Data-oriented design answers:
- In what structure is the data stored?
- Does access have good locality?
- Can it be batched or vectorized?
- Are allocations and object indirection excessive?
- Does the schema fit the computations?

Dataflow answers:
- Which computation depends on which output?
- Which nodes can run in parallel?
- Which results must be routed to which nodes?
- When is a node eligible to execute?

The two approaches complement each other at different layers.

## 8. Data-Driven Behavior Also Does Not Mean Dataflow

The term data-driven is often used for designs where behavior is determined by data, configuration, or rules rather than hardcoded logic.

Examples:
- A configuration table determining fraud thresholds.
- A rule engine choosing processing steps by order type.
- A feature flag toggling a branch.
- A workflow engine reading workflow definitions from a database.

A data-driven system can change behavior based on configuration without having a dataflow dependency graph. Conversely, a dataflow graph can be statically defined in code without being data-driven.

If configuration dynamically generates a graph, the system has both characteristics. Name each part accurately instead of using "data-driven" as a synonym for dataflow.

## 9. Direct Comparison on the Same Problem

Suppose an order-processing system needs to:
1. Check customer information.
2. Check inventory.
3. Calculate total price.
4. Persist the order.
5. Send a notification.

| Perspective | Design focus |
| --- | --- |
| Dataflow | Specifies that calculating total needs customer and inventory; persisting needs valid results; notification depends on persistence outcome |
| Reactive | Reacts as async results or streams change; combines results to produce a summary |
| Event-driven | OrderPlaced or OrderConfirmed triggers inventory, billing, and notification handlers |
| Data-oriented | Chooses schemas, layouts, and batching to calculate totals and check stock efficiently |
| Data-driven | Rules/configuration determine checks, thresholds, and workflow branches |

The same system can employ all five perspectives. When describing architecture, state clearly whether you are talking about dependencies, change propagation, event triggers, data layout, or rule-driven behavior.

## 10. Dataflow Example Using CompletableFuture

CompletableFuture fits expressing dependencies between individual asynchronous results. For example, two tasks reading customer and orders can run independently; the invoice-building step waits for both to complete.

~~~java
Executor executor = Executors.newFixedThreadPool(8);

CompletableFuture<Customer> customerFuture =
    CompletableFuture.supplyAsync(
        () -> loadCustomer(customerId),
        executor
    );

CompletableFuture<List<Order>> ordersFuture =
    CompletableFuture.supplyAsync(
        () -> loadOrders(customerId),
        executor
    );

CompletableFuture<Invoice> invoiceFuture =
    customerFuture.thenCombine(
        ordersFuture,
        this::buildInvoice
    );

CompletableFuture<Receipt> receiptFuture =
    invoiceFuture.thenCompose(this::persistInvoiceAsync);

CompletableFuture<Void> notificationFuture =
    invoiceFuture.thenCompose(this::sendNotificationAsync);
~~~

Dependency graph:

~~~mermaid
flowchart LR
    C["loadCustomer"] --> I["buildInvoice"]
    O["loadOrders"] --> I
    I --> P["persistInvoice"]
    I --> N["sendNotification"]
~~~

This is dataflow driven by completion result dependencies. CompletableFuture is an abstraction for a single future completion result, not a continuous stream and not a Reactive Streams Publisher.

### 10.1. Notes

- thenCombine waits for both input futures to complete normally before applying the combiner function.
- thenCompose chains a future created from the preceding result, avoiding nested futures.
- thenAccept creates a stage dependent on a result without producing a useful output value.
- Async methods without an explicit executor may use the default executor, typically the common pool in common cases.
- If persist or notify performs blocking I/O, choose an appropriate executor and bound concurrency.
- Future completion does not automatically guarantee side effects run only once.

The example illustrates dependencies. In production code, handle exceptions, timeouts, cancellation, and ensure notifications have correct semantics if persistence fails.

## 11. Reactive Stream Example Using Flow

Flow fits situations requiring demand-driven transmission of multiple elements. For example, a subscriber requests a batch, processes each item, and then requests more.

~~~java
final class BatchSubscriber
        implements Flow.Subscriber<OrderEvent> {

    private static final int BATCH_SIZE = 32;

    private Flow.Subscription subscription;
    private int remaining = BATCH_SIZE;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onNext(OrderEvent event) {
        process(event);

        remaining--;
        if (remaining == 0) {
            remaining = BATCH_SIZE;
            subscription.request(BATCH_SIZE);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
~~~

The example assumes process executes synchronously and does not throw exceptions. If process only enqueues an async task and returns, demand may be replenished before the work actually finishes. In that case, in-flight capacity must be managed.

Flow describes a stream protocol. Operators from a reactive library can form a stream-processing graph, yet a single Subscriber should not be equated with a full dataflow runtime.

## 12. Event-Driven Example

An event handler can be registered by event type:

~~~java
eventBus.subscribe(OrderPlaced.class, event -> {
    reserveInventory(event);
});

eventBus.subscribe(PaymentCaptured.class, event -> {
    issueReceipt(event);
});

eventBus.subscribe(ShipmentDispatched.class, event -> {
    notifyCustomer(event);
});
~~~

This is a conceptual example; the event bus API depends on the library or broker used.

An event handler runs when the corresponding event arrives. The causal relationship between OrderPlaced and PaymentCaptured may be enforced by a workflow or another service, but it is not inherently visible in handler registration code.

If coordinating multiple steps with complex dependencies is needed, a workflow or dataflow graph can be modeled behind the event handler.

## 13. An Architecture Can Combine All Three

Example telemetry system:
1. A broker emits MeasurementReceived events.
2. An event-driven consumer receives the event.
3. A reactive stream filters, maps, and windows the data.
4. A dataflow graph combines calibration results and measurements to compute metrics.
5. A data-oriented layout groups data into batches to reduce allocations.
6. A sink writes aggregates and alerts.

~~~mermaid
flowchart LR
    B["Event broker"] --> H["Event handler"]
    H --> R["Reactive stream"]
    R --> G["Dataflow graph"]
    G --> D["Data-oriented batch transform"]
    D --> S["Storage / alert sink"]
~~~

There is no need to force every layer under a single label. Choose the abstraction matching the problem that layer solves.

## 14. Dataflow Graphs and Event Graphs Are Not Identical

An event graph typically describes event emit/receive relationships or broker topology. A dataflow graph describes data relationships between computations.

An event can trigger a node in a dataflow graph, yet an event graph does not necessarily contain the internal computation dependencies inside each consumer.

Example:
- Event OrderPlaced is delivered to two consumers.
- The inventory consumer loads policy, checks stock, and reserves items.
- The analytics consumer parses the event, enriches it, and aggregates by window.

Broker topology shows who receives events. The graph inside each consumer shows which computation depends on which result.

## 15. Dataflow Graphs and Call Graphs Also Differ

A call graph shows which function calls which function in a program. A dataflow graph shows which data moves from one computation to another.

One function can call another sequentially without creating an explicit dependency graph. A dataflow node can be scheduled by a runtime independently of the original call stack.

In distributed pipelines, a logical graph can be optimized into a physical execution plan with fusion, shuffles, and partitions. It does not necessarily resemble the code's call graph.

## 16. Common Misconceptions

### 16.1. "Having callbacks means it is reactive"

A callback is merely a mechanism to invoke code when a condition occurs. Reactive also entails abstractions and semantics for change, composition, lifecycle, and error propagation.

### 16.2. "Having a message broker means it is dataflow"

A broker delivers messages/events. Without describing dependencies between computations, that is not yet evidence of dataflow programming.

### 16.3. "Using CompletableFuture is Reactive Streams"

CompletableFuture represents a single completion result; Reactive Streams represents demand-controlled transmission of an element sequence. Both abstractions solve different problems.

### 16.4. "Having a stream guarantees backpressure"

A stream API may buffer or enqueue unboundedly. Only when the contract and implementation propagate demand/bound capacity properly does backpressure actually protect downstream.

### 16.5. "Reactive is always faster than synchronous"

Reactive can reduce thread blocking and aid concurrency, yet it still incurs scheduler, queue, context-propagation, and allocation overhead. Small or CPU-bound workloads may not be faster.

### 16.6. "Data-oriented means everything must use arrays"

Data-oriented design chooses layout based on access patterns. Arrays, columnar layouts, struct-of-arrays, or objects all have trade-offs. No single data structure is optimal for every workload.

### 16.7. "Event-driven automatically guarantees loose coupling"

A broker removes direct coupling, yet schemas, event ownership, ordering, retries, and consumer dependencies can still create tight coupling.

### 16.8. "Dataflow always runs in parallel"

A graph represents opportunities for parallelism. The runtime is still constrained by dependencies, resources, schedulers, backpressure, hot keys, and downstream capacity.

## 17. How to Choose an Abstraction

| Need | Abstraction to consider |
| --- | --- |
| A task depending on multiple asynchronous results | CompletableFuture or task graph |
| Continuous event sequence, transform, and combine | Reactive stream |
| Producer and consumer communicating via events/messages | Event-driven architecture and broker |
| Optimizing layout, locality, and batching | Data-oriented design |
| Distributed computation by dependency graph | Dataflow engine/framework |
| Workflow with steps, retries, compensation, and approvals | Workflow engine or orchestration |
| Configuration/rules determining behavior | Data-driven design/rule engine |

This is a starting point, not an absolute rule. One system may require several abstractions at once.

## 18. Design Questions Before Choosing a Model

Before picking a framework, answer:

1. Is the data a single result or a continuous stream of events?
2. Which steps' results does a task depend on?
3. Must multiple inputs be awaited before computing?
4. Is the message a fact that happened or a command requesting action?
5. How many items can downstream process at once?
6. Do you need backpressure, bounded queues, or a durable backlog?
7. Do you need replay, ordering, deduplication, or event-time windows?
8. Does the data need a layout optimized for batching/cache/vectorization?
9. Who owns retries, timeouts, cancellation, and side effects?
10. At which layer do you need observability: dependency graph, event flow, or resource layout?

These answers prevent choosing technology just because its name contains reactive, stream, or data.

## 19. Testing Different Models

Each abstraction has its own contract to test.

| Model | Critical tests |
| --- | --- |
| Dataflow | Dependency readiness, parallel branches, failure propagation, and graph outputs |
| Reactive | Operator composition, demand, cancellation, errors, and backpressure |
| Event-driven | Delivery, duplicates, ordering, replay, idempotency, and consumer failures |
| Data-oriented | Correctness, allocations, locality, batch sizes, and benchmarks |
| Data-driven | Rule/config validation, versioning, and behavior per config input |

Do not use a single throughput test to prove every property. For example, Reactive Streams tests must check demand; event-driven tests must check duplicates/replay; dataflow tests must check node dependencies and failures.

## 20. Diagnostic Guide When Concepts Are Mixed Up

During design review, ask:

- If you remove the message broker, is the computation dependency graph still clear?
- If you swap the stream library, do event-time or demand semantics change?
- If you change the data layout, do graph dependencies change?
- If the producer emits events faster than the consumer, where does the system bound load?
- If one input fails, which downstream nodes are affected?
- If an event is delivered twice, who is responsible for deduplication?
- If a node has two inputs, what condition gives the node sufficient data to run?

If the answers are unclear, the architecture is mixing multiple responsibilities into one abstraction and needs separated contracts.

## 21. Process from Concepts to Design

1. **Define the data unit:** record, event, batch, or result.
2. **Draw the dependency graph:** which node needs which node's output.
3. **Define event boundaries:** which events trigger workflows or consumers.
4. **Choose propagation models:** synchronous, future, stream, or message.
5. **Set capacity:** demand, queues, concurrency, and in-flight limits.
6. **Define lifecycle:** completion, cancellation, retries, and cleanup.
7. **Choose data layout:** schemas, immutable records, batches, or columnar.
8. **Define delivery semantics:** ordering, replay, duplicates, and durability.
9. **Write contract tests:** dependencies, demand, event delivery, and data correctness.
10. **Measure workload:** latency, throughput, memory, and queue growth.
11. **Document abstraction boundaries:** which parts are dataflow, reactive, event-driven, or data-oriented.

## 22. Practice Exercise: Classifying an Order-Processing System

A system has the following components:
- An API receives OrderPlaced.
- A broker dispatches the event to inventory and analytics.
- Inventory reads policy and stock in parallel and then decides on reservation.
- Analytics processes the event stream in 5-minute windows.
- A reactive branch sends notifications when order state changes.
- Total-amount calculations run over OrderLine batches.
- A rule table decides fraud-check thresholds.

Answer:

1. Which components are event-driven?
2. Which parts exhibit dataflow dependencies?
3. Which reactive abstraction can the analytics windowed stream use?
4. Which boundary does Reactive Streams demand protect?
5. Why does CompletableFuture fit the two policy and stock read tasks?
6. How do OrderLine batches and data layout relate to data-oriented design?
7. Where does the rule table make the system data-driven?
8. Does the broker by itself describe dependencies inside the inventory handler?
9. If the notification consumer is slow, where must queues or demand be bounded?
10. When OrderPlaced is replayed, which components need idempotency?
11. Which tests prove each contract?
12. How do you draw an architecture diagram without lumping everything under one "reactive dataflow" label?

<details>
<summary>Suggested Solution</summary>

The API and broker form the event-driven boundary. Inside the inventory handler, loading policy and stock can be two independent dataflow nodes; the reserve decision depends on both results. Analytics is windowed stream processing and can use reactive operators; Reactive Streams demand controls how many events are emitted to subscribers. CompletableFuture fits combining two single asynchronous results. OrderLine batches and layout choices for efficient summation belong to data-oriented design. The rule table makes fraud decisions data-driven. The broker only describes emitting/receiving events; it does not represent dependencies inside the handler.

Notifications need a bounded queue or demand/in-flight limits. Inventory reservation and other side effects need idempotency keyed by order ID/event ID. Test dataflow readiness/failure, stream demand/windows, event duplicates/replay, data layout performance, and rule versioning separately. The diagram should show event boundaries, dependency graphs, stream operators, and data representations separately, connected through explicit contracts.

</details>

### Self-check questions

1. **What does dataflow focus on?** Dependencies between computations through data.
2. **What does reactive programming focus on?** Reacting to and propagating changes/signals.
3. **What does Reactive Streams define?** A Publisher/Subscriber/Subscription protocol with demand and backpressure.
4. **What does event-driven architecture focus on?** Events triggering consumers/handlers.
5. **What does data-oriented design focus on?** Data structures, layout, and access patterns.
6. **What is data-driven behavior?** Behavior determined by data/config/rules.
7. **Is CompletableFuture a stream?** No; it represents a single completion result.
8. **Does having a broker mean there is a dataflow graph?** No; a broker does not automatically describe computation dependencies.
9. **Does having a stream mean backpressure is guaranteed?** No; actual demand propagation and buffers must be checked.
10. **Can a system combine these models?** Yes, provided each layer's boundaries and contracts are clear.

## 23. Terms to Remember

| Term | Meaning |
| --- | --- |
| **Dataflow programming** | Programming around a dependency graph between computations |
| **Dependency graph** | A graph representing dependency relationships |
| **Reactive programming** | Programming that reacts to changes and propagates signals |
| **Reactive Streams** | Asynchronous item-transfer protocol with demand |
| **Publisher** | Component that emits items |
| **Subscriber** | Component that receives items |
| **Subscription** | Contract for requesting and cancelling |
| **Backpressure** | Throttling upstream according to downstream capacity |
| **Event-driven architecture** | Architecture in which events trigger handlers |
| **Event** | Notification that something has happened |
| **Command** | Request for an action |
| **Data-oriented design** | Design focused on data representation and access |
| **Data-driven design** | Behavior driven by data or configuration |
| **CompletableFuture** | Abstraction for a future completion result |
| **Stream operator** | Transformation over a sequence of items |
| **Data locality** | Degree to which related data resides close together in memory |
| **Idempotency** | Repeated processing without causing erroneous side effects |

## 24. Conclusion

Dataflow, reactive, event-driven, data-oriented, and data-driven can be combined within one architecture, yet each concept answers a different question. Dataflow expresses computation dependencies; reactive expresses change propagation; Reactive Streams specifies demand when transferring items; event-driven organizes producers and handlers around events; data-oriented optimizes how data is represented and accessed; data-driven decides behavior via data or rules.

When designing, draw the dependency graph separately, define event boundaries, pick a stream protocol when demand/backpressure is needed, and optimize data layout for the workload. Do not infer semantics from a framework name or from having callbacks, a broker, or a stream. Naming abstractions accurately clarifies where responsibility lies for dependencies, ordering, retries, cancellation, capacity, and pipeline correctness.
