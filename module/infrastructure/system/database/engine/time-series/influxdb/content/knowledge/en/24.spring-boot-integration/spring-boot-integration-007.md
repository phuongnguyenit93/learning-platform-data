# Handling Blocking Calls in Servlet or Reactive Applications

> **Chapter: Spring Boot Integration.** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, helping learners organize and query time-series data for metrics, sensors, and events. This lesson shows how to invoke the InfluxDB Java client in Spring Boot when using Spring MVC on the Servlet stack or Spring WebFlux on the Reactive stack. The focus is on identifying blocking calls, keeping the event-loop unblocked, offloading synchronous APIs to a bounded scheduler when needed, or using the Reactive Streams client to stream data according to subscriber demand.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the threading models of Spring MVC/Servlet and Spring WebFlux.
2. Identify InfluxDB Java client APIs that block the calling thread versus APIs that return asynchronous results.
3. Integrate the InfluxDB client as a Spring-managed bean with clear open/close lifecycles.
4. Use QueryApi and WriteApiBlocking in Servlet applications.
5. Use Callable or WebAsyncTask to offload blocking work to an AsyncTaskExecutor in Spring MVC.
6. Wrap blocking calls with Mono.fromCallable or Mono.fromRunnable and Schedulers.boundedElastic in WebFlux.
7. Use influxdb-client-reactive to convert Publishers to Flux/Mono while preserving backpressure.
8. Avoid common mistakes such as calling block() on the event-loop, eager Mono.just(), or calling subscribe() inside services.
9. Configure timeouts, concurrency limits, and queues to protect the application when InfluxDB is slow.
10. Test data paths, cancellation, error handling, and load pressure across both models.

## 2. Choosing the Right Execution Model

Spring MVC and Spring WebFlux can both serve HTTP APIs in Spring Boot, yet their thread usage differs.

| Characteristic | Spring MVC / Servlet | Spring WebFlux |
|---|---|---|
| Processing model | Imperative; a request is normally bound to a worker thread | Reactive; event-loop and callbacks |
| I/O assumption | May block the current thread | Must not block the event-loop |
| Resources while waiting on network | Worker thread remains occupied | Event-loop can serve other requests |
| Common return types | DTO, List, ResponseEntity | Mono, Flux |
| Blocking libraries | Directly usable if load is bounded | Must offload to a dedicated scheduler |
| Reactive Streams libraries | Can be integrated | Natural fit |

Spring MVC assumes the application may block request threads when calling remote services. The Servlet container uses a larger thread pool to absorb I/O wait operations. Spring WebFlux assumes request processing is non-blocking; the event-loop typically has a small thread count close to the CPU core count. If a WebFlux request invokes InfluxDB synchronously and waits on network I/O directly on the event-loop, other requests sharing that event-loop stall as well.

**Important point:** WebFlux running on Tomcat or Jetty is still WebFlux. Having a Servlet container underneath does not turn WebFlux code into Spring MVC. Distinguish the application's programming model from the server runtime type.

### 2.1. Do Not Equate the Servlet Container with Spring MVC

Spring Boot can run Spring WebFlux on Netty, Tomcat, or Jetty. When using WebFlux, the execution contract remains non-blocking. Do not introduce Servlet Filters or blocking Servlet API operations into a WebFlux pipeline without valid reasons and supported adapters.

If the system relies heavily on JDBC, JPA, or other blocking libraries, Spring MVC is usually the more natural choice. You can combine WebClient or reactive publishers inside MVC without rewriting the entire application onto WebFlux.

### 2.2. Selection Flowchart

```mermaid
flowchart TD
    A["Spring Boot receives request"] --> B{"Which model does the app use?"}
    B -->|Spring MVC / Servlet| C{"Is the InfluxDB API blocking?"}
    C -->|Yes| D["Call on request worker or Callable/WebAsyncTask"]
    C -->|No| E["Return Publisher / reactive type if appropriate"]
    B -->|Spring WebFlux| F{"Is reactive InfluxDB client available?"}
    F -->|Yes| G["Flux.from(Publisher) / Mono"]
    F -->|No| H["Mono.fromCallable or fromRunnable"]
    H --> I["subscribeOn(boundedElastic)"]
    G --> J["Preserve backpressure and cancellation"]
    I --> K["Dedicated bounded worker"]
```

## 3. Which InfluxDB Java APIs Block the Thread?

In the InfluxDB 2.x Java client, APIs have similar names yet distinct semantics.

| API | Type | Behavior |
|---|---|---|
| QueryApi.query(query) | Synchronous | Waits for query completion and returns a List |
| QueryApi.query(query, onNext, onError, onComplete) | Asynchronous callback | Streams records to callbacks |
| WriteApiBlocking.writePoint/writePoints | Synchronous | Waits for HTTP write completion, throws on error |
| WriteApi.writePoint/writePoints | Asynchronous | Enqueues points into background pipeline; outcomes reported via events |
| QueryReactiveApi.query | Reactive Publisher | Streams results per Reactive Streams |
| WriteReactiveApi.writeMeasurements/writePoints | Reactive Publisher | Writes via publisher and reports completion via publisher |

### 3.1. Synchronous QueryApi Can Load Full Results into a List

Example:

```java
QueryApi queryApi = influxDBClient.getQueryApi();

List<Temperature> rows =
    queryApi.query(fluxQuery, Temperature.class);
```

This call blocks the current thread until querying and mapping finish. It fits MVC applications or blocking background jobs. Never call it directly on a WebFlux event-loop.

APIs returning a List also warrant caution for large queries because the entire result set is materialized in memory. For large point counts, use callback streaming or the reactive client to process records incrementally.

### 3.2. WriteApiBlocking Blocks Until the Write Completes

```java
WriteApiBlocking writeApi = influxDBClient.getWriteApiBlocking();

writeApi.writePoint(point);
```

WriteApiBlocking writes directly without background batching, jitter, or WriteApi backpressure. The calling thread waits for the operation to complete and may receive an InfluxException.

This is a clear choice when business logic must know immediately on the processing thread whether a write succeeded or failed. For continuous telemetry, WriteApi or the reactive write API is usually more appropriate.

### 3.3. Asynchronous WriteApi Is Not Equivalent to a Publisher

```java
WriteApi writeApi = influxDBClient.makeWriteApi();

writeApi.writePoint(point);
```

This call places the point into a background write pipeline and typically returns quickly. That does not mean InfluxDB has confirmed the data. Outcomes are observed through WriteSuccessEvent, WriteRetriableErrorEvent, WriteErrorEvent, and BackpressureEvent.

Do not write:

```java
return Mono.fromRunnable(() -> writeApi.writePoint(point));
```

and treat Mono completion as proof that the server finished writing. The Mono only wraps the enqueue call; WriteApi's HTTP request and retries happen afterward. If a publisher completing on write confirmation is required, use the reactive client or a dedicated confirmation mechanism.

## 4. Managing the InfluxDB Client in Spring Boot

Create the client once in the application context and reuse it. Never create new clients, connection pools, and background resources per HTTP request.

### 4.1. Properties Configuration

Example application.yml:

```yaml
app:
  influx:
    url: http://localhost:8086
    org: telemetry-team
    bucket: telemetry
```

Spring Boot binds the environment variable APP_INFLUX_TOKEN to app.influx.token. Provide this variable from a secret manager or deployment environment; never commit real tokens to source control.

### 4.2. Typed Configuration Binding

```java
@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    String url,
    String token,
    String org,
    String bucket
) {}
```

Enable configuration properties scanning in the Spring Boot application or register this class with @EnableConfigurationProperties.

### 4.3. Beans for the Blocking 2.x Java Client

Dependency:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
```

Example configuration:

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxBlockingConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }

    @Bean
    QueryApi influxQueryApi(InfluxDBClient client) {
        return client.getQueryApi();
    }

    @Bean
    WriteApiBlocking influxWriteApiBlocking(InfluxDBClient client) {
        return client.getWriteApiBlocking();
    }
}
```

Spring manages the client bean and invokes close when the application context shuts down. QueryApi and WriteApiBlocking come from the same client; do not close each API object separately. Never call close inside individual service methods.

### 4.4. Configuring the Reactive Client

For WebFlux, use the dedicated reactive artifact:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-reactive</artifactId>
    <version>8.0.0</version>
</dependency>
```

The reactive client provides QueryReactiveApi and WriteReactiveApi. These APIs return Reactive Streams Publishers that Reactor can consume via Flux.from or Mono.from.

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxReactiveConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClientReactive influxDBClientReactive(
            InfluxProperties properties) {

        return InfluxDBClientReactiveFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }
}
```

Use one client bean for the application lifecycle. Never close the client right after constructing a Publisher, because Publishers are cold: the request to InfluxDB starts only when a subscriber subscribes. If the client closes before subscription occurs, the pipeline fails.

### 4.5. Do Not Mix Both Client Types Arbitrarily

An application can have both blocking and reactive clients, but use cases should be clearly separated and each client bean managed explicitly. If an application uses only WebFlux and the reactive client, do not add a blocking client just for one controller.

If an existing MVC application runs QueryApi/WriteApiBlocking stably, do not rewrite everything to reactive merely so controllers can return Mono. Choose based on load model and concrete benefits.

## 5. Spring MVC: Calling Blocking APIs Directly

In Spring MVC, controllers and services normally run on Servlet request workers. Calling InfluxDB blocking APIs directly matches the execution model.

Example service:

```java
@Service
public class TemperatureQueryService {

    private final QueryApi queryApi;

    public TemperatureQueryService(QueryApi queryApi) {
        this.queryApi = queryApi;
    }

    public List<TemperatureRow> findRecent() {
        String flux = """
            from(bucket: "telemetry")
                |> range(start: -1h)
                |> filter(fn: (r) =>
                    r._measurement == "temperature"
                )
            """;

        return queryApi.query(flux, TemperatureRow.class);
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/temperatures")
public class TemperatureController {

    private final TemperatureQueryService service;

    public TemperatureController(TemperatureQueryService service) {
        this.service = service;
    }

    @GetMapping("/recent")
    public List<TemperatureRow> recent() {
        return service.findRecent();
    }
}
```

If InfluxDB takes 300 ms to return results, the request worker handling the endpoint waits for that duration. This is normal MVC behavior, though concurrency is bounded by the Servlet thread pool size.

### 5.1. When Is Direct Calling Appropriate?

Direct calls fit when:

- Queries have bounded time ranges.
- Result sets are small or moderate.
- Request frequency fits within Servlet worker pool capacity.
- Client and server timeouts are properly configured.
- The application accepts request threads waiting on I/O.

Do not run queries returning millions of rows inside a synchronous HTTP request. Bound time ranges, aggregate on InfluxDB, paginate by time, or stream data.

### 5.2. Protecting the Servlet Worker Pool

If all requests wait on InfluxDB for long durations, worker threads can become exhausted. New requests will then queue or time out before reaching controllers.

Ensure you:

- Set reasonable timeouts for connecting and querying InfluxDB.
- Limit concurrent queries at the application layer.
- Validate time ranges and result sizes.
- Set HTTP request timeouts.
- Monitor active threads, request queues, p95/p99 latency, and timeout errors.
- Avoid excessive synchronous retries within a single request.

Retrying many times directly on the request thread multiplies wait times and drains the thread pool faster.

## 6. Spring MVC: Offloading Blocking Calls with Callable or WebAsyncTask

If a blocking query takes time and you want to release Servlet request threads early, Spring MVC can return Callable or WebAsyncTask. Spring delegates the Callable to an AsyncTaskExecutor while releasing the initial request thread and keeping the response open.

### 6.1. Callable

```java
@GetMapping("/recent-async")
public Callable<List<TemperatureRow>> recentAsync() {
    return service::findRecent;
}
```

This does not turn QueryApi into non-blocking I/O. An AsyncTaskExecutor thread still blocks waiting on InfluxDB. The benefit is that the original Servlet container thread is freed, and the application can size capacity separately for blocking InfluxDB work.

### 6.2. Configuring a Bounded Executor

Do not use an unbounded executor for blocking queries. Example dedicated pool configuration:

```java
@Configuration(proxyBeanMethods = false)
public class InfluxMvcExecutorConfiguration {

    @Bean("influxMvcExecutor")
    public ThreadPoolTaskExecutor influxMvcExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("influx-mvc-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

Dedicated MVC async configuration:

```java
@Configuration(proxyBeanMethods = false)
public class MvcAsyncConfiguration implements WebMvcConfigurer {

    private final AsyncTaskExecutor influxMvcExecutor;

    public MvcAsyncConfiguration(
            @Qualifier("influxMvcExecutor")
            AsyncTaskExecutor influxMvcExecutor) {
        this.influxMvcExecutor = influxMvcExecutor;
    }

    @Override
    public void configureAsyncSupport(
            AsyncSupportConfigurer configurer) {
        configurer.setTaskExecutor(influxMvcExecutor);
        configurer.setDefaultTimeout(5000);
    }
}
```

These values are illustrative. Core/max/queue sizes must reflect InfluxDB latency, concurrent requests, and the JVM thread budget. A bounded queue lets the application reject or apply backpressure under overload instead of queuing tasks indefinitely.

### 6.3. WebAsyncTask for Per-Endpoint Timeouts

Example standalone controller injecting the configured executor:

```java
@RestController
public class AsyncTemperatureController {

    private final TemperatureQueryService service;
    private final AsyncTaskExecutor influxMvcExecutor;

    public AsyncTemperatureController(
            TemperatureQueryService service,
            @Qualifier("influxMvcExecutor")
            AsyncTaskExecutor influxMvcExecutor) {
        this.service = service;
        this.influxMvcExecutor = influxMvcExecutor;
    }

    @GetMapping("/temperatures/recent-task")
    public WebAsyncTask<List<TemperatureRow>> recentTask() {
        return new WebAsyncTask<>(
            5000L,
            influxMvcExecutor,
            service::findRecent
        );
    }
}
```

WebAsyncTask allows setting a custom timeout and executor for a specific endpoint. Request timeout alone does not guarantee the underlying HTTP call stops immediately; configure timeouts at the HTTP transport/client layer and handle cancellation properly.

### 6.4. Async MVC Still Uses Blocking Workers

Distinguish the participants:

- Servlet request thread: released when MVC starts async processing.
- AsyncTaskExecutor worker: executes QueryApi and blocks while waiting.
- InfluxDB server: executes the query and returns results.
- Servlet container: dispatches again to finalize the response.

Do not call this non-blocking I/O. It is offloading blocking I/O onto another bounded pool.

## 7. Spring WebFlux: Never Call Blocking APIs Directly on the Event-Loop

A common anti-pattern:

```java
@GetMapping("/recent")
public Mono<List<TemperatureRow>> recent() {
    List<TemperatureRow> rows = service.findRecent();
    return Mono.just(rows);
}
```

service.findRecent() runs eagerly when the controller method executes. If the method runs on the event-loop, the event-loop blocks before the Mono is even returned.

An equally broken variant:

```java
@GetMapping("/recent")
public Mono<List<TemperatureRow>> recent() {
    return Mono.fromCallable(service::findRecent);
}
```

fromCallable defers invocation until subscription time, yet without switching schedulers the callable can still execute on the subscribing thread, typically the WebFlux event-loop.

### 7.1. Proper Wrapping with boundedElastic

```java
@GetMapping("/recent")
public Mono<List<TemperatureRow>> recent() {
    return Mono.fromCallable(service::findRecent)
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(5));
}
```

Explanation:

- fromCallable creates a Mono source that invokes the synchronous call upon subscription.
- subscribeOn moves subscription and source execution onto boundedElastic.
- boundedElastic provides resource-bounded workers intended for blocking I/O tasks.
- timeout bounds waiting duration at the reactive pipeline layer.

Place subscribeOn immediately after the blocking source. publishOn shifts the scheduler for downstream operators; it does not substitute for proper subscribeOn placement to move the blocking source call.

### 7.2. Blocking Writes

```java
public Mono<Void> writeBlocking(Point point) {
    return Mono.fromRunnable(
            () -> writeApiBlocking.writePoint(point)
        )
        .subscribeOn(Schedulers.boundedElastic());
}
```

If writePoint throws an exception, the failure propagates into the Mono's error signal. The controller can return Mono<Void> and let WebFlux handle completion/error.

Never call writeApiBlocking.writePoint(point) before creating the Mono. Calling it beforehand executes the blocking work on the current thread.

### 7.3. Converting a Blocking List into a Flux

If the service returns a List:

```java
public Flux<TemperatureRow> recentAsFlux() {
    return Mono.fromCallable(service::findRecent)
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(Flux::fromIterable);
}
```

This does not make the query streaming. QueryApi still materializes the full List first; only after the query finishes does Flux emit each element from the List. Use this only for bounded result sizes.

For large results, use a reactive query Publisher to avoid holding the entire dataset in RAM.

## 8. Using the Reactive Streams Client Directly in WebFlux

InfluxDB 2.x provides the influxdb-client-reactive module. This module returns Reactive Streams Publishers supporting streaming queries and writes while preserving backpressure across the publisher/subscriber boundary.

### 8.1. Querying with QueryReactiveApi

Service:

```java
@Service
public class ReactiveTemperatureService {

    private final InfluxDBClientReactive client;

    public ReactiveTemperatureService(InfluxDBClientReactive client) {
        this.client = client;
    }

    public Flux<FluxRecord> recent() {
        String flux = """
            from(bucket: "telemetry")
                |> range(start: -1h)
                |> filter(fn: (r) =>
                    r._measurement == "temperature"
                )
            """;

        Publisher<FluxRecord> publisher =
            client.getQueryReactiveApi().query(flux);

        return Flux.from(publisher);
    }
}
```

QueryReactiveApi returns Publisher<FluxRecord>. Flux.from converts that Publisher into a Reactor Flux without writing manual thread bridges.

Controller:

```java
@RestController
@RequestMapping("/reactive/temperatures")
public class ReactiveTemperatureController {

    private final ReactiveTemperatureService service;

    public ReactiveTemperatureController(
            ReactiveTemperatureService service) {
        this.service = service;
    }

    @GetMapping("/recent")
    public Flux<TemperatureDto> recent() {
        return service.recent()
            .map(record -> new TemperatureDto(
                record.getTime(),
                String.valueOf(record.getValueByKey("_value")),
                String.valueOf(record.getValueByKey("device_id"))
            ));
    }
}
```

Example DTO:

```java
public record TemperatureDto(
    Instant time,
    String value,
    String deviceId
) {}
```

In production code, validate nullness and types of tag/field values before mapping. FluxRecord may omit fields on some rows if the source schema is heterogeneous.

### 8.2. Reactive Publishers Are Cold

The reactive client's Publishers are cold. Until a subscription happens, no query is sent to InfluxDB.

This aligns naturally with WebFlux because the framework subscribes when writing the response. Never call subscribe() manually inside a service:

```java
// Anti-pattern: creating a subscription detached from the HTTP lifecycle.
service.recent().subscribe();
return Mono.just("accepted");
```

Instead, return the Publisher to the controller:

```java
@GetMapping("/recent")
public Flux<TemperatureDto> recent() {
    return service.recent().map(this::toDto);
}
```

When an HTTP client disconnects, cancellation propagates upstream through the reactive chain to the source publisher. Keep queries time-bounded and monitor server resources for long-lived requests.

### 8.3. Writing Data with WriteReactiveApi

The reactive client includes WriteReactiveApi to write Line Protocol, Points, or POJOs.

Example POJO:

```java
@Measurement(name = "temperature")
public class TemperatureMeasurement {

    @Column(tag = true)
    public String deviceId;

    @Column
    public Double value;

    @Column(timestamp = true)
    public Instant time;
}
```

Service writing a measurement:

```java
@Service
public class ReactiveTemperatureWriter {

    private final InfluxDBClientReactive client;

    public ReactiveTemperatureWriter(InfluxDBClientReactive client) {
        this.client = client;
    }

    public Mono<Void> write(TemperatureMeasurement measurement) {
        Publisher<WriteReactiveApi.Success> result =
            client.getWriteReactiveApi().writeMeasurements(
                WritePrecision.NS,
                Mono.just(measurement)
            );

        return Flux.from(result).then();
    }
}
```

Controller:

```java
@PostMapping
public Mono<Void> write(
        @RequestBody Mono<TemperatureMeasurement> body) {

    return body.flatMap(writer::write);
}
```

WriteReactiveApi returns Publisher<Success>. Flux.from(result).then() completes only when the write publisher completes; failures become error signals. This differs from the void asynchronous WriteApi, where the enqueue call returns before the HTTP write completes.

### 8.4. Batching in the Reactive Client

The reactive client provides WriteOptionsReactive with batchSize, flushInterval, jitterInterval, retryInterval, maxRetries, maxRetryDelay, and maxRetryTime. Common defaults in client 8.0.0 documentation include batchSize 1,000, flushInterval 1,000 ms, retryInterval 5,000 ms, and maxRetries 5.

Backpressure is governed by the upstream Publisher. If the producer is a continuous Flux, match emission rates and batch sizing appropriately; if upstream cannot slow down, the application must choose buffering, dropping, or failing according to business requirements.

Do not confuse WriteReactiveApi batching with building an enormous in-memory List and sending it all at once. Let upstream emit on demand and keep buffers bounded.

## 9. Asynchronous Callback QueryApi: An Intermediate Option

If an application already uses the standard 2.x Java client and prefers not to add the reactive artifact yet, QueryApi offers callback overloads to stream FluxRecord asynchronously:

```java
queryApi.query(
    fluxQuery,
    org,
    (cancellable, record) -> {
        // Receive each record.
    },
    error -> {
        // Handle query error.
    },
    () -> {
        // Query completed.
    }
);
```

This API does not block the calling thread like query() returning a List. However, the callback API does not directly return a Reactor Publisher, and coordinating demand/backpressure is less natural than with the reactive client. For end-to-end WebFlux integration, prefer QueryReactiveApi. If wrapping callbacks with Flux.create, carefully handle cancellation, errors, completion, buffering, and race conditions.

Do not push callback records into an unbounded queue. A query returning millions of rows can exhaust heap if the consumer is slower than the producer.

## 10. Can MVC Return Reactive Types?

Spring MVC supports several reactive return types such as Mono and Flux. That helps when a controller invokes a reactive service or WebClient.

However, Spring MVC retains Servlet semantics. Writing elements to the HTTP response can involve dedicated threads and blocking writes; this differs from WebFlux's non-blocking response model.

If an application is already MVC and uses the blocking InfluxDB client, keeping the imperative model is usually simpler. Return reactive types only when composing remote calls or genuinely streaming data, not merely to change return signatures.

## 11. Never Use block() or subscribe() Inside a WebFlux Service

### 11.1. block() Breaks the Reactive Model

```java
public Mono<List<TemperatureDto>> recent() {
    List<TemperatureDto> rows =
        reactiveService.recent().collectList().block();

    return Mono.just(rows);
}
```

This code waits for the publisher to finish on the current thread. If that thread is a WebFlux event-loop thread, the event-loop blocks. In Reactor environments, calling block() on a non-blocking thread may be detected and throw an exception.

Compose publishers using map, flatMap, collectList, zip, or other appropriate operators instead of blocking.

### 11.2. subscribe() Inside a Service Loses Caller Control

When a service subscribes on its own:

- The controller loses control over operation completion.
- Errors may bypass the request's exception handling.
- The HTTP response may finish before the write/query completes.
- Client cancellation is no longer cleanly linked to the operation.
- Tests struggle to determine when processing finished.

Services should return Mono/Flux or Publisher so the controller/application layer lets the framework manage subscription.

### 11.3. Never Use parallel() to Fix Blocking

Schedulers.parallel() is meant for short CPU-bound tasks, not waiting on HTTP or blocking I/O. Running synchronous QueryApi on parallel can starve compute workers.

For blocking calls, use boundedElastic. For reactive APIs, keep publishers on the reactive chain and switch schedulers only for genuinely CPU-bound segments.

## 12. Timeouts, Cancellation, and Resource Limits

An InfluxDB integration requires multiple timeout layers:

| Layer | Purpose |
|---|---|
| HTTP client connect timeout | Bounds connection establishment time |
| HTTP client read/call timeout | Bounds response wait time |
| InfluxDB query time range | Limits the data volume the server must process |
| Reactor timeout | Bounds how long the pipeline may wait |
| MVC async request timeout | Bounds how long an async request stays open |
| Application executor queue | Bounds queued blocking tasks |
| Server-side query/write limits | Protects InfluxDB from oversized queries or payloads |

### 12.1. Reactor Timeout Does Not Replace Transport Timeout

Example:

```java
return Mono.fromCallable(service::findRecent)
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(3));
```

If the Mono times out, the subscriber receives a TimeoutException and upstream is cancelled. However, an already-started blocking call does not necessarily stop immediately just because the subscription was cancelled. The thread may continue waiting on HTTP until the transport timeout or call finishes.

Therefore, timeouts at the HTTP client and server remain necessary. Do not stack retries across Reactor, the Java client, and the HTTP layer without an overall budget; nested retries can stretch request latency beyond expectations.

### 12.2. Limiting Concurrency

With blocking bridges, boundedElastic has worker limits, yet it should not be treated as the sole business concurrency limit. Use a dedicated semaphore or bulkhead to cap concurrent queries to InfluxDB.

Conceptual example:

```java
return Mono.fromCallable(() -> {
        if (!querySemaphore.tryAcquire()) {
            throw new RejectedExecutionException(
                "InfluxDB query capacity is full"
            );
        }

        try {
            return service.findRecent();
        } finally {
            querySemaphore.release();
        }
    })
    .subscribeOn(Schedulers.boundedElastic());
```

In production code, guarantee the semaphore is released on exceptions or cancellation, and size permits according to server capacity. For non-interruptible blocking calls, a permit should only be released when the call actually finishes.

### 12.3. Bounded Queries

Do not allow public APIs to accept arbitrary unbounded time ranges. Design endpoints with:

- Valid start/stop bounds.
- Maximum allowed time span.
- Bounded number of series/tag combinations.
- Server-side aggregation when appropriate.
- Capped row counts or controlled response streaming.
- Timeouts and rate limits.

This protects both InfluxDB and prevents a single request from tying up workers for long periods.

## 13. Errors and HTTP Response Mapping

In MVC, exceptions from QueryApi or WriteApiBlocking are thrown directly on the call stack. In WebFlux, exceptions from blocking bridges or reactive publishers become error signals.

One service-level handling approach:

```java
public Mono<List<TemperatureRow>> recent() {
    return Mono.fromCallable(service::findRecent)
        .subscribeOn(Schedulers.boundedElastic())
        .onErrorMap(
            InfluxException.class,
            ex -> new InfluxUnavailableException(
                "Cannot query telemetry",
                ex
            )
        );
}
```

With the reactive client:

```java
public Flux<FluxRecord> recent() {
    return Flux.from(
        client.getQueryReactiveApi().query(FLUX_QUERY)
    ).onErrorMap(
        InfluxException.class,
        ex -> new InfluxUnavailableException(
            "Cannot query telemetry",
            ex
        )
    );
}
```

Use @RestControllerAdvice to map domain errors to consistent HTTP statuses:

| Error | Suggested HTTP | Notes |
|---|---:|---|
| InfluxDB temporarily unavailable | 503 | Retriable per client policy |
| Query timeout | 504 | Review time range and timeouts |
| Invalid request filter/time range | 400 | Do not retry |
| Wrong token/service configuration | 500 or 503 depending on internal error | Requires operational alert |
| Executor or bulkhead overloaded | 429 or 503 | May include Retry-After |
| Client cancelled request | Not necessarily logged as server error | Record cancellation separately |

Never return raw tokens, internal URLs, or sensitive InfluxDB response bodies to HTTP clients. Logs should include correlation ID, query duration, bucket, error category, and sanitized details.

## 14. Choosing a Model by Use Case

| Use Case | Spring MVC | Spring WebFlux |
|---|---|---|
| API reading a few hundred rows, moderate latency | QueryApi.query() directly | Wrap in boundedElastic or use reactive client |
| API reading large datasets | QueryApi callback streaming or export job | QueryReactiveApi and Flux |
| Writing a single point needing immediate result | WriteApiBlocking | Mono.fromRunnable + boundedElastic or reactive write |
| Continuous telemetry writes | WriteApi with event listeners | WriteReactiveApi |
| SSE/WebSocket streaming from InfluxDB | Can return reactive types via MVC async support | Flux fits more naturally |
| Project with heavy blocking JDBC/JPA | MVC usually fits best | Must offload each call; reactive benefits may shrink |
| Non-blocking multi-service pipelines | Can use WebClient/Publishers | WebFlux fits well |

Do not pick WebFlux solely because an API has Mono or Flux in its name. WebFlux's value comes from keeping the entire I/O path non-blocking and backpressured.

## 15. Java Client 1.x and 3.x in Spring Applications

This lesson uses Java client 2.x as its primary example because InfluxData publishes both a blocking API and a reactive module for it.

| Generation | Client | Blocking Characteristics |
|---|---|---|
| InfluxDB 1.x | influxdb-java | Synchronous and batch APIs; callback/background batching depending on configuration |
| InfluxDB 2.x | influxdb-client-java | Synchronous/callback QueryApi, WriteApiBlocking, and WriteApi |
| InfluxDB 2.x Reactive | influxdb-client-reactive | Publishers for query/write, suited to Reactor integration |
| InfluxDB 3.x | influxdb3-java | Dedicated client; does not reuse 2.x QueryApi/WriteReactiveApi APIs |

With Java client 3.x, if a method is synchronous or returns a Stream requiring blocking consumption, verify the exact semantics of that method/version. In WebFlux, wrap both the call and blocking consumption in boundedElastic. Do not assume the 3.x client has the same reactive module as Java client 2.x.

Do not mix packages/imports from 1.x, 2.x, and 3.x clients in the same example. Lock dependency versions and read the corresponding Javadocs before writing Spring configuration.

## 16. Micrometer and Actuator Do Not Replace the Data Client

Spring Boot Actuator can export application metrics through the Micrometer Influx registry. That is a telemetry pipeline for application monitoring.

It differs from the InfluxDB Java client used to:

- Query business data.
- Write business events or sensor points.
- Perform custom batch ingestion.
- Control write/query errors and retries at the application layer.

If you only need to export JVM metrics, HTTP request metrics, or application counters to InfluxDB, evaluate the Micrometer registry and Actuator configuration. If you need to query sensor data or write business points, use the appropriate Java client.

Do not configure two metric export paths writing the same dataset with inconsistent measurement/tag naming; that creates duplicate series or dashboards where sources are hard to distinguish.

## 17. Integration Testing and Detecting Blocking Calls

### 17.1. Testing Reactive Services with StepVerifier

Example testing a service returning Flux:

```java
StepVerifier.create(service.recent())
    .expectNextCount(2)
    .verifyComplete();
```

Use fixtures or an InfluxDB test instance to verify data, mapping, error signals, and cancellation. Do not check only that the controller returns 200; verify the publisher is actually subscribed and the query executes.

### 17.2. Testing the Blocking Bridge

Verify the blocking bridge executes on boundedElastic instead of the event-loop. You can log the thread name inside the callable in tests:

```java
Mono.fromCallable(() -> {
    log.info("Influx call thread={}",
        Thread.currentThread().getName());
    return service.findRecent();
})
.subscribeOn(Schedulers.boundedElastic());
```

In WebFlux, the thread name typically contains boundedElastic when offloaded properly. Never hardcode thread-name checks in business logic; treat it as a diagnostic signal.

BlockHound can help detect certain blocking calls executing on threads marked non-blocking in tests. It is a supplementary tool, not a replacement for load, timeout, and executor capacity testing.

### 17.3. Testing Slow or Disconnected InfluxDB

Exercise scenarios:

1. InfluxDB returns queries normally.
2. InfluxDB is unreachable.
3. Query time range is too large.
4. HTTP request timeout.
5. Reactive client cancelled mid-stream.
6. Blocking bridge times out while the HTTP call is still running.
7. Executor queue full.
8. Wrong token or nonexistent bucket.
9. Write rejected due to Line Protocol or schema.
10. Spring context shutdown while requests remain in flight.

Observe HTTP responses, logs, active threads, queue depth, and resource cleanup timing.

## 18. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| WebFlux slows down across all endpoints | Blocking query running on event-loop | Use reactive client or boundedElastic |
| Mono returns immediately yet query already ran | Service called before Mono.just | Move call into fromCallable |
| fromCallable still blocks event-loop | Missing subscribeOn | Add subscribeOn(boundedElastic) |
| Used publishOn yet source still blocks | Switched scheduler after the source | Put subscribeOn right after the blocking source |
| WebFlux throws error on block() | Blocking on a non-blocking thread | Compose via map/flatMap/Flux |
| MVC exhausts Servlet threads | Queries blocking too long or too many concurrent requests | Bound queries, timeouts, executors, and concurrency |
| MVC Callable still overloads | Unbounded async executor or oversized queue | Configure bounded pool and queue |
| Flux never executes the query | Cold Publisher not subscribed | Return Publisher to framework or subscribe at composition edge |
| Write response succeeds prematurely | Enqueued with WriteApi and returned completed Mono | Use reactive write Publisher or blocking bridge with completion |
| Query results consume excessive heap | QueryApi.query() materializing huge List | Use callback or reactive streaming |
| Cancelled request leaves thread busy | Blocking HTTP call has not finished | Configure transport timeouts and limit concurrency |
| Client closed as query starts | Closed client before subscription | Manage client via Spring bean lifecycle |
| Writes hang indefinitely | Retries or slow server | Monitor timeouts, Retry-After, and retry budgets |
| Data missing without exceptions | WriteApi background errors unobserved | Register event listeners or use reactive/blocking API |
| Request queue grows continuously | Producer faster than InfluxDB | Reduce concurrency, apply backpressure, or add durable queue |

## 19. Practice Exercises with Solutions

### Exercise 1 — QueryApi in Spring MVC

An MVC controller calls QueryApi.query() and takes 200 ms. Must it be moved to boundedElastic?

**Answer:** Not mandatory. MVC allows request threads to wait on I/O. Check thread pool sizing, request concurrency, timeouts, and query size. Callable/WebAsyncTask can be used to isolate blocking work onto a dedicated executor if desired.

### Exercise 2 — QueryApi in WebFlux

A WebFlux controller calls QueryApi.query() before returning Mono.just(result). What is the issue?

**Answer:** The query executes immediately on the current thread, likely the event-loop. Use the reactive client or Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic()).

### Exercise 3 — fromCallable Without subscribeOn

Why can it still block the event-loop?

**Answer:** fromCallable defers execution until subscription, yet it does not pick a worker thread itself. Subscription can run on the event-loop. Add subscribeOn(boundedElastic).

### Exercise 4 — Use publishOn or subscribeOn?

**Answer:** To move a blocking call at the source, use subscribeOn right after fromCallable/fromRunnable. publishOn primarily switches schedulers for downstream operators.

### Exercise 5 — Choosing a Client for WebFlux

An application uses WebFlux and needs to stream thousands of records from InfluxDB 2.x. What should be chosen?

**Answer:** influxdb-client-reactive and QueryReactiveApi. Convert the Publisher to Flux via Flux.from to preserve streaming and backpressure. Do not query into a huge List and then convert to Flux.

### Exercise 6 — Void WriteApi

Can you return a Mono<Void> that completes immediately after writeApi.writePoint()?

**Answer:** Not if the response must reflect server write completion. writePoint() only enqueues into the background pipeline. Use WriteReactiveApi or an offloaded WriteApiBlocking that awaits results.

### Exercise 7 — MVC Callable

What does Callable accomplish when calling synchronous QueryApi?

**Answer:** Spring MVC releases the Servlet request thread and runs the Callable on an AsyncTaskExecutor. The executor worker still blocks, so bounded pools and queues are necessary.

### Exercise 8 — Mono Timeout

Does Mono timeout after 3 seconds guarantee stopping a blocking HTTP call?

**Answer:** No. Reactive chain cancellation is not guaranteed to interrupt an already-running blocking call. Transport timeouts and worker/concurrency bounds are required.

### Exercise 9 — Publisher Never Executes

A service returns a Publisher, yet no requests hit InfluxDB. What is the likely cause?

**Answer:** The Publisher is cold; with no subscription, no request is sent. Return the Publisher to WebFlux or compose it into a pipeline subscribed by the framework.

### Exercise 10 — WebFlux Running on Tomcat

Can you call blocking QueryApi directly because the server is Tomcat?

**Answer:** No. If the application uses Spring WebFlux, follow the non-blocking execution model even when the underlying runtime is Tomcat or Jetty.

## 20. Implementation Checklist

- [ ] Identified whether the application uses Spring MVC or Spring WebFlux.
- [ ] Distinguished Servlet container from programming model.
- [ ] Identified which InfluxDB APIs are blocking, callback-based, or Reactive Streams.
- [ ] Client created once and managed as a Spring bean.
- [ ] Tokens loaded from secret manager/environment, never committed to repository.
- [ ] MVC uses blocking APIs with bounded query sizes and timeouts.
- [ ] MVC async uses a bounded AsyncTaskExecutor.
- [ ] WebFlux never calls QueryApi/WriteApiBlocking directly on the event-loop.
- [ ] Blocking bridges use fromCallable/fromRunnable and subscribeOn(boundedElastic).
- [ ] No block() calls inside WebFlux pipelines.
- [ ] No manual subscribe() calls inside services merely for background execution.
- [ ] Reactive client Publishers returned to the framework for lifecycle-managed subscription.
- [ ] Large queries are streamed instead of materialized into Lists.
- [ ] Write responses report success only after completion matching the API semantics.
- [ ] Timeouts configured at HTTP transport, request, and pipeline levels.
- [ ] Concurrency, executor queues, and query time ranges bounded.
- [ ] Cancellation and client shutdown handled.
- [ ] WriteApi events/errors monitored when using background writes.
- [ ] Tested slow InfluxDB, lost connectivity, and full queues.
- [ ] Verified JDK and Java client version compatibility.

## 21. Version Scope and Compatibility Notes

| Component | Scope | Blocking Handling |
|---|---|---|
| Spring MVC / Servlet | Servlet-based Spring Boot apps | Blocking APIs can run on request workers or AsyncTaskExecutor |
| Spring WebFlux | Reactive-stack Spring Boot apps | Never block event-loop; use Publishers or boundedElastic bridge |
| influxdb-client-java 8.0.0 | InfluxDB 2.x, Java 17+ | Synchronous QueryApi/WriteApiBlocking; background async WriteApi |
| influxdb-client-reactive 8.0.0 | InfluxDB 2.x, Java 17+ | QueryReactiveApi/WriteReactiveApi return Reactive Streams Publishers |
| influxdb-java | InfluxDB 1.x and compatible APIs | Check each method; many operations are synchronous or background batched |
| influxdb3-java | InfluxDB 3.x | Separate client; do not assume identical 2.x reactive module |

The illustrative versions in this lesson must be pinned and re-verified when upgrading Spring Boot, JDK, or InfluxDB clients. The 2.x reactive client uses Reactive Streams Publishers and can be consumed by Reactor without converting the whole application to RxJava. However, never mix 1.x/2.x/3.x client classes in the same configuration.

## 22. Conclusion

When integrating InfluxDB into Spring Boot, handling blocking calls depends on the application's execution model. Spring MVC/Servlet allows request threads to wait on I/O, provided queries, timeouts, and thread pools are bounded. To free request threads early, use Callable or WebAsyncTask with a bounded AsyncTaskExecutor; note that this remains a blocking worker, not non-blocking I/O.

Spring WebFlux requires keeping the event-loop unblocked. Prefer influxdb-client-reactive with QueryReactiveApi and WriteReactiveApi, convert Publishers to Flux/Mono, and let Spring manage subscriptions. If you must call blocking APIs, wrap the source in Mono.fromCallable or fromRunnable with subscribeOn(Schedulers.boundedElastic()). Never call block(), never call subscribe() inside services, and never confuse WriteApi's enqueue step with server write confirmation.

Configure the client as a shared Spring bean and manage lifecycle, timeouts, concurrency, and queues. For large queries, stream results rather than materializing Lists. For critical writes, choose an API with matching completion/error semantics and test cancellation, retries, shutdown, and InfluxDB overload scenarios.

## Official Reference Documentation

1. Spring Framework — WebFlux concurrency model, Servlet versus Reactive, blocking APIs, and event-loop: https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html
2. Spring Framework — Spring MVC asynchronous requests, Callable, WebAsyncTask, DeferredResult, and AsyncTaskExecutor: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html
3. Project Reactor — How to wrap a synchronous blocking call with Mono.fromCallable and Schedulers.boundedElastic: https://projectreactor.io/docs/core/release/reference/faq.html
4. InfluxData — influxdb-client-reactive, QueryReactiveApi, WriteReactiveApi, cold Publisher semantics, and backpressure: https://github.com/influxdata/influxdb-client-java/tree/master/client-reactive
5. InfluxData — QueryApi, synchronous queries and asynchronous callback streaming: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html
6. InfluxData — WriteApiBlocking, synchronous write behavior and non-blocking alternatives: https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html
7. InfluxData — InfluxDB Java client repository, version 8.0.0 and client modules: https://github.com/influxdata/influxdb-client-java
8. Spring Boot — Actuator and Micrometer metrics export to InfluxDB: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
