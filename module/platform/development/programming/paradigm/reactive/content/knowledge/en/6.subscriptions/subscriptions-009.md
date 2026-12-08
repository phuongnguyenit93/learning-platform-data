# Subscriptions

## Tracking Relationships Among Subscriptions, Sources, and Processing Branches

In a reactive pipeline, the data source describes where elements originate, operators describe how data is transformed, and a subscription represents a specific consumption run. Understanding the relationships among these three parts helps answer practical questions: how many times does a pipeline run, do multiple subscribers share a single data read, how can one source feed multiple processing branches, and when one branch stops does the source keep running?

With Project Reactor, calling operators like **map**, **filter**, or **flatMap** usually only assembles a pipeline description. Only upon subscription do signals flow through the source and operators. Each subscription can create an independent execution or join a shared source, depending on how the publisher is built.

### 1. One Subscription Connects a Source to One Consumption Run

The basic relationship can be visualized as follows:

~~~text
Source
  |
  v
Publisher + operators
  |
  v
Subscription <---- Subscriber
  |
  v
Signals: onNext / onError / onComplete
~~~

The Subscriber subscribes to the Publisher. The Publisher provides a Subscription for the Subscriber to request data or cancel the subscription. As data is emitted, it travels through upstream and downstream operators according to the declared structure. The Subscription holds the demand state and lifecycle of that consumption run.

A Java variable holding **Flux<OrderEvent>** does not mean a subscriber is already receiving events. It only references a publisher. Calling **subscribe** creates a subscription and starts consumption according to the source's semantics. With a cold publisher, each subscription typically initiates a new execution. With a hot publisher, emission can proceed independently of individual subscribers.

### 2. Assembly and Subscription Are Two Different Times

Reactor distinguishes pipeline assembly time from subscription time. At assembly time, you combine a source and operators to create a new publisher. At subscription time, a subscriber connects to the publisher and triggers consumption.

Example:

~~~java
Flux<Integer> numbers =
    Flux.range(1, 3)
        .map(number -> number * 10);

// No subscriber yet; the pipeline has only been assembled.

numbers.subscribe(System.out::println);
~~~

**Flux.range** and **map** construct the stream description. When **subscribe** is called, values 1, 2, 3 are emitted and transformed into 10, 20, 30.

The **defer** operator helps create a new source on each subscription:

~~~java
import java.time.Instant;

Flux<Instant> timestamps =
    Flux.defer(() -> Flux.just(Instant.now()));

timestamps.subscribe(System.out::println);
timestamps.subscribe(System.out::println);
~~~

Each subscription re-invokes the supplier inside **defer**, so two subscribers can receive two different timestamps. If you wrote **Flux.just(Instant.now())**, the **Instant.now()** call would happen when assembling the pipeline; both later subscribers could receive the same pre-created value. This distinction matters when a source reads a database, calls an external service, or initializes resources.

### 3. Multiple Subscriptions on a Cold Source Create Multiple Executions

A cold publisher usually creates data separately for each subscriber. Example:

~~~java
Flux<OrderEvent> events =
    Flux.defer(() -> {
        log.info("Starting to read order events");
        return repository.loadRecentEvents();
    });

events.subscribe(this::updateDashboard);
events.subscribe(this::writeAuditLog);
~~~

Two calls to **subscribe** create two subscriptions. With the cold source in this example, the supplier runs twice and the repository may be called twice. This can be the desired behavior if two consumers need independent reads. However, if reading is expensive or both consumers need the exact same event sequence, duplicate execution can generate unnecessary load.

Hooks help observe subscription counts and lifecycles:

~~~java
Flux<OrderEvent> observed =
    repository.loadRecentEvents()
        .doOnSubscribe(subscription ->
            metrics.incrementSourceSubscriptions()
        )
        .doFinally(signalType ->
            metrics.recordSourceTermination(signalType)
        );
~~~

**doOnSubscribe** runs for each subscription passing through the hook's position. **doFinally** observes how each subscription terminates, such as completion, error, or cancellation. Placing a hook before or after a sharing operator changes the meaning of the recorded metrics.

### 4. Hot Sources Can Emit Independently of Subscribers

A hot publisher can emit data driven by a timer, callbacks, a message broker, or an active event stream. A subscriber subscribing to the source receives only the signals the source emits while that subscription is active, unless the source has a storage and replay mechanism.

Example of a continuously emitting price source:

~~~java
Flux<PriceUpdate> livePrices = priceFeed.liveUpdates();

livePrices.subscribe(this::updateChart);

// A second subscriber may subscribe later.
livePrices.subscribe(this::checkPriceAlert);
~~~

If **liveUpdates()** returns a non-replaying hot publisher, the second subscriber can miss updates emitted before it subscribed. Thus, two variables referencing the same publisher do not automatically guarantee that two subscribers see the entire same data history.

When designing consumers for hot sources, clarify whether an initial snapshot, event retention, offset-based replay, or only new data from subscription time is needed. This is part of the data source contract and cannot be inferred from the **Flux<T>** type alone.

### 5. One Source Feeding Multiple Processing Branches

A single event may need to trigger multiple tasks. For example, upon receiving a paid-order event, the system needs to generate billing data while simultaneously writing an audit log. If each branch subscribes directly to a cold publisher, the source may be read twice.

The **publish(Function)** operator lets you create a shared scope: Reactor subscribes once to the upstream source and passes the shared publisher to the branches inside the function:

~~~java
record OrderEvent(String orderId, boolean paid) {}

record ProcessingResult(String branch, String orderId) {}

Flux<ProcessingResult> results =
    repository.orderEvents()
        .doOnSubscribe(subscription ->
            log.info("Subscribing to order source")
        )
        .doOnNext(metrics::recordReceived)
        .publish(shared ->
            Flux.merge(
                shared
                    .filter(OrderEvent::paid)
                    .map(event ->
                        new ProcessingResult("BILLING", event.orderId())
                    ),
                shared
                    .map(event ->
                        new ProcessingResult("AUDIT", event.orderId())
                    )
            )
        );

results.subscribe(this::handleResult);
~~~

In the example, **shared** is the stream shared across two branches. The **BILLING** branch keeps only paid events; the **AUDIT** branch receives all events. **Flux.merge** merges the outputs of both branches into a single output stream. The repository source has only one subscription within the **publish(Function)** scope, so reads and hooks placed before the sharing point run once per source event. Transformations inside each branch run against the data that branch receives.

**merge** emits results as the branches emit them, so the interleaving order between BILLING and AUDIT results is not necessarily fixed. If business logic requires global ordering or one branch finishing before another, choose an appropriate coordination operator instead of assuming **merge** preserves cross-branch order.

Because the branches share a multicast stream, downstream demand also affects the shared source. The **publish(Function)** operator coordinates demand across branches; if one branch has no further demand, upstream emission may pause until that branch is ready. A slow branch can therefore affect the pace of the other branches. Design separate buffers or handling policies when branches have very different speed characteristics.

### 6. Distinguishing Branching from flatMap

Splitting one source across multiple processing branches and mapping each element to a publisher are two different structures.

| Structure | Relationship expressed | Commonly used operators |
| --- | --- | --- |
| Fan-out from one source | One event can pass through multiple independent processing branches | **publish(Function)**, **share()**, **ConnectableFlux** |
| Asynchronous per-element mapping | Each element spawns a child publisher, whose results are merged | **flatMap** |
| Sequential asynchronous per-element processing | Waits for the current child publisher to complete before processing the next element | **concatMap** |

Example of **flatMap**:

~~~java
Flux<Invoice> invoices =
    repository.orderEvents()
        .filter(OrderEvent::paid)
        .flatMap(event -> invoiceService.createInvoice(event));
~~~

Here, each paid event creates a child publisher from **createInvoice**. **flatMap** subscribes to the child publishers and merges their results; it does not mean two independent branches are observing one source together. You can bound the number of concurrent active child publishers using **flatMap**'s concurrency parameter when load control is needed.

### 7. Sharing a Subscription Among Multiple Subscribers

When multiple independent components need to consume the same source together, **share()** can be used:

~~~java
Flux<OrderEvent> sharedEvents =
    repository.orderEvents()
        .doOnSubscribe(subscription ->
            log.info("Upstream subscribed")
        )
        .share();

sharedEvents
    .filter(OrderEvent::paid)
    .subscribe(this::createBillingTask);

sharedEvents
    .subscribe(this::writeAuditRecord);
~~~

**share()** allows active subscribers to receive data from a shared upstream subscription. The source starts when the first subscriber joins. With default ref-count semantics, when the last subscriber cancels, the upstream connection can be cancelled. Because this shares a running stream, late subscribers do not automatically receive elements emitted earlier.

The two subscribe calls in the example need to join at the same time to observe the same stream together. If a synchronous source emits and completes immediately during the first subscriber before the second subscriber subscribes, the second subscriber may miss participating in that stream. For long-lived asynchronous sources, manage consumer subscription timing so they join before the shared data is emitted.

If history replay is needed for late subscribers, consider **cache()** or bounded replay variants. Caching can retain elements in memory; choose count or duration limits suited to data size and application lifecycle. Live sharing and replay are two distinct policies.

### 8. Controlling Connection Timing with ConnectableFlux

When you need to explicitly decide when the source begins emitting, Reactor provides **ConnectableFlux**. The **publish()** operator produces a publisher that waits for **connect()**:

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.ConnectableFlux;

ConnectableFlux<OrderEvent> connectable =
    repository.orderEvents().publish();

connectable
    .filter(OrderEvent::paid)
    .subscribe(this::createBillingTask);

connectable
    .subscribe(this::writeAuditRecord);

// Start connecting to the source only after branches have subscribed.
Disposable connection = connectable.connect();
~~~

This is useful when ensuring all branches have subscribed before the source begins emitting. The object returned from **connect()** lets you manage the connection. If the application needs automatic connection once enough subscribers join or automatic disconnection when subscriber count drops, consider **autoConnect(n)** or **refCount(n)** according to the desired lifecycle.

**autoConnect(n)** connects once the required subscriber count is reached and typically stays connected until the source terminates or the connection is managed separately. **refCount(n)** also waits for enough subscribers, yet manages the connection based on active subscriber count; when the count drops below the threshold, upstream can be disconnected. Choose based on startup, sharing, and source shutdown requirements.

### 9. Cancellation Propagates Through the Subscription Graph

When the final subscriber calls **dispose()** or cancels its subscription, the cancellation request propagates backward upstream. However, the exact effect depends on the sharing structure:

- In a linear pipeline, cancellation usually travels back through operators so the source stops emitting for that subscription.
- With a source shared across multiple active branches, one branch stopping does not necessarily stop the upstream source immediately; remaining branches still need data.
- With **share()** or **refCount**, upstream is typically cancelled only when the remaining subscriber count drops below the connection threshold.
- With **publish(Function)**, when the publisher returned by the function terminates or is cancelled, the shared scope is cleaned up; an individual branch completing does not necessarily terminate the other branches.

Therefore, do not tie the source lifecycle to a single branch if other branches still depend on the source. Determine which component owns the shared subscription and which components own only their individual processing branches.

### 10. Placement of Side Effects and Observation Hooks

Where side effects are placed in the graph affects how many times they execute:

~~~java
Flux<OrderEvent> source =
    repository.orderEvents()
        .doOnNext(event -> metrics.recordSourceEvent(event));

Flux<ProcessingResult> sharedResults =
    source.publish(shared ->
        Flux.merge(
            shared.map(this::toBillingResult),
            shared.map(this::toAuditResult)
        )
    );
~~~

The **doOnNext** hook sits before the sharing point and thus records once per source element. Placing a separate hook inside each branch runs it according to the elements received by that branch. Likewise, **doOnSubscribe** before the sharing point observes upstream subscriptions; placed after the sharing point, it observes subscriptions of each branch or downstream subscriber.

Hooks such as **doOnSubscribe**, **doOnCancel**, and **doFinally** are useful for logging and lifecycle metrics. They should not replace explicit subscription management. In particular, avoid calling nested **subscribe()** inside a service merely to kick off a secondary branch; doing so creates detached subscriptions, making errors, cancellation, and resources hard to coordinate with the main pipeline.

### 11. Testing Source Subscription Counts and Branches

You can combine **defer** with a counter to verify that a source is subscribed to only once within a shared scope:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

AtomicInteger sourceSubscriptions = new AtomicInteger();

Flux<Integer> source =
    Flux.defer(() -> {
        sourceSubscriptions.incrementAndGet();
        return Flux.range(1, 3);
    });

Flux<Integer> branched =
    source.publish(shared ->
        Flux.merge(
            shared.map(value -> value * 10),
            shared.map(value -> value * 100)
        )
    );

StepVerifier.create(branched)
    .expectNextCount(6)
    .verifyComplete();

assertEquals(1, sourceSubscriptions.get());
~~~

Both branches receive three elements from a single source subscription; **merge** produces six results. The counter confirms that the **defer** supplier ran only once during that subscription to **branched**. Replacing this structure with two independent cold pipelines and subscribing separately could subscribe to the source twice.

When testing hot sources or **share()**, control subscription and emission timing. Otherwise, tests can depend on scheduling order and which subscriber joins first. **Sinks.Many** can be used in tests to emit events explicitly after subscribers are set up.

### 12. Design Principles

When tracing relationships among subscriptions, sources, and branches, answer these questions:

- Is the source cold or hot? Does each subscription create a new read or operation?
- How many independent subscribers exist, and do they need the exact same upstream execution?
- Do multiple branches need to receive the same event, or does each element need to spawn a child publisher?
- Do late subscribers need history, or only new data?
- When one branch cancels, should the other branches and the shared source continue or stop?
- Are side effects and observation hooks placed before or after the sharing point?
- Which component owns the subscription and is responsible for disposing of it on shutdown?

In Project Reactor, a subscription is a specific consumption run, the source determines how data is produced and emitted over its lifecycle, and sharing or branching operators define how multiple consumers coordinate. Mastering this graph helps avoid duplicate source reads, prevents missing events from hot publishers, keeps cancellation scoped properly, and controls side effects in asynchronous Java pipelines.
