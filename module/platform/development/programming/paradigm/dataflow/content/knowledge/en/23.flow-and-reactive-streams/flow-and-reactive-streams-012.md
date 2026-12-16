# When to Use a Reactive Library Instead of Building the Protocol Yourself

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish the Java Flow API, the Reactive Streams protocol, and reactive libraries with operator graphs.
- Choose among CompletableFuture, Flow/SubmissionPublisher, and libraries such as Reactor, RxJava, Mutiny, or Akka Streams based on requirements.
- Identify the complexity of building Publisher/Subscriber/Subscription yourself.
- Evaluate needs for backpressure, buffering, retries, cancellation, scheduling, state, and integration.
- Understand why a reactive library does not automatically turn blocking I/O into non-blocking I/O.
- Design adapters between Flow, Reactive Streams, and other asynchronous APIs.
- Reduce risks when mixing multiple reactive frameworks in the same application.
- Test demand, cancellation, errors, time, and concurrency with appropriate tools.
- Plan a migration from callbacks or CompletableFuture to reactive pipelines.
- Choose just enough abstraction, avoiding reimplementing the protocol when a library already solves the problem.

In **Dataflow Programming**, a pipeline can consist of just a few asynchronous steps or a large graph with multiple branches, merges, buffers, retries, windows, and rate regulation. Java provides the Flow API to describe a demand-driven Publisher/Subscriber protocol. Reactive libraries build operators, schedulers, error handling, testing, and integrations on top of this protocol or a compatible model.

Not every project needs a reactive framework. If you only need to call two asynchronous services and combine their results, CompletableFuture can be simpler and easier to maintain. If you need a small in-process publisher or want to integrate with JDK APIs, Flow may suffice. When a graph has many operators, end-to-end backpressure, multiple async boundaries, retries/fallbacks, virtual time for testing, and framework integration, a dedicated library is usually worth choosing.

The guiding principle is: **choose a library according to the semantics and operational capabilities your application genuinely needs**. Building the protocol yourself only makes sense when scope is very small, special constraints exist, or you are writing an adapter for a custom data source; reimplementing the entire protocol usually increases risk and long-term cost.

## 1. API Layers in Java

The commonly mentioned tools do not solve the same layer of problems:

| Layer | Tool | Primary Responsibility |
| --- | --- | --- |
| One-shot asynchronous result | CompletableFuture / CompletionStage | Represents a single result or error completing in the future |
| Reactive Streams protocol in JDK | java.util.concurrent.Flow | Publisher, Subscriber, Subscription, Processor, and demand |
| Basic publisher in JDK | SubmissionPublisher | Emits items asynchronously with buffers and an executor |
| Reactive library | Reactor, RxJava, Mutiny | Operator composition, scheduling, error handling, testing, and integration |
| Stream processing runtime | Akka Streams, Apache Pekko Streams, and similar engines | Graph execution, materialization, buffering, supervision, and runtime lifecycle |
| Durable messaging | Kafka, brokers, or log-based platforms | Persists and distributes data across processes/restarts per delivery contract |

Do not confuse a reactive library with a distributed stream processing engine or message broker. Reactor/RxJava run inside a single JVM; by themselves they do not provide durable logs or distributed checkpoints for pipelines.

### 1.1. CompletableFuture for a Single Result

CompletableFuture fits when each operation produces one final result:

```java
CompletableFuture<Customer> customer =
    repository.findCustomerAsync(customerId);

CompletableFuture<OrderView> view =
    customer.thenCombine(
        pricingService.calculateAsync(order),
        OrderView::new
    );
```

This API offers composition, error handling, and timeouts for one-shot computations. It does not provide a demand protocol for an unbounded stream of items. If an application only needs a few independent futures, adopting a reactive framework can introduce unnecessary abstraction and learning cost.

### 1.2. Flow Is a Low-Level Protocol

Flow defines:

- Publisher emits items.
- Subscriber receives signals.
- Subscription allows request(n) and cancel().
- Processor combines subscriber and publisher roles.

Flow specifies the protocol; it does not provide a built-in comprehensive DSL to map, filter, merge, retry, window, schedule, and test every scenario.

### 1.3. SubmissionPublisher Is a Basic Implementation

SubmissionPublisher in the JDK supports publishing items to subscribers using an executor and buffers. It is useful for simple internal event distribution and educational examples. It is not a full reactive framework, not a durable broker, and does not itself provide all operators needed for complex pipelines.

### 1.4. Reactive Libraries Are a Higher Composition Layer

Reactive libraries provide abstractions to connect multiple stages into pipelines. Instead of manually managing demand counters, queue drains, and terminal signals for every operator, users compose operators whose semantics have already been implemented and tested by the library.

Even so, libraries do not make business decisions for you regarding which events may be dropped, whether retries are safe, what data needs durability, or whether cancellation implies compensation.

## 2. Why Does Building the Protocol Yourself Quickly Become Complex?

A minimal Publisher might look like keeping a list of subscribers and calling onNext. Yet a protocol-compliant implementation must handle many concurrent cases:

- onSubscribe must occur before other signals.
- onNext must not exceed demand.
- request(n) must accumulate safely, even when called from multiple threads.
- Overflow must be handled when demand accumulates.
- request(0) and negative requests must be treated as invalid demand.
- Signals for a subscription must be serialized.
- onError or onComplete may only be emitted terminally once.
- Cancel can race with request and onNext.
- A Subscriber can request more right inside onNext (reentrant request).
- Producers can emit from multiple threads.
- Buffers must have bounds or overflow policies.
- Exceptions from sources, operators, and callbacks must be routed to the proper channels.
- Resources, timers, and upstream subscriptions must be released.

```mermaid
flowchart TD
    SOURCE["Source events"] --> QUEUE["Bounded queue"]
    QUEUE --> DRAIN["Serialized drain loop"]
    DEMAND["Atomic demand counter"] --> DRAIN
    CANCEL["Cancellation state"] --> DRAIN
    DRAIN --> SIGNAL["onNext / onError / onComplete"]
    SIGNAL --> SUB["Subscriber"]
    SUB --> REQUEST["request(n)"]
    REQUEST --> DEMAND
```

### 2.1. Demand Accounting

The implementation must avoid emitting beyond the requested item count. Multiple requests can arrive concurrently, so demand updates must be atomic. Saturate when total demand exceeds Long.MAX_VALUE and decrement demand exactly once per onNext.

### 2.2. Serialized Signals

If multiple producer threads emit concurrently, the implementation needs a drain/queue mechanism so the subscriber never receives two overlapping onNext calls. Reentrant requests inside onNext must also not cause the drain loop to invoke callbacks nestedly by accident.

### 2.3. Cancellation and Terminal Races

Cancel can happen while the producer is preparing to emit an item or while a terminal signal is being sent. The implementation must decide which signals were accepted and clean up resources accordingly. Never emit onNext after a terminal signal or keep holding buffers for a cancelled subscriber.

### 2.4. Backpressure Across Multiple Operators

When a graph has map, filter, flatMap, buffer, and merge, demand must propagate backward through each operator. An operator can produce multiple outputs from one input or drop some inputs. Translating demand between upstream and downstream is no longer a simple counter.

### 2.5. Asynchronous Boundaries

When an operator shifts items to another executor, you need queues, in-flight bounds, error handling when submitting tasks, cancellation, and ordering. An unbounded queue can make backpressure vanish right at the thread-crossing point.

### 2.6. Testing and Protocol Conformance

A custom implementation requires testing many races and edge cases. Reactive Streams has a Technology Compatibility Kit (TCK) for verifying Publisher/Subscriber protocol behavior. The TCK does not replace business tests, yet it is an essential tool if implementing Reactive Streams–compatible components yourself.

## 3. When Should Each Option Be Used?

| Scenario | Typically Suitable Option | Reason |
| --- | --- | --- |
| One request produces one async result | CompletableFuture | Small API, clear composition |
| Combining a few futures, no continuous stream | CompletableFuture | No demand protocol needed |
| Simple in-process Publisher needing Flow API | Flow/SubmissionPublisher | Built into JDK, minimal dependencies |
| Need an adapter from callback API to Publisher | Flow or Reactive Streams adapter | Only a narrow boundary needs implementation |
| Pipeline with many maps/filters/merges/flatMaps | Reactor or RxJava | Rich operator graph |
| Need demand/backpressure across pipeline | Reactor Flux or RxJava Flowable | Implemented stream and operator semantics |
| Spring app needing reactive HTTP/database integration | Reactor usually fits | Spring WebFlux ecosystem uses Reactor |
| App needing Uni/Multi API and Mutiny style | Mutiny | Event-driven API, fits Quarkus ecosystem |
| Need stream graphs with materialized runtime, buffers, and supervision | Akka Streams or Apache Pekko Streams | Stream graph abstraction and runtime |
| Need persistence across restarts or multi-service distribution | Durable broker/stream platform + consumer library | In-JVM reactive libraries do not replace durable logs |

These are guidelines, not rigid laws. Check Java version, frameworks, existing libraries in the app, licenses, support lifecycles, and operational capabilities before deciding.

## 4. Popular Libraries and Their Strengths

### 4.1. Project Reactor

Reactor provides two commonly used abstractions:

- Mono<T>: at most one item, or empty/error.
- Flux<T>: a stream with zero to many items.

Reactor offers operators for map, filter, flatMap, concat, merge, zip, retry, timeout, buffer, window, and more. It integrates naturally with Spring WebFlux and many components in the Spring reactive ecosystem.

Example:

```java
Flux<OrderView> views =
    orderSource
        .filter(Order::isValid)
        .flatMap(
            order -> customerClient.find(order.customerId())
                .map(customer -> toView(order, customer)),
            16
        )
        .onErrorResume(this::fallbackViews);
```

The concurrency parameter limits how many inner publishers flatMap subscribes to simultaneously per Reactor semantics. It does not automatically bound all other resources such as connection pools or rate quotas.

Choose Reactor when the application needs an operator graph and uses the Spring reactive ecosystem, or when the team already has experience with Mono/Flux, schedulers, and Reactor Context.

### 4.2. RxJava

RxJava provides multiple source types:

- Flowable<T>: stream with backpressure.
- Observable<T>: stream without the Reactive Streams backpressure protocol.
- Single<T>: one success result or error.
- Maybe<T>: possibly one result or empty.
- Completable: represents only completion or error, emitting no values.

Distinguishing Flowable and Observable is critical. If a source emits faster than consumers and needs the demand protocol, Flowable is generally the abstraction to consider; Observable needs a different buffering/overflow strategy.

RxJava suits Java/Android applications or codebases already using RxJava that need its stream types and operators. Control Schedulers carefully and do not move blocking calls onto computation schedulers arbitrarily.

### 4.3. Mutiny

Mutiny uses Uni<T> for one asynchronous result and Multi<T> for multi-item streams. The API focuses on event-driven pipeline expression with operations for items, failures, completion, and subscription.

Mutiny is often the natural choice when an application uses Quarkus and its reactive extensions. When choosing it, check the adapters and semantics of the version in use rather than assuming every API matches Reactor or RxJava.

### 4.4. Akka Streams and Apache Pekko Streams

Stream graph runtimes like Akka Streams or Apache Pekko Streams provide DSLs to describe graphs, materialize graphs into runtime flows, and configure async boundaries, buffers, supervision, and lifecycles.

They fit problems needing multi-stage streaming graphs with backpressure and explicit operational controls. Evaluate framework ecosystems, deployment models, licensing/support policies, and version compatibility before choosing.

### 4.5. JDK Flow and SubmissionPublisher

Flow is useful when you want the JDK's built-in protocol or to write a concise adapter. SubmissionPublisher fits simple publishers within a single JVM.

If you start writing many custom operators such as retry, merge, window, timeout, scheduling, replay, metrics, and test schedulers, pause and evaluate an existing library. Maintenance cost of a custom implementation can quickly exceed a library dependency.

## 5. Decision Criteria

Do not pick a library solely on operator count or isolated benchmarks. Evaluate against graph needs and team capabilities.

### 5.1. Is Backpressure Truly Needed?

Backpressure is especially useful when:

- Sources can emit continuously or in large bursts.
- Downstream has variable processing speeds.
- Items are sizeable.
- Multiple async boundaries exist.
- In-flight work must be bounded.

If a pipeline only processes one result per request, CompletableFuture may suffice. If an unbounded stream or producer/consumer speed mismatch exists, a demand protocol or equivalent flow control is needed.

### 5.2. Complexity of the Operator Graph

List and describe the operations actually needed:

- map/filter and validation.
- Fan-out, merge, and zip.
- FlatMap with bounded concurrency.
- Buffer, batch, window, and time-based operations.
- Retry, timeout, fallback, and cancellation.
- Hot/cold sources, multicast, and replay.
- Context, tracing, and transaction propagation.

If the graph has only a few linear stages, adding a reactive framework may not pay off. If operators appear densely and must coordinate demand/errors/threading, a dedicated library cuts down self-managed plumbing.

### 5.3. Is I/O Truly Non-Blocking?

A reactive library does not automatically turn blocking JDBC calls, file reads, or blocking HTTP clients into non-blocking I/O. Calling a blocking function inside map or a callback on an event loop still holds that thread until I/O finishes.

To leverage non-blocking I/O:

- Use client/database drivers with appropriate asynchronous/reactive APIs.
- If a blocking API must be called, move it to a dedicated bounded worker pool.
- Bound concurrency and queues.
- Set timeouts/deadlines.
- Measure how long threads are blocked.

### 5.4. Error and Retry Semantics

Check how the library supports:

- Terminal errors vs. recovered errors.
- Retries with backoff/jitter and retry budgets.
- Overall timeouts vs. per-request timeouts.
- Cancellation and cleanup.
- Fallbacks by error type.
- Unknown outcomes for write effects.

Do not pick a library expecting retries to automatically make side effects exactly-once. Write effects still require idempotency, transactions, or deduplication.

### 5.5. Schedulers and Async Boundaries

Evaluate:

- Are there separate schedulers/executors for CPU and blocking I/O?
- Can concurrency be bounded at each stage?
- Are queue capacities explicit?
- Can execution contexts be switched intentionally?
- Are context/correlation IDs propagated across thread boundaries?

### 5.6. Testing and Observability

A good library for a project must let you test:

- Demand and backpressure.
- Errors, retries, and fallbacks.
- Cancellation.
- Ordering and concurrency.
- Virtual time for timeouts/windows/retries.
- Resource cleanup and subscription lifecycles.

It must also integrate metrics, tracing, logging, and health checks per the system's operational standards.

### 5.7. Ecosystem and Team Capability

Consider:

- Which library do existing frameworks already use?
- Can the team debug operator chains and thread dumps?
- Is there documentation, community, and production support?
- How much do the dependency tree and runtime footprint grow?
- Are licensing and support policies acceptable?
- Would we end up maintaining two reactive abstractions in the same app?

Onboarding and operational costs sometimes exceed initial coding costs.

## 6. When Should You Avoid a Reactive Library?

Reactive abstractions are not the best fit for every program.

### 6.1. A Few Simple Futures

If an endpoint calls two services, combines results, and returns a response, CompletableFuture expresses that directly. There is no need to convert an entire codebase to Flux or Flowable just because async calls exist.

### 6.2. Simple, Sequential, Finite Batches

If data is small, processed synchronously, has no producer/consumer speed mismatch, and does not need continuous streaming, the Stream API or loops are usually easier to read.

### 6.3. Team Lacks Operational Readiness

Reactive pipelines can be hard to debug when stack traces cross callbacks, schedulers, and async boundaries. If the team lacks logging, tracing, metrics, and thread-dump reading skills, adding a framework can make production incidents harder to resolve.

### 6.4. Blocking Dependencies Dominate the Work

If most time is spent in blocking drivers that cannot be isolated to bounded pools, a reactive chain creates no non-blocking benefit on its own. Assess drivers and workloads first.

### 6.5. No Stream Protocol Needed

If only a callback or one-shot result is needed, a simpler abstraction clarifies intent better than a Publisher with demand/cancel lifecycles.

## 7. When Is Building Part of It Yourself Reasonable?

There are cases where writing code around the protocol makes sense:

- Wrapping a custom callback API as a Flow.Publisher.
- Adapting data from hardware/legacy APIs into a bounded-buffer stream.
- Writing an adapter between Flow and an existing reactive library.
- Creating a small Processor with domain-specific logic.
- Learning the protocol or prototyping outside production.

In these cases, build a **narrow adapter**, not an entire operator library.

### 7.1. Boundary of a Custom Publisher

A custom publisher should focus on:

- Receiving callbacks from the source.
- Placing items into a bounded queue.
- Managing demand/cancel per the Flow contract.
- Serializing signals.
- Forwarding terminal/error signals.
- Releasing resources.

Subsequent map/filter/merge/retry/scheduler operations should be delegated to the chosen reactive library.

### 7.2. When to Build the Whole Protocol Yourself?

Consider only when:

- Very special runtime constraints exist.
- External dependencies cannot be used.
- Needed protocol scope is small and tightly specified.
- Long-term maintainers are committed.
- Conformance tests, race tests, load tests, and operational docs exist.

If a component must support many operators, schedulers, and source/sink types, maintenance costs escalate rapidly.

### 7.3. Use the TCK and Race Tests

If a custom implementation claims Reactive Streams compliance, run the corresponding Reactive Streams TCK. Supplement with tests for:

- concurrent requests and demand overflow.
- requests inside onNext.
- cancel racing with item emission.
- source errors and terminal races.
- full/overflowing buffers.
- slow subscribers.
- sources emitting from multiple threads.

Do not test only the happy path with one subscriber and one item.

## 8. Interoperability Between Flow and Reactive Streams

Java Flow and Reactive Streams share a matching protocol across Publisher, Subscriber, Subscription, and Processor. However, the JDK interfaces and the interfaces in org.reactivestreams are distinct Java types. You cannot pass an object of one type to an API expecting the other without an adapter.

### 8.1. Choose One Abstraction at the Boundary

An application can use:

- Flow in adapters close to the JDK or JDK libraries.
- Reactor/RxJava/Mutiny inside the pipeline.
- CompletableFuture in one-shot APIs.

Clearly define conversion boundaries and which types belong to each layer.

### 8.2. Avoid Converting Back and Forth Repeatedly

Repeatedly converting among Flow, Reactive Streams Publisher, Flux, Flowable, and CompletableFuture obscures:

- How demand is translated?
- Does cancellation propagate?
- Do errors preserve their causes?
- Is context/trace metadata propagated?
- Which scheduler owns callbacks?
- Who manages subscription lifecycles?

Place each bridge at a single boundary with clear tests and contracts.

### 8.3. One-Shot Bridges

A stream needing only its first value can be converted to a future/mono/single depending on the library. Still, define who cancels the subscription after taking the first value and whether the source might continue producing side effects.

### 8.4. Do Not Assume All APIs Have Identical Semantics

RxJava's Observable does not share the same backpressure protocol as Flowable. Mono/Flux, Uni/Multi, and CompletableFuture also differ in lifecycles. Adapters must map semantics, not merely convert types.

## 9. Example: Choosing a Library for a Pipeline

Suppose a system receives orders continuously, loads customer profiles, computes risk scores, calls payment, and publishes results.

```mermaid
flowchart TD
    SRC["Order source"] --> VALID["Validate"]
    VALID --> CUSTOMER["Load customer"]
    CUSTOMER --> RISK["Calculate risk"]
    RISK --> DECIDE{"Risk policy"}
    DECIDE -->|Accept| PAY["Authorize payment"]
    DECIDE -->|Reject| REJECT["Reject branch"]
    PAY --> OUTBOX["Persist result and outbox"]
    REJECT --> OUTBOX
    OUTBOX --> PUB["Publish event"]
```

### 9.1. If Handling Only a Single Order

A request arrives, the system calls repository and payment, and returns one result. CompletableFuture may suffice:

```java
CompletableFuture<OrderResult> result =
    customerRepository.findAsync(order.customerId())
        .thenCompose(customer ->
            riskService.scoreAsync(order, customer)
        )
        .thenCompose(score ->
            paymentService.authorizeAsync(order, score)
        );
```

This snippet needs error policies, timeouts, and payment idempotency added, yet does not necessarily need a stream library.

### 9.2. If Processing Continuous Events with Demand

When the source emits many events, downstream has finite capacity, and rate throttling is needed, the Flow protocol or a reactive library fits better. If the graph has many operators and async I/O, Reactor/RxJava/Mutiny can cut orchestration code.

### 9.3. If Durable Replay Across Restarts Is Needed

Reactive libraries only orchestrate in-process pipelines. If persisting events, replaying after restarts, partitioning, and consumer offsets are required, use a suitable broker/stream processing platform. A reactive library can still serve as the client/adapter within each worker.

### 9.4. Decide by Boundaries

An architecture can use CompletableFuture for certain RPCs, Reactor for in-service streams, and Kafka for durable event logs. What matters is clear conversion boundaries and not letting multiple frameworks fight over the same lifecycle.

## 10. Java 17: Reactor and JDK Flow Examples

### 10.1. Illustrative Reactor Pipeline

The following example shows how an operator library reduces manual coordination code. Ports are assumed to return Mono; this is illustrative Reactor API code requiring the Reactor Core dependency in the project:

```java
Flux<OrderView> views =
    orderPublisher
        .filter(Order::isValid)
        .flatMap(
            order -> customerRepository.findById(order.customerId())
                .map(customer -> toOrderView(order, customer)),
            16
        )
        .onErrorResume(
            RecoverableReadException.class,
            error -> fallbackOrderViews()
        );
```

Points to note:

- filter/map describe transformations.
- flatMap allows several inner publishers to run concurrently; the limit 16 is this operator's concurrency cap.
- onErrorResume handles errors of the specified type.
- The pipeline does not itself guarantee payment idempotency, transactions, or durable delivery.
- If the repository performs blocking I/O, an appropriate adapter/scheduler is needed; reactive types do not make blocking calls vanish.

### 10.2. Simple Flow Publisher with SubmissionPublisher

If only emitting a set of items in-process where subscribers request themselves, the JDK can be enough:

```java
import java.util.concurrent.Flow;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.SubmissionPublisher;

public class SimpleFlowExample {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch completed = new CountDownLatch(1);
        try (SubmissionPublisher<String> publisher =
                 new SubmissionPublisher<>()) {
            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    this.subscription = subscription;
                    subscription.request(2);
                }

                @Override
                public void onNext(String item) {
                    System.out.println("Received: " + item);
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Completed");
                    completed.countDown();
                }
            });

            publisher.submit("A");
            publisher.submit("B");
            publisher.submit("C");
            publisher.close();

            completed.await();
        }
    }
}
```

This is a short example illustrating the Flow API; CountDownLatch holds the main thread until the subscriber receives a terminal signal. SubmissionPublisher also has configurable executors and buffer capacities.

### 10.3. Choosing an Implementation

| Requirement of the Case | Flow/SubmissionPublisher | Reactor or Equivalent Library |
| --- | --- | --- |
| Simple internal item emission | Sufficient | May be excessive abstraction |
| Multi-stage map/filter/merge | Wire operators manually | Built-in DSL |
| Retry/backoff/timeout | Coordinate manually | Operators available, still need policies |
| Backpressure across long graphs | Manage processors/adapters manually | Built-in operator semantics |
| Virtual-time testing | Build tooling yourself | Library test utilities included |
| Spring reactive integration | Needs bridges | Reactor fits naturally |

## 11. Testing and Operating Reactive Libraries

### 11.1. Testing the Protocol

If writing a custom Publisher/Processor, test demand, signal serialization, invalid requests, cancellation, and terminal behavior. Use the Reactive Streams TCK when components declare protocol compliance.

### 11.2. Testing Operator Pipelines

With reactive libraries, use the corresponding test tools to verify:

- Items are emitted in the expected order or concurrency semantics.
- Error branches and fallbacks.
- Retry counts and backoff.
- Cancellation and resource cleanup.
- Demand and backpressure.
- Timeouts/windows using virtual time if supported by the library.

For example, Reactor commonly uses StepVerifier and virtual-time support; RxJava has TestSubscriber/TestObserver and test schedulers; Mutiny has version-appropriate test utilities. Specific APIs depend on the dependency in use.

### 11.3. Do Not Test with Sleep When Time Can Be Controlled

Tests relying on Thread.sleep are usually slow and flaky. Use latches, future completions, test schedulers, or virtual time to control ordering and deadlines.

### 11.4. Production Observability

Monitor:

| Metric | Meaning |
| --- | --- |
| active_subscriptions | Number of active subscriptions |
| requested_total | Total requested demand |
| emitted_total | Number of emitted items |
| buffer_depth / buffer_bytes | Backlog and buffer occupancy |
| downstream_lag | Consumer lag |
| operator_duration | Duration of each operator |
| scheduler_queue_depth | Tasks waiting on schedulers |
| blocked_thread_time | Time threads spent blocked |
| retry_total | Retry count |
| cancellation_total | Cancelled subscription count |
| dropped_or_rejected_total | Dropped/rejected items |
| terminal_error_total | Stream-terminating errors |

Do not put high-cardinality user IDs, order IDs, or event IDs into metric labels. Use traces/correlation IDs to investigate specific pipeline runs.

### 11.5. Thread Dumps and Schedulers

When latency climbs, check:

- Is blocking I/O running on an event loop?
- Are scheduler queues growing continuously?
- Is there thread pool starvation?
- Are callbacks performing overly heavy CPU work?
- Is a retry storm overloading downstream?
- Are subscriptions failing to cancel/clean up?

Reactive code still runs on real threads; understand the implementation's threading model.

## 12. Migrating from Custom Code to a Library

If an application already has custom publishers or callback pipelines, migrate boundary by boundary:

1. Document current contracts: ordering, errors, cancellation, buffering, and delivery.
2. Write characterization tests for existing behavior.
3. Select a library fitting the framework/runtime.
4. Build adapters at sources or sinks instead of rewriting the whole graph at once.
5. Replace groups of operators with equivalent operators step by step.
6. Preserve demand/overflow and cancellation semantics.
7. Compare outputs, throughput, p95/p99 latency, and memory.
8. Remove old implementations once new adapters are verified.

### 12.1. Do Not Change APIs While Forgetting Semantics

Converting callbacks to Flux or Flowable does not automatically guarantee:

- Zero lost items.
- Zero duplicates.
- Identical ordering.
- Safe retries.
- Cancellation stopping side effects.
- Proper context propagation.

These properties must be preserved across adapters and tested.

### 12.2. Keep Boundaries Small

A service can continue using CompletableFuture for one-shot APIs while using a reactive library at stream boundaries. There is no need to convert every method to the same abstraction if there is no clear benefit.

## 13. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Writing a full Publisher just to map/filter | Taking on protocol and concurrency complexity | Use a reactive library or minimal Flow adapter |
| Picking a framework just because it is popular | Unnecessary dependencies and learning cost | Match against concrete graph needs |
| Thinking reactive means non-blocking | Event loops get blocked | Use async drivers or bounded blocking pools |
| Using Observable when demand is needed | Lacks Reactive Streams backpressure contract | Consider Flowable or demand-aware APIs |
| Using SubmissionPublisher as a durable broker | Data lost on process restart | Use durable messaging/stream platforms |
| Mixing multiple reactive frameworks | Hard-to-follow lifecycles, context, and cancellation | Pick a primary abstraction, bridge at boundaries |
| Constantly converting types | Lost semantics or extra overhead | Minimize bridges, test adapters |
| Retrying non-idempotent effects | Duplicate payments/writes | Idempotency, transactions, outbox/inbox |
| Using unbounded queues | Memory grows unboundedly | Bounded buffers and overflow policies |
| Not testing cancellation | Request/resource leaks | Manage lifecycles and cleanup |
| Testing with sleep | Flaky and slow tests | Latches, futures, test schedulers, or virtual time |
| Not measuring scheduler queues | Starvation goes undetected | Metrics, traces, and thread dumps |
| Benchmarking only the happy path | Misses overload and failures | Test bursts, slow consumers, errors, and cancellations |

## 14. Decision Process

1. **Identify work shape:** one-shot result, finite collection, or continuous stream.
2. **Determine flow control:** is demand/backpressure required?
3. **List operators:** map/filter, merge, window, retry, timeout, fan-out, state.
4. **Identify I/O model:** non-blocking drivers or blocking adapters?
5. **Check existing frameworks:** Spring, Quarkus, Android, or other runtimes.
6. **Pick minimal abstraction:** CompletableFuture, Flow, reactive library, or stream runtime.
7. **Assess protocol cost:** if implementing yourself, do you have tests/TCK and maintainers?
8. **Specify semantics:** ordering, errors, retries, cancellation, durability, and delivery.
9. **Check integrations:** bridges, context, tracing, metrics, and schedulers.
10. **Benchmark realistic workloads:** throughput, tail latency, memory, queues, and CPU.
11. **Test overload/failures:** slow consumers, bursts, timeouts, cancels, and duplicates.
12. **Record the decision:** rationale, bounds, owners, and operational practices.

## 15. Practice Exercises

### Exercise 1: Choosing an Abstraction

An HTTP endpoint calls two independent services, combines both results, and returns one response.

1. Are Reactive Streams needed?
2. Which Java tool may be sufficient?
3. When would that choice change?

### Exercise 2: Continuous Pipeline

A broker emits events continuously, the consumer has lower throughput than the producer, and backpressure is needed.

1. Why could creating a CompletableFuture per record create too many pending tasks?
2. Which protocol/library should be used?
3. What additional semantics must be specified besides backpressure?

### Exercise 3: Custom Publisher

A team writes a Publisher from a callback API and has only happy-path tests.

1. List five protocol edge cases that must be tested.
2. Which tool checks Reactive Streams conformance?
3. Why is a narrow adapter better than building an operator framework yourself?

### Exercise 4: Reactor and Blocking I/O

A Flux calls blocking JDBC inside map.

1. Do reactive types make JDBC non-blocking?
2. What can happen to event loops/schedulers?
3. Propose a fix.

### Exercise 5: RxJava Types

One source can emit many items and needs demand; another API returns only one result.

1. Choose Flowable or Observable for the demand-driven stream source?
2. Which type fits a one-shot result in RxJava?
3. Why is reading the semantics of each type important?

### Exercise 6: Durable Streams

An application uses SubmissionPublisher and requires replaying events after a process restart.

1. Does SubmissionPublisher provide durability?
2. Where should the durable log live?
3. What role does a reactive library still play once a broker exists?

### Exercise 7: Interoperability

An adapter returns Flow.Publisher while the pipeline uses a library requiring org.reactivestreams.Publisher.

1. Can the two types be passed directly?
2. What is needed at the boundary?
3. Which semantics must be checked across the bridge?

### Exercise 8: Migration

A custom pipeline has its own retries, buffers, cancellation, and metrics.

1. Which contracts must be documented before migration?
2. Why migrate boundary by boundary / operator by operator?
3. Which metrics compare before and after?

### Reference Answers

- **Exercise 1:** Reactive Streams are not strictly necessary because these are two one-shot results. CompletableFuture with thenCombine may suffice. If the endpoint becomes a continuous stream or needs demand/backpressure, the choice may change.
- **Exercise 2:** A future per record can accumulate many pending tasks with no shared demand protocol. Use Flow or a Reactive Streams–supporting library like Reactor/Flowable. Also specify ordering, ack/commit, retries, duplicates, durability, and overflow.
- **Exercise 3:** Test request(0)/negative, demand overflow, concurrent/reentrant requests, cancel races, serialized signals, terminal signals, and full buffers. Use the Reactive Streams TCK. A narrow adapter only translates the source protocol; the operator graph is delegated to a battle-tested library.
- **Exercise 4:** No. JDBC remains blocking. Event loops can be tied up, causing scheduler starvation and rising latency. Use a reactive database driver or offload blocking calls to a bounded worker pool with concurrency limits.
- **Exercise 5:** Flowable has the backpressure protocol; Observable does not share that protocol. Single fits a one-shot result, or Maybe/Completable depending on whether empty or value-less completion is possible. Each type has distinct lifecycle and error semantics.
- **Exercise 6:** No. SubmissionPublisher is an in-process publisher, not a durable log. Use a broker/stream platform to store events and offsets; reactive libraries can still orchestrate consumer processing inside each process.
- **Exercise 7:** No, they are two different interface types. An adapter/bridge is needed. Verify demand, cancellation, signal serialization, error propagation, context, and thread dispatch.
- **Exercise 8:** Document ordering, retry/backoff, buffer/overflow, cancellation, terminal/error, and metrics contracts. Replacing boundary by boundary isolates differences and simplifies rollbacks. Compare throughput, p95/p99 latency, memory, queue depth, retries, drops/rejects, cancellations, and error rates.

## Summary

Choose a reactive library when the graph needs operator composition, demand/backpressure, async boundaries, retry/error handling, schedulers, testing, and integrations beyond the low-level Flow protocol. CompletableFuture fits one-shot results; Flow/SubmissionPublisher fits simple internal publishers or JDK adapters; Reactor, RxJava, and Mutiny offer distinct operator models; Akka Streams/Pekko Streams target stream graph runtimes. Building an adapter for a custom source can make sense, whereas building the entire protocol yourself requires handling demand, signal serialization, cancellation races, buffering, errors, and conformance tests. Reactive libraries also do not automatically turn blocking I/O into non-blocking I/O, do not guarantee durable delivery, and do not make side effects exactly-once. Choose based on the graph, existing frameworks, operational readiness, and required semantics; then measure real workloads and test overload/failures before deploying to production.
