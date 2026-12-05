# Monitoring Endpoint Errors and Response Times

## Learning Objectives

In the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, Spring Modulith helps describe application module boundaries and observe interactions across parts of a Spring Boot application. This lesson focuses on using **Spring Boot Actuator, Micrometer, and metrics systems** to detect endpoints with rising error rates, slow responses, or degradation over time.

After this lesson, you can:

1. Explain the roles of Actuator, Micrometer Observation, and the `http.server.requests` meter.
2. Read the `method`, `uri`, `status`, `outcome`, and `error` tags to classify errors by endpoint.
3. Use `/actuator/metrics` to inspect meters on a single instance and understand why it is not a metrics backend.
4. Configure the Prometheus registry and `/actuator/prometheus` for continuous metrics collection.
5. Write PromQL queries for request rate, 5xx error ratio, p95 latency, and SLO buckets.
6. Distinguish 4xx, 5xx, handled exceptions, and genuine server errors.
7. Understand histograms, percentiles, SLOs, and the limits of averages alone.
8. Cross-reference HTTP metrics with traces and Spring Modulith module entry spans to pinpoint slow modules.
9. Design dashboards, alerts, and investigation workflows without creating high tag cardinality.
10. Expose and secure Actuator endpoints properly in operational environments.

**Context:** The module graph shows module structure; Actuator provides management details; event metrics reveal publication trends; tracing shows a request's path across modules. HTTP metrics answer **which endpoint is failing or slow at scale**, whereas module spans help find **which processing step inside a request caused the issue**.

> **Version scope:** Primary examples reference Spring Boot 4.2 and Spring Framework 7.1. Spring Boot 3.x shares the same Micrometer concepts and `http.server.requests` meter, though configuration, dependencies, and some semantic keys can vary by release. Use the BOM and reference guide matching your project version.

---

## 1. What Does Endpoint Monitoring Need to Observe?

An endpoint needs more than returning HTTP 200. In operations, you need to know:

- **Traffic:** how many times is an endpoint called over a given interval?
- **Error rate:** how many requests return 5xx, and how many are rejected with 4xx?
- **Response time:** how long does a request take from when the server begins processing until completion?
- **Latency percentiles:** what do p50, p90, p95, or p99 reveal about typical requests versus the slow tail?
- **Trends:** did metrics shift after a deployment, traffic spike, database change, or dependency change?
- **Scope:** does the issue affect the whole service, a single route, an HTTP method, or a subset of instances?

Example e-commerce service endpoints:

| Endpoint | Role | What to Monitor |
| --- | --- | --- |
| `POST /api/orders` | Create order | 5xx, timeouts, p95, and traffic. |
| `GET /api/orders/{id}` | View order | p95, 404, and traffic. |
| `POST /api/payments` | Initiate payment | 5xx, timeouts, and external dependency latency. |
| `GET /api/catalog` | Browse catalog | Traffic, p95, and cache behavior. |

Never look at a single metric in isolation. A rising request rate might be good news; rising 404s could come from users entering invalid IDs or a changed route; rising p95 while average stays flat can signal severe slowdowns for a subset of requests.

### 1.1. Distinguishing Health Checks from Endpoint Performance

`/actuator/health` reports health status from health indicators. It is useful for liveness/readiness and dependency state, yet **it is not a per-endpoint latency dashboard**.

An application can report `UP` while:

- `POST /api/orders` p95 climbs to several seconds;
- the database connection pool nears exhaustion;
- the payment provider times out;
- a route returns 5xx at a high rate while the process remains alive.

Hence, health endpoints and HTTP metrics answer different operational questions.

## 2. The Default Metric: `http.server.requests`

For Spring MVC and Spring WebFlux, Spring Boot automatically instruments requests flowing through controllers and functional handlers. The default meter name is:

~~~text
http.server.requests
~~~

This meter is a Micrometer **timer**. It records request count, total time, and configured distribution statistics. Different registries may expose sub-meters or normalized names.

Key low-cardinality tags under Spring Framework's current semantic conventions:

| Tag | Meaning | Example |
| --- | --- | --- |
| `method` | HTTP method. | `GET`, `POST`. |
| `uri` | URI pattern/route template when resolvable. | `/api/orders/{id}`. |
| `status` | HTTP response status code. | `200`, `404`, `500`. |
| `outcome` | HTTP outcome group. | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR`. |
| `error` | Exception class if recorded by the observation, or `none`. | `TimeoutException`, `none`. |

In some older convention versions, an `exception` tag was used or emitted alongside; in current Spring Framework, `exception` is deprecated and `error` is the corresponding key. Inspect the actual tags emitted by your project's meters.

### 2.1. URI Templates Keep Cardinality Bounded

For requests:

~~~text
GET /api/orders/10001
GET /api/orders/10002
GET /api/orders/10003
~~~

the `uri` tag should represent the route template:

~~~text
uri=/api/orders/{id}
~~~

Never put raw paths containing specific IDs or query strings into metric tags. Creating a separate time series per order ID scales cardinality with transaction volume. Raw URLs can be captured in traces as high-cardinality attributes, never as metric labels.

When a route cannot be resolved, conventions may fall back to values such as `NOT_FOUND` or `UNKNOWN`. When these spike, check routing, static resources, health probes, reverse proxies, and requests to nonexistent URLs.

### 2.2. `outcome` Is Not the Same as `status`

`status` is the specific HTTP code; `outcome` is the broad category. For example:

| Status | Typical Outcome | Interpretation |
| --- | --- | --- |
| 200 | `SUCCESS` | Request completed successfully. |
| 302 | `REDIRECTION` | Redirected. |
| 400 | `CLIENT_ERROR` | Invalid request. |
| 404 | `CLIENT_ERROR` | Route or resource not found. |
| 429 | `CLIENT_ERROR` | Rate limited. |
| 500 | `SERVER_ERROR` | Server-side error. |
| 503 | `SERVER_ERROR` | Service temporarily unavailable. |

Not all 4xx responses are operational errors. 400, 401, 403, or 404 can reflect normal user behavior or security policies. Availability alerts usually focus on 5xx and timeouts; UX/API quality monitoring can track meaningful 4xx trends as well.

## 3. Where Are Request Metrics Recorded?

Spring Framework uses HTTP server observations to measure request handling duration. In Spring MVC applications, instrumentation is typically performed by `ServerHttpObservationFilter`; in WebFlux, observation hooks into reactive HTTP handling.

Observations can generate both metrics and traces through Micrometer Observation handlers. When Spring Boot configures a `MeterRegistry`, HTTP observations are recorded into the `http.server.requests` meter. When Micrometer Tracing is present, the same observation can also produce spans.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Spring MVC / WebFlux"]
    B --> C["HTTP server Observation"]
    C --> D["Observation Context"]
    D --> E["Meter handler"]
    D --> F["Tracing handler"]
    E --> G["MeterRegistry"]
    G --> H["/actuator/metrics"]
    G --> I["Prometheus registry"]
    I --> J["/actuator/prometheus"]
    J --> K["Prometheus / monitoring backend"]
    F --> L["Micrometer Tracing"]
    L --> M["Trace exporter / backend"]
~~~

This yields two complementary views:

- **Metrics:** counts and duration distributions across many requests.
- **Traces:** concrete spans for investigating a single request or workflow.

### 3.1. Observation Scope

HTTP server observation measures handling time at the Spring Framework layer. It does not necessarily include client-side, load balancer, reverse proxy, or network time before requests reach the application.

When comparing against browser timings or API gateway latencies, verify where each measurement starts and ends. Do not expect two systems to report identical durations if they measure different segments.

## 4. Exposing Actuator Endpoints for Diagnostics

Baseline dependency:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

Local configuration example exposing required endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics"
~~~

Only `health` is exposed over HTTP by default. `metrics` must be exposed explicitly. Never open every Actuator endpoint just to inspect request metrics.

### 4.1. Listing Meters

Start the application and call:

~~~bash
curl --fail-with-body --silent --show-error \
  http://localhost:8080/actuator/metrics
~~~

In the output, look for:

~~~text
http.server.requests
~~~

If this meter is absent, verify:

- whether the app is a web application running a supported Spring MVC/WebFlux/Jersey stack;
- whether a request actually hit a controller/functional handler;
- whether Actuator/Micrometer auto-configuration was excluded;
- whether `ObservationRegistry` is configured properly;
- whether requests hit the exact instance being inspected.

### 4.2. Viewing a Specific Metric

~~~bash
curl --fail-with-body --silent --show-error \
  http://localhost:8080/actuator/metrics/http.server.requests
~~~

The response typically contains:

- `name`: meter name;
- `description`: description;
- `baseUnit`: measurement unit;
- `measurements`: statistics such as `COUNT`, `TOTAL_TIME`, `MAX`;
- `availableTags`: available tag keys and values.

Illustrative condensed response:

~~~json
{
  "name": "http.server.requests",
  "baseUnit": "seconds",
  "measurements": [
    { "statistic": "COUNT", "value": 1250.0 },
    { "statistic": "TOTAL_TIME", "value": 42.7 },
    { "statistic": "MAX", "value": 1.82 }
  ],
  "availableTags": [
    { "tag": "method", "values": ["GET", "POST"] },
    { "tag": "status", "values": ["200", "404", "500"] },
    { "tag": "uri", "values": ["/api/orders", "/api/orders/{id}"] }
  ]
}
~~~

Values above illustrate structure only. Actual measurements depend on the registry, distribution config, and runtime activity.

### 4.3. Drilling Down by Endpoint and Status

The Actuator metrics endpoint accepts multiple `tag` query parameters:

~~~bash
curl --fail-with-body --silent --show-error \
  --get "http://localhost:8080/actuator/metrics/http.server.requests" \
  --data-urlencode "tag=uri:/api/orders/{id}" \
  --data-urlencode "tag=method:GET" \
  --data-urlencode "tag=status:500"
~~~

This confirms whether the instance recorded requests for a specific route/method/status. For a given route, pass the exact URI template listed in `availableTags`.

**Limitation:** `/actuator/metrics` is a diagnostic endpoint for inspecting current meters on a single application instance. It is not a metrics backend, not a continuous Prometheus scrape endpoint, and does not replace historical dashboards.

### 4.4. When Is the `httpexchanges` Endpoint Useful?

Actuator can expose `/actuator/httpexchanges` if the application configures an `HttpExchangeRepository`. By default, the sample repository holds a bounded number of recent exchanges (e.g., 100), helpful for viewing recent requests/responses during debugging.

It is not a long-term statistics system, cannot replace histograms, and must not be used to compute p95 or error rates on production traffic. Use a metrics backend for time-series statistics.

## 5. Continuous Collection with Prometheus

To let Prometheus scrape metrics, add the registry:

~~~groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Maven:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Expose the Prometheus endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
  metrics:
    tags:
      application: shop-service
~~~

Then access:

~~~text
GET /actuator/prometheus
~~~

This endpoint exports data in Prometheus scrape text format. Micrometer's `http.server.requests` meter is typically normalized to Prometheus names such as:

~~~text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_max
~~~

When histograms are enabled, `http_server_requests_seconds_bucket` series appear with an `le` label. Exact names and tags depend on the registry, semantic conventions, and naming conventions in use.

### 5.1. Prometheus Scrape Config

Example `prometheus.yml`:

~~~yaml
scrape_configs:
  - job_name: "shop-service"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "shop-service:8080"
~~~

The target address must be reachable from Prometheus. In Docker/Kubernetes, use service DNS or environment endpoints instead of defaulting to `localhost`.

### 5.2. Verifying the Scrape

In the Prometheus UI, verify the `shop-service` target status is `UP`. Then run a query:

~~~promql
http_server_requests_seconds_count
~~~

If no data appears:

1. Check the `micrometer-registry-prometheus` dependency.
2. Check whether `/actuator/prometheus` returns metrics text.
3. Check whether the endpoint is exposed and permitted.
4. Check target/port/path in the Prometheus scrape config.
5. Check network, authentication, and TLS.
6. Check the normalized metric name.

## 6. Tracking Request Rate

Request rate is requests per unit of time. With a Prometheus counter:

~~~promql
sum(
  rate(http_server_requests_seconds_count{application="shop-service"}[5m])
)
~~~

This returns average requests/second over a 5-minute window, assuming the `application` label is configured as shown.

To group by endpoint:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{application="shop-service"}[5m])
)
~~~

To compare GET and POST:

~~~promql
sum by (method, uri) (
  rate(http_server_requests_seconds_count{application="shop-service"}[5m])
)
~~~

Request rate highlights traffic shifts, though it does not prove the service is healthy. Dropping traffic can stem from fewer users, routing bugs, or the service failing to receive requests; cross-check with gateway, health, and business metrics.

## 7. Tracking Endpoint Error Rates

### 7.1. Service-Wide 5xx Error Ratio

A basic query:

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    application="shop-service",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    application="shop-service"
  }[5m])
)
~~~

This yields the ratio of 5xx requests to total requests in a 5-minute window. If the denominator is 0, the result can be NaN; dashboards/alerts must handle zero-traffic periods.

### 7.2. Per-Endpoint 5xx Error Ratio

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="shop-service",
    status=~"5.."
  }[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="shop-service"
  }[5m])
)
~~~

Use this query to spot which route produces more 5xx responses. Add `method` to distinguish GET/POST.

### 7.3. Distinguishing 4xx and 5xx

- **4xx:** rejected or invalid requests from HTTP's perspective. Many 4xx codes are expected behavior, such as 401 when unauthenticated or 404 for nonexistent resources.
- **5xx:** server-side errors or failure to complete requests. This is typically the primary group for availability alerts.
- **Timeouts:** can manifest as 5xx, client errors, or gateway timeouts depending on where the timeout occurs. Check server metrics, client metrics, and traces.
- **Exceptions:** not every exception results in 5xx; controller advice can translate exceptions into 4xx/2xx.

Do not apply one threshold across all status codes. For instance, 404s on a lookup endpoint might be routine, while a sudden spike in 404s on a newly deployed endpoint can signal broken route mappings.

### 7.4. Exceptions Handled in Controllers

Sometimes an exception is handled by `@ExceptionHandler`, so the request observation does not automatically record it in the `error` tag. When handled exceptions should appear in observations, Spring Framework provides APIs to record them:

- Servlet MVC: `ServerHttpObservationFilter.recordHandledException(request, exception)`.
- WebFlux: `ServerRequestObservationContext.recordHandledException(exchange.getAttributes(), exception)`.

Record an exception only when operationally meaningful in telemetry. Otherwise, the `status` tag still captures `404`/`400` responses even while `error` remains `none`—which is not necessarily an instrumentation bug.

## 8. Measuring Response Time: Count, Total Time, and Max

`http.server.requests` is a timer. Common measurements:

| Measurement | Meaning | Usage |
| --- | --- | --- |
| `COUNT` | Number of recorded requests. | Request volume. |
| `TOTAL_TIME` | Cumulative duration of requests. | Computing averages within meter scope. |
| `MAX` | Maximum observed duration in the registry's window/aggregation. | Spotting outliers, though not a replacement for percentiles. |

A rough average can be computed as:

\[
\text{average latency} =
\frac{\text{TOTAL\_TIME}}{\text{COUNT}}
\]

However, **averages hide tail latency**. If 99 requests take 50 ms and 1 takes 5 seconds, the average can still look acceptable while some users experience severe slowness.

To track endpoint quality, monitor p50, p95, p99, or SLO buckets rather than relying solely on averages or max.

## 9. Histograms and Percentiles for Latency

Micrometer can publish histograms suitable for backends to compute aggregatable percentiles across multiple instances. Example enabling histograms for HTTP server requests:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

You can bound the expected value range or configure SLO buckets. Histograms create additional time series, so enable them only on meters where quantile tracking is genuinely needed.

### 9.1. PromQL p95

Once Prometheus histogram buckets are published:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      application="shop-service"
    }[5m])
  )
)
~~~

This estimates p95 per endpoint over 5 minutes. Timer units in Prometheus here are seconds.

Replace `0.95` with:

- `0.50` for p50;
- `0.90` for p90;
- `0.99` for p99.

**Note:** p95 computed from histogram buckets is an approximation bounded by bucket edges. If histograms are not enabled or the backend lacks bucket series, the query will not return expected results.

### 9.2. Client-Side Percentiles vs. Histograms

Micrometer can compute percentiles on the application side or publish histograms. Per-instance percentiles generally cannot be accurately summed or averaged into a cluster-wide percentile. Histogram buckets let the backend aggregate distributions across multiple instances before estimating percentiles.

Therefore, for service-wide p95, prefer backend-aggregatable histograms over averaging per-pod p95 values.

## 10. Defining SLOs for Response Times

An SLO might set a target like: **95% of requests to the order creation endpoint complete within 300 ms**, or a target success ratio over a 30-day window. Thresholds should come from product expectations and user experience, not merely from what is easy to pass.

Configuring SLO buckets:

~~~yaml
management:
  metrics:
    distribution:
      slo:
        http.server.requests:
          - 100ms
          - 300ms
          - 1s
~~~

This ensures the histogram emits buckets at the selected thresholds for that timer. Depending on the registry, cumulative buckets are exported as corresponding series.

### 10.1. Share of Requests Under 300 ms

Using bucket `le="0.3"`:

~~~promql
sum(
  rate(http_server_requests_seconds_bucket{
    application="shop-service",
    uri="/api/orders",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    application="shop-service",
    uri="/api/orders"
  }[5m])
)
~~~

This gives the fraction of requests completing within roughly 300 ms over the observation window, assuming the 300 ms SLO bucket is exported and route labels match live data.

### 10.2. Error Budgets and Availability

If the SLO is 99.9% successful requests, the error budget is 0.1% of requests over the SLO window. Measure the success ratio using an explicit HTTP/business definition:

- exclude 4xx classified as client errors if required by product policy;
- count server-side 5xx and timeouts as failures;
- define how 429, 404, or canceled requests are treated;
- weight by real traffic so low-volume endpoints do not skew the dashboard.

SLOs must have an **explicit definition of success**. Never assume every 2xx is a business success or every 4xx is unimportant.

## 11. Which Panels Should a Dashboard Include?

An endpoint operations dashboard can start with:

| Panel | Content | Question |
| --- | --- | --- |
| Request rate | Requests/second by service/uri. | Is traffic rising or falling? |
| 5xx ratio | 5xx ratio by service/uri. | Which endpoint is failing? |
| 4xx ratio | 4xx ratio by route/status. | Did client behavior or auth change? |
| Latency p50/p95/p99 | Histogram quantiles by uri. | Are users hitting slow requests? |
| SLO compliance | Share of requests under threshold. | Is the endpoint meeting commitments? |
| Status distribution | Breakdown of 2xx/3xx/4xx/5xx. | Which response class increased? |
| Instance breakdown | Requests/errors/latency by instance. | Is a specific pod/node having trouble? |

~~~mermaid
flowchart TB
    A["HTTP server requests"] --> B["Request rate"]
    A --> C["Status / outcome"]
    A --> D["Latency histogram"]
    B --> E["Traffic dashboard"]
    C --> F["Error dashboard"]
    D --> G["p95 / SLO dashboard"]
    E --> H["Alert rules"]
    F --> H
    G --> H
    H --> I["On-call investigation"]
~~~

Include filters for service, environment, instance, and URI template. Never add raw URLs, user IDs, or order IDs as labels just to let dashboards filter granularly.

## 12. Alerting When Errors or Latency Exceed Thresholds

Alerts should reflect user/system impact rather than isolated numbers.

Illustrative examples:

| Alert | Example Condition | Meaning |
| --- | --- | --- |
| High server error ratio | 5xx ratio > 2% for 5 minutes with sufficient request volume. | Endpoint is failing noticeably. |
| High p95 latency | p95 > 500 ms continuously for 10 minutes. | Tail latency exceeds target. |
| Sudden 404 increase | 404 rate spikes several times over baseline. | Possible route, client, or deployment change. |
| No traffic unexpectedly | Critical route sees zero requests during expected period. | Possible routing, client, or scrape failure. |
| SLO burn rate | Error budget consumed faster than allowed rate. | Needs prioritized incident response. |

These thresholds are illustrative. Base alerts on SLOs, baseline traffic, seasonality, criticality, and response urgency. 5xx alerts need a minimum volume guard to avoid firing on a single error during quiet traffic.

### 12.1. Do Not Base Alerts on a One-Request p95

Percentiles need sufficient samples. On low-traffic endpoints, 1-minute p95 values can be noisy or empty. Use longer windows paired with error rates, synthetic checks, or business metrics.

### 12.2. Distinguish Application Alerts from Monitoring Alerts

If Prometheus fails to scrape a target, dashboards may show gaps. That is a **monitoring pipeline issue**, not necessarily an application endpoint failing. Maintain separate alerts for target down/scrape failures.

## 13. Customizing Tags per Endpoint

By default, `http.server.requests` already emits key tags. If you need extra tags such as API version or request class, use `ServerRequestObservationConvention` while preserving default tags.

Approach example for Spring MVC:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.server.observation.DefaultServerRequestObservationConvention;
import org.springframework.http.server.observation.ServerRequestObservationContext;

@Configuration(proxyBeanMethods = false)
class HttpObservationConfiguration {

    @Bean
    DefaultServerRequestObservationConvention serverRequestObservationConvention() {
        return new DefaultServerRequestObservationConvention() {
            @Override
            public KeyValues getLowCardinalityKeyValues(
                    ServerRequestObservationContext context) {

                return super.getLowCardinalityKeyValues(context)
                    .and(KeyValue.of("api.version", "v1"));
            }
        };
    }
}
~~~

This illustrates adding a fixed low-cardinality tag. In real apps, if the version varies by route, map it to a bounded set such as `v1`/`v2`.

Do not replace the entire convention when only adding one tag, or you may accidentally drop default `method`, `status`, `outcome`, or `uri` tags. For WebFlux, the convention lives in the corresponding reactive package; never reuse MVC classes in a reactive app.

### 13.1. Never Add High-Cardinality Tags

Never use these values as metric tags:

- raw URLs with query strings;
- order IDs, customer IDs, or user IDs;
- trace IDs/span IDs;
- exception messages;
- request payloads;
- emails or personal data.

When request-level details are required, use trace attributes or structured logs governed by data retention policies. Metrics require tags with bounded values.

## 14. Combining Endpoint Metrics with Spring Modulith Module Spans

HTTP metrics reveal which endpoint is slow; module spans help pinpoint which internal step inside the request is responsible.

Example:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant I as inventory
    participant P as payments
    participant M as Metrics
    participant T as Trace backend

    C->>O: POST /api/orders
    O->>M: http.server.requests timer
    O->>I: InventoryFacade.reserve()
    I->>T: Module entry span (inventory)
    O->>P: Publish OrderPlaced
    P->>T: Module entry span (payments listener)
    O-->>C: HTTP response
    O->>M: Record status, outcome, duration
~~~

An investigation workflow:

1. Dashboard shows rising p95 on `POST /api/orders`.
2. Locate a slow request trace via exemplars or trace ID if supported by the backend.
3. Open the trace and inspect module entry spans.
4. Identify which span (`inventory` or `payments`) shows abnormal duration.
5. Inspect child spans to databases, HTTP clients, or event listeners.
6. Use log correlation to read detailed error messages.
7. Cross-reference the module graph to understand module dependencies and architectural boundaries.

**Do not assume HTTP metrics carry a `module.identifier` tag.** Module identifiers usually live on Spring Modulith module observations/spans. If per-module timing statistics are needed, use appropriate module spans/metrics or dedicated low-cardinality instrumentation; never attach an arbitrary module tag to HTTP metrics without a clear relationship.

### 14.1. Metrics and Traces Complement Each Other

| HTTP Metrics | Module Spans |
| --- | --- |
| Summarize request rate, status, and duration by route. | Describe cross-module calls within a specific trace. |
| Cover all traffic regardless of trace sampling. | Subject to instrumentation, sampling, and exporters. |
| Ideal for aggregate dashboards and alerts. | Ideal for investigating a specific slow/failing request. |
| Do not directly identify which module caused slowness. | Reveal modules and dependencies along the instrumented path. |

## 15. Common Causes of Slow Endpoints

When p95 rises, inspect layer by layer:

| Symptom | Possible Cause | Metrics / Traces to Inspect |
| --- | --- | --- |
| Slow HTTP span, long database span | Slow query, lock contention, connection pool. | JDBC spans, DB metrics, active/idle connections. |
| Slow HTTP span, long client span | Downstream API timeout or network. | `http.client.requests`, client spans, retry counts. |
| Rising request rate and rising latency | Saturation in CPU, thread pools, database, or dependencies. | CPU, thread pools, queues, connection pools. |
| Rising p95 while p50 stays steady | Specific subset of requests or inputs is slow. | Per-route p95/p99, sample traces, and logs. |
| 5xx rises after deployment | Regression, bad config, migration, or dependency mismatch. | Error ratio by revision, logs, traces. |
| Only one instance is slow | Node/pod issue, GC, CPU throttling, local connection pool. | Per-instance metrics, JVM/GC, container metrics. |
| Sharp 404 spike | Clients calling old routes, bad gateway rewrite, missing resource. | Status/uri/method, access logs, deployment diffs. |

Never attribute root cause from a single chart alone. Use traces to locate slow spans, logs for error details, infrastructure metrics to confirm saturation, and the module graph to understand dependency structure.

## 16. Troubleshooting Missing Metrics or Inaccurate Counts

### 16.1. `http.server.requests` Is Missing

- Confirm the app runs Spring MVC, WebFlux, or a supported stack.
- Send an actual request through a controller/functional handler.
- Check Actuator/Micrometer dependencies and auto-configuration.
- Check whether `ObservationRegistry` was overridden or misconfigured.
- Confirm `/actuator/metrics` is exposed and you are querying the right instance.

### 16.2. Metric Exists Yet `uri` Tag Is `UNKNOWN` or `NOT_FOUND`

- Check whether requests match controller mappings.
- Check static resources, fallback handlers, and reverse proxy rewrites.
- Check whether dynamic paths fail to resolve to a route template.
- Check `availableTags` before writing Prometheus queries.

### 16.3. Missing Exception Tag Despite 404/400 Response

The exception may have been handled by `@ExceptionHandler`. By default, some handled exceptions are not recorded as exceptions on the request observation. To record them, use the Servlet MVC/WebFlux handled-exception API from Section 7.4.

`status` and `outcome` remain reliable signals for classifying responses; never rely solely on the `error` tag.

### 16.4. Actuator Metrics Have Data Yet Prometheus Does Not

- Check `micrometer-registry-prometheus`.
- Check that `/actuator/prometheus` returns metrics data.
- Check `management.endpoints.web.exposure.include`.
- Check Prometheus target, scrape interval, path, port, and networking.
- Check authentication/TLS and scrape error logs.
- Remember Actuator uses Micrometer metric names, while Prometheus uses normalized names.

### 16.5. No Data for p95

- Histograms are not enabled for `http.server.requests`.
- Registry/backend does not export buckets in the format assumed by the query.
- PromQL uses the wrong metric name or label.
- Endpoint lacks sufficient requests in the window.
- SLO buckets are unconfigured or `le` labels omit the expected threshold.

### 16.6. Error Ratio Is NaN or Empty

The denominator may be 0 due to zero traffic in the window. Check request rate before evaluating error ratio. For low-traffic endpoints, use wider windows or synthetic checks.

## 17. Security and Cardinality When Exposing Actuator

Actuator endpoints can expose details about the application and infrastructure. By default, Spring Boot exposes only `health` over HTTP. When adding `metrics` or `prometheus`, restrict access via network policies, firewalls, a separate management port, or Spring Security.

Example intentional exposure:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
    access:
      max-permitted: read-only
~~~

The access policy setting above illustrates Spring Boot 4.2; for other releases, verify supported properties. Exposing an endpoint does not mean every user should be allowed to reach it.

Principles:

- Do not expose all endpoints with `*` without clear justification.
- Protect Actuator with authentication/authorization or a management network.
- Consider separating the management port from public traffic.
- Grant scrape permissions only to Prometheus/monitoring agents.
- Never add raw URLs, user IDs, order IDs, or trace IDs to metric tags.
- Use URI templates and bounded value sets to preserve low cardinality.
- Set appropriate retention and access controls for metrics, logs, and traces.

## 18. Operational Workflow When an Endpoint Fails or Slows Down

~~~mermaid
flowchart TD
    A["Alert: error ratio or p95 rising"] --> B["Identify service, route, method, and time window"]
    B --> C{"5xx rising?"}
    C -->|"Yes"| D["Classify status/error, read logs"]
    C -->|"No"| E["Inspect p50/p95/p99 and request rate"]
    D --> F["Find sample error trace"]
    E --> G["Find slow trace"]
    F --> H["Inspect module entry spans and child spans"]
    G --> H
    H --> I["Cross-check module graph, DB/client metrics"]
    I --> J["Identify root cause and mitigation"]
    J --> K["Monitor error ratio, latency, and SLO after fix"]
~~~

Practical sequence:

1. Pinpoint when the incident started and which service is affected.
2. Check request rate to see whether traffic shifted.
3. Classify errors by status, outcome, URI, and method.
4. Inspect p50/p95/p99 latency by route.
5. Find an error/slow trace if retained by sampling and exporters.
6. Open module spans to locate which module boundary shows abnormal duration.
7. Inspect child spans, downstream metrics, database pools, CPU, and thread pools.
8. Read correlated logs for detailed error messages.
9. Apply a controlled mitigation.
10. Verify error ratio, latency, and SLO return within thresholds.

## 19. Endpoint Monitoring Implementation Checklist

- [ ] Spring Boot Actuator and the appropriate Micrometer registry are present.
- [ ] Confirmed `http.server.requests` is emitted for real requests.
- [ ] Understood `method`, `uri`, `status`, `outcome`, and `error` tags.
- [ ] Verified URI templates are used rather than dynamic raw URLs.
- [ ] Distinguished 4xx, 5xx, handled exceptions, and timeouts.
- [ ] Exposed `metrics` only when needed for diagnostics.
- [ ] If using Prometheus, added the registry and exposed `prometheus`.
- [ ] Prometheus scrape target is `UP` and collecting series.
- [ ] Dashboard includes request rate, error ratio, p95/p99, and status distribution.
- [ ] Histograms/SLO buckets enabled for timers requiring tracking.
- [ ] Alerts configured around SLOs, traffic volume, and criticality.
- [ ] Handled endpoints with zero traffic or low sample counts.
- [ ] Actuator endpoints protected with appropriate access controls.
- [ ] Avoided high-cardinality tags such as user IDs, order IDs, or raw URLs.
- [ ] Combined HTTP metrics with Spring Modulith module spans and log correlation.
- [ ] Documented runbooks for investigating errors, latency, and scrape failures.

## 20. Self-Practice Exercises

1. **Reading metrics:** Explain the role of `http.server.requests` and the `method`, `uri`, `status`, and `outcome` tags.
2. **Classifying errors:** Why shouldn't all 4xx and 5xx responses be lumped into a single alert?
3. **Actuator:** Which endpoints do you call to list meters and drill down into `http.server.requests`?
4. **Limitations:** Why shouldn't `/actuator/metrics` be used as a metrics backend or Prometheus scrape target?
5. **Prometheus:** Write a PromQL query computing the 5xx ratio by URI over a 5-minute window.
6. **Latency:** Why is an average insufficient to detect tail latency? What does p95 mean?
7. **Histograms:** Which property enables histograms for `http.server.requests`? Why are histograms needed to aggregate p95 across multiple instances?
8. **SLO:** Configure 100 ms, 300 ms, and 1 second buckets for the order creation endpoint; write a query for the share of requests under 300 ms.
9. **Exceptions:** An exception is handled in `@ExceptionHandler`, yet the `error` tag reports `none`. Why can this happen?
10. **Spring Modulith:** HTTP metrics show `POST /api/orders` is slow. How do you use module entry spans to pinpoint the slow module?
11. **Security:** Why is only `health` exposed by default? What steps are needed when exposing `metrics`/`prometheus`?
12. **Cardinality:** Why shouldn't raw URLs or order IDs be used as metric tags?
13. **Troubleshooting:** Actuator has metrics, yet Prometheus shows none. List investigation steps.
14. **Operations:** Propose a dashboard and alerts for a system with `orders`, `inventory`, and `payments` modules.

## 21. Summary

To monitor endpoint errors and response times, Spring Boot Actuator combined with Micrometer provides the `http.server.requests` meter for requests instrumented via Spring MVC/WebFlux. Tags such as `method`, `uri`, `status`, `outcome`, and `error` classify traffic and errors by route.

`/actuator/metrics` fits single-instance meter diagnostics; the Prometheus registry and `/actuator/prometheus` fit continuous collection to compute request rates, error ratios, and latency percentiles. Tracking p95/p99 or SLOs requires enabling appropriate histograms/buckets and understanding each registry's behavior.

When an endpoint slows down or fails, metrics point to **the route and trend**; traces and Spring Modulith module entry spans help pinpoint **the module or dependency** behind the issue; logs supply detailed messages. Combining these three signals with the module graph, tests, and business data lets teams verify modular architecture in operations without mistaking HTTP metrics for business outcomes.

### Official References

1. [Spring Boot 4.2 — Metrics: HTTP server metrics, Prometheus, histograms, and the metrics endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
2. [Spring Boot 4.2 — Actuator Endpoints: exposure, access control, and security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
3. [Spring Boot 4.2 — Prometheus Actuator API](https://docs.spring.io/spring-boot/api/rest/actuator/prometheus.html).
4. [Spring Boot 4.2 — Metrics Actuator API](https://docs.spring.io/spring-boot/api/rest/actuator/metrics.html).
5. [Spring Framework 7.1 — Observability Support: HTTP server observations, tags, and handled exceptions](https://docs.spring.io/spring-framework/reference/integration/observability.html).
6. [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).
7. [Spring Modulith — Production-ready Features: Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html).
