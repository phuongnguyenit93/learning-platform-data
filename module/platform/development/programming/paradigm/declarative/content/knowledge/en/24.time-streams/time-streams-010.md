# Distinguishing Declarative Models from Underlying Event-Driven or Reactive Mechanisms

A declarative program describes results, rules, relationships, or desired state. It states what must hold, which data should be selected, or which state the system should converge toward. Meanwhile, event-driven mechanisms and reactive programming describe how a system receives changes, propagates signals, and triggers work over time.

These two concepts often appear together yet belong to different layers. A SQL query is declarative even though the database may execute it via pull iterators, push pipelines, or in parallel. A reactive pipeline can use declarative operators like `filter`/`map`, yet subscription, backpressure, schedulers, and cancellation determine how data actually moves. A desired-state controller may simply declare `replicas = 3`, while events from the API server wake the controller to reconcile state.

Understanding this boundary prevents confusing specifications with triggering and orchestration mechanisms. The declarative model specifies the meaning to uphold; the event-driven/reactive runtime decides when and how the engine evaluates that meaning. This article connects SQL, Java Streams, logic/constraints, DSLs, and desired state with event loops, message brokers, reactive streams, push/pull, time, and consistency.

## 1. Two Different Questions: What Is True vs. What Triggers Execution?

When reading a program, separate two questions:

1. **Specification:** what result or state is required? What conditions and relationships must hold?
2. **Execution mechanism:** how does the system receive data or changes, when does it evaluate the specification, how are results transmitted, and how is load pressure handled?

Example:

~~~sql
SELECT id, total
FROM orders
WHERE status = 'PAID'
  AND total > 500000;
~~~

SQL describes the set of rows to return. It does not say which socket the application opens, how each page is read, which thread runs, or which index is used. The database optimizer and execution engine decide those details.

Another example:

~~~text
desired replicas = 3
~~~

This is desired state. The controller can be awakened by a "pod changed" event, by a timer, or by a polling cycle. How it is triggered does not change the meaning of the desired state.

## 2. Declarative Is Not Synonymous with Event-Driven

These are independent axes:

| Axis | Question | Examples |
|---|---|---|
| Declarative vs. imperative | Describe results/rules or list step-by-step instructions? | SQL `SELECT` vs. loop manually filtering rows |
| Event-driven vs. request/poll driven | Does work start from events, direct calls, or periodic checks? | Message broker, HTTP request, polling |
| Reactive vs. blocking | Are data and signals passed asynchronously with demand regulation, or synchronously waiting? | Reactive Streams vs. blocking calls |
| Push vs. pull | Does the producer push data or the consumer request data? | Push callbacks, pull iterators |

A system can be:

- Declarative and event-driven: a rule engine receives an event and evaluates rules.
- Declarative and pull-based: a database executes a query when called by a client and pulls rows from upstream operators.
- Imperative and event-driven: a callback receives a message and runs a sequence of imperative mutations.
- Imperative and polling: a worker periodically reads a queue and processes items sequentially.

Do not infer execution mechanics solely from specification style.

## 3. Events, Commands, and State Are Three Distinct Concepts

In event-driven architecture, distinguish:

- **Command:** a request for an action, such as `ReserveInventory` or `CancelOrder`. A command can be accepted or rejected.
- **Event:** a fact that has occurred, such as `InventoryReserved` or `OrderCancelled`. Events are typically treated as historical facts whose contents should not be altered after publication.
- **State:** current state derived or persisted, such as `order.status = CONFIRMED`.

A command can produce zero or more events. Events can be used to update state or evaluate specifications.

~~~text
Command: ConfirmOrder
       |
       v
Application / domain logic
       |
       +----> State change: order.status = CONFIRMED
       |
       +----> Event: OrderConfirmed
                         |
                         v
                  Subscribers / projections
~~~

A specification can describe when a command is valid or what state must be maintained. An event is a signal of change; it does not by itself define all business rules.

## 4. Event-Driven Architecture: Events Trigger Interested Components

An event-driven system typically has producers, event channels/brokers, and consumers:

~~~text
Producer
   |
   v
Event broker / event log
   |
   +------> Consumer A
   |
   +------> Consumer B
   |
   +------> Consumer C
~~~

Producers emit events without directly calling each consumer. Consumers subscribe to event types they care about and perform their own work.

For example, when `OrderConfirmed` is emitted:

- Inventory projection updates confirmed order counts.
- Notification consumer sends notifications.
- Analytics consumer updates metrics.
- Shipping consumer creates a delivery request.

Event-driven design reduces direct coupling between producers and consumers, yet introduces concerns around delivery, ordering, duplicates, retries, schema evolution, and eventual consistency.

## 5. Reactive Programming: Describing Transformations Over Time-Varying Data

Reactive programming often models data or events as a stream of values over time. Instead of calling a function and immediately receiving a single result, the application describes how arriving values are processed:

~~~text
Event source
    |
    v
filter(condition)
    |
    v
map(transformation)
    |
    v
window(time interval)
    |
    v
aggregate
    |
    v
Subscriber
~~~

Operators like `filter`, `map`, `window`, and `aggregate` describe transformations. The runtime manages subscriptions, emission, schedulers, backpressure, errors, and cancellation.

Reactive does not necessarily imply message brokers or distributed systems. A reactive stream can run inside a single process; an event-driven architecture can use blocking callbacks without Reactive Streams backpressure.

## 6. Distinguishing Event-Driven from Reactive

The two concepts overlap yet are not identical:

| Event-driven | Reactive |
|---|---|
| Organizes processing around events and consumers | Organizes processing around data/signal streams and transformations |
| May use brokers, event buses, or callbacks | Typically uses publisher/subscriber and operator pipelines |
| Does not inherently guarantee backpressure | Reactive Streams defines demand/backpressure mechanisms |
| Can process each event with imperative commands | Can compose declarative operators to transform streams |
| Emphasizes decoupling producers/consumers | Emphasizes propagation, composition, and non-blocking flow |

A consumer reading Kafka messages and sequentially calling services is event-driven, not necessarily reactive. An application using a reactive stream of UI click events inside one process is reactive, without necessarily using an event broker.

The term reactive is also used at the system-architecture level. A reactive system in that architectural sense emphasizes being responsive, resilient, elastic, and message-driven. Reactive Streams is a specific technical contract for publishers/subscribers and demand. Using `Flow` does not automatically turn an application into an architectural reactive system with all those properties.

## 7. Push and Pull Describe Data Transfer Direction

In the **push** model, the producer proactively sends data to the consumer when a new value exists:

~~~text
Producer --push(value)--> Consumer
~~~

In the **pull** model, the consumer requests data when ready:

~~~text
Consumer --request/next()--> Producer
Consumer <--value---------- Producer
~~~

Push gives low latency when events occur, yet the producer can generate data faster than the consumer processes it. Pull gives the consumer control over intake speed, yet can incur polling or per-item request overhead.

Reactive Streams combines publisher/subscriber with demand: the subscriber reports how many elements it is ready to receive; the publisher must not emit beyond the requested demand per contract. This is the basis of backpressure.

## 8. Backpressure Protects Slow Consumers

Suppose a source emits 10,000 events/second while the consumer processes only 2,000 events/second. If the producer pushes without limit, queues can grow continuously and eventually exhaust memory.

Backpressure lets downstream propagate demand or rate limits:

~~~text
Source: 10,000 events/s
          |
          v
Buffer / operator
          |
          v
Consumer capacity: 2,000 events/s
          |
          +---- demand limits upstream
~~~

Common strategies:

- Request in small batches.
- Bounded buffers with full-buffer policies.
- Dropping or sampling data if business logic allows.
- Latest-value strategy for state needing only the newest value.
- Time-based throttling/debouncing.
- Increasing consumer concurrency within backend limits.

No single policy fits every stream. For payments or audit events, dropping may be unacceptable. For mouse cursor coordinates, keeping only the latest value may suffice.

## 9. Declarative Operator Pipelines Do Not Specify Execution Timing

A pipeline can be written as:

~~~java
Stream<Order> paid = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total().compareTo(limit) > 0);
~~~

This is a Java Stream pipeline declaring data transformation steps. Intermediate operations are usually lazy; processing begins upon a terminal operation like `collect`, `count`, or `forEach`.

Java Stream usually processes a bounded source in a single consumption pass. It does not become a continuous event stream merely by using `filter`/`map`. To handle continuously arriving data, you need an event/reactive stream abstraction, queue consumer, or equivalent mechanism.

## 10. Java Flow and Reactive Streams

Java 9 introduced `java.util.concurrent.Flow` with the `Publisher`, `Subscriber`, `Subscription`, and `Processor` roles. Reactive Streams is the corresponding interface specification designed to coordinate asynchronous streams and backpressure; `Flow` provides the JDK interfaces.

A typical subscriber:

~~~java
import java.util.concurrent.Flow;

public final class OrderSubscriber
        implements Flow.Subscriber<OrderEvent> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(OrderEvent event) {
        process(event);
        subscription.request(1);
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

This is a minimal example illustrating one-by-one demand; `OrderEvent`, `process`, `report`, and `finish` are application types/methods. `process` should complete quickly or offload work to a bounded executor; do not block the signal thread for long durations. Real applications must handle thread safety, cancellation, errors inside `process`, and batch-sized requests. Publishers must obey `Flow`'s contract; they cannot arbitrarily call `onNext` before subscription or exceed requested element counts.

Libraries like Project Reactor and RxJava provide richer operators, schedulers, and framework integrations. They still must be understood via subscription, error, demand, and cancellation contracts.

## 11. Assembly Time, Subscription Time, and Execution Time

A reactive pipeline typically has multiple phases:

1. **Assembly time:** constructing the publisher and chaining operators.
2. **Subscription time:** the subscriber subscribes and begins requesting data.
3. **Signal time:** `onNext`/`onError`/`onComplete` are emitted.
4. **Side-effect time:** an external action runs when a signal passes through a corresponding operator.

Reactor example:

~~~java
import java.time.Instant;
import reactor.core.publisher.Mono;

Mono<Instant> captured = Mono.just(Instant.now());

Mono<Instant> evaluatedOnSubscribe =
    Mono.defer(() -> Mono.just(Instant.now()));
~~~

`Mono.just` captures the value computed right when the expression is constructed; `Mono.defer` defers creating the inner publisher until subscription time. Consequently, the two pipelines can return different timestamps despite looking similar.

`Mono` and `Flux` in these examples are Project Reactor types, not part of the Java Stream API or JDK `Flow`.

A pipeline can be subscribed to multiple times. With a cold publisher, each subscription typically starts a fresh source execution. With a hot publisher, the source can emit independently of subscribers, and multiple subscribers can observe the same live stream. Check each publisher/operator's specific contract.

## 12. Cold Streams vs. Hot Streams

**Cold streams** usually start work only when a subscriber attaches. Each subscriber can receive an independent execution:

~~~text
Subscriber A ---> subscribe ---> Source execution A
Subscriber B ---> subscribe ---> Source execution B
~~~

For example, a cold publisher might issue a fresh HTTP call per subscription.

**Hot streams** can emit events even when no subscriber is currently attached. New subscribers usually receive only events from the moment they join, unless the source supports replay/caching:

~~~text
Shared event source: e1 -- e2 -- e3 -- e4 -- e5
                         |              |
                     Subscriber A   Subscriber B joins
~~~

Hot vs. cold affects how many times side effects occur, missed events, replay, and lifecycles. Do not assume subscribing a second time simply re-reads the same result.

## 13. Declarative SQL and Pull-Based Execution

SQL describes the result relation:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

A database may execute this via the volcano/iterator model: each operator exposes `next()` so the operator above pulls the next tuple. That is pull-based execution at the operator layer, even though the client sent the query in one request.

Some engines also use vectorized execution, push pipelines, parallel exchanges, or hybrid models. The optimizer chooses the physical plan; the SQL author does not specify the step-by-step order of table scans, joins, and aggregations.

Thus, SQL is declarative at the specification layer while the execution engine may use pull, push, or hybrid models. Do not call a query event-driven merely because the database uses internal callbacks or background workers.

## 14. Java Streams and Reactive Streams Differ in Data Sources and Lifecycles

| Characteristic | Java Stream | Reactive stream |
|---|---|---|
| Common sources | Collections, arrays, bounded I/O sources | Event sources, async APIs, queues, networks |
| Lifecycle | Single terminal consumption | Subscription and signal lifecycle |
| Cardinality | Usually bounded or source-terminated | Can be bounded or unbounded |
| Backpressure | No standard Reactive Streams demand protocol | Contract-based demand/backpressure |
| Async | Stream API does not inherently provide async non-blocking pipelines | Typically supports async/non-blocking |
| Errors | Exceptions during terminal execution | Error signals or framework-specific channels |
| Cancellation | No general cancellation protocol across all pipelines | Subscriptions support cancel |

Java Streams fit transforming/reducing existing data. Reactive streams fit when data arrives over time, involves async I/O, or requires throttling between producers and consumers.

Reactive is not automatically faster. If the workload is a small in-memory list, a Java Stream or simple loop is usually simpler. Reactive abstractions pay off when lifecycle, concurrency, I/O, and backpressure are real concerns.

## 15. Desired State Can Be Triggered by Events or Polling

A controller may declare:

~~~yaml
spec:
  replicas: 3
  image: app:v2
~~~

The controller compares desired state with observed state and generates actions to reduce the difference:

~~~text
Desired state
     |
     v
Compare with observed state
     |
     v
Compute difference
     |
     v
Apply corrective action
     |
     v
Observe again
~~~

The controller can be woken when the API server emits an event, by a timer, or by polling. Regardless of trigger, the specification still says `replicas = 3` and `image = app:v2`.

This is a classic illustration of separation: the desired-state model describes the target state; the reconciliation loop is the reactive and converging mechanism.

## 16. A Reconciliation Loop Is a Form of Reactive Controller

A reconciliation loop typically:

1. Receives a signal that a resource changed.
2. Reads the latest desired state and observed state.
3. Computes the diff.
4. Executes one or more actions.
5. Waits for the next event or schedules another reconcile.

Controllers should be idempotent: if state already matches the target, re-running creates no redundant changes. Events may be duplicated or coalesced; the controller must still read the latest state rather than assuming each event maps one-to-one to a single mutation.

Events are merely signals that "it may be time to check." Current state and the latest specification determine which actions to take.

## 17. Change Data Capture Connects Databases to Event Streams

Change Data Capture (CDC) records database changes and turns them into events or change records:

~~~text
Database transaction log
          |
          v
       CDC reader
          |
          v
   Change event stream
          |
          +----> Search index
          +----> Analytics view
          +----> Cache projection
~~~

CDC lets consumers update projections or materialized views as source data changes. A declarative query can describe the projection to maintain; CDC is the mechanism supplying deltas.

Clarify whether events represent row-level changes or business events. A row update may be only a technical mutation; an `OrderConfirmed` event carries clearer business intent. Do not automatically equate every row update to a domain event.

## 18. Event Sourcing Differs from Reactive Execution

Event sourcing stores events as the source of truth to reconstruct state:

~~~text
OrderCreated
OrderItemAdded
PaymentAuthorized
OrderConfirmed
       |
       v
Fold / reduce events
       |
       v
Current order state
~~~

A reducer can be a pure computation: accepting prior state and the next event to yield new state. This is how state is built from an event sequence; emitting events, persisting event logs, and reactive consumers are surrounding runtime mechanisms.

Event sourcing is not automatically reactive programming. You can replay an event log sequentially in a batch process. Conversely, a reactive stream can process values without persisting a long-term event log.

## 19. Event Time and Processing Time

In stream systems, distinguish:

- **Event time:** when the event actually occurred per source timestamps.
- **Processing time:** when the system receives or processes the event.
- **Ingestion time:** when the event was recorded into the pipeline/broker.

For example, a transaction occurs at 10:00 yet the device is offline and uploads it at 10:05. Event time is 10:00; processing time may be 10:05.

If computing revenue by processing time, the transaction lands in the 10:05 window. If computing by event time, it belongs to the 10:00 window. The two results can differ.

DSLs or query specifications for streams must clarify which timestamp drives windows, watermarks, and late-event policies.

## 20. Windowing Turns Unbounded Streams into Bounded Sets

A stream can be split into windows:

- Tumbling windows: fixed, non-overlapping intervals.
- Sliding windows: shifting windows that can overlap.
- Session windows: grouping events by quiet gaps between activities.

Example 1-minute tumbling windows:

~~~text
10:00:00 - 10:00:59 -> Window A
10:01:00 - 10:01:59 -> Window B
10:02:00 - 10:02:59 -> Window C
~~~

A specification may say "count paid orders per minute." The runtime must define timestamps, watermarks, late arrivals, result triggers, and updating already-emitted windows.

## 21. Late Events and Watermarks

Events can arrive late or out of order. A watermark is an estimate of event-time progress used by the engine to decide when a window can be treated as near-complete per policy.

If an event with event time `10:00:30` arrives after the watermark passed `10:01:00`, the engine needs a policy:

- Drop events that are too late.
- Write to a side output for separate handling.
- Allow updating already-emitted window results.
- Keep a correction window open during a grace period.

A watermark does not prove absolutely that no older events remain; it is part of the operational contract based on latency assumptions and policy.

## 22. Ordering and Partitioning

Event streams generally guarantee ordering only within a limited scope, such as within a partition or by key. Do not assume all events across multiple producers have a global total order.

If per-`orderId` ordering is needed, partition by `orderId` so events for the same order are processed sequentially in the corresponding partition. If a consumer processes items concurrently within a partition, per-key sequencing must still be preserved when business logic requires it.

Timestamps are not always enough to determine causal order. Two events can share the same timestamp; clocks across machines can drift. Sequence numbers, aggregate versions, or causal metadata may be necessary.

## 23. Consistency: Immediate, Eventual, and Read-Your-Writes

Event-driven systems often update projections asynchronously. After a command commits, events can take time to reach consumers:

~~~text
Command accepted
      |
      v
Write model committed
      |
      v
Event published
      |
      v
Read projection updated later
~~~

During that lag, the write model holds new data while the read projection is still stale. This is eventual consistency.

APIs must define what clients can observe:

- Strong/transactional reads from the primary source.
- Eventual reads that may lag.
- Read-your-writes by waiting until the projection version reaches the required level.
- Returning the projection version/offset so clients know how fresh the data is.

Do not present a stale projection as if it immediately reflects the command just executed.

## 24. Exactly-Once Is Not a Default Guarantee of Event Pipelines

A consumer can process an event, commit side effects, and crash before acknowledging the offset. Upon restart, the event is redelivered.

Systems typically handle at-least-once delivery using:

- Stable event IDs.
- Deduplication.
- Idempotent handlers.
- Transactional offset/state updates where supported by broker and storage.
- Outbox/inbox patterns.

"Exactly once" usually holds only within the scope and conditions of a specific platform or transaction boundary. Do not assume single-delivery semantics implies external side effects occur literally once.

## 25. Side Effects in Reactive Pipelines

`filter`/`map` operators should describe pure transformations whenever possible. Putting email sending or database writes inside an operator that can be re-evaluated, retried, or subscribed to multiple times can repeat side effects.

Conceptual example:

~~~java
import reactor.core.publisher.Flux;

Flux<Order> confirmedOrders = orderEvents
    .filter(event -> event.type() == ORDER_CONFIRMED)
    .map(OrderEvent::toOrder);
~~~

This pipeline describes filtering and mapping. Subscribing and side-effect operators trigger execution per the publisher's lifecycle. When database writes or message publishing are needed, clearly define retry boundaries, transactions, idempotency keys, and error handling.

Do not use logging or metrics inside callbacks as proof that each event is processed once. Retries, replays, resubscriptions, or broker redeliveries can re-invoke handlers.

## 26. Cancellation Does Not Always Revoke Existing Side Effects

When a subscriber cancels:

- The publisher can stop emitting additional items.
- Running tasks can receive cancellation signals.
- HTTP requests can be cancelled if client/server support it.
- Database statements can be cancelled per driver/server.

However, cancellation cannot automatically recall an already-sent email, captured payment, or committed transaction. Systems must distinguish "stopped waiting for results" from "reliably cancelled the external action."

If an operation might have completed while the caller missed the response, the state is an unknown outcome. Status queries, idempotency keys, or reconciliation are needed to determine the result.

## 27. Error Channels and Retry Policies

Reactive pipelines typically have a terminal error signal. An error can:

- Terminate the subscription.
- Be converted into a fallback value.
- Be retried per policy.
- Be routed to a dead-letter/side channel.
- Be logged and skipped if business rules permit.

Do not use default fallbacks that turn every error into an empty stream. Turning a database timeout into `Flux.empty()` can mislead users into thinking "no records exist."

Retries fit only transient errors and safely repeatable operations. Bound attempts, backoff, jitter, overall deadlines, and idempotency. Syntax/type errors or permission errors should not be retried.

## 28. Observability for Declarative/Reactive Systems

To understand how a specification is triggered and executed, observe:

- Specification/query/rule version.
- Trigger event, request, or polling cycle.
- Subscription ID and consumer group/partition if applicable.
- Event time, processing time, and lag.
- Demand, queue depth, buffer size, and dropped item count.
- Scheduler/thread pool utilization.
- Per-stage execution latency.
- Retries, duplicates, cancellations, and terminal errors.
- Projection/version or reconciliation generation.

Traces should link from event producer to consumer and side effects. Avoid putting sensitive payloads or high-cardinality user identifiers into metric labels.

## 29. Testing Specifications Independently of Trigger Mechanisms

Tests can be separated into layers:

1. **Specification tests:** predicates, rules, queries, or desired state yield accurate results on fixed inputs.
2. **Operator tests:** `filter`/`map`/`window`/`aggregate` preserve expected semantics.
3. **Runtime tests:** subscriptions, demand, cancellation, schedulers, and lifecycles.
4. **Event contract tests:** schemas, event IDs, ordering, and versions.
5. **Integration tests:** brokers/databases/CDC and transaction boundaries.
6. **Failure tests:** duplicates, retries, timeouts, late events, consumer restarts.
7. **Consistency tests:** projection lag, read-your-writes, and replay.

If the specification is right yet the runtime delivers duplicate events, it is a delivery/handler bug. If the runtime is right yet the predicate is wrong, it is a specification bug. Separating tests pinpoints which layer is responsible.

## 30. Integrated Example: High-Value Order Alerts

Business requirement: when an order is confirmed, generate an alert if the total exceeds a configured threshold.

Specification:

~~~text
OrderConfirmed
AND order.total > configuredThreshold
=> HighValueOrderAlert
~~~

Event-driven runtime:

~~~text
Order service
    |
    v
Publish OrderConfirmed
    |
    v
Event broker
    |
    v
Alert consumer
    |
    v
Evaluate declarative rule
    |
    +---- false ---> acknowledge
    |
    +---- true ----> write alert/outbox
                         |
                         v
                   Notification publisher
~~~

The rule describes the condition to satisfy. The broker, consumer, offsets, retries, and outbox are execution mechanics. If the consumer receives the event again, event IDs and idempotency keys prevent duplicate alerts. If the threshold changes, decide whether the new rule applies only to new events or historical replays; rule versions must be recorded if audit results must be reproducible.

## 31. Common Design Mistakes

- Treating declarative and event-driven as the same concept.
- Assuming Java Stream is an unbounded event stream.
- Treating every reactive pipeline as a distributed event architecture.
- Failing to distinguish commands, events, and state.
- Using unbounded push, causing buffers to grow infinitely.
- Failing to specify hot/cold behavior and subscription counts.
- Placing side effects inside derived computations that can re-run.
- Relying on timestamps to infer global causal order.
- Failing to define event time, processing time, and late-event policies.
- Treating broker delivery as exactly-once for all side effects.
- Failing to publish eventual consistency or projection lag.
- Treating cancellation as rollback.
- Retrying unrecoverable errors or non-idempotent operations.
- Letting reactive fallbacks convert system failures into empty results.
- Failing to test specification semantics separately from runtime lifecycles.

## 32. Design Checklist for Declarative Models Running on Reactive Runtimes

Before implementing, verify:

1. Exactly what result, rule, or desired state does the specification describe?
2. Is the trigger a request, event, timer, polling, or subscription?
3. How are events, commands, and state distinguished?
4. Does the runtime use push, pull, or a hybrid model?
5. If it is a stream, is the source hot or cold, and who owns the subscription?
6. What are the backpressure, bounded buffer, and overload policies?
7. Are event time, processing time, windows, and late-event policies defined?
8. Within what scope is ordering guaranteed?
9. Are consistency models and projection lag published?
10. How are retries, duplicates, idempotency, and unknown outcomes handled?
11. Does cancellation propagate to backends and clean up resources?
12. Are side effects separated from predicates/derived computations?
13. Are event/schema/rule versions managed?
14. Are there metrics and traces spanning producers and consumers?
15. Do specifications and runtime lifecycles have separate tests?

Declarative models and event-driven or reactive mechanisms solve two different problems. The specification defines what must hold; the event-driven/reactive runtime defines when and how data, signals, and work move. SQL remains declarative even though the engine may pull rows; Java Stream remains a bounded pipeline even with `filter`/`map`; desired state keeps its meaning whether a controller wakes via events or polling. Separating these two layers lets you swap runtimes, tune backpressure, or switch from polling to event triggers without changing the specification's business contract.
