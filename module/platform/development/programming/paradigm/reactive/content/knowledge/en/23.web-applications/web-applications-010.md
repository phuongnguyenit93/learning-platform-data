# Choosing WebFlux or a Blocking Web Model by Workload Characteristics

## Choosing an Execution Model Based on Application Work Type

When building a Java API, the question of whether to use Spring WebFlux or a blocking web model such as Spring MVC on Servlets is often framed as a framework choice. In reality, it is a decision about how the application uses threads, waits on I/O, manages concurrency, and structures its data-access layers.

The blocking web model typically assigns one worker thread per request: the thread calls the database or another service, waits for the result, and then continues building the response. This approach is straightforward and aligns with JDBC/JPA libraries and many business systems designed synchronously. When a request waits on I/O for a long time, the worker thread remains held during the wait.

Spring WebFlux is designed for asynchronous, non-blocking processing. On an event-loop-based server, a small number of threads can coordinate many connections waiting on I/O. Layers in the pipeline return `Mono` or `Flux`, allowing operations to be composed without dedicating a thread for the entire wait period. This model fits when an application performs extensive asynchronous I/O, requires streaming, or handles high connection concurrency with bounded threads.

Neither model is universally faster. An application primarily using synchronous JDBC/JPA can run simply and efficiently on Spring MVC. A gateway calling many non-blocking services or an API pushing continuous events can leverage WebFlux more effectively. The choice should be based on the full request path, including server, HTTP clients, database drivers, business libraries, and operational practices.

## Two Request-Processing Models

### Thread-per-Request in the Blocking Web Model

In the traditional Servlet model, the container accepts a request and assigns it to a worker thread. That thread runs the controller, calls services, accesses the database or external services, and writes the response. When a synchronous JDBC or HTTP call awaits a result, the thread stays waiting and cannot process another request during that time.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Servlet container
    participant W as Worker thread
    participant DB as Database
    C->>S: HTTP request
    S->>W: Assign request to worker
    W->>DB: Synchronous query
    Note over W,DB: Worker thread waits on I/O
    DB-->>W: Result
    W-->>S: Build response
    S-->>C: HTTP response
```

As concurrent requests increase, the container needs enough workers to serve them. If all workers are waiting on the database or external services, new requests must queue or be rejected per configuration. Enlarging the thread pool can admit more requests, yet also increases stack memory, scheduling overhead, context switching, and pressure on the database connection pool.

The strength of this model is sequential control flow, straightforward debugging, and compatibility with a rich blocking ecosystem. With JDBC, JPA/Hibernate, and libraries offering only synchronous APIs, keeping a synchronous model often avoids unnecessary translation overhead.

### Event Loop in Non-Blocking WebFlux

WebFlux can run on a non-blocking runtime such as Reactor Netty. The event loop receives I/O events, invokes callbacks when sockets are ready, and drives pipelines. An event-loop thread must not be held while waiting on databases or external services; instead, non-blocking operations register work and yield control so the event loop can handle other connections.

```mermaid
sequenceDiagram
    participant C1 as Client A
    participant C2 as Client B
    participant E as Event loop
    participant DB as Reactive database
    C1->>E: HTTP request A
    E->>DB: Register query A
    Note over E: Do not block; keep processing
    C2->>E: HTTP request B
    E->>DB: Register query B
    DB-->>E: Result B ready
    E-->>C2: HTTP response B
    DB-->>E: Result A ready
    E-->>C1: HTTP response A
```

While query A waits on the database, the event loop can accept request B or handle other signals. Once results are available, callbacks return to the pipeline to continue. Multiple requests can progress concurrently without pinning a dedicated thread to each I/O-waiting request.

WebFlux does not mean every operation runs on a single thread, nor does it mean the entire application runs in parallel automatically. Schedulers, clients, and operators may move work to other workers. The essential point is that I/O operations on the request path do not block coordinating threads while waiting.

## WebFlux Does Not Eliminate Threads; It Changes How Threads Are Used

A WebFlux application still uses threads to execute Java code. Event loops run short segments of work; schedulers can run CPU tasks or isolated blocking work; clients and drivers may maintain their own pools. The non-blocking advantage comes from not holding a thread solely to wait on I/O.

A WebFlux request can traverse multiple callbacks and workers throughout its lifecycle. Therefore, do not rely on thread-affinity assumptions, use `ThreadLocal` to store request metadata, or perform blocking operations inside event-loop callbacks. Use Reactor `Context` for subscription-scoped metadata and pick the right scheduler for each work type.

Calling `block()` on a pipeline from an event loop, or invoking JDBC/JPA directly inside `map`, `flatMap`, or a WebFlux controller, can block the coordinating thread. Even a few prolonged blocking calls can degrade event-loop responsiveness and impact many requests at once.

## Comparing by Workload Characteristics

| Characteristic | Spring MVC / Blocking Web Model | Spring WebFlux / Non-Blocking Model |
|---|---|---|
| Common processing style | Request runs on a worker thread; synchronous calls hold the thread while waiting | Asynchronous pipeline; threads are not held merely waiting on non-blocking I/O |
| Database I/O | JDBC/JPA fits naturally | Prefer reactive drivers such as R2DBC for a non-blocking path |
| HTTP service calls | Blocking clients integrate easily | WebClient or non-blocking clients fit naturally |
| Many requests waiting on I/O | Requires sufficient workers or async request handling; thread pool is bounded | Can manage many waiting connections with fewer event-loop threads |
| Heavy CPU computation | Use dedicated workers/executors if needed | Also requires bounded CPU schedulers; event loop must not run long computations |
| Streaming | Streaming and async supported depending on API/container | `Flux`, SSE, streaming responses, and WebSocket are natural use cases |
| Complexity | Familiar synchronous control flow | Requires understanding subscription, cancellation, backpressure, schedulers, and context |
| Existing blocking libraries | Integrate directly | Must isolate blocking or replace with non-blocking clients/drivers |
| Testing and debugging | Usually follows synchronous call stacks | Requires tracing async signals, context, and scheduler boundaries |

## When the Blocking Web Model Is the Reasonable Choice

Spring MVC is usually a suitable choice when most requests exhibit these traits:

- Business logic mainly calls JDBC/JPA or synchronous SDKs.
- Concurrent load stays within levels that worker threads and connection pools can serve reliably.
- Requests are short operations returning finite responses with little streaming demand.
- The team and existing systems already have effective synchronous operations, observability, and testing practices.
- The cost of migrating the entire data and service stack to reactive brings no measurable gain.

Example MVC controller calling a synchronous service:

```java
@RestController
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/orders/{id}")
    OrderView find(@PathVariable String id) {
        return orderService.findById(id);
    }
}
```

The controller returns the result object. The service can call JDBC/JPA repositories synchronously, keeping a linear call stack. When query times and load are well controlled, this model is straightforward to operate and avoids adding reactive complexity.

Spring MVC also supports asynchronous request processing via types such as `Callable`, `DeferredResult`, or `CompletionStage`. That can free the servlet request thread while awaiting an asynchronous result. However, it does not turn blocking JDBC/JPA calls into non-blocking I/O; if work is handed off to another executor and blocks there, thread resources are still consumed. Evaluate the actual APIs and executors rather than looking solely at the controller's return type.

## When WebFlux Has a Clear Advantage

WebFlux is worth considering when:

- A request aggregates data from multiple non-blocking services with significant concurrent I/O waiting.
- The application serves as a gateway, proxy, or API composition layer with high concurrent connections.
- Data is emitted continuously over SSE, WebSocket, or streaming HTTP.
- Pipelines must stream data to avoid collecting full results into large in-memory lists.
- Critical layers all offer non-blocking clients and drivers, keeping the path non-blocking from server to dependencies.
- The system needs to manage demand and cancellation across publishers to stop unneeded work.

Example WebFlux controller combining two reactive sources:

```java
import reactor.core.publisher.Mono;

@RestController
class ReactiveOrderController {
    private final ReactiveOrderService orderService;

    ReactiveOrderController(ReactiveOrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/reactive/orders/{id}")
    Mono<OrderView> find(@PathVariable String id) {
        return orderService.findView(id);
    }
}

class ReactiveOrderService {
    private final ReactiveOrderRepository orders;
    private final WebClient inventoryClient;

    Mono<OrderView> findView(String id) {
        return orders.findById(id)
            .flatMap(order -> inventoryClient.get()
                .uri("/inventory/{sku}", order.sku())
                .retrieve()
                .bodyToMono(Inventory.class)
                .map(inventory -> new OrderView(order, inventory)));
    }
}
```

The example assumes the repository uses a reactive driver and `WebClient` performs non-blocking HTTP. The controller returns `Mono<OrderView>` so the server subscribes and writes the response once the result is ready. There is no need to call `block()` to obtain `OrderView` inside the controller; doing so breaks pipeline benefits and can block the event loop.

For multi-element responses, controllers can return `Flux<T>` for streaming. Choose an appropriate HTTP format and semantics, such as JSON array, NDJSON, or Server-Sent Events. Calling `collectList()` before returning the response gathers all elements back into memory and loses incremental delivery benefits.

## Mixed Case: WebFlux with Remaining Blocking Dependencies

Not every system can replace JDBC/JPA or blocking SDKs immediately. Temporary integration is possible by isolating blocking operations onto `Schedulers.boundedElastic()`:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<LegacyOrder> findLegacyOrder(String id) {
    return Mono.fromCallable(() -> legacyJpaRepository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id)))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable` defers the JPA call until subscription. `subscribeOn(boundedElastic())` shifts the blocking operation to a pool designed to isolate blocking work, keeping it off the event loop. Still, the JPA call holds a worker for the duration of the query. The pool is bounded; when too many blocking operations wait concurrently, they queue and increase latency.

This is a useful bridge during migration or when an irreplaceable blocking library remains. It does not create a fully non-blocking path. If nearly every request executes blocking JDBC/JPA calls, WebFlux's advantages shrink considerably while the application still pays the cost of managing schedulers and reactive boundaries.

Do not call blocking methods directly in the pipeline:

```java
// Avoid: the JDBC/JPA call runs directly on the signal-emitting thread.
Mono<Order> unsafe = orderRepository.findById(id);

// Prefer: defer and isolate the blocking operation.
Mono<Order> isolated = Mono.fromCallable(() -> blockingRepository.findById(id))
    .subscribeOn(Schedulers.boundedElastic());
```

In real code, `orderRepository` in the first snippet would be a blocking repository to illustrate the issue. A reactive repository returning `Mono<Order>` does not need to be wrapped in `fromCallable` or shifted to `boundedElastic` simply because it accesses a database.

## How Do Java Virtual Threads Affect This Decision?

With Java 21 and later, virtual threads can make the thread-per-request model scale more easily for blocking workloads because the per-thread cost of waiting on I/O is lower than with traditional platform threads in many scenarios. Spring MVC and blocking libraries can benefit when the runtime and application configuration support virtual threads.

Virtual threads do not turn JDBC/JPA into reactive non-blocking I/O, do not create backpressure across the dependency chain, and do not remove database connection pool limits. If 5,000 requests wait concurrently while the database can only serve 100 connections, the database limit remains the bottleneck. Virtual threads help manage many waiting tasks more efficiently, yet do not increase target system capacity.

Consequently, virtual threads make the blocking web model a stronger contender for many I/O-bound applications using synchronous libraries. The decision still hinges on driver capabilities, streaming requirements, concurrent load, latency, and operational overhead. Do not migrate to WebFlux solely for high request concurrency if virtual-thread MVC already meets SLAs and keeps the system simpler.

## Backpressure and Streaming in WebFlux

Reactor uses Reactive Streams to pass demand between publisher and subscriber. With `Flux`, downstream can request data on demand; intermediate operators coordinate demand and may use prefetching or buffers. This helps when processing large or long-lived data streams.

However, do not assume Reactor backpressure automatically regulates the entire HTTP network, reverse proxies, brokers, and databases. Some sources are push-based and cannot pause; servers or clients may maintain separate buffers; HTTP protocols and proxies may buffer data. If an adapter receives data faster than downstream consumes it, pick an overflow strategy and bound queues. When responses use `Flux`, still monitor buffers, element sizes, and socket write rates.

Example of event streaming with SSE:

```java
import java.time.Duration;
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

@GetMapping(value = "/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerEvent> events() {
    return eventService.streamEvents()
        .timeout(Duration.ofSeconds(30));
}
```

This example assumes `eventService.streamEvents()` returns a `Flux` emitting events with an appropriate timeout policy. For long-lived SSE streams, inter-signal timeouts must be weighed carefully: if no event arrives for 30 seconds even though the source is healthy, the pipeline errors. An alternative is emitting heartbeats or tailoring timeouts to business requirements.

Streaming fits when clients need partial results or continuous events. If an endpoint simply returns a small, finite list, a standard JSON response in MVC may be simpler. WebFlux does not automatically make a small response faster just because it uses `Flux`.

## CPU-Bound Workloads Do Not Automatically Benefit from WebFlux

WebFlux efficiently addresses I/O waiting; it does not make heavy CPU computations run faster. If a controller performs image compression, large encryption, document rendering, or complex math directly on the event loop, the event loop is blocked and many other requests suffer.

For CPU-bound tasks, use a bounded CPU scheduler or a dedicated worker pool and control concurrency. If tasks can run in the background for a long time, consider enqueuing them into a job queue and returning a tracking ID instead of keeping HTTP requests open. Both MVC and WebFlux need explicit strategies for CPU-bound work; choosing WebFlux does not replace CPU workload partitioning.

## Costs and Risks of Choosing WebFlux

WebFlux can improve thread efficiency in I/O-bound workloads, but demands stricter engineering discipline:

- Any blocking call on the event loop can affect many requests simultaneously.
- Reactive drivers can have different behaviors, connection limits, and transaction models compared to JDBC/JPA.
- Asynchronous pipelines make call stacks harder to follow; solid tracing, correlation IDs, and metrics are essential.
- Cancellation must reach actual clients and resources; not every blocking API stops immediately.
- `flatMap` concurrency, prefetch, and buffers must be bounded to avoid spawning excessive requests or queued data.
- Request-scoped state should use Reactor Context or compatible context propagation rather than fixed `ThreadLocal`.
- Teams must understand `Mono`, `Flux`, demand, error recovery, schedulers, and testing with Reactor Test.

Additionally, WebFlux can run on different runtimes. Spring WebFlux supports non-blocking runtimes like Reactor Netty and can also run on compatible Servlet containers. Therefore, do not equate "WebFlux" with "Netty" in every deployment; check the actual runtime and server configuration. Likewise, Spring MVC is not limited to purely synchronous processing because it provides async request mechanisms.

## Decision Table by Workload

| System Characteristic | Initial Choice | Rationale and Conditions |
|---|---|---|
| Business CRUD, JDBC/JPA, short requests | Spring MVC | Matches synchronous drivers and readable call stacks |
| Gateway calling multiple non-blocking WebClient services | WebFlux | Holds waiting requests without pinning dedicated worker threads |
| SSE/WebSocket APIs or continuous streaming | WebFlux is often convenient | `Flux` and async model align with long-lived streams |
| Application relying heavily on blocking SDKs | Spring MVC is usually simpler | Avoids isolating blocking work across nearly every layer |
| WebFlux with only a small blocking dependency | Can use WebFlux with boundedElastic temporarily | Must bound the pool and measure queues; do not treat as fully non-blocking |
| Heavy I/O-bound load with non-blocking drivers and clients | WebFlux worth testing | Opportunity to reduce threads held waiting |
| Primarily CPU-bound tasks | Do not decide on MVC/WebFlux alone | Needs CPU worker pool, bounded concurrency, and offloading heavy work |
| Java 21+ with blocking workload suited to virtual threads | Evaluate MVC with virtual threads | Retains imperative model while lowering waiting-thread cost |

## Evaluate Through Benchmarks Instead of Guessing

Before migrating a live system from MVC to WebFlux, model a workload close to production. The same endpoint can perform differently depending on database latency, cache hit ratio, payload sizes, concurrent requests, and downstream service limits.

A comparison process can follow these steps:

1. **Choose a representative workload:** include fast requests, slow I/O-waiting requests, burst traffic, streaming if applicable, and error/timeout scenarios.
2. **Keep conditions equivalent:** same data, database, connection pools, client settings, CPU/RAM limits, and dependency versions when comparing.
3. **Measure throughput and latency:** track requests per second alongside p50, p95, and p99, not merely averages.
4. **Observe resources:** thread counts, CPU, heap, garbage collection, queues, active connections, and in-flight requests.
5. **Identify bottlenecks:** determine whether server threads, database, HTTP client, connection pool, or downstream services cap throughput.
6. **Test overload behavior:** ramp load to saturation, observe queue growth, timeouts, dependency errors, and post-burst recovery.
7. **Assess operational cost:** code complexity, tracing, testing, team skill, and effort to swap drivers/clients.

Benchmarks must run long enough to reach steady state and be repeated multiple times. Do not compare a warmed-up MVC run against a cold WebFlux run. Nor should you enlarge connection pools or thread pools on one side while leaving the other at defaults if the goal is a fair architectural comparison.

Metrics to examine side by side:

| Metric Group | What to Observe | Significance |
|---|---|---|
| Throughput | Requests/second at each load level | Overall serving capacity |
| Latency | p50, p95, p99, and timeout rate | Typical and tail request experience |
| Threads | Worker count, event loops, blocked threads | Execution resource utilization |
| CPU | Utilization, run queue, processing time | Separates CPU bottlenecks from I/O |
| Memory | Heap, allocation, GC, buffers | Detects growing queues or collections |
| Dependencies | Connection pool, query time, HTTP in-flight | Pinpoints bottlenecks outside the web server |
| Resilience | Retries, cancellation, errors, recovery time | Behavior when dependencies slow down or fail |

## Common Misconceptions

- **WebFlux is always faster than MVC:** benefits depend on workload and how non-blocking the entire dependency chain is.
- **Returning `Mono` is enough to make an app non-blocking:** if JDBC/JPA or `block()` is called inside, threads are still blocked.
- **MVC cannot handle asynchronous processing:** Spring MVC supports async request processing; distinguish async responses from end-to-end non-blocking I/O.
- **WebFlux mandates Netty:** WebFlux can run on non-blocking runtimes or compatible Servlet containers; verify the actual runtime.
- **Backpressure protects the entire system automatically:** buffers in adapters, servers, proxies, and brokers can still accumulate; bound and monitor every boundary.
- **Many concurrent requests mean parallel CPU execution:** I/O concurrency does not add CPU capacity for heavy computation.
- **Virtual threads make all reactive decisions obsolete:** virtual threads help blocking models scale better on some workloads, but do not provide Reactive Streams streaming, demand, or backpressure semantics.
- **boundedElastic can be used for every blocking call without bounds:** the pool has limits and queues; heavy blocking load still causes contention.

## Decision Process

Start by breaking down where a request spends its time: what percentage goes to CPU processing versus waiting on databases, HTTP, or message brokers. Next, audit whether libraries at each layer provide truly non-blocking APIs. If most of the path relies on JDBC/JPA and synchronous SDKs, Spring MVC is usually the natural choice. If requests primarily coordinate multiple non-blocking I/O operations, require streaming, or serve many idle/waiting connections, WebFlux can deliver clearer benefits.

Next, examine dependency and operational limits: connection pools, rate limits, timeouts, buffers, thread pools, and cancellation propagation. If blocking dependencies remain, identify precisely where they are isolated and measure boundedElastic's impact; never let blocking run on the event loop. On Java 21 or later, also compare MVC with virtual threads when the workload is predominantly blocking.

Finally, benchmark both options under identical workloads and infrastructure conditions. Pick the model that satisfies SLAs, expected traffic, and operational maintainability with reasonable complexity. WebFlux shines when the entire pipeline leverages asynchronous, non-blocking execution; the blocking web model remains a solid choice when the application ecosystem is naturally synchronous and load is well bounded. Grounding the decision in real workload characteristics ensures your Java application uses threads, I/O, and memory in line with its actual needs.
