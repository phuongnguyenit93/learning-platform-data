# Measuring Stage-by-Stage Latency to Determine the Real Cost of Layer Boundaries

This lesson belongs to the **Performance and Deployment** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the **Learning Software Organization with Layered Architecture** curriculum. Layered architecture introduces responsibility boundaries such as presentation, application, domain, and data access. Each boundary can add method calls, data conversions, validation, or orchestration. To know whether those boundaries significantly affect performance, you need to measure processing time by stage and place those measurements in the context of the entire request.

A slow request does not mean every layer is slow. Most of the time may be spent on database queries, waiting for the connection pool, calling network services, concurrency locks, or thread queues. Conversely, many small conversion steps can also accumulate into noticeable cost on a high-throughput path. Measuring properly helps the team identify where time is actually spent before changing the architectural structure.

After this lesson, you will be able to choose measurement points at layer boundaries, distinguish inclusive time from exclusive time for a stage, use metrics/tracing to locate bottlenecks, and evaluate the cost of internal calls compared to I/O or deployment boundaries.

## 1. Start from end-to-end time

**End-to-end latency** is the time from when an operation begins at a chosen boundary until the result completes at that boundary. For an HTTP API, it is usually measured from when the server receives the request until the server sends the response; if you want to measure user experience, you also need to measure on the client side from sending the request until receiving and finishing processing the response.

Before measuring individual layers, clearly define:

- Start and end points of the measurement: the whole request, a use case, a query, or a client-side operation.
- Request type: endpoint, use case, data size, cache state, and execution branches.
- Load conditions: number of concurrent requests, throughput, test data, warm-up state, and deployment environment.
- Metrics to observe: latency, throughput, error rate, CPU, memory, pools/queues, and related resources.

Without an end-to-end measurement, a 20 ms stage might look significant when in reality it accounts for only a small fraction of an 800 ms request. Conversely, a 20 ms stage inside a 25 ms request can be a clear optimization target.

## 2. Choose measurement points at layer boundaries

In an order-creation request, measurement points can be placed at meaningful boundaries:

1. **HTTP/server:** time the request spends passing through the server and middleware until the response completes.
2. **Presentation/controller:** request binding, format validation, DTO mapping, and converting the result into a response.
3. **Application/use case:** time coordinating the use case, including domain and data access calls.
4. **Domain:** time computing business rules, pricing, or state transitions.
5. **Data access:** time acquiring a connection, executing queries, and mapping data in the adapter/repository.
6. **Database or external service:** time executing the query or waiting for a response from another system, if observable separately.

```mermaid
flowchart TD
    Request["HTTP request starts"]
    Server["Server / filter chain"]
    Presentation["Presentation\nController + DTO mapping"]
    Application["Application\nUse-case orchestration"]
    Domain["Domain\nBusiness computation"]
    Data["Data access\nRepository / DAO"]
    DB[(Database)]
    Response["Response completes"]
    Request --> Server --> Presentation --> Application
    Application --> Domain
    Application --> Data --> DB
    Domain --> Application
    DB --> Data --> Application --> Presentation --> Response
```

It is not necessary to instrument every method. Start at the boundaries the team wants to compare or suspects carry high cost. One span per getter/setter or per line of code usually generates heavy data volume and overhead without helping explain performance.

### An illustrative trace example

Suppose a request has a server latency of 180 ms. When broken down into non-overlapping exclusive intervals, the illustrative measurements might look like this:

| Exclusive stage | Illustrative time | Interpretation |
|---|---:|---|
| Controller, binding, and response mapping | 8 ms | Receiving DTO, format validation, and building response |
| Application orchestration | 12 ms | Preparing command, calling collaborators, and handling result |
| Domain computation | 3 ms | Business checks and calculations |
| Repository/DAO outside DB time | 18 ms | Data conversion, adapter handling, and local steps |
| JDBC and database wait/execution | 95 ms | Acquiring connection, sending query, waiting on database, and reading results |
| Serialization/response handling | 7 ms | Writing body and completing response |
| Unlabeled wait or other overhead | 37 ms | Scheduler, contention, middleware, or uninstrumented intervals |
| **Total** | **180 ms** | **Equals end-to-end latency in the example** |

The numbers only illustrate how to decompose time. In a real trace, database time may be a child span inside the repository span; in that case, you must not add both inclusive spans into the total because that would double-count. Check the waterfall or compute exclusive time to see how much each interval contributes on its own.

## 3. Inclusive time and exclusive time

When a span contains child spans, there are two ways to read its duration:

- **Inclusive time:** the entire duration of the span, including child calls. For example, an application span may take 140 ms because it calls the repository and waits on the database.
- **Exclusive time:** the time inside the span that does not belong to measured child spans. It indicates the work performed directly by that stage under the current instrumentation model.

Suppose `PlaceOrderService.execute()` takes 130 ms; inside it, `OrderRepository.save()` takes 105 ms and domain computation takes 4 ms. The inclusive time of the application stage is 130 ms, not 130 + 105 + 4. The exclusive part is approximately 21 ms if the child spans cover their corresponding intervals accurately and do not overlap. If tasks run in parallel, calculating exclusive time and summing child spans is more complex; the sum of child span durations can exceed the parent's wall-clock time.

Do not subtract measurements mechanically when they do not share the same start/end points or are not properly nested. A DB span may exclude connection pool wait time if instrumentation starts after acquiring the connection. Conversely, a repository span may include pool wait, mapping, and the DB call. Span names and instrumentation placement must accurately describe what is being measured.

## 4. Distinguish wall-clock time, CPU time, and wait time

**Wall-clock time** is actual elapsed time. It includes thread execution time, waiting for I/O, waiting for locks, waiting for the connection pool, and time paused by the scheduler. This is usually the most important metric when measuring user-perceived latency.

**CPU time** is the time the CPU actually spends executing the measured thread/process. A request with 500 ms wall-clock time but only 20 ms CPU time may be waiting on the database, network, locks, or queues. Optimizing a CPU loop in this case is unlikely to improve latency as much as addressing the cause of waiting.

Types of wait to examine:

- **Connection pool wait:** the application has no idle connection and must wait for the pool to allocate one.
- **Database wait:** the database waits on I/O, locks, resources, or complex query execution.
- **Network wait:** calling a remote API, broker, or database over the network.
- **Lock/contention:** a thread waits for a synchronized lock, semaphore, or database lock.
- **Queue/scheduler wait:** a request waits for a worker thread, executor, or event loop to process it.

An aggregate span usually only tells you which stage is slow. To distinguish CPU from wait, combine tracing with thread dumps, CPU profiling, pool/database metrics, and OS/runtime observation.

## 5. Measuring with metrics and tracing

### Metrics answer aggregate questions over time

A metric is a numerical measurement aggregated across a group of events over a time window, for example:

- Histograms or timers of endpoint/use-case latency.
- Throughput, requests per second, and error rate.
- In-flight request count, queue depth, and wait time.
- Connection pool active/idle/pending counts and connection acquisition time.
- CPU, heap, garbage collection, and thread count.

Metrics are suited for tracking trends, comparing before/after deployments, and detecting when p95/p99 increases. Average alone often hides slow tail requests. Inspect percentiles such as p50, p95, and p99 alongside throughput and error rate.

### Distributed tracing answers where a specific request went

A trace consists of spans with parent-child relationships. A trace can show an HTTP request calling a use case, the use case calling a repository, and the repository calling a database or external service. The waterfall helps find long-running stages, sequential calls, parallel calls, and unlabeled wait gaps.

Metrics and tracing complement each other: metrics show whether an issue is frequent and widespread; traces help investigate a specific request. Logs containing trace ID/span ID help correlate error details with the request path.

### Micrometer Timer for synchronous stages

In Spring Boot using Micrometer, you can time an operation and record it into a registry:

```java
@Component
public class TimedOrderLookup {
    private final OrderRepository orders;
    private final MeterRegistry registry;

    public TimedOrderLookup(OrderRepository orders,
                            MeterRegistry registry) {
        this.orders = orders;
        this.registry = registry;
    }

    public Optional<Order> find(OrderId id) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return orders.findById(id);
        } finally {
            sample.stop(registry.timer("orders.repository.find"));
        }
    }
}
```

This is a minimal example; an appropriate registry/exporter configuration is needed to observe the metric. Metric names should be stable and describe the operation. Do not add `orderId`, email, full URL, or arbitrary values as tags because high cardinality can cause excessive memory usage and slow queries in the metrics system. Use tags with bounded value sets such as operation, outcome, or adapter type.

`Timer` measures the duration of synchronous code on the current thread. If a method only starts an async task and returns, this timer measures the launch time rather than the task completion time. For async tasks, measure both start and completion in the callback/completion stage or use tracing context to connect spans.

### OpenTelemetry span to inspect a request's path

When you need to link stages inside a trace, you can create a span for a notable operation:

```java
public Order loadOrder(UUID id) {
    Span span = tracer.spanBuilder("OrderRepository.load")
            .startSpan();
    try (Scope scope = span.makeCurrent()) {
        return repository.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));
    } catch (RuntimeException ex) {
        span.recordException(ex);
        span.setStatus(StatusCode.ERROR);
        throw ex;
    } finally {
        span.end();
    }
}
```

The example assumes `tracer` is a configured OpenTelemetry `Tracer` and the corresponding `Span`, `Scope`, and `StatusCode` imports are present. In a real application, prefer automatic instrumentation from frameworks/clients/databases when it provides suitable spans; add manual spans for business boundaries that are not yet observed. Avoid creating duplicate spans for the same operation if automatic instrumentation already records it.

## 6. Measuring the cost of calls across layer boundaries

### In-process calls

A Java call from a controller to an application service or from a service to a domain object is typically a call within the same JVM. Its cost depends on JIT, allocation, dispatch, data size, and the work performed inside. Calling a method itself is usually very small compared to a database query or network call, but many mappings/copies/validations or object allocations on a hot path can accumulate into real cost.

To determine the cost of a boundary, compare equivalent parts:

- Time calling the service and executing business logic using the real implementation.
- Time mapping DTO/domain/persistence models.
- Number of objects created, allocation rate, and GC.
- Number of repository/DAO calls and SQL statements generated.
- Total latency when increasing forwarding layers or changing how operations are grouped.

Do not conclude that an abstraction slows down the application merely because there is an extra interface or class. The JIT can inline small calls; the real cost usually lies in the work inside, allocations, queries, or resource contention. Measure before merging layers or removing abstractions.

### I/O and deployment tier boundaries

When a layer calls a database or another service over the network, latency can include pool wait, serialization, network round trips, queueing on the receiving side, and remote processing time. This is substantially larger than internal calls in many systems.

If you split the application layer and data access into two separate processes, an internal call can turn into a network call. In that case, you must also measure serialization, DNS/TLS if applicable, retries, timeouts, queues, connection reuse, and inter-region deployment latency. Separating logical layers does not require separating physical tiers; keeping multiple layers in the same process keeps internal communication simple.

## 7. Microbenchmarks and load testing under traffic are different tasks

### Microbenchmarks for small code snippets

If you want to compare two mapping approaches or two pure Java algorithms, use a benchmarking tool such as JMH. JMH manages warm-up, forks, measurement iterations, and JIT pitfalls far better than a hand-written `System.currentTimeMillis()` loop.

A meaningful benchmark needs to:

- Use representative data and prevent the compiler from eliminating unused results.
- Include warm-up so the JIT optimizes before recording measurements.
- Run multiple forks/iterations to observe variance.
- Keep the environment and JVM configuration equivalent when comparing.
- Measure allocation or throughput if that is the factor being optimized, not only average latency.

A microbenchmark does not represent full-request latency, because it usually excludes the database, network, pools, contention, and real load behavior.

### Load testing for use cases and APIs

To know how the architecture behaves under load, run load tests with realistic request profiles, data, and concurrency. Monitor latency percentiles, throughput, error rate, CPU, heap/GC, thread pools, connection pools, and the database simultaneously. As concurrency rises, a component can shift from fast to bottlenecked due to pools or locks; a sequential benchmark will not detect that.

Compare the baseline and the modified version under nearly identical conditions. Record commit/build, JVM flags, instance count, database, dataset, cache state, warm-up duration, and load profile. Changing multiple factors at once makes it hard to isolate the cause of the results.

## 8. Common pitfalls in layered performance measurement

1. **Looking only at the average.** The average can look fine even when a small percentage of requests are very slow. Inspect p50/p95/p99, throughput, and error rate.
2. **Summing inclusive spans.** A parent span already contains its child spans; adding them double-counts time. Inspect the waterfall and exclusive time.
3. **Instrumenting too many tiny points.** Heavy instrumentation increases overhead, noise, and cardinality. Measure meaningful boundaries first, then add detail when needed.
4. **Confusing wait time with CPU.** A long-running method may mostly be waiting on the database or a lock. Combine tracing, profilers, and resource metrics.
5. **Measuring only in a local environment.** A local database, warm cache, and zero network load do not represent production. Use a realistic environment and dataset.
6. **Benchmarking immediately after startup.** JIT, class loading, connection pools, and caches are not yet stabilized. Use warm-up and multiple runs.
7. **Using IDs as metric tags.** Unbounded-cardinality tags increase storage and query cost. Put request identifiers in traces/logs, not metric labels.
8. **Optimizing one stage while inflating another.** Caching may reduce queries but increase memory and stale-data risk; batching reduces round trips but adds batching wait latency. Measure end-to-end after changes.
9. **Treating a measurement as a root cause.** A long span shows where time goes, not always why. Investigate the corresponding lock, query plan, pool, CPU, or network issue.

## 9. Practical bottleneck investigation workflow

A workflow you can apply to a slow endpoint:

1. **Identify symptoms:** which endpoint/use case is slow, what p95/p99 looks like, since when, and under what request types and load.
2. **Measure the end-to-end baseline:** record latency, throughput, error rate, and run conditions.
3. **Open representative traces:** inspect span order, inclusive/exclusive durations, sequential/parallel calls, and uninstrumented gaps.
4. **Isolate the region:** determine whether time is spent mainly in controller/application/domain, pool, database, or external services.
5. **Drill down in the right place:** use a CPU profiler/flame graph for CPU; query plans and DB metrics for SQL; pool metrics for connection wait; thread dumps for locks/queues.
6. **Propose a small change:** optimize queries, reduce redundant mapping, batch calls, tune pools, or change boundaries if measurements prove it necessary.
7. **Re-measure under equivalent conditions:** compare percentiles, throughput, error rate, and resources; verify business behavior remains intact.

### Example of interpreting results

If a trace shows a 180 ms request where JDBC/database accounts for about 95 ms, repository mapping takes 18 ms, and application/domain takes only 15 ms, merging application with domain is unlikely to yield a large improvement. Inspect query plans, indexes, round-trip count, and connection pool first. If a query change cuts DB time from 95 ms to 30 ms, re-measure end-to-end to confirm the actual improvement.

If the database takes only 10 ms while controller/application spends 70 ms mapping thousands of objects or repeatedly calling the same service, check allocations, call counts, algorithms, and fetched data. In that case, optimizing the processing structure or using a projection may be much more effective.

## 10. Principles for evaluating layer boundary cost

Stage-by-stage timing helps answer architectural questions with data: which boundaries actually add cost, which parts are waiting on I/O, which parts consume CPU, and which parts are not worth optimizing. Keep an end-to-end measurement as your anchor; instrument meaningful boundaries; read inclusive/exclusive time correctly; and combine traces with metrics, profilers, and load tests.

In Java/Spring applications, you can start with HTTP server metrics and traces, then add spans for use cases or repositories when observability is missing. Only split or merge layers when measurements reveal a specific cost and the change preserves responsibilities, testability, and business correctness. The goal is to reduce latency and increase throughput according to real needs, not to make the diagram have fewer layers.
