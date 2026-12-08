# Knowledge scope and learning sequence from model to application

Reactive Programming in Java is a way of organizing processing around data and event streams that may arrive over time. Learners need to understand how a source emits data, how consumers subscribe to receive data, how rates are regulated, and how a pipeline ends upon completion, error, or cancellation. On that foundation, Reactor provides `Mono` and `Flux` to compose asynchronous steps; Java frameworks and libraries help bring pipelines into real-world applications.

The learning scope of this module moves from model to application: grasping reactive thinking and the Reactive Streams contract, working with Reactor data types and operators, controlling execution, designing error policies, integrating I/O, and finally testing and evaluating a complete pipeline. This sequence is intentional. Starting by chaining operators without understanding subscription, demand, or terminal signals often leads to code that works in small examples but becomes difficult to control when load increases or a dependent service fails.

## 1. Objectives and knowledge boundaries

After completing the learning path, learners will be able to:

- Explain when the reactive model is beneficial, its associated costs, and when a simpler imperative model is the better choice.
- Distinguish data streams, business events, and Reactive Streams signals.
- Describe the roles of `Publisher`, `Subscriber`, `Subscription`, demand, backpressure, cancellation, `onComplete`, and `onError`.
- Choose `Mono` or `Flux` based on element cardinality and compose pipelines without arbitrarily blocking execution threads.
- Use transformation, filtering, combining, serialization, throttling, and error-handling operators according to business semantics.
- Select appropriate schedulers and thread-switching boundaries; identify and isolate blocking calls.
- Integrate publishers with reactive I/O components in the Java ecosystem while recognizing blocking boundaries in the system.
- Test values, ordering, timing, errors, cancellation, and demand; evaluate pipelines using operational metrics.

The module focuses on reactive thinking, Reactive Streams, and practical Reactor usage in Java applications. Foundational knowledge of Java, object-oriented programming, generics, lambdas, exceptions, HTTP, and concurrency remains necessary. Topics such as designing entire distributed event-driven architectures, deep operation of message brokers, distributed algorithms, or advanced JVM tuning can support system deployment, but do not replace the core goals of the module.

## 2. Learning map

The roadmap is divided into dependent stages. Each stage answers a question and builds the foundation for the next stage.

```mermaid
flowchart TD
    A[1. Reactive thinking and data streams] --> B[2. Reactive Streams and backpressure]
    B --> C[3. Mono, Flux, and subscription lifecycle]
    C --> D[4. Operators and pipeline composition]
    D --> E[5. Schedulers, concurrency, and context]
    E --> F[6. Errors, timeouts, retries, and cancellation]
    F --> G[7. I/O integration in Java applications]
    G --> H[8. Testing and observing pipelines]
    H --> I[9. Building and evaluating applications]
```

The order above is the recommended learning path. When working on a specific project, you can revisit an earlier stage to adjust the model, demand, or error policy. Completing a syntax example should not be mistaken for mastering an entire stage; each part should be verified through a scenario with observable behavior.

## 3. Stage 1 — Understanding the problem and reactive thinking

First, compare synchronous processing with asynchronous processing. In typical imperative code, the caller invokes a function and receives the result before proceeding. When an operation must wait on a network or database, the thread may be held for the duration of the wait. The asynchronous model allows registering work and handling the result when ready; the reactive model adds a way to represent signal streams, compose steps, and regulate consumed data volume.

In this stage, study:

- Why concurrent I/O and continuously arriving data can put pressure on threads, memory, and queues.
- Differences between asynchronous, non-blocking, and reactive.
- Concepts of finite/continuous data streams, business events, and protocol signals.
- Benefits, costs, and cases unsuitable for reactive.

Practical example: an API aggregating customer information from profiles and orders. Two HTTP calls can wait independently; a reactive pipeline can coordinate them without holding a separate thread waiting for each response. However, the benefit only materializes if the HTTP client and critical I/O components support non-blocking execution. If blocking JDBC is still called inside an event loop, the design must be revisited.

**Expected outcome:** able to describe the problem reactive solves, identify which parts mainly wait on I/O versus CPU computation, and explain why to choose or not choose reactive for a processing flow.

## 4. Stage 2 — Mastering the Reactive Streams contract

Once you understand why the reactive model is needed, learn the underlying protocol before diving deeply into Reactor. Reactive Streams standardizes how publishers and subscribers exchange data, especially how subscribers declare data reception demand.

Components to grasp:

| Component or signal | Role |
| --- | --- |
| `Publisher<T>` | Source emitting zero or more elements of type `T` |
| `Subscriber<T>` | Party subscribing to receive signals and process elements |
| `Subscription` | Link allowing the subscriber to call `request(n)` and `cancel()` |
| `onSubscribe` | Delivers the subscription to the subscriber after subscribing |
| `request(n)` | Declares demand, i.e., how many more elements the subscriber is ready to receive |
| `onNext(value)` | Emits one data element |
| `onComplete()` | Terminates the stream normally |
| `onError(error)` | Terminates the stream due to an error |
| `cancel()` | Requests to stop receiving data through the subscription |

Backpressure is an essential part of this contract. When a consumer processes slowly, demand helps regulate the number of elements transferred. However, not every source can be slowed down: callbacks or external devices may not support demand. Adapters must then apply explicit policies such as bounded buffering, dropping elements, keeping the latest value, or signaling overload.

Learners must also distinguish terminal signals from business data. `onComplete` and `onError` terminate the subscription; they are not elements emitted via `onNext`. After this stage, you should be able to read a publisher–subscriber lifecycle diagram and explain what happens when a subscriber requests more data or cancels a subscription.

**Expected outcome:** accurately describe the sequence of subscription, demand, data emission, completion, errors, and cancellation; identify risks when the consumer is slower than the producer.

## 5. Stage 3 — Getting familiar with Mono, Flux, and subscription

Reactor provides two commonly used publisher types:

| Type | Number of elements | Examples |
| --- | --- | --- |
| `Mono<T>` | Zero or one | Finding an account, fetching configuration, saving an order |
| `Flux<T>` | Zero, one, or many | Reading a list, processing an event sequence, streaming data in chunks |

Learn how to create publishers from values, collections, ranges, callables, empty sources, and errors. Also distinguish three moments in time: pipeline declaration, subscription registration, and signal emission. Many Reactor pipelines are lazy: creating a `Mono` or `Flux` does not mean the I/O call has executed. Subscription triggers data emission.

Cold and hot concepts also belong to this stage. A cold publisher typically creates a separate stream for each subscriber; a hot publisher shares an ongoing stream, and late subscribers may miss already-emitted data if the source does not replay. When using `share`, `publish`, `replay`, or `Sinks`, understand subscriber counts, start timing, buffers, and source lifecycles.

Examples of different outcomes:

```java
Mono<String> found = Mono.just("account-42");
Mono<String> missing = Mono.empty();
Mono<String> failed = Mono.error(new IllegalStateException("Repository unavailable"));

Flux<Integer> finite = Flux.range(1, 3);
Flux<Integer> empty = Flux.empty();
```

`Mono.empty()` is normal completion with no value; `Mono.error` terminates with an error. Reactive Streams forbids emitting `null` via `onNext`, so use an empty publisher or a data type explicitly representing absence.

**Expected outcome:** choose `Mono` or `Flux` correctly, explain lazy subscription, distinguish empty from error, and predict basic behavior of cold/hot publishers.

## 6. Stage 4 — Composing pipelines with operators

Once you understand publisher types and subscription lifecycles, learn how to chain processing steps. Each operator creates a new publisher from an upstream publisher and supplies results downstream.

| Group | Representative operators | Questions to answer |
| --- | --- | --- |
| Transform and filter | `map`, `filter`, `handle` | Which values are transformed or retained? |
| Switch publisher | `flatMap`, `concatMap`, `flatMapSequential` | Do inner tasks run concurrently or sequentially? Is order preserved? |
| Combine sources | `zip`, `merge`, `concat`, `when` | Are sources paired, interleaved, or sequenced? |
| Collect and split data | `collectList`, `buffer`, `window`, `groupBy` | Is it necessary to hold data in memory or create groups? |
| Limit stream | `take`, `limitRate`, `onBackpressureBuffer` | When to stop receiving, cap demand, or handle overflow? |
| Observe | `doOnNext`, `doOnError`, `doFinally` | Which signals should be recorded for debugging and metrics? |

For example, two independent calls can be combined with `Mono.zip`:

```java
Mono<User> user = userClient.findById(userId);
Mono<List<Order>> orders = orderClient.findByUserId(userId).collectList();

Mono<UserOverview> overview = Mono.zip(user, orders)
    .map(tuple -> new UserOverview(tuple.getT1(), tuple.getT2()));
```

This snippet describes two sources that both need values to build a `UserOverview`. In real projects, define behavior when a source is empty, errors, or is slower than the request deadline. `flatMap` is useful when one value leads to another publisher; `concatMap` fits when inner publishers must execute sequentially and preserve source order. Do not choose an operator simply for concise syntax: start from requirements on ordering, concurrency, and memory.

**Expected outcome:** build pipelines combining sources, transformations, filters, and compositions; explain emission order, concurrency, and implications of collection-gathering operations.

## 7. Stage 5 — Schedulers, concurrency, and context

Reactive does not automatically allocate a thread per operator. Many steps run on the signal-emitting thread until the pipeline crosses a scheduler boundary. Therefore, learners need to know where work is running and when to switch threads.

Common schedulers in Reactor:

| Scheduler | Common purpose | Notes |
| --- | --- | --- |
| `Schedulers.parallel()` | CPU-bound work that can run in parallel | Do not use for blocking I/O waits |
| `Schedulers.boundedElastic()` | Isolating hard-to-remove blocking calls | Resource-bounded; monitor load and queues |
| `Schedulers.single()` | Work requiring sequential execution on one thread | Can become a bottleneck |
| `Schedulers.immediate()` | Executes on the current thread | Creates no thread-switching boundary |

`subscribeOn` affects where subscription begins and upstream initialization runs. `publishOn` switches execution of downstream operators from the point where it is placed. Using a scheduler needs a specific reason; excessive thread switching creates overhead, while running blocking work on an event loop can stall many requests.

When a blocking library cannot yet be replaced, that call can be isolated:

```java
Mono<LegacyResult> result = Mono.fromCallable(() -> legacyClient.fetch(key))
    .subscribeOn(Schedulers.boundedElastic());
```

This is an isolation measure; the `legacyClient.fetch` call itself remains blocking. Alongside schedulers, learn how to propagate context such as correlation IDs, tracing, security, and transactions across asynchronous boundaries. Never assume `ThreadLocal` is always present across every thread.

**Expected outcome:** distinguish CPU-bound, non-blocking I/O, and blocking I/O; explain where `publishOn` and `subscribeOn` take effect; avoid blocking event loops and know how to observe context.

## 8. Stage 6 — Errors, timeouts, retries, and cancellation

In Reactive Streams, `onError` is a terminal signal. To recover, the pipeline must convert the error into another publisher or replacement value using an explicit policy. Reactor provides operators such as `onErrorMap`, `onErrorResume`, `onErrorReturn`, `retryWhen`, `timeout`, and `doFinally`.

Learn to distinguish:

- Business errors should not be retried, such as invalid input data.
- Infrastructure errors may be transient and can be retried with bounds if the operation is safe.
- A timeout is a wait deadline; a timeout does not prove the target system has not executed the operation.
- Cancellation is a request to stop consuming; actual ability to halt work depends on the publisher and adapter.

Retrying an operation with side effects can produce duplicate outcomes if the first attempt succeeded server-side but the response was lost. Thus, evaluate idempotency, error types, attempt counts, backoff, jitter, total timeout, and load limits. An overly broad `onErrorResume` can turn severe failures into seemingly valid results; every fallback must reflect proper business semantics.

**Expected outcome:** design bounded error policies, explain retry risks, set appropriate timeouts, and handle cancellation when clients no longer need results.

## 9. Stage 7 — I/O integration in the Java ecosystem

After mastering publishers, operators, schedulers, and errors, bring pipelines to application boundaries. A reactive application typically combines multiple components: HTTP server, HTTP client, data stores, message brokers, caches, and internal services.

Integration points to explore:

1. **Web endpoints:** Spring WebFlux can accept and return reactive types like `Mono<T>` or `Flux<T>`. Understand how the framework manages subscription and cancellation tied to the request lifecycle.
2. **HTTP clients:** WebClient provides a reactive API for calling external services, converting bodies into `Mono` or `Flux`, setting timeouts, and mapping HTTP errors to application errors.
3. **Databases:** R2DBC provides a reactive relational access API when supported by the corresponding driver. JDBC/JPA is blocking; returning a `Mono` wrapped around a JDBC query does not make that query non-blocking.
4. **Message brokers and callback sources:** adapters can convert messages or callbacks into publishers. Check each technology's semantics for acknowledgment, redelivery, ordering, demand, and buffering.
5. **Transactions and context:** reactive transactions must be managed via the corresponding framework's reactive context. Do not assume transactions bind to a single thread as in traditional imperative code.

Example of a service aggregating results from two WebClient sources:

```java
public Mono<CustomerSummary> getSummary(String customerId) {
    Mono<Customer> customer = customerClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class);

    Mono<List<Order>> orders = orderClient.get()
        .uri("/customers/{id}/orders", customerId)
        .retrieve()
        .bodyToFlux(Order.class)
        .collectList();

    return Mono.zip(customer, orders)
        .map(tuple -> new CustomerSummary(tuple.getT1(), tuple.getT2()))
        .timeout(Duration.ofSeconds(3));
}
```

This is an illustrative example; clients, domain types, and imports must be declared in the application. The service returns a publisher so the caller or framework manages the subscription. Add error-mapping policies, fallbacks if appropriate, and timeout observability. Avoid calling `block()` inside pipelines or `subscribe()` arbitrarily in services, as they can strip the caller of control over lifecycle, errors, and cancellation.

**Expected outcome:** build a reactive request flow from endpoint through client and service, identify blocking dependencies, and explain boundaries responsible for subscription management.

## 10. Stage 8 — Testing and observing pipelines

Reactive testing must verify signals over time, not just check a final value. Reactor Test provides `StepVerifier` to subscribe to a publisher and inspect elements, errors, completion, demand, and cancellation. For pipelines using delays or timers, `withVirtualTime` allows testing time without long real-world waits.

Example of testing a publisher:

```java
StepVerifier.create(Flux.just("created", "paid"))
    .expectNext("created")
    .expectNext("paid")
    .verifyComplete();

StepVerifier.create(Mono.error(new NotFoundException()))
    .expectError(NotFoundException.class)
    .verify();
```

Beyond values and errors, test ordering, concurrency limits, retries, timeouts, cancellation, and backpressure according to pipeline requirements. Avoid using `Thread.sleep` to synchronize tests when signals can be verified with `StepVerifier` or virtual time.

Runtime observability must combine structured logging, correlation IDs, distributed tracing, and metrics. Useful metrics include throughput, p95/p99 latency, connection counts, thread counts, CPU, heap, buffer/queue sizes, timeouts, retries, and error rates. When dedicated schedulers or source adapters are used, monitor their utilization and overload states.

**Expected outcome:** write tests verifying both success and failure, test timers with virtual time when appropriate, and choose metrics capable of detecting bottlenecks or growing queues.

## 11. Stage 9 — Completing a reactive application

The final stage combines prior knowledge into a runnable and evaluable application slice. You can pick a customer data aggregation problem, an order status tracking API, or a live notification stream. The practice scope should be small enough to inspect every decision, yet include I/O, errors, and consumption demand.

A suggested implementation workflow:

1. **Define requirements:** what data is emitted, which sources produce data, concurrent request counts, business ordering, and target latency.
2. **Choose the model:** decide where to use `Mono`, where to use `Flux`, and identify which dependencies have non-blocking APIs.
3. **Design the pipeline:** connect sources, operators, and combining branches; specify concurrency, ordering, and buffer limits.
4. **Design lifecycle:** determine who subscribes, who owns the subscription, when completion occurs, how errors are handled, and how work is canceled.
5. **Design execution:** place schedulers at necessary boundaries; isolate blocking calls and propagate context.
6. **Design error handling:** set timeouts, bounded retries, and fallbacks matching idempotency and business requirements.
7. **Test:** verify data, ordering, terminal signals, demand, cancellation, and behavior when dependencies are slow or failing.
8. **Measure:** run representative load, tracking latency, throughput, CPU, heap, threads, connection pools, and queues.

A practical application is considered complete when you can explain the data path from source to consumer, justify resource bounds, test critical branches, and show how to detect incidents in production. Merely returning `Mono` from a controller does not prove the entire path is non-blocking or handles load well.

## 12. How to study and practice stage by stage

Each stage should be studied in a cycle: read the model, predict behavior, write a small example, observe signals, and change one condition to inspect the outcome. For example, when learning demand, vary the requested element count; when learning `flatMap`, create inner publishers with differing completion times; when learning timeouts, simulate a slow source; when learning cancellation, cancel a subscription before the source completes.

There is no need to memorize every Reactor operator. It is more important to know how to look up operators by semantics, understand impacts on ordering and demand, and verify with tests. When encountering a hard-to-read pipeline, split it into named steps, identify upstream/downstream, mark scheduler boundaries, and find where the subscription is owned.

| Signs of stage mastery | How to self-verify |
| --- | --- |
| Understands the model | Can explain why reactive fits a specific workload and cite cases where it should not be chosen |
| Understands Reactive Streams | Can draw the subscription lifecycle and explain demand, terminal signals, and cancellation |
| Uses Mono/Flux | Distinguishes empty/error, cold/hot, and assembly/subscription |
| Composes operators | Predicts ordering, concurrency, zip results, and impact of collection-gathering operations |
| Controls execution | Identifies appropriate threads/schedulers and isolates blocking calls |
| Handles errors | Designs timeouts, bounded retries, and fallbacks without distorting semantics |
| Integrates applications | Traces publishers across endpoints, clients, and data stores |
| Tests/operates | Has signal tests and metrics detecting overload, timeouts, and errors |

## 13. Learning and design mistakes to avoid

- Learning operators before understanding publisher, subscriber, and subscription, resulting in uncertainty about who triggers or owns the work.
- Assuming every API returning `Mono`/`Flux` is non-blocking, even when blocking libraries are called underneath.
- Using `block()` to extract results mid-pipeline or calling `subscribe()` in services without clear lifecycle ownership.
- Using `flatMap` when business rules require sequential ordering, or raising concurrency without bounds.
- Gathering an entire stream into memory with `collectList` or unbounded buffers when the source can be very large.
- Retrying every error without considering idempotency, backoff, timeouts, and target service load.
- Ignoring cancellation, causing work to continue even when clients no longer need results.
- Testing only the happy path without checking errors, timeouts, demand, and slow-source behavior.
- Evaluating performance with a simple benchmark without observing latency, heap, threads, connection pools, and queues under realistic load.

## 14. Module completion criteria

Learners complete the module when they can explain the Reactive Streams model in their own words, build `Mono`/`Flux` pipelines for a practical problem, combine operators according to ordering and concurrency requirements, place schedulers appropriately, design bounded error handling, integrate reactive I/O, and write tests checking key signals. Learners must also be able to pinpoint where blocking remains, how demand is handled, how cancellation takes effect, and which metrics evaluate the system.

The progression from model to application gives each technique a clear place: the contract explains how data is exchanged; `Mono` and `Flux` represent publishers; operators describe transformations and coordination; schedulers determine where execution runs; error policies and cancellation manage lifecycle; integration, testing, and observability prove the pipeline works in a Java application. This provides the foundation for advancing to deeper reactive topics while retaining the ability to explain and control system behavior.
