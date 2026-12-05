# Measuring Request Count, Latency, and Error Rate per Operation

A service broker implementing the Open Service Broker API (OSB API) handles several request types with distinct characteristics: reading the catalog, provisioning, updating, deprovisioning, binding, unbinding, fetching instances, and polling operation status. Monitoring only CPU, memory, or total HTTP requests is not enough to know whether the broker is serving the platform properly. A broker might respond over HTTP quickly while the provider processes slowly; a request might return `202 Accepted` successfully while the asynchronous operation fails later; or provisioning works fine while binding repeatedly fails.

To observe the quality of each operation, measure at least three categories of telemetry:

1. **Request count:** how many requests each operation receives, and how many succeed, are rejected, are accepted asynchronously, or fail.
2. **Request latency:** how long the broker takes to process an HTTP request from receipt to response.
3. **Error rate:** the rate of HTTP-level errors and the rate of business operations failing after being accepted.

These two types of latency and error are not the same. For asynchronous operations, the HTTP request can finish in milliseconds with `202 Accepted`, while creating a database takes several minutes. Therefore, the broker must track both request acceptance time and operation completion time.

## 1. Operations That Must Be Measured Separately

A broker should define a stable list of operations and attach metrics to each one. They can be grouped as follows:

| Operation | Typical HTTP Endpoint | Purpose |
|---|---|---|
| `catalog` | `GET /v2/catalog` | Returns the list of service offerings and plans |
| `provision` | `PUT /v2/service_instances/{instance_id}` | Creates a service instance |
| `update` | `PATCH /v2/service_instances/{instance_id}` | Updates instance configuration |
| `deprovision` | `DELETE /v2/service_instances/{instance_id}` | Deprovisions an instance |
| `bind` | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Creates a binding for a consumer |
| `unbind` | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Revokes a binding |
| `fetch_instance` | `GET /v2/service_instances/{instance_id}` | Retrieves instance details when the broker advertises the capability |
| `fetch_binding` | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Retrieves binding details when supported |
| `last_operation` | `GET .../last_operation` | Returns asynchronous operation status |

Do not lump everything into `http_requests_total` and look only at the aggregate. If total requests spike without knowing which operation increased, it is hard to tell whether it is normal platform polling, timeout retries, or a new wave of provisions.

Beyond operation, you can break down by a few bounded-value dimensions:

- Outcome: `success`, `accepted_async`, `client_error`, `server_error`, `conflict`, `cancelled`.
- HTTP status family: `2xx`, `4xx`, `5xx`.
- Provider type: `postgres`, `kubernetes`, `object_storage`.
- Execution mode: `sync`, `async`.

Add a tag only if it answers a specific operational question. Every new tag multiplies the number of time series the monitoring system must store.

## 2. Distinguishing HTTP Requests from Business Operations

An HTTP request is a single platform call to the broker. A business operation can span multiple requests and workers:

```mermaid
sequenceDiagram
    participant CF as Cloud Foundry platform
    participant B as Broker API
    participant DB as Operation store
    participant W as Async worker
    participant P as Provider

    CF->>B: PUT provision
    B->>DB: Save operation IN_PROGRESS
    B-->>CF: 202 Accepted + operation ID
    Note over B,CF: HTTP request ends
    W->>P: Create database
    P-->>W: Provider resource ID
    W->>DB: Save SUCCEEDED
    CF->>B: GET last_operation
    B->>DB: Read operation
    DB-->>B: SUCCEEDED
    B-->>CF: 200 OK + state succeeded
```

In this example:

- The `provision` request is counted once when the broker receives `PUT`.
- HTTP request duration measures the time from when the broker receives `PUT` until it returns `202`.
- Operation duration measures the time from when the operation starts until the worker persists the terminal state `SUCCEEDED` or `FAILED`.
- Each time the platform calls `last_operation` is a separate HTTP request; it is not a new provision.

If you only measure `http.server.requests`, dashboards may show provision as very fast because the broker returns `202` immediately. That says nothing about whether the provider completes within the SLA. Separate metrics are needed for the operation lifecycle.

## 3. Minimal Metric Set

A useful metric set for each operation includes:

| Logical Metric | Type | Question Answered |
|---|---|---|
| Request count | Counter | How many requests were received and with what outcome? |
| Request duration | Timer/Histogram | How long did the broker take to return an HTTP response? |
| Operation started | Counter | How many business operations were created? |
| Operation duration | Timer/Histogram | How long did the operation take from start to finish? |
| Operation outcome | Counter | How many operations succeeded or failed? |
| Active operations | Gauge | How many operations are currently running? |
| Provider call duration | Timer/Histogram | How long did the broker spend calling the provider? |
| Provider call errors | Counter | Which types of errors occurred on provider calls? |

Not every metric needs to exist in the first version. You can start with request count, request duration, operation duration, and outcome, then add provider metrics when root-cause analysis requires them.

### 3.1. Suggested Metric Names

Example Micrometer metric names:

```text
broker.osb.requests
broker.osb.request.duration
broker.osb.operations.started
broker.osb.operations.completed
broker.osb.operation.duration
broker.provider.requests
broker.provider.request.duration
broker.provider.errors
```

When exported to Prometheus, metric names are typically normalized to underscores; Timers typically get the `_seconds` suffix, and Counters typically get the `_total` suffix. For example:

```text
broker_osb_requests_total
broker_osb_request_duration_seconds_bucket
broker_osb_operations_completed_total
broker_osb_operation_duration_seconds_bucket
```

Exact names depend on the registry and naming conventions configured. Inspect the application's `/actuator/prometheus` endpoint so you use the actual metric names in PromQL.

## 4. Counting Requests by Operation and Outcome

Counters are suitable for counting how many times an event occurs. For an OSB broker, increment a counter per request tagged with the operation and classified outcome.

Example logical metric:

```text
broker.osb.requests{
  operation="provision",
  result="accepted_async"
}
```

A normalized outcome set can be defined as follows:

| Result | Meaning |
|---|---|
| `success` | Request completed synchronously and succeeded |
| `accepted_async` | Broker accepted an asynchronous operation and returned `202` |
| `client_error` | Request was invalid or unauthorized, typically `4xx` |
| `conflict` | Request hit a state or concurrency conflict |
| `server_error` | Broker failed to process the request, typically `5xx` |
| `cancelled` | Request was cancelled by the client or the connection closed before completion |

`accepted_async` is not an error. `AsyncRequired` or `ConcurrencyError` may be represented with `422` under OSB, but dashboards should separate protocol/validation errors from system failures. You can add an `error_type` tag with a small set of values such as `validation`, `not_found`, `concurrency`, `provider_unavailable`, `internal`; never use exception messages as tags.

### 4.1. Counting at the HTTP Layer and Business Layer

Spring Boot Actuator with Micrometer automatically creates HTTP server metrics, typically `http.server.requests` for MVC/WebFlux when the corresponding instrumentation is enabled. This metric tracks method, route template, status, outcome, and exception at the web layer.

The business metric `broker.osb.requests` adds the `operation` dimension with OSB semantics. Do not disable the default HTTP metric; the two metrics answer different questions:

- HTTP metric: which endpoint is slow or returning error statuses?
- OSB operation metric: is provision, bind, or deprovision having trouble?

If you add a custom `WebFilter`/Servlet filter counting all requests, check whether it duplicates the HTTP server metric. You can keep the automatic HTTP metric and instrument operations at the service/use-case layer.

## 5. Measuring Request Latency

Micrometer's `Timer` records duration and invocation count. For HTTP requests, Spring Boot already provides automatic instrumentation. For business metrics, you can time the service method or use case.

Example with a reactive use case:

```java
import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

@Service
public class InstrumentedProvisionUseCase {

    private final ProvisionUseCase delegate;
    private final MeterRegistry registry;

    public InstrumentedProvisionUseCase(
            ProvisionUseCase delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    public Mono<ProvisionResult> execute(ProvisionCommand command) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            AtomicReference<String> result = new AtomicReference<>("success");

            return Mono.defer(() -> delegate.execute(command))
                    .doOnNext(provisionResult -> {
                        if (provisionResult.acceptedAsync()) {
                            result.set("accepted_async");
                        }
                    })
                    .doOnError(error -> result.set(classify(error)))
                    .doFinally(signal -> {
                        if (signal == SignalType.CANCEL) {
                            result.set("cancelled");
                        }

                        sample.stop(Timer.builder("broker.osb.request.duration")
                                .tag("operation", "provision")
                                .tag("result", result.get())
                                .register(registry));

                        registry.counter("broker.osb.requests",
                                "operation", "provision",
                                "result", result.get()).increment();
                    });
        });
    }

    private String classify(Throwable error) {
        if (error instanceof BrokerConcurrencyException) {
            return "conflict";
        }
        if (error instanceof BrokerValidationException) {
            return "client_error";
        }
        return "server_error";
    }
}
```

`ProvisionUseCase`, `ProvisionCommand`, `ProvisionResult`, and the exceptions are application abstractions; the example assumes `ProvisionResult.acceptedAsync()` indicates the broker accepted asynchronous processing. The inner `Mono.defer()` also ensures that synchronous exceptions thrown when invoking `delegate.execute()` enter the reactive chain so the timer and counter are still recorded. If the operation is handed off to a worker, the request timer stops when the HTTP request finishes; do not keep the request timer open for the entire worker execution time.

For other endpoints, use a shared decorator or helper accepting the operation name from a fixed enum. Never derive the operation name directly from an arbitrary URL.

### 5.1. Timing at the Right Boundaries

For a provision request, separate intervals can be timed individually:

| Interval | Start | End |
|---|---|---|
| HTTP request | Web server receives request | Response is written/completed |
| Broker use case | Service method starts | Use case returns sync result or async acceptance |
| Provider call | Before calling provider | Response received or timeout |
| Async operation | Operation persisted as `IN_PROGRESS` | Operation transitions to `SUCCEEDED`/`FAILED` |
| Queue wait | Worker enqueues | Worker starts processing |

If you only measure total request duration, you cannot tell whether slowness came from authentication, database, queue, or provider. Instrumenting key dependencies pinpoints the cause without excessive logging.

## 6. Measuring Asynchronous Operation Latency

For async operations, start and end timestamps must be persisted durably. The worker may run on a different replica or process than the initial HTTP request, so you cannot hold a `Timer.Sample` only in the controller's memory.

The operation record should store:

| Field | Purpose |
|---|---|
| `operation_id` | Operation identifier |
| `operation_type` | `provision`, `update`, `deprovision`, `bind`, `unbind` |
| `started_at` | Timestamp when the operation was accepted/started |
| `completed_at` | Timestamp when it reached a terminal state |
| `state` | `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, or internal equivalent |
| `provider_operation_id` | Provider-side job ID if available |
| `failure_code` | Normalized error code on failure |

When the worker finishes, compute the duration from the persisted timestamps and record the Timer/counter tagged with operation and outcome. If the broker restarts, operation duration can still be computed accurately because timestamps do not live in process memory.

Example:

```java
public Mono<Void> recordOperationCompletion(OperationRecord operation) {
    return Mono.fromRunnable(() -> {
        Duration duration = Duration.between(
                operation.startedAt(), operation.completedAt());

        Timer.builder("broker.osb.operation.duration")
                .tag("operation", operation.type().metricName())
                .tag("outcome", operation.state().metricName())
                .register(meterRegistry)
                .record(duration);

        meterRegistry.counter("broker.osb.operations.completed",
                "operation", operation.type().metricName(),
                "outcome", operation.state().metricName()).increment();
    });
}
```

`OperationRecord`, `OperationType`, and `OperationState` are application models. The snippet simply illustrates recording metrics when the operation transitions to its final state. Ensure completion logic runs only once per terminal transition; if a worker retries after a crash, idempotency or event/outbox deduplication is required so counters and timers are not recorded twice.

### 6.1. Tracking In-Progress Operations

A gauge can report how many operations are currently `IN_PROGRESS`. There are two approaches:

- A local gauge counting tasks actively running in one process, useful for worker utilization.
- An aggregate gauge from the operation store, useful for overall broker backlog.

Do not let every replica query the same global total and expose it under an instance-agnostic metric; Prometheus scrapes each replica and may double-count values. If a global total is needed, use a dedicated exporter/collector or clearly scoped metrics.

You can also add metrics for the oldest in-progress operation age or the count of operations exceeding SLA. These are often stronger signals than a raw total gauge because a small backlog stuck for a long time is still a problem.

## 7. Defining and Calculating Error Rates

Do not combine all HTTP `4xx` and `5xx` responses into a single error rate. The platform sending invalid parameters, unauthorized requests, or operation conflicts is fundamentally different from a broker crash or provider outage.

Track at least three rates:

1. **HTTP server error rate:** requests ending in `5xx` over total relevant requests.
2. **Client/protocol rejection rate:** requests ending in `4xx`, broken down by error type.
3. **Operation failure rate:** accepted operations that ultimately transition to `FAILED` over total completed operations.

Classification examples:

| Scenario | HTTP Result | Operation Result |
|---|---|---|
| Synchronous provision succeeds | `2xx` | `succeeded` |
| Async provision accepted | `202` | Not yet terminal |
| Invalid parameters | `4xx` | No operation started or validation failed per policy |
| Concurrency conflict | `422` per OSB error mapping | Existing operation may still be running; do not mark it failed just because a retry was rejected |
| Provider timeout after accepting request | Possibly `5xx` or async operation stays `IN_PROGRESS` | `unknown`/retrying before final conclusion |
| Async provision finishes failed | Polling response reflects `failed` | `failed` |
| Deprovision of already missing resource | `410 Gone` per OSB delete semantics | Deletion goal achieved; do not treat as system error |

`202 Accepted` is not an error and must not be in the numerator of the server error rate. `410 Gone` in delete semantics can represent that the target state is already met. `ConcurrencyError` or `AsyncRequired` are protocol/business outcomes to track separately, not automatically counted as infrastructure errors.

## 8. Histograms and Latency Percentiles

Average latency can hide a subset of very slow requests. For example, 99 requests finish in 50 ms and one request takes 10 seconds; the average does not reveal the experience of the slowest request.

Percentiles show the distribution:

- **p50:** half of requests are faster than or equal to this value.
- **p90:** 90% of requests are faster than or equal to this value.
- **p95:** 95% of requests are faster than or equal to this value.
- **p99:** 99% of requests are faster than or equal to this value.

With Prometheus, histogram buckets allow aggregating percentiles across multiple broker replicas. Micrometer `Timer` can publish histograms via configuration:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        broker.osb.request.duration: true
        broker.osb.operation.duration: true
        http.server.requests: true
```

Buckets must match the SLA. HTTP requests may use thresholds from milliseconds to a few seconds; provision/deprovision operations may need thresholds from seconds to many minutes. Do not reuse the same bucket range for fast requests and long operations if that makes the distribution unreadable.

Percentiles computed locally inside each process cannot be accurately summed or averaged across replicas. With Prometheus, prefer histogram buckets and calculate quantiles server-side using `histogram_quantile()`.

## 9. Basic PromQL Queries

Assume Micrometer exports counters and histograms using the normalized names below.

### 9.1. Requests per Second by Operation

```promql
sum by (operation) (
  rate(broker_osb_requests_total[5m])
)
```

`rate()` calculates the average counter increase rate over a 5-minute window. You can use `increase()` to inspect the total number of requests over a time range:

```promql
sum by (operation, result) (
  increase(broker_osb_requests_total[1h])
)
```

### 9.2. HTTP Server Error Rate

The custom metric `broker_osb_requests_total` only reflects requests that reach the business instrumentation point. To include errors occurring before the service layer—such as authentication, routing, or request parsing—use Spring Boot's automatic HTTP server metric:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_server_requests_seconds_count[5m])), 1)
```

Metric/tag names can vary by version and registry; inspect `/actuator/prometheus` before using the query. If you need an error rate specific to OSB endpoints, filter by route template `uri` after verifying the actual tag values.

The rate from the business metric can be calculated separately as:

```promql
sum(rate(broker_osb_requests_total{result="server_error"}[5m]))
/
clamp_min(sum(rate(broker_osb_requests_total[5m])), 1)
```

If the counter is recorded only after the request finishes, the denominator consists of classified requests. If you want to count every started request including those interrupted by process kill, you need an ingress/gateway metric or instrumentation that increments a counter when the request arrives.

### 9.3. p95 Request Duration by Operation

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(broker_osb_request_duration_seconds_bucket[5m])
  )
)
```

The result shows the p95 HTTP/use-case request duration per operation. Confirm that the `Timer` is configured to publish histograms and that bucket names match the Prometheus endpoint.

### 9.4. Operation Failure Rate

```promql
sum(rate(broker_osb_operations_completed_total{outcome="failed"}[15m]))
/
clamp_min(sum(rate(broker_osb_operations_completed_total[15m])), 1)
```

This ratio considers only completed operations. If many operations are still running, also display active operation count and operation age so you do not assume the system is healthy just because final outcomes have not arrived yet.

### 9.5. p99 Operation Duration

```promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(broker_osb_operation_duration_seconds_bucket[1h])
  )
)
```

Use a window long enough to gather an adequate sample size. When operation volume is low, percentiles can fluctuate sharply; display sample count alongside percentiles.

## 10. Avoiding High Metric Cardinality

Metric labels form time-series dimensions. If you attach each service instance ID or binding ID as a tag, the number of series can grow with resource count and time.

Do not use the following values as default labels:

- `service_instance_id`, `binding_id`, `app_guid`.
- Organization, space, tenant, or user IDs.
- Provider resource ID, database name, or volume ID.
- Raw URLs containing path parameters or query strings.
- Exception messages, stack traces, or request bodies.
- Credentials, tokens, or email addresses.

Unsafe example:

```java
Counter.builder("broker.osb.requests")
        .tag("operation", "provision")
        .tag("service_instance_id", request.getServiceInstanceId())
        .register(registry)
        .increment();
```

Safer example:

```java
Counter.builder("broker.osb.requests")
        .tag("operation", "provision")
        .tag("result", "success")
        .tag("provider", "postgres")
        .register(registry)
        .increment();
```

If you need to trace a specific instance, use structured logs or distributed traces with proper access controls and retention. Metrics are for aggregate statistics, not a catalog of every resource.

## 11. Integrating Micrometer and Spring Boot Actuator

Spring Boot Actuator exposes endpoints for observing metrics. For Prometheus, add the corresponding registry and expose the required endpoint.

Gradle example:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    runtimeOnly "io.micrometer:micrometer-registry-prometheus"
}
```

Manage versions through the Spring Boot dependency management/BOM in use. Configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    distribution:
      percentiles-histogram:
        broker.osb.request.duration: true
        broker.osb.operation.duration: true
```

The Prometheus endpoint is typically `/actuator/prometheus`. Do not expose this endpoint publicly without proper network policies or authentication. Health and metrics endpoints may require separate security rules.

### 11.1. Creating Custom Metrics with MeterRegistry

Example recording counters and timers:

```java
@Component
public class BrokerMetrics {

    private final MeterRegistry registry;

    public BrokerMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void requestCompleted(String operation, String result,
                                 Duration duration) {
        registry.counter("broker.osb.requests",
                "operation", operation,
                "result", result).increment();

        Timer.builder("broker.osb.request.duration")
                .tag("operation", operation)
                .tag("result", result)
                .register(registry)
                .record(duration);
    }

    public void operationStarted(String operation) {
        registry.counter("broker.osb.operations.started",
                "operation", operation).increment();
    }

    public void operationCompleted(String operation, String outcome,
                                   Duration duration) {
        registry.counter("broker.osb.operations.completed",
                "operation", operation,
                "outcome", outcome).increment();

        Timer.builder("broker.osb.operation.duration")
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(registry)
                .record(duration);
    }
}
```

`BrokerMetrics` is an application-defined component. Centralize metric names and tags in one class or convention so services do not invent different tags for the same operation. If requests can be cancelled, decide explicitly whether cancelled requests are counted and how their duration is classified.

### 11.2. Leveraging Automatic HTTP Metrics

With Spring MVC/WebFlux, Spring Boot integrates Micrometer to record HTTP requests. Before writing your own filter to time all HTTP requests, check `/actuator/metrics/http.server.requests` or `/actuator/prometheus` to see if metrics are already present.

Automatic metrics are useful for:

- Latency distribution by route template.
- HTTP status and outcome.
- Method and exception category.
- Detecting specific endpoints with rising p95/p99.

Custom OSB metrics should add operation name, operation outcome, and lifecycle duration that HTTP instrumentation cannot infer on its own.

## 12. Separating Provider Latency from Broker Latency

A provision request can spend time across multiple steps:

```mermaid
flowchart LR
    REQ[HTTP request]
    AUTH[Authentication / validation]
    DB[Broker database]
    QUEUE[Operation queue]
    PROVIDER[Provider API]
    SAVE[Persist result]
    RESP[HTTP response]

    REQ --> AUTH --> DB --> QUEUE --> RESP
    QUEUE -. async worker .-> PROVIDER --> SAVE
```

For synchronous operations, provider latency sits directly inside request duration. For asynchronous operations, provider latency sits inside operation duration and worker metrics.

Instrument provider calls separately by provider type and operation:

```java
Timer.Sample sample = Timer.start(registry);

return providerClient.createDatabase(command)
        .doOnError(error -> providerErrors.increment())
        .doFinally(signal -> sample.stop(
                Timer.builder("broker.provider.request.duration")
                        .tag("provider", "postgres")
                        .tag("operation", "create_database")
                        .register(registry)));
```

This snippet illustrates a reactive method; `providerErrors` and `providerClient` are application-defined dependencies. In production, classify provider errors into a bounded set such as `timeout`, `rate_limited`, `auth`, `not_found`, `server_error`, instead of tagging with exception messages.

When request duration rises while provider duration stays stable, inspect authentication, database, queue wait, or serialization. When provider duration rises alongside operation duration, the root cause likely lies in the provider or network.

## 13. Dashboards for a Service Broker

Dashboards should help on-call engineers quickly answer:

1. Which operation is receiving the most requests?
2. Are p95/p99 request latencies for provision, bind, and delete exceeding thresholds?
3. Is the HTTP 5xx rate rising?
4. Which async operations are failing or stuck?
5. Which provider is slow or returning errors?
6. Are polling requests spiking abnormally due to long-running operations?

A dashboard can be organized into rows:

| Panel | Contents |
|---|---|
| Traffic | Requests/s by operation and result |
| Latency | p50/p95/p99 request duration by operation |
| HTTP errors | 4xx and 5xx rates, broken down by operation |
| Operation lifecycle | Started/completed, success/failure, active and oldest pending |
| Async duration | p95/p99 provision/update/deprovision/bind duration |
| Provider | Request latency, error rate, timeouts, and rate limits by provider |
| Saturation | CPU, memory, database pool, worker queue depth, and concurrency |

Place traffic, latency, and errors at the top of the dashboard. Saturation and provider dependency metrics help diagnose root causes below.

## 14. SLOs and Alerting

SLOs should reflect the platform experience and business outcomes. Do not set a single threshold across all operations because catalog, bind, and provision have different characteristics.

Illustrative targets to adjust based on actual SLAs:

| Indicator | Sample Target | Scope |
|---|---|---|
| Catalog p95 | Under 300 ms | `catalog` HTTP request |
| Provision acceptance p95 | Under 1 s | Time to return `200/202`, not provider completion |
| Bind p95 | Under 2 s | Synchronous binding or async acceptance |
| HTTP 5xx rate | Under 1% | OSB requests within measurement window |
| Async provision completion | 99% completed within 10 minutes | Operation lifecycle |
| Operation stuck | Zero `IN_PROGRESS` operations past deadline | Operation store |

### 14.1. Latency Alerts

Alert when p95 or p99 remains elevated across multiple windows, rather than firing on a single brief spike. You can combine latency thresholds with error budget burn rates.

### 14.2. Error Rate Alerts

Separate alerts:

- High HTTP 5xx rate on provision/bind/deprovision.
- High operation failure rate after async jobs complete.
- Rising provider timeouts/rate limits.
- `UNKNOWN` operations or abnormal queue retry spikes.
- Sudden `4xx` spikes, which may indicate the platform sending wrong API versions, catalog mismatches, or bad credentials.

Do not fire critical alerts merely because of `202 Accepted`, `410 Gone` in delete semantics, or certain expected `4xx` responses such as validation/concurrency. Classify by outcome and business semantics.

### 14.3. Alert Fatigue

Every alert should include:

- Trigger condition and evaluation duration.
- Severity level.
- Related dashboard or log query.
- Initial investigation action.
- Owner or escalation channel.

Avoid alerting per service instance ID because their large count creates noise. Alert by low-cardinality dimensions such as operation/provider/environment.

## 15. Tracking Polling and Retries

Platforms may poll `last_operation` many times for a single async operation. If operations finish slowly, polling traffic can grow even when new operations do not.

Measure separately:

- `last_operation` requests per second.
- Active async operations.
- Average polls per operation.
- Time from `202 Accepted` to terminal state.
- Operations exceeding deadline.
- Retry/idempotency replay requests if the broker instruments them.

Do not count each poll as a new provision operation. You can create a `broker.osb.polls` metric tagged with `operation` and `result` to analyze platform behavior.

If the polling rate spikes suddenly, inspect operation durations and response states. The platform may be polling on its normal schedule, yet stuck operations or ones returning `in progress` too long still drive up request counts. The broker must serve `last_operation` consistently and update terminal states promptly.

## 16. Testing Metrics and Instrumentation

Metrics should be tested as part of system behavior, especially with reactive flows and async workers.

| Scenario | Expected Result |
|---|---|
| Synchronous provision succeeds | Request counter increments with `operation=provision`, `result=success`; request timer records duration |
| Provision returns `202` | Request result is `accepted_async`; operation started increments |
| Async operation completes | Operation completed counter and operation duration are recorded once |
| Async operation fails | Outcome `failed`; not recorded as success |
| Validation returns 4xx | Client error classified separately, not counted as server error |
| Provider timeout | Provider error/duration recorded; operation may be `UNKNOWN` or retrying |
| Request cancelled | Outcome `cancelled` recorded if instrumentation policy tracks cancellation |
| Platform polling | Increments `last_operation`/poll metric, does not increment provision operation count |
| Two replicas handle same completion event | Terminal counter/timer are not recorded twice |
| Different instance IDs | No separate metric time series created per instance ID |
| Route path contains IDs | HTTP metric uses route template, not raw path |

Example test with `SimpleMeterRegistry`:

```java
class BrokerMetricsTests {

    private final SimpleMeterRegistry registry = new SimpleMeterRegistry();
    private final BrokerMetrics metrics = new BrokerMetrics(registry);

    @Test
    void recordsProvisionRequestAndDuration() {
        metrics.requestCompleted("provision", "success", Duration.ofMillis(120));

        Counter counter = registry.get("broker.osb.requests")
                .tag("operation", "provision")
                .tag("result", "success")
                .counter();

        Timer timer = registry.get("broker.osb.request.duration")
                .tag("operation", "provision")
                .tag("result", "success")
                .timer();

        assertThat(counter.count()).isEqualTo(1.0);
        assertThat(timer.count()).isEqualTo(1L);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(120.0);
    }
}
```

This illustrative test assumes `BrokerMetrics` is the class from the earlier section. Add tests for the async lifecycle, failure classification, cancellation, and idempotent completion. `SimpleMeterRegistry` is great for unit tests; integration tests should verify the actual Prometheus registry format and Actuator endpoint.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only total HTTP requests | Unknown which operation has an issue | Attach business metrics per operation |
| Treating `202` as final success | Misses async failures and stuck operations | Measure acceptance and lifecycle separately |
| Treating all `4xx` as broker errors | False alerts on expected validation or concurrency | Classify client/protocol outcomes |
| Using only average latency | Hides tail latency | Use histograms and p95/p99 |
| Measuring operation duration in memory | Loses timing on worker restart/replica change | Persist started/completed timestamps durably |
| Recording terminal metrics multiple times | Counters and durations get doubled | Deduplicate terminal transitions |
| Tagging by instance/binding ID | Cardinality explodes | Use logs/traces to investigate specific resources |
| Using raw URLs as tags | Every path parameter creates a new series | Use route templates or an operation enum |
| Merging provider and broker latency | Hard to identify slow dependencies | Measure provider calls separately |
| Letting every replica expose the same global gauge | Prometheus double-counts values | Use a dedicated exporter or per-instance gauges |
| Exposing Actuator publicly | Leaks metrics and runtime metadata | Restrict network access and require authentication |
| Not measuring polling | Slow async operations go unnoticed | Measure `last_operation` requests and poll counts separately |

## 18. Implementation Checklist

- [ ] Define a stable operation list: catalog, provision, update, deprovision, bind, unbind, fetch, and last operation.
- [ ] Enable Micrometer HTTP server metrics for MVC/WebFlux.
- [ ] Add business counters by operation and result.
- [ ] Measure request duration separately from operation lifecycle duration.
- [ ] Persist operation start/end timestamps in a durable store.
- [ ] Distinguish `success`, `accepted_async`, `client_error`, `conflict`, `server_error`, and `cancelled`.
- [ ] Classify HTTP 4xx/5xx per OSB semantics; do not treat expected 202/410 as system errors.
- [ ] Enable histograms for request and operation Timers; choose SLA-appropriate buckets.
- [ ] Use p50/p95/p99 and sample counts on dashboards.
- [ ] Measure provider latency/errors and queue wait when using async workers.
- [ ] Measure polling rate separately; do not count polls as new operations.
- [ ] Avoid tagging instance ID, binding ID, tenant ID, raw URL, secrets, or exception messages.
- [ ] Expose `/actuator/prometheus` only on a secured monitoring network.
- [ ] Build dashboards for traffic, latency, errors, operation lifecycle, and provider dependencies.
- [ ] Set separate SLOs/alerts for request acceptance and async completion.
- [ ] Test metrics with success, failure, async, cancellation, retries, and multiple replicas.

## 19. References

- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — HTTP Server Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.supported.spring-mvc)
- [Spring Boot — Prometheus Endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus)
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Naming and Labels](https://prometheus.io/docs/practices/naming/)
- [Open Service Broker API v2.17 Specification](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md)
- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)

Metric names and configurations in this article are recommended broker conventions. Automatic HTTP metrics and export formats depend on the web stack, Spring Boot, and Micrometer registry in use. Before building dashboards or alerts, verify actual metric names, tags, and histogram buckets on the deployment environment's Prometheus endpoint.
