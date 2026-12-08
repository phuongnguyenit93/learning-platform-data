# Monitoring Queues, Demand, Connections, and Scheduler Utilization

In the `REACTIVE_PROGRAMMING` module, we build asynchronous pipelines following the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and testing in the Java ecosystem. A pipeline can be slow even when each individual operator looks simple. The cause often lies in accumulating queues, slow downstream consumption, exhausted connection pools, or overloaded schedulers.

Effective diagnostics require observing four signal groups together: **demand** shows how much data downstream is requesting; **queue** shows how many elements or tasks are waiting; **connection** shows whether requests are waiting for network/database resources or actively being processed; **scheduler** shows whether workers are busy or task backlogs are growing. Looking only at overall latency or process-wide CPU is rarely enough to locate the bottleneck.

## 1. Viewing Pipelines as Measurable Boundaries

A reactive request can pass through many stages: receiving data, transforming, calling services, waiting for a connection, writing to a database, and building a response. Each boundary can introduce queues or alter consumption speed.

```mermaid
flowchart LR
    A[HTTP ingress] --> B[Source / Publisher]
    B --> C[Operator queue]
    C --> D[Scheduler worker]
    D --> E[Connection pool]
    E --> F[Remote service / Database]
    F --> G[Downstream subscriber]
```

When latency rises, determine where requests are waiting:

- If `request(n)` is small or arrives late, downstream may be throttling the source.
- If the number of queued elements keeps climbing, production rate has exceeded processing speed for a sustained period.
- If the connection pool has many requests waiting to acquire, calls may not even be reaching the target server yet.
- If the scheduler has many pending tasks or long execution times, workers may be occupied or under-provisioned.

These signal groups interact. For instance, an exhausted connection pool causes Publishers to wait longer; waiting requests can fill downstream queues and extend completion times. Correlate the same time window and request/trace to identify the root cause.

## 2. Tracking Demand with `doOnRequest`

Reactive Streams controls flow rate via `Subscription.request(n)`. Subscribers send demand upstream; Publishers must not emit more `onNext` signals than the number of requested elements. Reactor provides `doOnRequest` to observe demand passing through a position in the pipeline.

```java
Flux<Event> events = eventSource.read()
    .doOnSubscribe(subscription ->
        log.debug("Subscribed to event source")
    )
    .doOnRequest(n ->
        log.debug("Upstream received demand: {}", n)
    )
    .doOnNext(event ->
        log.debug("Received event id={}", event.id())
    )
    .doOnError(error ->
        log.warn("Event source failed", error)
    )
    .doFinally(signal ->
        log.debug("Pipeline terminated: {}", signal)
    );
```

`doOnRequest` observes requests at its placement point. Because demand flows upstream, placing the operator at different positions can show different request amounts after operators like `publishOn`, `limitRate`, or `flatMap` adjust prefetching or concurrency.

A request of `Long.MAX_VALUE` represents unbounded demand at that boundary. This does not mean every queue in the pipeline is infinite or that the entire source can safely emit without limits; it only means the subscriber at that boundary did not bound elements with a finite demand.

Avoid logging every request and every element in high-volume production. Per-signal logging raises CPU and I/O load right when the system is already stressed. Prefer aggregated metrics, sampling, or time-boxed detailed logging during diagnostics.

## 3. Distinguishing Demand, Production Rate, and Consumption Rate

These three quantities answer different questions:

| Quantity | Meaning | Warning sign |
|---|---|---|
| Demand | Number of elements downstream permits upstream to emit | Small, stalled, or non-increasing requests |
| Production rate | Speed at which the source creates/emits elements | Sudden spikes or exceeding processing capacity |
| Consumption rate | Speed at which downstream processes elements | Drops due to slow I/O, busy CPU, or queued waiting |

If production rate exceeds consumption rate long enough, backlogs grow. With backpressure-compliant sources, demand slows down upstream. With unstoppable hot sources or external sources ignoring demand, you need a buffering, dropping, latest-value, or durable storage policy.

For example, `limitRate` splits demand into smaller batches:

```java
Flux<Event> controlled = eventSource.read()
    .limitRate(64)
    .doOnRequest(n -> metrics.recordUpstreamRequest(n));
```

`limitRate(64)` adjusts how Reactor requests data upstream in batches, preventing a huge request from propagating straight to the source. It does not increase downstream processing speed and does not replace concurrency limits on external calls.

## 4. Inspecting Operator Queues with `Scannable`

Some Reactor operators can be inspected via `Scannable`. This API exposes introspection attributes published by operators, such as buffered element count, capacity, prefetch, demand, cancellation state, and execution mode.

```java
Flux<Result> pipeline = source
    .publishOn(Schedulers.parallel(), 128)
    .map(this::transform);

Scannable root = Scannable.from(pipeline);

root.parents().forEach(operator -> {
    if (!operator.isScanAvailable()) {
        return;
    }

    Integer buffered = operator.scan(Scannable.Attr.BUFFERED);
    Integer capacity = operator.scan(Scannable.Attr.CAPACITY);
    Integer prefetch = operator.scan(Scannable.Attr.PREFETCH);
    Long requested = operator.scan(Scannable.Attr.REQUESTED_FROM_DOWNSTREAM);

    log.debug(
        "operator={} buffered={} capacity={} prefetch={} requested={}",
        operator.name(), buffered, capacity, prefetch, requested
    );
});
```

Not all attributes are supported by every operator. A `null` value or unavailable attribute does not necessarily mean a queue is empty; it may simply mean the operator does not expose that metric. `Scannable` is suited for diagnosing the structure and state of operators that support scanning, not as a contract for driving business logic.

In particular, `Scannable` provides a point-in-time snapshot. To track queue growth/shrinkage trends, sample periodically at an appropriate observability layer and avoid scanning the entire operator tree too frequently. For per-request pipelines, consider introspection overhead and instance counts.

## 5. Where Do Queues Live in a Pipeline?

Queues can appear in many places:

- `publishOn` needs a queue to pass signals to a downstream worker.
- `flatMap` may maintain multiple active inner Publishers and prefetch data from each branch.
- `buffer`, `onBackpressureBuffer`, and windowing operators hold elements until batch emission criteria are met.
- A scheduler may hold tasks waiting for worker execution.
- A connection pool maintains a queue of requests waiting for an available connection.
- HTTP clients, message brokers, or database drivers may maintain their own internal buffers.

A deep queue does not automatically prove the operator immediately preceding it is the culprit. Downstream might be slowed down by a database or remote API further along. Measure queue depth, queue wait time, processing time, and throughput together to locate the segment causing backlog.

With `flatMap`, two important parameters are concurrency and prefetch:

```java
Flux<EnrichedOrder> enriched = orders
    .flatMap(order -> inventoryClient.enrich(order), 8, 16);
```

Here, up to eight inner Publishers run concurrently and each inner has a configured prefetch of 16. Increasing concurrency can improve throughput when the dependency still has headroom, yet it also raises concurrent requests and connection pool pressure. If the pool has only 10 connections and many branches compete for connections, raising concurrency to hundreds may just create a longer queue waiting to acquire.

## 6. Measuring Pipelines with Micrometer

Reactor offers Micrometer integration in the `reactor-core-micrometer` artifact. With compatible Reactor versions, you can attach metrics to a pipeline using `Micrometer.metrics(registry)`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import reactor.core.observability.micrometer.Micrometer;

Flux<Order> observedOrders = orderSource
    .name("orders.processing")
    .tag("component", "order-service")
    .tap(Micrometer.metrics(registry));
```

Exact meter names and emitted sets depend on the Reactor version and registry configuration. This integration can record aspects such as subscription counts, processing durations, terminal signals, and request activity. Inspect the meters actually registered in your application rather than assuming every operator or version emits the exact same metric set.

When naming and tagging:

- Use stable, functional pipeline names like `orders.processing`.
- Tag by low-cardinality dimensions such as `component`, `operation`, or `result`.
- Do not tag by `orderId`, `userId`, trace ID, or unbounded input values.
- Keep trace IDs in tracing/logging context rather than turning every trace into a metric time series.

Overly high-cardinality tags inflate time-series count, memory, and metrics backend cost. To locate a specific request, use distributed tracing; to track trends and alerts, use aggregated metrics.

## 7. Tracking Schedulers and Task Backlogs

Schedulers execute scheduled callbacks and tasks. If workers are occupied by blocking I/O or long-running CPU work, other tasks must wait. Distinguish:

- **Worker utilization:** how much time workers spend busy.
- **Pending tasks:** tasks submitted but not yet started.
- **Execution duration:** how long callbacks/tasks run.
- **Queue wait:** time from submission until execution starts.
- **Rejected/overflow:** tasks rejected due to limits or a disposed scheduler.

With Reactor Micrometer, you can wrap a scheduler to measure tasks submitted through the wrapper:

```java
Scheduler rawScheduler = Schedulers.newBoundedElastic(
    12,
    500,
    "legacy-io"
);

Scheduler measuredScheduler = Micrometer.timedScheduler(
    rawScheduler,
    registry,
    "app.scheduler",
    Tags.of("name", "legacy-io")
);

Mono<Record> record = Mono.fromCallable(() -> legacyClient.load(id))
    .subscribeOn(measuredScheduler);
```

The wrapper measures tasks submitted directly through `measuredScheduler`. If another part of the application continues using `rawScheduler`, those tasks are not necessarily measured by the wrapper. Standardize where schedulers are provided and manage the lifecycle of application-created schedulers.

`boundedElastic` is suitable for isolating some blocking tasks, yet it still has thread and queue limits. If the backlog grows continuously, find overly long blocking callbacks, lower incoming concurrency, scale dependency capacity, or move to non-blocking APIs. Raising queue limits merely delays overload and increases latency and memory usage.

For CPU-bound tasks, `parallel` is usually a better choice. However, do not move blocking calls onto `parallel` just to avoid seeing a queue on `boundedElastic`; doing so ties up CPU workers waiting on I/O.

## 8. Diagnosing Connection Pools

A pipeline calling HTTP or a database may wait for a connection before sending a request. Thus, Publisher latency is not solely server processing time.

Useful connection pool metrics typically include:

| Metric | Meaning when elevated |
|---|---|
| Active connections | Many connections are in use; possibly near pool limit |
| Idle connections | Available connections; persistently low values may indicate insufficient pool capacity |
| Pending acquire | Requests waiting to borrow a connection |
| Acquire duration | Time spent waiting to obtain a connection |
| Max connections | Configured connection limit |
| Acquire timeout | Count or rate of failures to obtain a connection within the deadline |

With Reactor Netty, you can enable metrics on `ConnectionProvider`:

```java
ConnectionProvider provider = ConnectionProvider.builder("inventory-http")
    .maxConnections(80)
    .pendingAcquireMaxCount(160)
    .pendingAcquireTimeout(Duration.ofMillis(250))
    .metrics(true)
    .build();

HttpClient httpClient = HttpClient.create(provider);
```

Specific meters depend on the Reactor Netty version and registry. When observing, correlate active, idle, pending acquire, and acquire duration alongside request latency. A full pool when the target server has low CPU may indicate connections are held too long, response bodies are not consumed/released, or the pool cap is too small for the concurrency level.

For R2DBC connection pools, similarly track active/idle/pending acquisitions and connection acquire times. Do not just increase `maxSize`: databases also have connection limits and can be overwhelmed if multiple clients open oversized pools.

## 9. Separating Application Queues from Connection Pool Queues

Suppose `flatMap` has concurrency 100 while the HTTP connection pool allows only 20 connections. Up to many inner Publishers may be active while most requests wait to acquire a connection. At that point:

- Operator queues reflect elements or inner Publishers waiting to be processed.
- Pending acquire reflects requests waiting for a connection.
- Server processing time starts only after a connection is granted and the request reaches the server.

Looking only at total `WebClient` call duration can mislead you into blaming a slow remote server when most of the time was actually spent in pool acquisition. Separate request creation, connection acquisition, HTTP connection/exchange, and response reading where instrumentation supports it.

Tune concurrency based on dependency and pool capacity. A sound configuration bounds concurrent branches near downstream capacity, leaves headroom for other requests, and caps pending queues. When queues fill up, fail fast with clear overload signals rather than holding requests indefinitely.

## 10. Monitoring Subscriptions and Shared Connections

Beyond connection pools, reactive applications have subscriptions and connections to hot sources. With `ConnectableFlux`, subscribing downstream and connecting upstream are two separate actions:

```java
ConnectableFlux<Event> shared = eventSource.publish();

Disposable first = shared.subscribe(this::handleFirst);
Disposable second = shared.subscribe(this::handleSecond);

Disposable connection = shared.connect();
```

Register subscribers before calling `connect()` so they are ready to receive initial elements. `connect()` initiates the shared upstream subscription. Downstream subscribers jointly receive data from that connection. When ending the shared lifecycle, dispose the connection and downstream subscriptions according to your ownership design.

To observe lifecycles, attach callbacks at boundaries:

```java
Flux<Event> observed = shared
    .doOnSubscribe(s -> log.info("Downstream subscriber added"))
    .doFinally(signal -> log.info("Subscriber ended: {}", signal));
```

`doFinally` runs when a subscription ends via complete, error, or cancel. With multiple subscribers, downstream callbacks run per subscription; they do not represent the state of the shared upstream connection. Track the lifecycle of the connection returned by `connect()` separately.

## 11. Example Pipeline Observing Multiple Boundaries

The following example attaches logs/metrics at the source, scheduler switch, and HTTP call. In production, replace per-element logging with aggregated metrics or sampled tracing:

```java
Flux<OrderView> views = orderSource
    .name("orders.enrichment")
    .tag("operation", "enrich")
    .doOnRequest(n -> requestMetrics.record("source", n))
    .publishOn(Schedulers.parallel(), 64)
    .doOnNext(order -> stageMetrics.record("before-client"))
    .flatMap(order -> inventoryClient.findBySku(order.sku())
        .timeout(Duration.ofMillis(300))
        .map(inventory -> OrderView.from(order, inventory)),
        8,
        16
    )
    .doOnError(error -> errorMetrics.record("inventory", error))
    .doFinally(signal -> terminationMetrics.record(signal))
    .tap(Micrometer.metrics(registry));
```

When latency climbs, correlate:

1. Did demand requested from `orderSource` change?
2. Is the `publishOn` queue growing?
3. How many inventory calls are currently active?
4. Is the connection pool showing rising pending acquires or acquire durations?
5. Are timeouts and cancellations increasing alongside it?
6. Is the `parallel` scheduler occupied by blocking callbacks?

Do not register a separate meter per order. The metric `operation=enrich` keeps cardinality stable; `orderId` belongs in traces/logs when investigating a specific request.

## 12. Using BlockHound to Detect Unexpected Blocking

A common cause of scheduler starvation is calling blocking APIs on event-loop or CPU-bound worker threads. BlockHound can detect certain blocking operations on threads marked non-blocking in test environments.

```java
@BeforeAll
static void installBlockHound() {
    BlockHound.install();
}
```

Once installed in tests, if code invokes a disallowed blocking operation on a non-blocking thread, BlockHound can catch it and fail the test. Detection coverage depends on integrations and library allow-lists; do not treat passing BlockHound tests as proof that the entire path is free of blocking.

When blocking is detected:

- Offload the blocking task to `boundedElastic` if the library cannot yet be replaced.
- Switch to non-blocking drivers/clients when suitable alternatives exist.
- Avoid calling `.block()` inside pipelines running on event-loop threads.
- Measure callback execution times to find code holding workers too long.

## 13. Testing Demand, Cancellation, and Queue Behavior

`StepVerifier` lets you control demand to verify how a pipeline responds to partial requests:

```java
StepVerifier.create(Flux.range(1, 5), 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
```

The subscriber starts with zero demand, then requests two elements, then one more element, and finally cancels. The test confirms signals match granted demand.

You can observe requests in tests:

```java
List<Long> requests = new CopyOnWriteArrayList<>();

Flux<Integer> pipeline = Flux.range(1, 5)
    .doOnRequest(requests::add);

StepVerifier.create(pipeline, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();

assertFalse(requests.isEmpty());
```

When testing an operator with prefetch or `limitRate`, do not assert that every upstream request equals the exact downstream demand. Operators may prefetch according to configuration. Verify the contract of the specific pipeline segment and use tests to catch unintended changes during refactoring.

For time-based queues, use virtual time to test buffers and timeouts without waiting for wall-clock time. For connection pools, you need integration tests or a test server capable of controlling connection counts and response times; `StepVerifier` alone does not prove runtime pool sizing is correct.

## 14. Reading Signals to Identify Root Causes

| Observation | Possible cause | Next step to check |
|---|---|---|
| Operator queue grows, downstream throughput is low | Slow consumer or low concurrency | Measure callback durations and per-stage processing speeds |
| Demand is small or stops increasing | Downstream has not requested more, is waiting, or cancelled | Inspect subscriber, `limitRate`, `take`, and cancellations |
| Pending connection acquires rise | Pool full, connections held too long, or excessive concurrency | Measure active/idle, acquire duration, and connection hold time |
| Scheduler pending tasks rise | Workers busy, blocking, or burst submissions | Check task durations, blocking calls, and scheduler type |
| Low CPU yet high latency | Waiting on connections, network, locks, or queues | Separate acquire time, network time, and remote processing time |
| High CPU, growing queues | CPU-bound tasks exceed worker capacity | Profile callbacks, throttle inputs, or scale controlled parallelism |
| Cancellations rise alongside timeouts | Callers expiring or downstream no longer needs data | Correlate deadlines, timeouts, and cancellations via traces |

Do not draw conclusions from a single snapshot. Compare trends over time, normal-load baselines, and latency percentiles. A brief queue spike during a burst can be expected; a continuously growing queue that never drains indicates the system cannot keep up.

## 15. Alerting and Safe Operations

A good alert suite catches trends before users hit failures:

- Pending acquires exceed a threshold over a sustained window.
- Timeout or acquire-timeout rates increase.
- Queue occupancy stays high or approaches capacity.
- Scheduler task queues rise alongside execution duration.
- Throughput drops while active subscriptions increase.
- Cancellations spike or many requests keep running after caller deadlines have expired.

Choose thresholds based on actual capacity and baselines. Alerts expressed as a percentage of capacity are usually better than a fixed number across all environments. Never create per-request or per-order-ID alerts.

When the system is overloaded, prioritize concurrency limits, timeouts, pending queues, and admission control. Enlarging buffers, connection pools, or scheduler queues without addressing the root cause may merely shift failures to another tier and prolong resource retention.

## 16. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Measuring only overall latency | Cannot tell if requests wait in queues, pools, or remote services | Instrument individual boundaries and use traces |
| Treating `Long.MAX_VALUE` as an infinite queue | Confuses demand with buffer capacity | Track demand, queue, and capacity separately |
| Assuming all operators support `Scannable` identically | Misreads `null` values as empty queues | Check `isScanAvailable` and each attribute's support |
| Raising `flatMap` concurrency without considering pool size | Creates more pending acquires and dependency load | Align concurrency with downstream capacity |
| Enlarging scheduler queues to hide backlogs | Increases memory usage and tail latency | Find blocking tasks or overly fast sources |
| Tagging metrics by per-request IDs | Cardinality explodes | Use group tags; put IDs in traces/logs |
| Thinking downstream `doFinally` represents a shared connection | Misses multicast upstream lifecycle | Measure downstream subscriptions and shared connections separately |
| Logging every element during production overload | Logging adds load and obscures the issue | Use metrics, sampling, and time-boxed logging |

## 17. Outside-In Diagnostic Workflow

When a `Mono`/`Flux` pipeline is slow or showing overload symptoms, proceed in order:

1. **Define the scope:** affected endpoints, operations, dependencies, and time range.
2. **Measure per-stage latency:** separate internal processing, scheduler wait, connection acquisition, and remote calls.
3. **Inspect demand:** use metrics or `doOnRequest` to see how downstream is requesting data.
4. **Inspect queues:** check `BUFFERED`, `CAPACITY`, `PREFETCH` on scannable operators and queues at the client/pool tier.
5. **Inspect schedulers:** check pending tasks, task duration, worker utilization, and blocking calls.
6. **Inspect connection pools:** compare active, idle, pending acquire, acquire duration, and pool limits.
7. **Correlate cancellations/timeouts:** determine whether requests were cancelled by deadlines, downstream errors, or client disconnects.
8. **Tune one variable at a time:** concurrency, prefetch, queue capacity, pool size, or timeouts; re-measure p95/p99 and resource usage.
9. **Set up alerts:** monitor backlog and capacity trends before cascading overflows or timeouts happen.

Observing queues, demand, connections, and schedulers together helps distinguish fast producers, slow consumers, exhausted connection pools, and occupied workers. `doOnRequest` reveals demand at pipeline boundaries; `Scannable` inspects operators that expose attributes; Micrometer provides time-series metrics; scheduler and connection pool metrics pinpoint where tasks are waiting. Combining these signals with traces and demand/cancellation tests locates the exact tier causing backlogs and lets you tune limits to real capacity instead of blindly enlarging buffers or threads.
