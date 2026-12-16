# Relationships with Functional Programming, Actors, and Message Passing

## 1. Four Concepts at Different Layers

Dataflow Programming, Functional Programming, the Actor Model, and Message Passing often appear together in asynchronous processing systems. They can complement one another, yet they describe different aspects of a program.

- **Dataflow Programming** describes data and dependency relationships between processing steps. A step can run once its required inputs are ready.
- **Functional Programming** describes how to build computations using functions, favoring pure functions, immutable data, and composition.
- **Actor Model** describes how concurrent components are organized: each actor owns private state, receives messages, and processes them sequentially within that actor's scope.
- **Message Passing** describes how components exchange data or signals via messages. It is a communication mechanism that can be used in actors, distributed services, or pipelines.

Because they operate at different layers, a system can use pure functions inside Dataflow operators, implement stateful operators using actors, and pass records between workers via message passing.

```mermaid
flowchart TB
    F["Functional style<br/>How transformations are written"]
    D["Dataflow model<br/>How dependencies are represented"]
    A["Actor model<br/>How concurrent state is owned"]
    M["Message passing<br/>How components communicate"]
    F --> D
    M --> A
    M --> D
    A --> D
```

Do not treat these four concepts as four directly competing frameworks. When choosing an architecture, first identify the problem you need to solve: computation composition, dependency graphs, concurrent state management, or inter-component communication.

## 2. Dataflow Programming Is a Data-Dependency Model

In Dataflow, a program is represented by processing nodes and edges carrying data or dependencies. A node can be activated when the inputs specified by its firing rule are ready.

Example pipeline:

```mermaid
flowchart LR
    S["Sensor source"] --> N["Normalize"]
    N --> V["Validate"]
    V --> K["Group by device"]
    K --> A["Aggregate"]
    A --> O["Store / alert"]
```

Characteristics:

- Edges represent data or dependency relationships.
- Multiple independent nodes can run in parallel.
- Execution order is constrained by dependencies, not necessarily by line order in code.
- A graph can contain stateless or stateful nodes.
- The runtime can schedule, partition, transfer data, and recover work.

Dataflow focuses on the question: *Which step needs which result, and when can that step run?*

### 2.1. Partial Order

If A and B do not depend on each other, the runtime can execute A and B in any order or concurrently. If C needs the results of both A and B, C runs only when both dependencies are ready.

Thus, Dataflow typically defines a partial order. It does not automatically impose a global order on all records.

### 2.2. Nodes Can Use Multiple Programming Styles

A node can call a pure function, update state, send a message, or invoke a remote service. Dataflow describes the node's position and dependencies; the code inside the node can follow Functional, Actor, or imperative style.

## 3. Functional Programming Focuses on Transformations

Functional Programming constructs programs by combining functions. This style favors:

- Pure functions: the same input produces the same output with no observable side effects.
- Immutable data.
- Composition: combining small functions into larger computations.
- Referential transparency: a function call can be replaced with its result without changing semantics.
- Side effects confined to boundaries.

Example:

```java
record Reading(String deviceId, double celsius, long eventTime) {}
record NormalizedReading(
        String deviceId,
        double fahrenheit,
        long eventTime) {}

static NormalizedReading toFahrenheit(Reading reading) {
    double value = reading.celsius() * 9.0 / 5.0 + 32.0;
    return new NormalizedReading(
            reading.deviceId(), value, reading.eventTime());
}

static boolean isValid(NormalizedReading reading) {
    return Double.isFinite(reading.fahrenheit())
            && reading.fahrenheit() >= -100.0
            && reading.fahrenheit() <= 300.0;
}
```

These two functions do not read a database, mutate input objects, or send messages. They are easy to unit test independently.

### 3.1. Functional Composition

Functions can be composed:

```java
Function<Reading, NormalizedReading> normalize =
        reading -> toFahrenheit(reading);

Predicate<NormalizedReading> valid =
        reading -> isValid(reading);

List<NormalizedReading> output = readings.stream()
        .map(normalize)
        .filter(valid)
        .toList();
```

The stream in this example processes a finite collection. It is not synonymous with a distributed Dataflow runtime. However, separating transformations into small functions allows logic to be reused inside operators of a larger pipeline.

### 3.2. Referential Transparency and Testing

With pure functions, outputs can be verified against concrete inputs without spinning up a broker, database, or scheduler. This lowers the cost of debugging transformation logic.

### 3.3. When Is a Function No Longer Pure?

A function that reads the system clock, a random generator, mutable global state, or calls a remote API produces results depending on the environment. Pass such dependencies as explicit inputs or place side effects at boundaries so the core remains easy to test.

## 4. Functional Programming Integrates Naturally with Dataflow

A dataflow graph represents dependencies; functional operators are how logic inside nodes is written. Operations like `map`, `filter`, `flatMap`, `fold`, and `reduce` fit pipelines well.

| Dataflow Operation | Functional Idea | Example |
| --- | --- | --- |
| Map | Function application | Convert Celsius to Fahrenheit. |
| Filter | Predicate | Drop readings outside valid range. |
| FlatMap | Function returning multiple values | Split a batch into individual records. |
| Reduce / fold | Combining values | Sum values by key. |
| Join | Combining multiple inputs | Join orders with customer profiles. |
| Branch | One value feeding multiple computations | Compute alerts and archive storage. |

### 4.1. Benefits of Pure Operators

- Easy to unit test.
- Can be retried with the same input without repeating side effects.
- Reusable logic.
- Easy to compare outputs across operator versions.
- Opportunities for optimization or parallel execution when semantics permit.

### 4.2. Not Every Operator Is Pure

Operators that update state, send emails, or write to a database have side effects. These operations need idempotency, transactions, or appropriate commit mechanisms. Never assume a runtime can re-run an arbitrary function without affecting external systems.

### 4.3. Immutability and Cost

Immutable data avoids races caused by multiple nodes mutating the same object. However, copying large objects has a cost. You can use immutable records, persistent data structures, or explicit ownership; measure performance rather than deep-copying every payload by default.

## 5. The Actor Model Focuses on State and Concurrency

An actor is a concurrent entity with:

- Private state owned by the actor.
- A mailbox receiving messages.
- Rules for handling messages.
- Ability to send messages to other actors.
- Ability to spawn child actors or change behavior according to the runtime model.

An actor typically processes one message at a time in the order of its mailbox. Because state is updated only by that actor, multiple threads do not mutate internal state directly.

```mermaid
flowchart LR
    P1["Producer A"] --> M["Mailbox"]
    P2["Producer B"] --> M
    M --> A["Actor"]
    A --> S["Private state"]
    A --> O["Output message"]
```

Actors answer the question: *Who owns this state, and how are concurrent operations serialized?*

### 5.1. Encapsulation of State

Instead of letting multiple threads mutate a `HashMap`, one actor owns that map and receives commands like `AddReading`, `Reset`, or `GetSummary`. Commands are handled within the actor loop.

### 5.2. Mailbox and Serialization

The mailbox holds pending messages. The actor consumes one message at a time and updates state sequentially. This reduces the need for locks on the actor's private state.

This does not mean the entire system runs on a single thread. Many independent actors can process concurrently.

### 5.3. Actors Do Not Automatically Guarantee Global Order

The order between messages from multiple producers may be nondeterministic if they send concurrently. Some runtimes guarantee sender-to-recipient ordering under specific conditions, but global order should not be inferred from a mailbox.

### 5.4. Actors Do Not Automatically Guarantee Exactly-Once

Messages can be redelivered, lost, or processed multiple times depending on transport and runtime. If a command has side effects, an idempotency key, deduplication, or an appropriate transaction is required.

## 6. Message Passing Is a Communication Mechanism

Message Passing allows components to exchange information without directly sharing memory. A message can be:

- A command requesting an action.
- An event notifying that something happened.
- A query requesting information.
- A data record in a stream.
- A control signal such as stop, cancel, or barrier.

Message Passing can be used in:

- Actor-to-actor communication.
- Service-to-service RPC or asynchronous messaging.
- Producer/consumer pipelines.
- Broker-based event streaming.
- The control plane of a dataflow engine.

Message Passing answers the question: *How do components exchange information across boundaries?*

### 6.1. Commands and Events

A command expresses intent, e.g., `ReserveInventory`. An event expresses something that has happened, e.g., `InventoryReserved`. Distinguishing the two prevents consumers from treating an event notification as an unconfirmed mandatory directive.

### 6.2. Point-to-Point and Publish/Subscribe

- Point-to-point: a message is delivered to one consumer in a queue/group according to system semantics.
- Publish/subscribe: an event can be distributed to multiple subscribers.
- Request/reply: a request message and a corresponding response.

### 6.3. Message Contracts

Messages need schemas/versions, identity, correlation IDs, timestamps, and compatibility rules. Producers and consumers should not depend on field ordering or unversioned internal classes.

## 7. Distinguishing the Four Models

| Aspect | Dataflow | Functional | Actor | Message Passing |
| --- | --- | --- | --- | --- |
| Focus | Dependency graphs and data availability. | Functions and transformations. | State ownership and concurrency. | Communication via messages. |
| Primary Unit | Node/operator and edge. | Function/value. | Actor/mailbox/message handler. | Message and endpoint. |
| State | Can be stateless or stateful. | Prefers immutable, explicit state. | Actor owns private state. | Does not dictate state ownership. |
| Execution | By dependency/firing rules. | By composition and evaluation. | When actor receives a message. | By delivery/consumer semantics. |
| Parallelism | Independent nodes/partitions. | Pure functions can run in parallel. | Multiple actors run concurrently. | Multiple messages can be processed concurrently. |
| Ordering | Usually partial order by dependencies. | Does not define global order on its own. | Sequential within one actor per mailbox semantics. | Depends on transport and contract. |
| Failure | Retries, checkpoints, operator recovery. | Exceptions and error values. | Supervision/restart depending on runtime. | Redelivery, DLQ, timeout depending on transport. |
| Backpressure | Edges/buffers/demand depending on runtime. | Not provided inherently. | Mailbox can be bounded or unbounded. | Queues, credits, flow control depending on transport. |

## 8. Example of a System Combining All Four

Consider a telemetry system receiving data from thousands of devices.

1. Message Passing moves sensor events from gateways into a broker.
2. The Dataflow runtime reads the stream, partitions by device ID, and builds the processing graph.
3. Functional operators normalize units, validate value ranges, and extract features.
4. Actors or keyed state processors own the rolling-average state for each device.
5. The Dataflow graph joins results with alert thresholds and writes to a database or emits alert events.

```mermaid
flowchart LR
    G["Gateway"] -->|"message"| B["Broker"]
    B --> D["Dataflow source"]
    D --> N["Pure normalize"]
    N --> V["Pure validate"]
    V --> K["Key by device"]
    K --> A["Device actor / keyed state"]
    A --> J["Join with alert policy"]
    J --> S["Storage"]
    J --> E["Alert event"]
```

Each layer has distinct responsibilities:

- Broker/message protocol manages communication and delivery.
- Dataflow manages the graph, partitioning, and dependencies.
- Functional code handles independently testable transformations.
- Actor/keyed state manages per-device state and serializes updates by key.

In a specific engine, keyed state can be implemented by an operator runtime rather than an actor framework. What matters is that state ownership and concurrent execution semantics are clearly defined.

## 9. Java Example: Functional Transformations

First, write normalization and validation logic as pure functions:

```java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

record SensorReading(String deviceId, double celsius, long eventTime) {}
record NormalizedReading(
        String deviceId, double fahrenheit, long eventTime) {}

final class ReadingFunctions {
    static NormalizedReading normalize(SensorReading input) {
        return new NormalizedReading(
                input.deviceId(),
                input.celsius() * 9.0 / 5.0 + 32.0,
                input.eventTime());
    }

    static boolean valid(NormalizedReading reading) {
        return Double.isFinite(reading.fahrenheit())
                && reading.fahrenheit() >= -100
                && reading.fahrenheit() <= 300;
    }

    static List<NormalizedReading> process(
            List<SensorReading> input) {
        Function<SensorReading, NormalizedReading> normalize =
                ReadingFunctions::normalize;
        Predicate<NormalizedReading> valid =
                ReadingFunctions::valid;

        return input.stream()
                .map(normalize)
                .filter(valid)
                .toList();
    }
}
```

This code processes a collection within one process. If moved to a Dataflow runtime, the exact same `normalize` and `valid` logic can be placed inside map/filter operators without changing transformation semantics.

## 10. Java Example: Dataflow Dependencies with CompletableFuture

`CompletableFuture` expresses dependencies between asynchronous results. For example, two independent services are called in parallel; the aggregation step runs only after both complete.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Customer(String id, int discountPercent) {}
record Quote(String sku, long unitPrice) {}
record CheckoutInput(Customer customer, Quote quote) {}

static CompletableFuture<CheckoutInput> loadCheckout(
        String customerId,
        String sku,
        Executor ioExecutor) {
    CompletableFuture<Customer> customerFuture =
            CompletableFuture.supplyAsync(
                    () -> loadCustomer(customerId), ioExecutor);

    CompletableFuture<Quote> quoteFuture =
            CompletableFuture.supplyAsync(
                    () -> loadQuote(sku), ioExecutor);

    return customerFuture.thenCombine(
            quoteFuture, CheckoutInput::new);
}
```

Here:

- The two futures represent two independent branches.
- `thenCombine` describes the dependency of the fan-in step.
- No actor is needed to express a simple dependency graph.
- `loadCustomer` and `loadQuote` perform I/O side effects, so they are not pure functions.

`CompletableFuture` is an abstraction for asynchronous completion/dependencies in Java. It does not automatically provide a broker, durable mailbox, or distributed checkpoints.

## 11. Java Example: Actor with Mailbox and Private State

A simple actor can be illustrated with a bounded mailbox and a thread processing messages sequentially. The example below is not a complete actor framework, but demonstrates the principle of state ownership.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

record DeviceReading(String deviceId, double value) {}

sealed interface DeviceMessage permits ReadingMessage, StopMessage {}
record ReadingMessage(DeviceReading reading) implements DeviceMessage {}
record StopMessage() implements DeviceMessage {}

final class DeviceActor implements AutoCloseable {
    private final BlockingQueue<DeviceMessage> mailbox =
            new ArrayBlockingQueue<>(100);
    private final Thread worker;

    // Only the actor thread reads or updates these fields.
    private long count;
    private double sum;

    DeviceActor(String deviceId) {
        worker = new Thread(
                () -> runLoop(deviceId),
                "device-actor-" + deviceId);
        worker.start();
    }

    void tell(DeviceMessage message) throws InterruptedException {
        // Bounded mailbox: producer waits when capacity is exhausted.
        mailbox.put(message);
    }

    private void runLoop(String deviceId) {
        try {
            while (true) {
                DeviceMessage message = mailbox.take();
                if (message instanceof StopMessage) {
                    return;
                }
                if (message instanceof ReadingMessage readingMessage) {
                    DeviceReading reading = readingMessage.reading();
                    if (!deviceId.equals(reading.deviceId())) {
                        continue;
                    }
                    count++;
                    sum += reading.value();
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    @Override
    public void close() throws InterruptedException {
        mailbox.put(new StopMessage());
        worker.join();
    }
}
```

### 11.1. What Makes This Example Actor-Like?

- `DeviceActor` owns `count` and `sum`.
- Producers send `DeviceMessage` through the mailbox.
- Only the worker thread updates state.
- The mailbox has a capacity of 100, creating backpressure by blocking producers when full.
- `StopMessage` is a control message terminating the actor loop.

In production, an actor should not expose state through getters called directly from other threads. Actors typically receive query messages and send summaries/replies so that state reads also occur on the actor thread. The example also assumes a router sends only readings for the matching device to the corresponding actor's mailbox.

### 11.2. Limitations of the Sample Mailbox

The example uses one thread and one mailbox per actor. Systems with many devices must manage actor lifecycle, routing, supervision, bounded capacity, shutdown, and fairness. Concurrent sends from multiple producers also do not establish a stable business global order without a sequence or partition key.

## 12. Message Passing and Delivery Semantics

Message Passing only describes the communication mechanism. Reliability depends on transport, persistence, acknowledgments, and retry policies.

| Delivery Semantics | Meaning | Risks / Requirements |
| --- | --- | --- |
| At-most-once | Messages are not redelivered; may be lost. | Suitable when losing an event is acceptable. |
| At-least-once | Messages are redelivered until acknowledged per policy. | Consumers need idempotency/deduplication. |
| Exactly-once processing/effect | System guarantees results are not applied twice within a defined scope. | Requires transactions, checkpoints, sink semantics, and clear scope. |

Never advertise exactly-once merely because a transport supports acknowledgments. Specify clearly which sources, processing state, broker transactions, and sinks the guarantee covers.

### 12.1. Idempotency

An idempotent handler can receive the same command/event multiple times while yielding a business outcome equivalent to processing it once. Use an event ID or idempotency key to deduplicate.

### 12.2. Correlation and Causation

A Correlation ID links messages belonging to the same business flow. A Causation ID identifies the event that directly produced the current message. They aid tracing, but do not provide delivery guarantees on their own.

### 12.3. Dead-Letter Queue

Messages that cannot be processed after the retry policy can be routed to a DLQ. The DLQ should retain the failure reason, attempt count, source position, and metadata for investigation/replay.

## 13. Ordering and Consistency

Each model expresses ordering differently:

- Dataflow: dependencies create a partial order; independent branches may finish in any order.
- Functional: pure functions produce deterministic outputs for inputs, but do not define scheduling order.
- Actor: one actor's state is processed sequentially per mailbox semantics; across actors there is no default global order.
- Message Passing: order depends on transport, partitions, senders, routing, and consumer concurrency.

### 13.1. Per-Key Ordering

If ordering per customer/device/order is needed, partition or route messages by key so events for the same key go through a single state owner. Sequence numbers/versions are still needed if multiple producers can send concurrently.

### 13.2. Global Ordering Has a Cost

Global ordering usually requires a coordinator, sequencer, or single partition. This can limit parallelism and throughput. Require global ordering only when business rules genuinely demand it.

### 13.3. Determinism

Pure functions make transformations deterministic. Yet the overall pipeline can still be nondeterministic if it depends on time, races, external services, or completion order. Make clocks, random seeds, and external responses explicit dependencies when replay is needed.

## 14. State Management: Functional, Actor, and Dataflow

State can be managed in several ways:

| Management Approach | Description | Considerations |
| --- | --- | --- |
| Immutable state | Each step produces new state. | Easy to reason about, but may copy frequently. |
| Explicit state transition | Function takes old state and event, returns new state. | Easy to test and replay. |
| Actor-owned state | An actor owns and serializes state updates. | Must manage mailboxes, lifecycle, and recovery. |
| Keyed state in Dataflow | Runtime manages state per key/partition. | Must understand checkpoints, redistribution, and state backends. |
| Shared mutable state | Multiple threads access state simultaneously. | Needs locks/atomics and is prone to contention. |

### 14.1. Pure State Transitions

One way to combine Functional style with stateful Dataflow is to express transitions as functions:

```java
record CounterState(long count, double sum) {}
record CounterEvent(double value) {}

static CounterState apply(
        CounterState current,
        CounterEvent event) {
    return new CounterState(
            current.count() + 1,
            current.sum() + event.value());
}
```

The runtime is responsible for persisting the new state; the transition function remains pure and testable with concrete inputs and states.

### 14.2. Actor State vs. Dataflow Keyed State

A per-device actor and a per-device keyed operator can serve a similar goal: keeping isolated state per device. The difference lies in runtime contracts, scheduling, persistence, partition movement, checkpointing, and supervision.

Do not switch from keyed state to actors solely based on terminology. Compare actual semantics and operational capabilities.

## 15. Scheduling and Parallelism

Functional, Dataflow, and Actor models can all run in parallel, but they divide work differently.

- A Dataflow runtime schedules nodes, tasks, partitions, or operators based on the graph and resources.
- Functional code provides independent computations that can run in parallel if free of side effects and races.
- An Actor runtime schedules actors/message handlers on a dispatcher or executor.
- Message transport can buffer, batch, or distribute messages to consumers.

### 15.1. More Actors Do Not Automatically Increase Throughput

Mailboxes, schedulers, networks, and downstream systems can become bottlenecks. A slow actor accumulates backlog; creating one actor per record can introduce high overhead.

### 15.2. Not Every Functional Operation Is Safe in Parallel

If a function mutates shared mutable state or performs non-idempotent side effects, parallel execution can corrupt results. Purity and ownership must be verified.

### 15.3. Dataflow Parallelism Requires Independent Dependencies

If node B depends on A, adding more workers will not make B run before A produces its input. Parallelism only helps across independent branches or partitions.

## 16. Backpressure and Mailbox Capacity

A Dataflow runtime can enforce bounded buffers, demand propagation, or flow control between operators. Actors have bounded or unbounded mailboxes depending on the framework. Message brokers have queues/retention and consumer lag. Functional Programming itself does not define backpressure.

| Mechanism | Backpressure Expressed Through |
| --- | --- |
| Reactive Streams | `Subscription.request(n)` and `cancel`. |
| Dataflow edge | Buffer capacity, credits, or blocking/async exchange. |
| Actor mailbox | Mailbox capacity, sender throttling, or rejection. |
| Message broker | Consumer lag, quotas, pause/resume, and flow control. |
| Batch functional code | Usually requires batch limits or external runtime iterator demand. |

### 16.1. Unbounded Mailboxes

Unbounded mailboxes are easy to implement, but can cause memory to grow without limit if producers outpace the actor. Bounded mailboxes force the system to choose behavior when full: block, reject, drop by policy, or return an error.

### 16.2. Do Not Confuse Backpressure with Termination

Backpressure slows producers or caps queued data. It is not an algorithm termination condition and does not prove a pipeline has finished.

## 17. Failure Handling and Recovery

The models handle errors differently:

| Model | Common Failures | Handling Mechanisms |
| --- | --- | --- |
| Functional | Exceptions in computations. | Return error values, `Either`/`Result`, or propagate exceptions. |
| Dataflow | Operator/task failures, worker disconnects. | Retries, checkpoints, replay, restarts. |
| Actor | Actor crash or message handler failure. | Supervision/restart/resume/stop per policy. |
| Message Passing | Lost messages, duplicates, poison messages. | Acknowledgments, redelivery, idempotency, DLQ. |

### 17.1. Pure Functions Are Easier to Retry

If a pure function receives the same input, retrying causes no additional side effects. If a function sends emails or writes to a database, retries can repeat effects.

### 17.2. Actor Supervision Does Not Replace Transactions

Restarting an actor can recover the actor process, but does not automatically roll back side effects written to a database. Transactions or idempotency boundaries are still needed.

### 17.3. Checkpoints Do Not Replace Message Contracts

Checkpoints can save state and offsets according to runtime semantics. They do not automatically resolve duplicates at external sinks or messages sent outside a transaction.

## 18. Selecting a Model by Problem

| Primary Need | Suitable Starting Model | Rationale |
| --- | --- | --- |
| Record transformations, validation, mapping | Functional style | Small, pure, easily testable logic. |
| Combining multiple sources and async dependencies | Dataflow | Graph clarifies fan-out/fan-in and dependencies. |
| Independent per-entity state, commands/events | Actor | Clear state owners and message handlers. |
| Inter-service or inter-process communication | Message Passing | Decouples producers/consumers and boundaries. |
| Distributed streams, windows, checkpoints | Dataflow runtime | Provides scheduling, state, recovery, and event-time semantics. |
| Iterative computation with pure state transitions | Functional + Dataflow | Deterministic logic, graph orchestrates iterations. |
| Many stateful entities communicating asynchronously | Actor + Message Passing | Encapsulation and decoupled communication. |

### 18.1. When to Use Functional as the Core

When most logic consists of data transformation, validation, scoring, or calculation expressible with clear inputs/outputs. Keep I/O at boundaries and keep transformations pure.

### 18.2. When to Use Actors

When there are many independent entities, each owning private state and receiving continuous commands/events. Examples include sessions, devices, game rooms, or workflow instances.

### 18.3. When to Use Dataflow

When a pipeline has multiple steps, multiple sources, fan-out/fan-in, partitions, windows, backpressure, and recovery. Graphs help express dependencies and operations.

### 18.4. When Message Passing Alone Is Enough

A simple producer-consumer system may need only a queue and a message contract. Do not introduce an actor framework or dataflow engine if there are no corresponding requirements for state, scheduling, or distributed processing.

## 19. Anti-Patterns When Mixing Models

| Anti-pattern | Issue | Improvement |
| --- | --- | --- |
| Using actors for every small map/filter | Excessive mailbox and message overhead. | Use pure functions inside operators. |
| Using shared mutable state inside functional pipelines | Races and schedule-dependent results. | Use immutable state or keyed/actor ownership. |
| Using message passing without schemas | Producer/consumer coupling and compatibility errors. | Version message contracts. |
| Treating a mailbox as a durable queue | Messages lost on process crash if mailbox isn't persistent. | Use an appropriate broker or persistence. |
| Assuming actor mailboxes guarantee global order | Invalid assumption with multiple senders/actors. | Define ordering scopes and sequence numbers. |
| Using `CompletableFuture` instead of a distributed workflow engine | Dependencies exist only in process memory. | Pick a runtime with persistence/recovery when needed. |
| Placing side effects inside pure transformations | Retries can repeat effects. | Isolate effect boundaries and enforce idempotency. |
| Using unbounded mailboxes/buffers | Unbounded memory growth. | Bounded capacity and backpressure policies. |
| Using actor state instead of keyed state without considering checkpoints | Complex recovery and partition migration. | Compare state lifecycles and runtime guarantees. |
| Enforcing global order for all events | Reduces parallelism and increases coordination. | Require per-key order when sufficient. |

## 20. Hybrid Architecture Design Process

### Step 1 — Define the Data Contract

Define schemas, event IDs, keys, timestamps, versions, and delivery semantics.

### Step 2 — Identify the Dependency Graph

Draw sources, operators, branches, joins, state, and sinks. Mark independent nodes that can run in parallel.

### Step 3 — Isolate Pure Transformations

Write normalization, validation, and calculations as pure functions where possible.

### Step 4 — Identify State Owners

Decide whether state belongs to a keyed operator, actor, database, or another component. Only one owner should have permission to update logical state at a time per contract.

### Step 5 — Choose Communication Mechanisms

Select direct calls, in-process queues, actor messages, brokers, or Reactive Streams depending on boundaries and durability.

### Step 6 — Define Ordering and Consistency

Specify per-key, per-partition, or global ordering; define duplicate and idempotency policies.

### Step 7 — Define Backpressure

Set capacity, demand, producer rates, consumer rates, and behavior when queues fill.

### Step 8 — Define Failure and Recovery

Define retries, checkpoints, supervision, DLQs, and side-effect transactions.

### Step 9 — Observe and Test

Monitor queue depth, actor mailboxes, operator lag, processing latency, retries, and failures. Test duplicates, out-of-order events, actor restarts, and recovery.

## 21. Self-Assessment Exercises

**Exercise A — Conceptual Distinction.** What is the central difference between Functional Programming and Dataflow Programming?

**Hint:** Functional focuses on functions/transformations; Dataflow focuses on dependency graphs and data-driven execution conditions.

**Exercise B — Actors.** Why can an actor update its private state without multiple threads locking that state?

**Hint:** The actor owns the state and processes messages sequentially within its actor loop.

**Exercise C — Message Passing.** Does Message Passing automatically guarantee at-least-once or exactly-once?

**Hint:** No. Delivery guarantees depend on transport, acknowledgments, retries, transactions, and consumer semantics.

**Exercise D — Functional in Dataflow.** Why are pure map/filter operators easier to retry and test than operators with side effects?

**Hint:** The same input yields the same output without repeating external effects on re-execution.

**Exercise E — Ordering.** Do actor mailboxes create a global order across multiple actors?

**Hint:** No. Ordering is scoped to mailbox/runtime contracts; cross-actor global ordering requires additional coordination.

**Exercise F — Backpressure.** What problem can an unbounded actor mailbox cause?

**Hint:** Producers faster than consumers cause unbounded backlog and memory growth.

**Exercise G — State Ownership.** When is keyed state in Dataflow more suitable than an actor framework?

**Hint:** When state is tied to keys/partitions and the runtime needs to manage checkpoints, redistribution, and event-time/windows.

**Exercise H — Hybrid Architecture.** In a telemetry system, which components should use pure functions, Dataflow, actors, and a message broker?

**Hint:** Pure functions for normalize/validate; Dataflow for graph/partition/windows; actors or keyed state for per-device state; broker/message passing for gateways and service boundaries.

## 22. Key Takeaways

**Dataflow, Functional, Actor, and Message Passing solve different problems and can be combined within the same architecture.** Dataflow clarifies dependencies and scheduling; Functional makes transformations easy to test; Actors encapsulate state and handle concurrent messages; Message Passing decouples components across communication boundaries.

Choose based on requirements for dependencies, state ownership, ordering, delivery, backpressure, and recovery. An effective design typically keeps transformation logic pure where possible, uses Dataflow to orchestrate the graph, picks actors/keyed state for stateful entities, and uses message passing at boundaries requiring decoupling. Clearly define schemas, delivery guarantees, idempotency, and lifecycles so the models collaborate without false assumptions about ordering or reliability.
