# Normalizing URI Labels and Preventing Series Explosion from Request Data

## 1. The Problem: One Business Endpoint Can Generate Unbounded Time Series

Consider an order management API written in Spring Boot. From a business standpoint, all of the following requests hit the **same route**:

~~~http
GET /orders/10001
GET /orders/10002
GET /orders/10003
GET /orders/10004?expand=items
~~~

If an HTTP metric uses each request's **actual path** as its `uri` label, the system can end up storing:

~~~text
http_server_requests_seconds_count{uri="/orders/10001",method="GET",status="200"} 1
http_server_requests_seconds_count{uri="/orders/10002",method="GET",status="200"} 1
http_server_requests_seconds_count{uri="/orders/10003",method="GET",status="200"} 1
http_server_requests_seconds_count{uri="/orders/10004",method="GET",status="200"} 1
~~~

Every distinct `uri` value creates a **different label set**, meaning a distinct time series in Prometheus. With millions of order IDs, a single HTTP metric can generate massive series counts even though every request runs the exact same handler code.

Proper instrumentation represents the route with a **stable path template**:

~~~text
http_server_requests_seconds_count{uri="/orders/{orderId}",method="GET",status="200"} 4
~~~

Requests with different IDs aggregate onto the single `uri="/orders/{orderId}"` label. Micrometer still captures counts and processing durations; per-order details belong in logs, traces, or the business database.

This lesson belongs to the **Java and Spring Boot** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. This topic ties directly into the time-series data model, scraping, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality management.

**Learning objectives:** After this lesson, you can spot dangerous URI labels, explain how Spring MVC supplies URI templates to Micrometer, control labels in custom instrumentation, estimate series cost, configure defensive limits, verify with PromQL, and resolve a cardinality spike incident.

## 2. The Mechanics Behind the Cardinality Problem

### 2.1. A Time Series Is Identified by Metric Name and Label Set

In Prometheus, lines sharing a metric name yet differing in **any label value** are distinct time series:

~~~text
# Two separate series because uri differs.
http_server_requests_seconds_count{method="GET",uri="/orders/1"} 12
http_server_requests_seconds_count{method="GET",uri="/orders/2"} 17
~~~

Common HTTP labels include `method`, `uri`, `status`, `outcome`, `exception`, and configured app/deployment labels. The exact label set depends on Spring Boot version, Micrometer, Observation conventions, and project instrumentation.

**Cardinality** is the number of series or distinct label values the system must manage. For HTTP metrics, explosions usually stem from labels whose values come directly from request inputs.

| Label Value | Stability | Usage |
| --- | --- | --- |
| `method="GET"` | Bounded, few values | Suitable as a label |
| `status="500"` | Bounded, few values | Suitable as a label |
| `uri="/orders/{orderId}"` | Bounded when route list is controlled | Suitable as a label |
| `service="checkout"` | Few values, governed by service | Suitable as a label |
| `environment="prod"` | Few values | Suitable as a label |
| `uri="/orders/100021"` | Grows per order | Unsuitable as a label |
| `request_id="f43a..."` | Usually unique per request | Unsuitable as a label |
| `user_id="58492"` | Grows per user | Unsuitable as a label |
| `path="/search?q=abc"` | Query values nearly unbounded | Unsuitable as a label |
| `exception_message="..."` | Error text varies with input data | Unsuitable as a label |

Renaming the label from `uri` to `route` or `path` **does not solve the problem**: what matters is the **number of distinct values** the label can take.

### 2.2. Estimating Series Count

Suppose a service has 10 replicas, 40 normalized routes, 4 HTTP methods, 6 statuses, and 3 outcomes that actually occur. The theoretical combination count for one float metric is:

~~~text
10 instances × 40 URI templates × 4 methods × 6 statuses × 3 outcomes
= 28,800 time series
~~~

This is an **illustrative combinatorial upper bound**, not a claim that every combination occurs. `status` and `outcome` correlate closely, so actual series counts may be lower.

Replacing 40 URI templates with 200,000 ID-bearing paths turns the product into:

~~~text
10 × 200,000 × 4 × 6 × 3 = 144,000,000 theoretical combinations
~~~

The impact worsens with **classic histograms**, since a histogram-enabled timer emits multiple `_bucket{le="..."}` series per label combination alongside `_sum` and `_count`. A single bad label can drive CPU, RAM, TSDB, remote write, query, and dashboard costs up dramatically.

**Remember:** when budgeting cardinality, include **labels added by Prometheus** such as `job`, `instance`, `namespace`, or `pod`. Stable URI templates are essential, but insufficient if other labels carry dynamic IDs.

## 3. Spring Boot, Micrometer, and Normalized URI Labels

### 3.1. HTTP Metrics Creation Flow

A Spring Boot application using Spring MVC and Actuator/Micrometer observes HTTP requests roughly like this:

~~~mermaid
flowchart LR
    A["HTTP request<br/>GET /orders/10482"] --> B["Spring MVC<br/>matches @GetMapping"]
    B --> C["Route template<br/>/orders/{orderId}"]
    C --> D["Micrometer Observation<br/>low-cardinality tags"]
    D --> E["MeterRegistry<br/>http.server.requests"]
    E --> F["Actuator<br/>/actuator/prometheus"]
    F --> G["Prometheus scrape<br/>TSDB"]
    G --> H["PromQL / Grafana / alerting"]
~~~

In Spring MVC, the **matched route pattern** is used by the framework to populate a bounded `uri` tag. In Spring Boot 3.x, HTTP instrumentation integrates with Micrometer Observation; older versions used different hooks and customization types.

**Do not copy extension class names from an old Spring Boot version verbatim onto a newer release.** Verify your Spring Boot, Spring Framework, and Micrometer versions before writing custom Observation conventions.

### 3.2. Defining Routes with Clear URI Templates

Spring MVC example:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{orderId}")
    public OrderResponse findOne(@PathVariable String orderId) {
        return service.findById(orderId);
    }

    @GetMapping("/{orderId}/items/{itemId}")
    public ItemResponse findItem(
            @PathVariable String orderId,
            @PathVariable String itemId) {
        return service.findItem(orderId, itemId);
    }

    @GetMapping
    public List<OrderResponse> list(@RequestParam(required = false) String state) {
        return service.list(state);
    }

    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }
}
~~~

Incoming requests map to URI templates as follows:

| Real Request | Expected `uri` from Spring MVC |
| --- | --- |
| `GET /orders/10001` | `/orders/{orderId}` |
| `GET /orders/10002` | `/orders/{orderId}` |
| `GET /orders/10002/items/7` | `/orders/{orderId}/items/{itemId}` |
| `GET /orders?state=PAID` | `/orders` |
| `GET /orders?state=FAILED` | `/orders` |

In the last rows, the `state` query parameter can take many values yet **does not enter the URI label** under default instrumentation unless code manually copies query strings into tags.

Fallback values for unmatched paths, 404s, handler-less requests, or early errors **depend on framework and version**. You may see `NOT_FOUND`, `UNKNOWN`, or another fallback label. Never rebuild the raw path to "fix" fallback labels; first understand which stage executed and what the metric represents.

### 3.3. Versions and Exported Metric Names

In Micrometer, the HTTP server timing meter typically uses the logical name:

~~~text
http.server.requests
~~~

When exported to Prometheus, the timer typically emits series like:

~~~text
http_server_requests_seconds_count{method="GET",uri="/orders/{orderId}",status="200",...} 2580
http_server_requests_seconds_sum{method="GET",uri="/orders/{orderId}",status="200",...} 46.8
~~~

If classic histograms with buckets are enabled, you may also see:

~~~text
http_server_requests_seconds_bucket{method="GET",uri="/orders/{orderId}",status="200",le="0.3",...} 2490
http_server_requests_seconds_bucket{method="GET",uri="/orders/{orderId}",status="200",le="+Inf",...} 2580
~~~

In these snippets, `...` is shorthand for remaining labels—**not valid exposition syntax to paste into `/metrics`**. Check actual names and structures directly against your application because Micrometer version, client registry, histogram config, and deployment labels can vary.

**Distinguishing the numbers:**

- `_count` is observed requests since meter initialization or reset.
- `_sum` is cumulative duration in seconds.
- `_bucket` is a cumulative counter of observations up to each `le` threshold in a classic histogram.
- Rising `_count` alone does not tell requests/second; use `rate()` or `increase()` in PromQL.

## 4. Enabling and Checking HTTP Metrics in Spring Boot

### 4.1. Required Components

In a Spring Boot 3.x Maven project, relevant dependencies typically include:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Spring Boot dependency management or its BOM manages compatible versions, so avoid mixing arbitrary Micrometer versions with Spring Framework.

In `application.yml`:

~~~yaml
spring:
  application:
    name: checkout

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: checkout
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

This config is primarily for a **test/lab environment**. In production, expose only needed Actuator endpoints and guard them via internal networks, authentication/TLS, or equivalent security controls; `/actuator/prometheus` can leak system details.

Enabling `percentiles-histogram.http.server.requests` can substantially increase bucket/series counts and cost. Enable it only when Prometheus-side quantiles are needed, and budget the cost across `uri`, `instance`, and other labels.

### 4.2. Checking from Actuator

Start the app and invoke a few routes:

~~~bash
curl --fail http://localhost:8080/orders/10001
curl --fail http://localhost:8080/orders/10002
curl --fail http://localhost:8080/orders/10003/items/17
~~~

Returned HTTP statuses depend on `OrderService`; 4xx/5xx responses are still recorded in HTTP metrics. Inspect raw metrics:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/actuator/prometheus
~~~

Locate `http_server_requests_seconds_count` lines and verify whether **`uri` label values** are route templates.

You can also use the Actuator metrics endpoint to check recorded tags:

~~~bash
curl --get \
  http://localhost:8080/actuator/metrics/http.server.requests
~~~

In the JSON response, inspect `availableTags` and `measurements`. Depending on traffic and meter lifecycle, a route's tag may appear only after a matching request arrives. This catches problems **right inside the application** before Prometheus scrapes them.

### 4.3. Configuring Prometheus Scraping

Example Prometheus Server reaching two instances on the same network:

~~~yaml
scrape_configs:
  - job_name: checkout
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout-1.internal:8080
          - checkout-2.internal:8080
~~~

On Kubernetes, targets come from service discovery instead of static config. Scrape **each instance** to observe and aggregate latency/traffic distributions across replicas; avoid scraping through a load-balanced Service where Prometheus hits a different instance each poll.

## 5. Code Patterns That Produce Bad URI Labels

### 5.1. Using Raw Request URIs in Custom Metrics

Example of **what not to do**:

~~~java
@GetMapping("/orders/{orderId}")
public OrderResponse find(@PathVariable String orderId,
                          HttpServletRequest request) {
    Timer.Sample sample = Timer.start(registry);
    try {
        return service.findById(orderId);
    } finally {
        sample.stop(Timer.builder("checkout.order.lookup.duration")
                // Wrong: every order ID introduces a new tag value.
                .tag("uri", request.getRequestURI())
                .register(registry));
    }
}
~~~

Here `request.getRequestURI()` returns raw paths such as `/orders/10001`. Even if Spring Boot's built-in HTTP metric properly uses URI templates, **this custom timer still causes high cardinality** by tagging with request-specific IDs.

In practice, use a clean interceptor or service-level timing instead of placing boilerplate in every controller; this snippet solely illustrates a **tagging bug**.

### 5.2. Fixing with Stable Route Templates or Operations

If a custom metric only needs to distinguish business operations, choose a **bounded operation name**:

~~~java
@GetMapping("/orders/{orderId}")
public OrderResponse find(@PathVariable String orderId) {
    Timer.Sample sample = Timer.start(registry);
    try {
        return service.findById(orderId);
    } finally {
        sample.stop(Timer.builder("checkout.order.lookup.duration")
                .tag("operation", "find-by-id")
                .register(registry));
    }
}
~~~

Here `operation="find-by-id"` has a small value set. If you genuinely need to group a custom metric by route, use an intentionally defined template constant:

~~~java
Timer.builder("checkout.order.lookup.duration")
    .tag("uri", "/orders/{orderId}")
    .register(registry);
~~~

**Not every custom metric needs a `uri` label.** If a metric tracks a single operation, a clear `operation` label is often better than duplicating what the HTTP server timer already measures.

### 5.3. Similar Mistakes to Avoid

Avoid these patterns:

~~~java
// Every user creates a new series.
Counter.builder("checkout.request.total")
    .tag("user_id", userId)
    .register(registry)
    .increment();

// Every request creates a new series.
Counter.builder("checkout.request.total")
    .tag("request_id", requestId)
    .register(registry)
    .increment();

// Query strings can contain arbitrary or sensitive data.
Timer.builder("checkout.search.duration")
    .tag("query", request.getQueryString())
    .register(registry);
~~~

Even without a `uri` label, all three patterns are equally dangerous. You cannot fix cardinality by renaming tags to `customer`, `identifier`, or `search_term`.

**Separating telemetry signals:**

- Metrics serve aggregated statistics, SLIs/SLOs, and trends.
- Logs and traces store request IDs, order IDs, and transaction-specific debugging details (under proper security and PII controls).
- Micrometer Observation distinguishes **low-cardinality key values** from **high-cardinality key values**. When combining metrics and tracing, put only bounded values into **low-cardinality** metric tags; keep request-specific details in appropriate signals rather than exploding TSDB into millions of series.

## 6. Adjusting Route Mappings, Filters, and Observation Conventions

### 6.1. Route Requests Through Templated Handlers

In Spring MVC, prefer declaring parameterized routes:

~~~java
@GetMapping("/customers/{customerId}/orders/{orderId}")
public OrderResponse detail(
        @PathVariable String customerId,
        @PathVariable String orderId) {
    return service.detail(customerId, orderId);
}
~~~

Never attempt to register thousands of static routes per ID. The desired URI label is `/customers/{customerId}/orders/{orderId}`, even as both customer ID and order ID vary.

Do not write a custom `ObservationConvention` or filter that overwrites Spring's URI template with `request.getRequestURI()`. If a project adds custom tags like `tenant`, `region`, or `error_code`, confirm they are bounded and genuinely needed in dashboards or alerts.

### 6.2. Unmatched Routes or Early Failures

A request like `GET /orders/not-a-real-id` still matches `/orders/{orderId}` before the service returns 404, preserving the template. However, `GET /completely/unknown/path` matches no controller, so the framework falls back to a generic label.

Never write an interceptor that "fixes" `uri` on unmatched requests by plugging in the raw URL: every bot scan probing random paths will spawn new series. Keep a bounded fallback such as `NOT_FOUND`/`UNKNOWN` per your version's convention, or define a verified bounded fallback.

### 6.3. APIs with Dynamic URLs Lacking Handler Templates

Some apps use dynamic routers, gateways, custom servlets, or rewriting filters that do not pass route templates to the observability layer. Those instrumentations need an explicit **route naming convention** with a bounded catalog, such as:

| Real Path | Suggested Observation Label |
| --- | --- |
| `/v1/products/18` | `/v1/products/{productId}` |
| `/v1/products/19/reviews/3` | `/v1/products/{productId}/reviews/{reviewId}` |
| `/v1/files/a1b2c3/download` | `/v1/files/{fileId}/download` |
| `/static/abc1234.js` | `/static/{asset}` or aggregate `static-assets` |
| `/api/random-invalid-path-84728` | One shared fallback label |

When the framework lacks a matched route, a reliable route table or high-level functional label is safer than blindly stripping digits with regex. Naive regexes can merge distinct routes or miss UUIDs, alphanumeric IDs, and encoded tokens.

## 7. Defensive Guardrails Using MeterFilter

Fixing instrumentation at the **source** is the primary solution. In addition, you can cap distinct tag values on a meter to limit blast radius if someone accidentally introduces dynamic tags.

In Spring Boot with Micrometer, for example:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsCardinalityConfiguration {

    @Bean
    MeterFilter httpServerUriLimit() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
        );
    }
}
~~~

What this does:

- Watches meters whose name starts with `http.server.requests`.
- Allows at most **100 distinct `uri` values** within the filter/registry scope.
- When a new `uri` value exceeds the cap, `MeterFilter.deny()` rejects registering that new meter.

**This is a safety brake, not a URI normalization mechanism.** If legitimate APIs exceed 100 routes, new routes will **lose metrics**—breaking SLIs/SLOs, dashboards, and alerts. Already-registered meters do not automatically vanish when the cap triggers on new ones. Tune the threshold against real route counts, environments, rollout behavior, and your Micrometer version.

Additionally:

- `maximumAllowableTags` does not enforce a cluster-wide series cap: each process/registry has its own lifecycle.
- Capping `uri` alone will not stop series explosions caused by `user_id` or other tags.
- Never rely on `DENY` to "solve" an instrumentation bug; fix the dynamic tag source.
- Emit and alert on limit-breach signals via app logs/metrics where supported rather than silently dropping telemetry.

### 7.1. Avoid Relying Solely on Regex Relabeling

On the Prometheus side, `metric_relabel_configs` can drop samples before TSDB ingestion. However, once the exporter builds tens of thousands of series, the **application and registry** still pay CPU and RAM costs to track and serialize them before Prometheus ever drops them.

Furthermore, `labeldrop: uri` collapses distinct routes onto **the same metric name and label set**, causing duplicate-sample errors or losing per-route visibility. Using `action: drop` on suspicious URIs strips real error/latency samples, distorting SLOs.

The preferred order is therefore:

1. Fix instrumentation to emit only stable URI templates or operations.
2. Add `MeterFilter` as a blast-radius guardrail against regressions.
3. Use scrape/metric relabeling in Prometheus only for targeted filtering while understanding which samples get dropped.
4. Inspect series counts, latency/error accuracy, and dashboards after changes.

## 8. Verifying from Actuator to Prometheus

### 8.1. Checking Route Labels Directly on the Application

After sending requests with several different IDs, inspect:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics/http.server.requests
~~~

In the JSON output, inspect `availableTags` under `uri`. Seeing hundreds of `/orders/10001`, `/orders/10002` entries points to an instrumentation or convention bug. Seeing mostly `/orders/{orderId}` and a bounded list of routes shows normalization is working.

In environments supporting `grep`, filter Prometheus exposition text:

~~~bash
curl --fail --silent --show-error \
  http://localhost:8080/actuator/prometheus \
  | grep '^http_server_requests_seconds_count'
~~~

This checks **what the exporter emits** before Prometheus ingests and applies target/relabeling rules. If the app still leaks raw paths while Prometheus hides them, `metric_relabel_configs` may be masking the bug—fix it at the source.

### 8.2. Counting Stored HTTP Series in Prometheus

~~~promql
count(http_server_requests_seconds_count{job="checkout"})
~~~

This returns **active matching time series at query time**, not request count.

Check series per URI:

~~~promql
topk(
  20,
  count by (uri) (
    http_server_requests_seconds_count{job="checkout"}
  )
)
~~~

Count distinct URI values across current series:

~~~promql
count(
  count by (uri) (
    http_server_requests_seconds_count{job="checkout"}
  )
)
~~~

To spot raw paths after a new config deploys, inspect URI values directly in Prometheus's **Table** view or Grafana Explore. Regex checks help spot symptoms, though they do not prove every URI template is valid:

~~~promql
count by (uri) (
  http_server_requests_seconds_count{
    job="checkout",
    uri=~"/orders/[0-9]+"
  }
)
~~~

This expression specifically looks for **numeric IDs** in `uri`. It will miss UUIDs, alphanumeric codes, or other routes; audit full label values or match against known API specs for comprehensive detection.

### 8.3. Monitoring Overall TSDB Cardinality

~~~promql
prometheus_tsdb_head_series
~~~

This tracks **active series in Prometheus's TSDB head**, not just checkout HTTP series. When it climbs, correlate with target count changes, per-metric series counts, and recent deployments.

You can also inspect new-series creation rate if your Prometheus version exposes it:

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Short-lived increases during scale-outs, rollouts, or label migrations can be normal; sustained continuous growth points to unbounded dynamic URIs/IDs. With remote storage, also watch WAL pressure, remote-write queues, series limits, and remote ingestion load.

### 8.4. Avoiding PromQL Misinterpretations

Computing request rate per route:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="checkout"
  }[5m])
)
~~~

This formula is only useful when `uri` represents **stable routes**. When every ID gets its own URI, the table explodes into thousands of tiny-rate rows instead of per-endpoint rates.

Computing overall service 5xx error ratio:

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      job="checkout"
    }[5m])
  ),
  1e-9
)
~~~

`clamp_min` prevents division by zero, though zero-traffic periods mean **there are not enough requests to evaluate error ratio**. Nor does it undo sample loss if a cardinality filter dropped meters; numerator and denominator are trustworthy only when telemetry is recorded completely.

### 8.5. P95 Latency by Templated URI

When exporting a **classic histogram** with `_bucket` series:

~~~promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
~~~

Because classic histograms use `le` for bucket bounds, preserve `le` during aggregation; averaging per-Pod p95 values does not yield service-wide p95.

If the system uses **native histograms** or disables histograms, sample names and queries differ. Inspect the actual exported data type, Prometheus/Micrometer versions, and histogram config instead of assuming every project emits `_bucket`.

## 9. Recording and Alerting Rules for Route Traffic and Cardinality Cost

When multiple dashboards query per-route RPS, create a recording rule:

~~~yaml
groups:
  - name: checkout-http
    interval: 30s
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (uri, method, status) (
            rate(http_server_requests_seconds_count{
              job="checkout"
            }[5m])
          )
~~~

Understand that `sum by (uri, method, status)` intentionally drops `instance` to aggregate across the service. If you need cluster or region breakdowns, include those stable labels in `by(...)`.

**Recording rules do not fix cardinality at the source.** They materialize new aggregated series, speeding up repeated queries while adding stored series. If `uri` still carries order IDs, this recording rule will likewise generate massive series counts.

### 9.1. Alerting When Distinct URI Count Exceeds Budget

Example alert firing when distinct URI values in HTTP counts exceed 150 for 10 minutes:

~~~yaml
groups:
  - name: checkout-cardinality
    interval: 1m
    rules:
      - alert: CheckoutUriCardinalityTooHigh
        expr: |
          count(
            count by (uri) (
              http_server_requests_seconds_count{job="checkout"}
            )
          ) > 150
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout URI label cardinality exceeded budget"
          description: "Check URI templates, custom Observation conventions, and dynamic request labels."
~~~

Threshold **150 is strictly an example**; base it on expected route counts and real API growth. Also monitor total series counts, because 100 stable URIs multiplied by 100,000 values on another custom label still explodes cardinality.

### 9.2. Alerting When HTTP Data Disappears

If a `MeterFilter` begins rejecting new meters, some URIs vanish from Prometheus. Pair it with secondary checks—total requests at ingress/load balancer, logs, or business request counts—alongside scrape health monitoring:

~~~promql
up{job="checkout"} == 0
~~~

`up=0` catches only known targets failing scrapes. If a job drops out of discovery or `job` gets renamed, use expected-target checks and appropriately scoped `absent()` rules.

## 10. Real-World Incident: URI Cardinality Spike After Adding an Interceptor

### 10.1. Symptoms

The checkout service has ~60 routes across 8 replicas. After a deployment, dashboards show:

- `prometheus_tsdb_head_series` climbing rapidly.
- Remote-write queues backing up.
- PromQL grouped by `uri` returning tens of thousands of paths like `/orders/10482`.
- Application memory climbing due to registered meters despite steady requests/second.

A recent change added `Timer.builder("checkout.http.duration").tag("uri", request.getRequestURI())` inside an interceptor. **This is a diagnostic hypothesis** for practice; verify directly against live telemetry before concluding.

### 10.2. Ordered Investigation Workflow

1. **Confirm the source:** open `/actuator/prometheus` on a replica receiving traffic; check whether raw `uri` appears on built-in `http.server.requests` or a custom metric.
2. **Separate app bugs from Prometheus config:** if the exporter emits raw paths, the bug is in instrumentation/Observation conventions. If exporter output is clean yet TSDB series grow, check target labels and metric relabeling.
3. **Correlate with deployments:** compare image digests/app versions against the series-growth timeline; do not assume causation from proximity alone.
4. **Locate the tag source:** audit custom filters/interceptors, `Timer.builder`, `Counter.builder`, custom Observation conventions, legacy tag providers, and gateway HTTP metrics.
5. **Switch to templated/bounded labels:** use matched handler patterns or bounded operations; for the example custom timer, replace raw URI with `operation="find-by-id"`.
6. **Guard against regressions:** consider `MeterFilter.maximumAllowableTags` with a proper budget and operational alerts when the cap triggers.
7. **Verify post-deploy:** send requests with different IDs and confirm they share one route label; watch series count, HTTP counts, p95, and alerts.
8. **Monitor during transition:** old raw-URI series remain in TSDB until retention expires. Instant queries stop seeing stale series shortly after emission stops; historical range queries still show them.

**Do not reach for manual TSDB deletion as your first response.** Fixing instrumentation stops new dynamic series from being created. Evaluate retention and data-cleanup policies separately if genuinely needed.

### 10.3. Concrete Before/After Comparison

| Criterion | Before Fix | After Fix |
| --- | --- | --- |
| Label source | `request.getRequestURI()` | Route template or bounded operation |
| 1,000 order IDs | Can create 1,000 distinct URIs | Single label `/orders/{orderId}` |
| PromQL by route | Fragmented by ID | Accurate per-route throughput/latency |
| Cardinality | Grows with every distinct ID seen | Bounded by valid routes |
| Per-transaction debugging data | Leaks IDs into TSDB | Kept controlled in logs/traces |
| Fix verification | Raw URIs appear in exporter | No new raw URIs; templated data flows |

## 11. Common Pitfalls and Resolutions

| Symptom | Likely Cause | How to Verify and Fix |
| --- | --- | --- |
| `uri="/orders/12345"` keeps appearing | Custom tag uses raw request URI | Use matched route templates or bounded operations; grep instrumentation for `getRequestURI()` |
| `uri` includes query strings | Tagging `getQueryString()` or raw URL | Strip query strings from metrics; never pass user input into labels |
| URIs normalized yet series still spike | `user_id`, `request_id`, `tenant_id`, `error_message`, or other dynamic tags | Audit the entire tag set, not just `uri` |
| 404s create many distinct paths | Custom fallback logs raw path when unmatched | Switch to a bounded fallback; check framework conventions |
| `http_server_requests_seconds_bucket` missing | Classic histograms disabled or using a different histogram mode | Check `/actuator/prometheus`, distribution config, and registry |
| `MeterFilter` caps at 100 URIs yet API has 130 routes | Cap set below actual route count | Re-budget valid routes, raise threshold, and fix instrumentation |
| `http.server.requests` shows fewer URIs than expected | Routes received no traffic yet, excluded/uninstrumented, or denied by `MeterFilter` | Send test requests; inspect Actuator metrics/Prometheus and logs |
| `prometheus_tsdb_head_series` rises on rollout | New replicas/Pods changing `instance`/`pod` labels, or dynamic URIs | Compare target counts, per-metric series, label values, and rollout times |
| P95 by route has no data | No histograms, no traffic, or query dropped `le` | Verify bucket samples, `rate()` window, and selectors |
| Rate queries jump during label migration | Old and new label schemas coexist in history | Adjust query windows and update dashboards/rules |
| Scrape succeeds yet request counts missing | `MeterFilter` deny, `metric_relabel` drop, or custom filter blocking meter | Inspect Actuator raw output first, then scrape config |
| Multiple app instances merge into one series | `instance` label dropped or mis-relabeled | Restore target identity or appropriate unique stable label |
| `uri` shows `UNKNOWN`/`NOT_FOUND` | Unmatched request or early error before routing | Check status, exception, and Spring version; never substitute raw URL |
| Spring Boot upgrade changes conventions | Observation/metrics extensions changed | Check docs for that exact version and test label schemas before rollout |
| Grafana shows hundreds of thousands of route values | Request variables still in labels or dashboard repeating by user ID | Fix at source, group/filter by route template, redesign panel |

## 12. Verified Practice

### Exercise 1 — Spot Good vs. Bad URI Labels

Given four strings:

~~~text
A: uri="/customers/{customerId}/orders"
B: uri="/customers/21001/orders"
C: uri="/api/search?q=coffee"
D: uri="/api/search"
~~~

Explain why A and D have bounded value sets, whereas B and C can explode series across customers or search queries.

### Exercise 2 — Fix a Counter with Dynamic Tags

Current code:

~~~java
Counter.builder("checkout.payment.attempts")
    .tag("orderId", orderId)
    .tag("result", result)
    .register(registry)
    .increment();
~~~

Replace with:

~~~java
Counter.builder("checkout.payment.attempts")
    .tag("operation", "payment")
    .tag("result", result)
    .register(registry)
    .increment();
~~~

Condition: `result` must normalize to a bounded enum such as `success`, `declined`, `error`. If `result` carries thousands of raw external error codes, cardinality risk remains.

### Exercise 3 — Calculate Replica Multiplier Impact

Assume 6 replicas, 30 URI templates, 3 methods, 5 statuses, and 8 finite buckets plus `+Inf`. Under a classic histogram, the illustrative upper bound for `_bucket` series (assuming every combination appears and each `le` is one series) is:

~~~text
6 × 30 × 3 × 5 × 9 = 24,300 bucket series
~~~

Plus `_count` and `_sum` add up to `6 × 30 × 3 × 5 × 2 = 5,400` series before other labels. Substitute 50,000 raw paths for 30 URI templates to see the difference.

### Exercise 4 — Build a Dashboard

Using templated URI data, design three panels:

1. **Request rate by URI**: `sum by (uri) (rate(http_server_requests_seconds_count[5m]))`.
2. **Service-wide 5xx rate**: numerator filtering `status=~"5.."`, denominator summing all statuses when traffic exists.
3. **P95 latency by URI**: `histogram_quantile(0.95, sum by (uri,le) (rate(http_server_requests_seconds_bucket[5m])))` if classic histograms exist.

Ask yourself: if `uri` held real order IDs, which panel would fragment and break hardest, and why?

### Exercise 5 — Catch Regressions During Rollout

In staging, send 100 requests with 100 distinct order IDs against the same route. Before and after, inspect `/actuator/metrics/http.server.requests` and `http_server_requests_seconds_count`. **Goal:** the number of **`uri` values** for that route remains constant while the route's counter increments accordingly. If status/exception tags vary, sum across those tags before comparing counts.

### Exercise 6 — Distinguish Guardrails from Root-Cause Fixes

You deploy a `MeterFilter` capping `uri` at 100 and later notice Prometheus request totals lag behind access logs. You should:

- Audit which URIs exceeded the cap, across both custom metrics and framework meters.
- Fix the label-creation source to prevent raw URIs.
- Re-evaluate whether the cap exceeds your real route count.
- Re-verify telemetry and SLOs after the fix.

Never conclude the app simply received fewer requests when `MeterFilter` may have **blocked registering new meters**.

## 13. Production Checklist for URI Label Normalization

- [ ] HTTP metrics use stable route templates, e.g., `/orders/{orderId}`.
- [ ] No raw URIs, query strings, request IDs, user IDs, order IDs, or tokens appear in labels.
- [ ] Custom timers/counters do not copy raw paths from `HttpServletRequest`.
- [ ] Observation conventions add only governed low-cardinality tags.
- [ ] Unmatched/404 routes map to a bounded fallback instead of raw paths.
- [ ] All replicas scrape properly without accidentally stripping `instance`/`pod`.
- [ ] Checked `uri` tags at Actuator **before** data enters Prometheus.
- [ ] Measured distinct URI counts and active series in Prometheus.
- [ ] Defined a URI budget aligned with route counts and API growth.
- [ ] `MeterFilter` guards against bursts without silently dropping SLO data.
- [ ] Histograms and buckets/SLOs enabled based on measured cardinality budgets.
- [ ] Recording/alerting rules and dashboards group by URI templates, never by IDs.
- [ ] Monitored active series, new-series creation rate, scrape health, and remote write.
- [ ] Established pre/post-deploy checks and rollback procedures to preserve stable label schemas.
- [ ] Kept per-request details in logs/traces under security policy compliance.
- [ ] Verified instrumentation behavior on the exact Spring Boot/Micrometer versions in use.

**Key takeaway:** URI label normalization is part of **observability data design**, not cosmetic renaming. Both `/orders/10001` and `/orders/10002` belong on the `/orders/{orderId}` route metric. Keeping labels bounded at the **Spring Boot/Micrometer source** lets Prometheus reliably compute request rates, error ratios, and latency distributions without exploding time series per request payload. `MeterFilter`, metric relabeling, and cardinality alerts are supporting layers; clean instrumentation remains the foundation.

## References

- [Spring Boot — Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Micrometer — Meter filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer — Observation API](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
