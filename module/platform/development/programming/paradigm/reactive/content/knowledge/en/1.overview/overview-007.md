# Benefits, costs, and unsuitable cases

Reactive Programming helps model data and events arriving over time, especially when an application must wait on multiple I/O sources, process continuous data streams, or coordinate asynchronous tasks. In Java, Reactor provides `Mono` and `Flux` to represent pipelines; Reactive Streams defines the data-exchange contract between `Publisher` and `Subscriber`, in which subscribers can regulate demand via backpressure.

These capabilities can help a system use resources efficiently, respond early, and control data flow. However, reactive does not automatically make a program faster, does not turn a blocking library into a non-blocking one, and does not eliminate complexity. Choosing reactive is a decision about execution models and how the entire data path is organized. You must weigh benefits against actual workload, implementation cost, and the team's operational readiness.

## 1. What problem does reactive solve?

In the traditional synchronous model, a thread typically calls a function, waits for the result, and then proceeds to the next step. When a call must wait for the network, a database, or an external service, the execution thread can remain tied up even while the CPU is idle. If each request occupies a thread for the entire wait duration, thread counts and the memory reserved for them can grow rapidly as concurrent load increases.

The asynchronous model allows registering work and continuing processing when results become ready. Reactive adds a way to represent results as a stream of signals that can be composed with operators, canceled, and demand-regulated. In Reactor:

- `Mono<T>` represents zero or one element, accompanied by a completion or error signal.
- `Flux<T>` represents zero, one, or many elements, after which it can complete or error.
- `Publisher` emits signals to `Subscriber` according to the Reactive Streams contract.
- `Subscription` lets the subscriber request a number of elements (`request(n)`) or cancel the subscription (`cancel()`).

A `Mono` or `Flux` pipeline usually only describes work. It begins executing when a subscriber subscribes, such as when a web framework subscribes to the returned result or when the program calls a terminal operation like `subscribe` or `block`. Therefore, constructing a pipeline and triggering a pipeline are two distinct steps.

Reactive Streams defines the signal-passing and backpressure protocol. Reactor is a library implementing types and operators compliant with that protocol. Spring WebFlux, WebClient, and many other libraries integrate with Reactor, yet using an API that returns `Mono` or `Flux` is not enough to guarantee that the entire application is non-blocking. Components at both ends of the pipeline must also support this model or be properly isolated.

## 2. Benefits when applied properly

### 2.1. Efficient resource utilization during I/O waits

With asynchronous, non-blocking I/O, a bounded number of threads can serve many tasks waiting on the network or databases. Threads do not need to sit idle dedicated to each request throughout the entire I/O duration. This can reduce pressure on thread counts, stack memory, and context-switching overhead when the application handles many concurrent connections.

The clearest benefits typically appear in systems where I/O wait time dominates CPU processing time, such as APIs aggregating data from multiple services, gateways, notification systems, or applications maintaining many long-lived connections. Actual outcomes depend on drivers, HTTP clients, connection pools, resource limits, and scheduler configurations. Merely changing a controller to return `Mono` while still calling blocking JDBC on the event loop produces none of these benefits.

### 2.2. Clear composition of multiple asynchronous tasks

Reactor operators express relationships between steps in a pipeline. You can map data with `map`, switch to another publisher with `flatMap`, combine independent results with `zip`, group with `buffer`, or process elements with `concatMap` or `flatMap` depending on ordering and concurrency needs.

For example, an API needing to fetch a user profile and an order list from two independent endpoints can launch both requests and then combine the results:

```java
Mono<User> user = webClient.get()
    .uri("/users/{id}", userId)
    .retrieve()
    .bodyToMono(User.class);

Mono<List<Order>> orders = webClient.get()
    .uri("/users/{id}/orders", userId)
    .retrieve()
    .bodyToFlux(Order.class)
    .collectList();

return Mono.zip(user, orders)
    .map(result -> new UserOverview(result.getT1(), result.getT2()))
    .timeout(Duration.ofSeconds(2))
    .onErrorMap(TimeoutException.class,
        error -> new UpstreamTimeoutException("Service responded too slowly", error));
```

The example assumes `webClient`, `userId`, types, and exceptions are already declared. `Mono.zip` emits a result once both sources emit values; if either source errors, the combined pipeline errors as well. `timeout` sets a time limit for the combined result, while `onErrorMap` translates a timeout error into a domain exception. This style makes the relationship between both tasks, the deadline, and error translation explicit.

When ordering is mandatory, `concatMap` is usually more suitable than `flatMap`, because `flatMap` can execute inner publishers concurrently and emit results in completion order. Choose operators based on business semantics, not just line count.

### 2.3. Element-by-element processing and early responses

With `Flux`, an application can process each element as it arrives rather than waiting to load an entire dataset into a collection. This helps with data ingestion, log reading, event processing, large search results, notification streams, or server-sent events. Users can receive the first result before the entire source finishes.

Streaming processing can also reduce the need to hold all data in memory. However, this benefit only holds if the pipeline does not silently accumulate every element into an unbounded structure. Operations like `collectList`, `cache`, or `onBackpressureBuffer` can significantly increase memory usage if the source is large or unbounded.

### 2.4. Rate regulation and work cancellation

Backpressure lets a subscriber tell a publisher how many elements it is ready to receive. Instead of letting a producer emit faster than a consumer can handle, the pipeline can propagate demand back toward the source and limit the amount of queued data. This is critical when event generation and processing rates fluctuate.

The example below requests one element at a time after processing finishes. `BaseSubscriber` allows explicit demand control:

```java
Flux.range(1, 1_000)
    .map(this::transform)
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            persist(value);
            request(1);
        }
    });
```

In the example, the subscriber requests one element upon subscription and only requests the next element after `persist` completes. This illustrates demand; in production code you must handle write failures, decide whether to keep requesting or cancel the subscription, and avoid running blocking operations on an event loop.

Cancellation is also useful when a client closes a connection, a user leaves a screen, or results are no longer needed. When cancellation propagates to the source, unneeded work can stop and release resources. Actual effectiveness depends on whether the publisher and adapters support cancellation; an external call already dispatched may not be retractable.

### 2.5. Expressing error and timeout policies in the same pipeline

Reactor provides operators like `timeout`, `retryWhen`, `onErrorResume`, `onErrorReturn`, and `onErrorMap`. They make failure policies explicit: switching to a fallback source, retrying with bounds, mapping to a business error, or returning a replacement value.

These operators do not make errors disappear. For example, retrying a write operation can create duplicate records if the first attempt succeeded on the target system but the response was lost. Retry policies must account for error types, attempt counts, backoff intervals, timeouts, idempotency, and overall time budgets. When designed properly, pipelines expose error handling close to the workflow; when designed carelessly, they can mask failures or amplify load on an already struggling service.

## 3. Costs and complexity to accept

### 3.1. Harder-to-trace control flow

In synchronous code, a stack trace usually shows the call chain leading to a result. In an asynchronous pipeline, one step may be subscribed on one thread, execute on another thread, and emit signals after a delay. A stack trace at error time may not reflect the full subscription history. Reading logs chronologically also becomes harder when multiple requests interleave.

Teams need correlation IDs, structured logging, distributed tracing, and proper context propagation. Debugging requires understanding signals, subscriptions, and scheduler boundaries. This is a long-term design and operational cost, not merely a syntax learning curve.

### 3.2. Managing schedulers and thread boundaries

Reactive does not mean every operator runs on its own thread. Many operators execute on the thread emitting the signal until the pipeline crosses a scheduler boundary. Reactor provides common schedulers such as:

| Scheduler | Common purpose | Notes |
| --- | --- | --- |
| `Schedulers.parallel()` | CPU-bound work that can run in parallel | Do not use for blocking I/O waits |
| `Schedulers.boundedElastic()` | Isolating hard-to-remove blocking calls | Resource-bounded; monitor load and queues |
| `Schedulers.single()` | Work requiring execution on a single sequential thread | Can become a bottleneck if overloaded |
| `Schedulers.immediate()` | Executes immediately on the current thread | Creates no thread-switching boundary |

`subscribeOn` affects where subscription begins and upstream initialization runs. `publishOn` creates an execution boundary for downstream operators starting from where it is placed. Misplacing schedulers can block the event loop, increase thread switches, or build large queues. Propagating context such as authentication, tracing, and transactions across asynchronous boundaries must also be verified with proper context mechanisms; never assume `ThreadLocal` is present across every thread.

If calling a blocking library is unavoidable, that call can be isolated:

```java
Mono<Result> result = Mono.fromCallable(() -> legacyClient.fetch(key))
    .subscribeOn(Schedulers.boundedElastic());
```

This code keeps the blocking call from occupying the calling pipeline's event loop, yet `legacyClient.fetch` itself remains blocking. When most of an application relies on synchronous libraries, wrapping every call this way can increase complexity without achieving the efficiency of an end-to-end non-blocking system.

### 3.3. Backpressure requires policies at every boundary

Backpressure only works when data sources and adapters participate properly in the contract. A callback source, message broker, or external API might not support Reactive Streams demand. When adapting such a source into a `Flux`, the application must choose how to handle slow consumers: buffer, drop new elements, drop old elements, keep the latest element, or slow down the source if permitted.

Every choice has business consequences. Unbounded buffering can exhaust memory; dropping elements can lose events; keeping the latest value may not suit transactional streams; slowing the source can increase latency or impact upstream systems. Thus, define buffer limits, prefetch counts, overload behavior, and metric observability. Backpressure is a throttling protocol, not a guarantee that memory will never grow.

### 3.4. Error semantics and retries can easily distort business logic

In Reactor, an error is a terminal signal for the current pipeline. To continue with a replacement value or another publisher, you must express that using the right operator. Placing an overly broad `onErrorResume` can turn severe failures into seemingly valid results. Unbounded retries can hold resources too long and increase load when the target service is failing.

Operations with side effects—such as payments, sending emails, or writing data—must be designed to be idempotent if they can be retried. Distinguish transient errors from non-recoverable errors, cap retry counts and total timeouts, and log enough context for investigation. Never use error handling to hide data-contract violations.

### 3.5. Testing and maintenance require specialized tooling

Pipeline testing must verify values, order, emission timing, completion signals, errors, and cancellation. Reactor Test provides `StepVerifier` to inspect signals from `Mono` and `Flux` without relying on arbitrary sleep durations.

```java
StepVerifier.create(service.findEvents())
    .expectNext("created", "updated")
    .verifyComplete();

StepVerifier.create(service.loadMissingItem())
    .expectError(NotFoundException.class)
    .verify();
```

For pipelines using delays or timers, `StepVerifier.withVirtualTime` can test virtual time to avoid slowing down test suites. Tests still must be designed to verify critical behaviors such as concurrency limits, ordering, retries, and backpressure; verifying only that a pipeline emits a value is insufficient for complex flows.

Teams also need conventions for publisher variable naming, where subscriptions terminate, context handling, and scheduler placement. If every developer uses operators in an inconsistent style, code review and maintenance become significantly harder.

### 3.6. Ecosystem integration can negate benefits

An application that is non-blocking in only a few layers while calling JDBC, JPA, or blocking libraries on hot paths still pays blocking wait costs. In that situation, the system may have to maintain both reactive and imperative models, along with adapters and operational rules for both. Converting data, transactions, security, and context between the two models multiplies the cases requiring testing.

Before choosing reactive, check support across database drivers, HTTP clients, message brokers, security libraries, tracing, and frameworks in use. If critical dependencies lack reliable non-blocking integrations, overall gains may be smaller than migration costs.

### 3.7. Runtime overhead and no automatic speedup for CPU-bound work

Pipelines, subscriptions, signal coordination, queues, and thread switching all carry overhead. For small, finite tasks with low concurrency, imperative code or Java Streams can be simpler and faster. Reactive also does not make heavy CPU calculations finish faster simply because they are written with `Flux`; utilizing multiple cores requires choosing an appropriate parallel strategy and measuring overhead.

Performance must be evaluated under realistic workloads: throughput, p95/p99 latency, connection counts, CPU and heap usage, thread counts, queue lengths, timeout rates, and behavior when external dependencies slow down. A benchmark measuring only the happy path under ideal conditions does not reflect a system's load capacity.

## 4. Cases where reactive is usually unsuitable

Reactive is not the default choice for every Java application. The following situations are usually better started with an imperative model or a simpler solution:

1. **Simple CRUD with moderate load and low concurrent I/O.** If requests mainly read or write a few tables, processing times are short, and the thread-per-request model handles the load, Spring MVC with JDBC/JPA is usually easier to develop, debug, and staff for maintenance.
2. **Most dependencies are blocking.** If databases, SDKs, and internal services all use synchronous APIs, wrapping them with `Mono.fromCallable` does not make the system non-blocking. A clearly bounded thread pool in an imperative architecture can control load with fewer concepts.
3. **Purely CPU-bound tasks.** Encryption, compression, image processing, or heavy computation require CPU work-partitioning strategies and bounded parallelism. Reactive can help combine asynchronous results, but does not inherently speed up computation. A suitable executor or parallel stream can be easier to understand.
4. **Short, sequential, finite workflows.** A multi-step workflow that must run sequentially, lacks multiple event sources, and does not need incremental streaming results is usually clearer as synchronous functions. Adding publishers, schedulers, and operators can obscure control flow.
5. **Small batches or scheduled scripts.** For finite datasets of moderate size, loops or Java Streams are usually clear enough. Only use `Flux` when there is a real requirement for streaming, demand limiting, asynchronous data sources, or integration with an existing reactive pipeline.
6. **The team lacks time to build operational capability.** If the system lacks structured logging, tracing, asynchronous debugging skills, and proper testing conventions, incident-handling costs can outweigh resource savings. You can adopt it in a small scope to build experience before expanding.

These cases are not absolute prohibitions. A CRUD application may still have one event stream needing reactive; a reactive system may still call one isolated blocking component. Decisions should rest on the characteristics of each processing flow and the capabilities of the entire dependency chain.

## 5. How to choose a model for a problem

Before introducing Reactive Programming into a module, answer these questions:

| Evaluation question | Signals leaning toward reactive | Signals leaning toward imperative |
| --- | --- | --- |
| How does data arrive? | Continuous event streams, many elements, needs processing as data arrives | One request produces one finite result |
| Where is most time spent? | Waiting on high concurrent I/O | CPU computation or few I/O operations |
| Is rate regulation needed? | Producers and consumers have mismatched speeds; requires demand, bounded buffers, or cancellation | Small, finite data with no overload concerns |
| How do dependencies support it? | Key drivers and clients have non-blocking APIs with good Reactor integration | Most critical libraries are blocking |
| Is incremental output needed? | Yes, clients can consume results progressively | No, only the final result is needed |
| Can the team operate it? | Has logging, tracing, testing, and asynchronous experience | Lacks tooling or time to build that capability |

A sound decision should start from measurable requirements, such as concurrent requests, I/O wait ratio, data stream size, memory limits, or target latency. Then build a small representative slice of the real path: receiving requests, calling dependencies, processing results, handling errors, and returning responses. Measure both normal operation and scenarios where a dependency is slow or failing.

If choosing reactive, keep pipelines at meaningful boundaries: return `Mono` or `Flux` from the service layer, let the framework or appropriate orchestration layer manage subscriptions, limit concurrency and buffers, and record context. Avoid calling `block()` inside pipelines because it turns a step into a synchronous wait and can stall the event loop. Also avoid calling `subscribe()` arbitrarily inside services, as creating independent subscriptions detaches work from request lifecycles, complicating error management and cancellation.

If choosing imperative, use bounded thread pools and connection pools, set timeouts on external calls, and measure under load. Imperative does not mean ignoring concurrency or resource management. Both models require limits, timeouts, observability, and clear error policies.

## 6. Design warning signs to review

- **Having `block()` inside a pipeline running on an event loop:** check whether publishers can be composed end to end or whether blocking calls need isolation on an appropriate scheduler.
- **Having `subscribe()` inside a business layer:** verify who owns the subscription's lifecycle, errors, and cancellation; normally the business layer should return publishers for the caller to coordinate.
- **Using `flatMap` when business rules require ordering:** consider `concatMap` or an appropriate strategy for limiting concurrency and ordering results.
- **Buffers growing continuously when consumers are slow:** define memory limits and overflow policies; never use unbounded buffers to hide speed mismatches.
- **Retries causing duplicate data or load spikes:** check idempotency, error types, attempt limits, backoff, and total timeouts.
- **Pipelines running on an unsuitable scheduler:** clearly separate CPU-bound work, non-blocking I/O, and blocking calls; switch threads only for specific reasons.
- **Logs hard to correlate across steps of a request:** add correlation IDs, tracing, and context propagation across asynchronous boundaries.

## 7. Conclusion

Reactive Programming is valuable when a problem truly involves asynchronous data streams, high concurrent I/O, incremental result emission, or producer–consumer rate regulation. `Mono`, `Flux`, combining operators, and backpressure provide a unified way to express those flows. Resource and load-handling benefits materialize only when critical components support non-blocking execution and pipelines are properly bounded, observed, and tested.

In return, the development team must understand subscriptions, signals, schedulers, cancellation, context, backpressure, and error semantics. When work is small, sequential, CPU-bound, or dominated by blocking libraries, the imperative model usually carries lower total cost. Choose based on workload characteristics and business requirements, validate with measurements, and expand reactive where it solves concrete problems.
