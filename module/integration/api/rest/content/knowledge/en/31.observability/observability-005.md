# Route-Template Metrics Instead of ID-Containing URIs

> **Module:** `INTEGRATION_API_REST` — **Observability** chapter. This lesson builds HTTP metrics with useful granularity yet **bounded cardinality** for REST APIs: distinguishing actual URIs from **route templates**, using Spring Boot 3 / Micrometer / Actuator, avoiding ID and sensitive-data leaks, governing tags, analyzing latency/error rates, and testing with Java/Spring. The principles apply across API resources/URIs, HTTP status codes, authentication/authorization, caching, idempotency, and asynchronous operations.

## 1. One Route, Millions of Time Series?

An order-management app exposes:

~~~http
GET /v1/orders/ord_7849?include=items HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

The framework actually routes this request to:

~~~java
@GetMapping("/v1/orders/{orderId}")
public OrderView getOrder(@PathVariable String orderId) {
    // authorization + query + DTO mapping ...
}
~~~

If HTTP metrics carry the label `uri="/v1/orders/ord_7849"`, every new order ID spawns a new label value. When paths also include UUIDs, user IDs, session IDs, or random numbers, time-series counts grow without bound. Dashboards slow down, storage balloons, scrapes overload, and alerts lose reliability.

**Labels should use the stable route template:** `uri="/v1/orders/{orderId}"`, paired with **bounded** dimensions such as method, status, and a controlled service name.

~~~text
WRONG:   api_requests_total{method="GET", uri="/v1/orders/ord_7849", status="200"}
WRONG:   api_requests_total{method="GET", uri="/v1/orders/ord_7850", status="200"}

CORRECT: api_requests_total{method="GET", uri="/v1/orders/{orderId}", status="200"}
         [counter increments by 2 on the same series]
~~~

The goal is not to lose per-request debugging: **metrics answer "which route is slow or failing?"; access-controlled traces and logs investigate a specific request** via trace ID or correlation ID. Do not force metric labels to act as a log search engine.

**After this lesson**, you can:

- Explain cardinality and the cost of putting URIs/IDs into labels.
- Use router-determined route templates instead of ad-hoc regex ID replacement.
- Configure Spring Boot/Micrometer and secure the metrics endpoint.
- Choose bounded tags for method, route, status, and outcome while avoiding IDs, tenants, users, and tokens.
- Build dashboards for request rate, 5xx ratio, and p95 latency without exploding time series.
- Write integration tests ensuring distinct URIs map to one route label, including 404/401 and pre-routing errors.

## 2. Three Very Similar Names with Different Meanings

| Concept | Example | Include as HTTP Metric Label? |
|---|---|---|
| **Raw request target** | `/v1/orders/ord_7849?include=items` | **No**: contains ID and query |
| **Parsed path** | `/v1/orders/ord_7849` | **No**: still contains ID |
| **Route template** / matched pattern | `/v1/orders/{orderId}` | **Yes**, once confirmed by the router |
| **Unmatched route** | `/v1/this-does-not-exist` | Fixed label such as `NOT_FOUND` |
| **Request ID / Trace ID** | `52ab...` | **No** label; use in traces/logs |
| **Created resource URI** in `Location` | `/v1/orders/ord_7850` | **No** label |

In Spring MVC, the route template is known once `HandlerMapping` resolves a handler; Spring WebFlux has an equivalent matching mechanism. Never pass `request.getRequestURI()` directly into `Timer.builder(...).tag("uri", ...)`.

### 2.1. Metric Labels Are Part of the Operational Contract

Not only label values, but **route template names** must remain stable. Suppose an API team consistently uses:

~~~text
GET    /v1/orders/{orderId}
PATCH  /v1/orders/{orderId}
POST   /v1/orders
GET    /v1/orders/{orderId}/items
~~~

If a controller renames `{orderId}` to `{id}`, the public URI remains equivalent while the template label string changes, making dashboards and alerts look like "the old route vanished and a new route appeared." Review route-template tag changes as a **metric contract change** and update dashboards and recording rules accordingly.

### 2.2. Two Ways to Count a Request Are Two Different Concerns

An API request can emit:

1. **HTTP server metrics:** measuring every request, route/status outcome, and total latency.
2. **Business metrics:** e.g., `orders.created` or `payment.approved`, incremented **only when the business operation truly succeeds**.

Do not count "orders created" from `POST /orders 2xx` responses when async `202`, idempotent retries, cancellations, or post-commit lost responses exist. Likewise, do not count HTTP requests a second time via a custom interceptor when Actuator auto-instrumentation is active unless defining a genuinely distinct metric.

## 3. Cardinality: Why One Bad Label Overwhelms the System

A time series is uniquely identified by **metric name + complete set of labels and values**. If a metric has:

- 40 route templates,
- 5 HTTP methods,
- 6 observed statuses,
- 20 application instances,
- and 15 histogram buckets (if histograms are enabled),

theoretical cardinality can reach `40 × 5 × 6 × 20 × 15 = 360,000` series/bucket combinations before adding further dimensions. This is just an **illustrative multiplication**, not an exact prediction for every runtime, since histograms also add `_sum`/`_count`, bucket boundaries, missing combinations, system labels, and scrape topology.

Replacing 40 routes with **millions of IDs** multiplies series vastly further. **Hashing IDs does not solve cardinality**: a hashed ID still produces a unique label value and can still serve as a user-tracking identifier.

### 3.1. Label Classification for HTTP Metrics

| Tag / Label | Cardinality | Recommendation |
|---|---|---|
| `method` | Low, if restricted to standard methods | Use `GET/POST/PATCH/...`; fallback `OTHER` |
| `route` or Micrometer `uri` | Low, if using matched template | **Preferred** |
| `status` | Bounded (HTTP status code) | Use for error rates |
| `outcome` (2xx/4xx/5xx) | Very low | Suitable for summary reporting |
| `service`, `environment` | Bounded when set via deploy config | Allowed with governance |
| `tenantId`, `userId`, `orderId` | High / sensitive | **Never** as an HTTP tag |
| `requestId`, `traceId` | Nearly unique per request | **Never** as a tag |
| `path`, query string, headers/`Location` | Unbounded + may leak secrets | **Never** |
| `exceptionMessage`, `email`, `token` | Unbounded / sensitive | **Strictly avoid** |

Even a `clientType` label read from a header can be spoofed by clients with unbounded strings. Use it only if the server normalizes into a **small allowlist** (e.g., `web`, `mobile`, `batch`, `other`) rather than echoing the raw header.

### 3.2. Correct Flow Diagram

~~~mermaid
flowchart TD
    A["HTTP /v1/orders/ord_7849?include=items"] --> B["Spring routing / HandlerMapping"]
    B --> C{"Matched handler?"}
    C -- "Yes" --> D["Template /v1/orders/{orderId}"]
    C -- "No" --> E["Bounded fallback NOT_FOUND"]
    D --> F["Low-cardinality labels"]
    E --> F
    F --> G["Micrometer / Prometheus time series"]
    B --> H["Trace ID + sanitized detailed logs"]
    H --> I["Trace individual requests when needed"]
    G --> J["RPS / 5xx / p95 by route"]
~~~

Note: a route label is a **group classification**. Metrics themselves hold no order IDs, yet operators can still drill down to specific requests via trace IDs stored in access-controlled logs and traces with defined retention.

## 4. Route Templates Come from the Router, Not Guesswork

Where does `/v1/orders/{orderId}` come from? The cleanest source is **the HTTP framework's matched route**, because the router knows precedence rules, path variables, regex constraints, and which handler actually processed the request.

### 4.1. Special Routing Cases

| Request | Possible Outcome | Safe Metric Tag |
|---|---|---|
| `GET /v1/orders/ord_42` | Matched GET route, 200 | `/v1/orders/{orderId}` |
| `GET /v1/orders/missing` | Route matched, service returns 404 | Can still be `/v1/orders/{orderId}` |
| `GET /v1/unknown/x/y` | No route found, 404 | Fixed `NOT_FOUND` or `UNMATCHED` |
| `POST /v1/orders/ord_42` | No matching POST handler, 405 | Bounded fallback label; no raw path |
| `GET /v1/orders/ord_42` missing token | Security filter returns 401 **before router** | Bounded `UNMATCHED`/`UNKNOWN`, no real path |
| GET with matching `If-None-Match` | `304 Not Modified` | Route template and status 304 |
| `PATCH /v1/orders/ord_42` with stale `If-Match` | `412 Precondition Failed` | Matched PATCH route, status 412 |
| API gateway rejects oversized body | `413` occurs before Spring | Owned by gateway metrics with dedicated route/fallback |

**Do not lump all 404s together:** a matched handler whose domain resource does not exist differs from a URI matching no handler at all. Spring or agents may assign different fallback tags across versions/runtimes; inspect **actual scrape output** and build dashboards expecting stable fallbacks. Never record raw unmatched 404 URIs "just to see what was requested"—attackers can send infinite random paths and break your metrics.

### 4.2. Why Regex "Replace Digits with `{id}`" Falls Short

APIs commonly include:

~~~text
/v1/users/42/orders/5501
/v1/orders/01HXR7...        (ULID)
/v1/products/abc-123-summer   (slug)
/v1/files/report.2026-11.pdf  (filename)
/v1/search?q=secret
~~~

A regex matching `\d+` misses UUIDs, ULIDs, and slugs, and can accidentally rewrite fixed path segments or conflate distinct routes. Query strings also hold arbitrary values. When no matched pattern exists, use a **fixed fallback** (`UNKNOWN`/`NOT_FOUND`) or a verified manual **allowlist** mapping instead of parsing user input into labels.

### 4.3. Do Not Misclassify Statuses in Reports

A validation failure returns `400`, missing permission returns `403`, a stale precondition returns `412`, rate limiting returns `429`, and an unavailable server returns `503`. Route, method, and status are independent dimensions: **status 412 is not a 5xx**, nor does it automatically violate your reliability SLO.

Define an explicit error-rate policy: 5xx typically indicates server failure; 4xx can stem from client mistakes, authorization probes, rate limiting, or business conflicts. Never lump all 4xx into "server error rate," yet do not ignore spikes in 401/403/429 either. For caching, `304` is a **contract-valid conditional GET success** despite being in the 3xx range; never treat it as a redirect error.

## 5. Spring Boot/Micrometer: Leveraging Built-In Instrumentation

In Spring Boot 3.x with Spring MVC or WebFlux, **Actuator + Micrometer Observation** instruments HTTP server requests automatically when configured. Under many Micrometer setups, the logical meter is named `http.server.requests` and the `uri` tag uses the **matched route template** rather than the raw path. When exported to Prometheus, a common shape is `http_server_requests_seconds_count` / `_sum`, though **exact metric names and label sets depend on Micrometer/registry version and observation conventions**. Always inspect your running build's scrape endpoint.

Common dependencies:

~~~xml
<!-- In a Spring Boot Maven build -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Use equivalent dependencies for Gradle. In many Spring Boot apps, management configuration enables the Prometheus endpoint while Prometheus is configured to scrape it:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health, metrics, prometheus
  metrics:
    tags:
      application: orders-api
~~~

**Important:** this is a demo snippet only. Never expose `/actuator/prometheus` publicly to the Internet. Protect it with network policies, firewalls, reverse proxies, or proper authentication; consider a separate management port, scraper IP restrictions, and metadata access controls. `management.endpoints.web.exposure.include` is not an authentication mechanism.

### 5.1. Spring MVC Controller and Route Naming

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
class OrderResource {
    private final OrderService orders;

    OrderResource(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderView> get(@PathVariable String orderId) {
        return ResponseEntity.ok(orders.readAuthorized(orderId));
    }

    @PostMapping
    ResponseEntity<OrderView> create(@RequestBody CreateOrder input) {
        OrderView created = orders.createAuthorized(input);
        return ResponseEntity.status(201).body(created);
    }
}

interface OrderService {
    OrderView readAuthorized(String orderId);
    OrderView createAuthorized(CreateOrder input);
}
record OrderView(String id, String status) {}
record CreateOrder(String productId, int quantity) {}
~~~

This controller illustrates routing, **not production authorization**. `readAuthorized`/`createAuthorized` must verify principal/tenant/owner, validate inputs, and return proper HTTP errors. With SecurityFilterChain and Actuator active, `GET /v1/orders/ord_42` maps to pattern `/v1/orders/{orderId}`; never manually attach `orderId=ord_42` to the HTTP timer.

### 5.2. Inspecting Meters Without Confusing Labels

During tests or debugging, you can inspect the meter registry:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.List;

List<Meter> httpMeters = registry.getMeters().stream()
    .filter(m -> m.getId().getName().equals("http.server.requests"))
    .toList();

httpMeters.forEach(m -> {
    String route = m.getId().getTag("uri");
    String method = m.getId().getTag("method");
    String status = m.getId().getTag("status");
    // Never fall back to raw request URI instead of route.
});
~~~

This snippet uses an injected `registry` solely to illustrate the `MeterRegistry` API. Under newer or customized Micrometer Observation conventions, the Prometheus tag may be `uri` while OpenTelemetry conventions use `http.route`. Verify your actual configuration rather than assuming one label name holds across every backend.

**Never record manual Timers/Counters per request just to mimic `http.server.requests` when auto-instrumentation is active.** Dashboards summing both will double-count traffic. Custom business meters should have distinct names, semantics, and recording points from HTTP meters.

## 6. If Custom Instrumentation Is Unavoidable: Accept Only Verified Matched Patterns

In Spring MVC, `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` provides the matched pattern after router selection. The helper below **never uses the raw URI as a metric label** and admits only contract-approved routes:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.servlet.HandlerMapping;
import java.util.Set;

final class RouteLabels {
    private static final Set<String> ALLOWED = Set.of(
        "/v1/orders", "/v1/orders/{orderId}"
    );

    private RouteLabels() {}

    static String from(HttpServletRequest request) {
        Object matched = request.getAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        if (matched == null) return "UNMATCHED";
        String template = matched.toString();
        return ALLOWED.contains(template) ? template : "OTHER";
    }

    static String method(String method) {
        return switch (method) {
            case "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"
                -> method;
            default -> "OTHER";
        };
    }
}
~~~

Key detail: `getRequestURI()`, `getQueryString()`, `@PathVariable` values, and `X-Request-Id` **never** appear in label construction. `OTHER` and `UNMATCHED` are bounded values. When adding routes, update the allowlist and its tests. Never accept `template.toString()` without an allowlist if plugins or third-party modules can register dynamic routes.

Example **standalone demo metric** (not replacing auto-observation) counting requests that **matched an MVC handler**:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

@Component
class MatchedRouteProbe implements HandlerInterceptor {
    private final MeterRegistry metrics;

    MatchedRouteProbe(MeterRegistry metrics) {
        this.metrics = metrics;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler, Exception error) {
        String route = RouteLabels.from(request);
        String statusClass = response.getStatus() / 100 + "xx";
        metrics.counter("demo.mvc.matched.requests",
            "route", route,
            "method", RouteLabels.method(request.getMethod()),
            "status_class", statusClass).increment();
    }
}
~~~

To run, register the interceptor via `WebMvcConfigurer.addInterceptors(...)`. **This is not a full substitute for HTTP server instrumentation**: `afterCompletion` runs only when requests reach the MVC interceptor; preflight checks, security rejections, and pre-routing 404s may **never** invoke it. Rely on built-in HTTP observations for total request counts; this demo merely shows safe label construction for custom metrics.

Spring WebFlux does not use `jakarta.servlet.http.HttpServletRequest` or `HandlerInterceptor`. On the reactive stack, extract matched routes/context via the corresponding WebFlux observation/filter API while keeping the same rule: **bounded templates, never raw URIs**. At API gateways, use gateway-managed route IDs/templates rather than copying full `:path` into labels.

## 7. Guardrails: Capping Cardinality Before Data Leaves the App

Cardinality controls must operate **before meters are registered**, not merely after someone notices a graph looks huge.

### 7.1. `MeterFilter` as a Last Line of Defense

Micrometer can cap the number of **distinct tag values** on a meter group—for example, if `uri` receives too many values:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricSafetyConfiguration {
    @Bean
    MeterFilter limitHttpUriTags() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests", "uri", 100,
            MeterFilter.deny());
    }
}
~~~

This applies when the actual meter is named `http.server.requests` with tag key `uri`. **It denies registration of new meters past the cap rather than collapsing new values into `OTHER`**, meaning telemetry for later routes can be dropped once the cap is hit. Alert on distinct tag counts, fix the root cause at the source, and test route additions. The limit of 100 is illustrative; size it to your real route count and policy.

To **collapse** unrecognized routes into `OTHER`/`UNMATCHED`, normalize tags **before meter creation** using matched routes and an allowlist. Never let the first few raw IDs claim the tag budget and then let `MeterFilter.deny()` drop all subsequent requests—dashboards would silently stop representing real traffic.

### 7.2. Governance for Adding Labels

Any proposal to add `customerId`, `clientIp`, `userAgent`, or `errorDescription` as a metric label must answer:

- How many distinct values can the label reach at peak load, over a month, and over a year?
- Can users or HTTP clients control the value?
- Could it contain PII, tokens, internal IDs, or legally/policy-restricted data?
- Is the label truly required for alerts/SLOs, or is trace-ID lookup sufficient?
- Does it have an allowlist, TTL/retention, regression test, and an accountable owner?

If per-customer usage reporting is genuinely needed, use an **access-controlled aggregation/analytics pipeline** or filtered logs/traces instead of adding `tenantId` to every HTTP metric. Even 200 tenants × 50 routes × 6 statuses × 10 instances multiplies series dramatically.

### 7.3. Histograms and Percentiles Also Multiply Series

Computing cross-instance p95 latency in Prometheus usually requires **histogram buckets** or compatible native histograms; client-side percentile summaries generally cannot be aggregated accurately across instances. Example enabling histograms on a chosen meter:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

Exact property names and behavior depend on Spring Boot and Micrometer versions. Verify `_bucket` and `le` labels appear in real output before querying `histogram_quantile`; enabling histograms across every route/method/status raises storage cost. Consider targeted SLO buckets or route-group aggregation within your label budget.

## 8. Prometheus Dashboards by Route Template

The queries below assume the exporter emits `http_server_requests_seconds_count`, `http_server_requests_seconds_bucket`, labels `uri`, `method`, `status`, and `application="orders-api"`. That matches a common Micrometer Prometheus setup; **verify exact metric and label names on `/actuator/prometheus` in your real build** before copying them. Some OpenTelemetry stacks use different names and labels.

### 8.1. Request Rate (RPS) by Route and Method

~~~promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{application="orders-api"}[5m])
)
~~~

Because `uri` is a route template, all GETs to `/v1/orders/{orderId}` roll into a single group. If a dashboard lists tens of thousands of `/v1/orders/ord_*` values, you have discovered a **label leak**, not an API with tens of thousands of routes.

### 8.2. 5xx Ratio by Route

~~~promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{
    application="orders-api",status=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (uri, method) (
    rate(http_server_requests_seconds_count{
      application="orders-api"
    }[5m])
  ),
  0.001
)
~~~

`clamp_min` here only prevents division by zero on dashboards; it can distort ratios at very low traffic. On production dashboards, consider **displaying ratios only for routes with sufficient sample volume** and alerting via error budgets. Never lump `412` (stale precondition) into `5xx`; if `412` spikes, track it as **business concurrency contention** on its own chart.

### 8.3. p95 Latency from Histogram Buckets

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api"
    }[5m])
  )
)
~~~

This query works only for **classic histograms** when the exporter emits buckets and `le`. Native histograms or other metric conventions require different queries. Histogram p95 can lose accuracy under low request counts or coarse buckets. Never attach `orderId` to histograms to "find the slowest request": use trace exemplars, spans, and logs for individual requests.

### 8.4. Separating Unusual Statuses and Intentional Noise

Chart `401/403/404/409/412/429` by route or status group, while interpreting them accurately:

- Rising `401/403` may indicate expired tokens or probing; if returned **before routing**, a fallback route label like `UNKNOWN` is expected and proper.
- Automated scanner `404 NOT_FOUND` traffic must collapse cleanly instead of spawning a time series per random path.
- High `304` counts often reflect healthy cache revalidation, not redirect errors.
- `409` indicates state conflicts while `412` indicates stale `If-Match`—keep them separate for diagnostics.
- `429` from rate limiting protects server capacity, so tie alerts to client UX and quota policy rather than conflating `429` with `500`.

Across multiple instances, **sum counters/rates across instances** before computing ratios. Never average per-instance p95s to obtain a service-wide p95. Histograms aggregate cleanly across instances by summing buckets provided they share identical bucket boundaries and metric names.

## 9. Detailed Traces and Logs Without Losing Control of Metrics

One `GET /v1/orders/ord_42` request can emit observability across three layers:

| Form | Purpose | Recommended Content |
|---|---|---|
| **Metric** | Fast alerting and route-level aggregation | method, route template, status, duration |
| **Trace** | Dependency and critical-path view of a request | span name like `GET /v1/orders/{orderId}`, trace ID, service spans |
| **Structured log** | Specific event investigation under access control | timestamp, traceId, route, error code, sanitized context |

Structured log example:

~~~json
{
  "timestamp": "2026-11-18T12:00:00Z",
  "level": "WARN",
  "traceId": "77a516a84d8a...",
  "route": "/v1/orders/{orderId}",
  "method": "PATCH",
  "status": 412,
  "errorCode": "STALE_VERSION",
  "durationMs": 38
}
~~~

Notice there are no tokens, emails, request bodies, or raw `Location` headers. When order IDs are genuinely needed for investigation, put them into **access-controlled audits/traces** with masking, short retention, and restricted read permissions—**not** into universal metric labels.

### 9.1. Tracing Also Needs Low-Cardinality Span Names

In OpenTelemetry stacks, a common convention names HTTP server spans from method + route template while placing the template in `http.route`. If raw URL/path attributes are collected, scrub or restrict them due to PII risk. Never name spans `GET /v1/orders/ord_42` per request if you aggregate latency by operation: tracing backends will fragment groupings too.

You can attach **exemplars** pointing from a histogram/counter sample to a trace ID if supported by your instrumentation and storage. Exemplars **differ from Prometheus series labels**; the trace ID does not become a new label on every series. Test actual exemplar support across your SDK, collector, and query backend.

### 9.2. Business Metrics Require Commit Boundaries

In an idempotent API, a payment `POST` may be retried with the same `Idempotency-Key`. HTTP metrics must count **every attempt**, whereas a business metric `payments.created` must count **each committed logical payment**. For asynchronous jobs returning `202 Accepted`, HTTP request duration is not job execution duration: maintain `jobs.completed` and `job.duration` tagged by **bounded job type/status**, never job ID.

Similarly, `ETag`, `If-None-Match`, and `If-Match` drive `304/412` statuses, yet **ETag values** must never become metric tags. To investigate why preconditions fail, use access-controlled traces/logs plus a summary `precondition.failures` metric by route and status.

## 10. Security: Telemetry Is Also a Data Surface

When APIs handle JWT Bearers, cookies, multiple tenants, and personal data, metrics must uphold the same security boundaries as the REST API itself:

- **Never leak tokens, API keys, or cookies:** keep `Authorization`, `Cookie`, `Set-Cookie`, signed URLs, query strings, and secret-bearing raw paths out of labels, logs, and exemplars.
- **Never turn tenant/user IDs into labels:** tenant counts grow over time and user IDs are identifying data. For per-tenant reporting, build access-controlled analytics/audits with explicit aggregation governance.
- **Never expose Actuator publicly:** `/actuator/prometheus` reveals route names, traffic patterns, instances, errors, and partial topology. Enforce network controls and authentication.
- **Never rely on CORS to protect metrics endpoints:** `curl` and server-side HTTP clients ignore browser CORS. Use real security and network controls.
- **Never trust `X-Forwarded-*`/`X-Request-Id` blindly:** only trusted proxies may set them; normalize/bound values before logging and never use raw headers as metric labels.
- **Avoid leaking 404/403 details via metrics:** never add a label like `isForeignTenant=true` that reveals existence or creates an inference channel. Expose route/status summaries only to authorized telemetry readers.
- **Rate limits and metric DoS:** attackers can flood thousands of bogus URIs, weird HTTP methods, or random User-Agents; your label budget and low-cardinality fallbacks must withstand them.

**Being able to observe an error does not mean you are permitted to store every byte of the request.** Govern metrics with access controls, retention limits, alerts, and compliance matching other operational data.

## 11. Testing Cardinality: Many IDs Must Yield One Route Label

**Do not only test that a metric exists.** Prove that varying `orderId` **creates no extra series** and that unmatched requests do not grow distinct `uri` values unboundedly.

### 11.1. Unit Testing the Helper Against Raw Paths

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.servlet.HandlerMapping;
import static org.junit.jupiter.api.Assertions.*;

class RouteLabelsTest {
    @Test
    void rawIdsCannotBecomeMetricTags() {
        var a = new MockHttpServletRequest(
            "GET", "/v1/orders/ord_1");
        var b = new MockHttpServletRequest(
            "GET", "/v1/orders/ord_998877");

        a.setAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE,
            "/v1/orders/{orderId}");
        b.setAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE,
            "/v1/orders/{orderId}");

        assertEquals("/v1/orders/{orderId}", RouteLabels.from(a));
        assertEquals(RouteLabels.from(a), RouteLabels.from(b));

        // No matched handler: never fall back to raw request URI.
        b.removeAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        assertEquals("UNMATCHED", RouteLabels.from(b));

        // Unapproved pattern: collapse to a bounded fallback value.
        a.setAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE,
            "/internal/{secretKey}");
        assertEquals("OTHER", RouteLabels.from(a));
        assertEquals("OTHER", RouteLabels.method("CUSTOM_METHOD"));
    }
}
~~~

This tests the **illustrative helper** from Section 6. It does not prove Spring Actuator assigns tags properly, because no real HTTP request or observation filter executed.

### 11.2. Integration Testing with a Real Server and `MeterRegistry`

For auto-observation, prefer `@SpringBootTest(webEnvironment = RANDOM_PORT)` to issue real HTTP calls. While `MockMvc` is great for REST contract tests, some versions or setups bypass parts of real HTTP server instrumentation. Example test skeleton:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.*;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RouteCardinalityIT {
    @LocalServerPort int port;
    @Autowired TestRestTemplate http;
    @Autowired MeterRegistry metrics;

    @Test
    void thirtyOrderIdsStillShareOneRouteTemplate() {
        // Fixture: pre-seed 30 orders belonging to the test tenant.
        // Replace with a JWT signed by your test issuer.
        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(validTestJwt());
        HttpEntity<Void> request = new HttpEntity<>(headers);

        for (int i = 0; i < 30; i++) {
            http.exchange(
                "http://localhost:" + port
                    + "/v1/orders/ord_" + i,
                HttpMethod.GET, request, String.class);
        }

        List<Meter> serverMeters = metrics.getMeters().stream()
            .filter(m -> m.getId().getName()
                .equals("http.server.requests"))
            .toList();

        assertTrue(serverMeters.stream().anyMatch(m ->
            "/v1/orders/{orderId}".equals(
                m.getId().getTag("uri"))));

        // No meter may contain an individual request ID.
        assertTrue(serverMeters.stream().noneMatch(m -> {
            String uriTag = m.getId().getTag("uri");
            return uriTag != null && uriTag.contains("/ord_");
        }));
    }

    private String validTestJwt() {
        // Fixture/helper issuing a valid token for the test tenant.
        throw new UnsupportedOperationException(
            "Implement with test issuer");
    }
}
~~~

**This is a test skeleton** and will not run until you seed 30 orders and implement `validTestJwt()` with a token trusted by your Resource Server. For public test routes you can omit JWT, but **never disable production security** just to test metrics. Run against a DB/test profile matching real behavior with Actuator/Micrometer initialized. If meter/tag names change between versions, update assertions to match your **documented telemetry contract** without relaxing the "no IDs" invariant.

Also measure the count of distinct route-tag values **before and after** the 30 requests: it must not grow with the number of IDs. Series may legitimately grow for distinct statuses (200 vs. 404), **never for path values**. To assert all 30 requests were counted, wait for observations to finish and check timer count deltas while avoiding races with background exporters.

### 11.3. Testing Pre-Routing Errors and Adversarial Paths

Send 100 random paths from `/not-a-route/a_1` through `/not-a-route/a_100`. When no handler matches, metric labels must collapse into a small fixed set (`NOT_FOUND`/`UNKNOWN` depending on framework) **with zero random suffixes**.

Also send:

- Requests missing a Bearer token → 401 at security filter; labels stay bounded.
- Requests matching a route whose domain ID does not exist → 404; may carry the matched template.
- `GET` with matching `If-None-Match` → 304; route template unchanged.
- `PATCH` with stale `If-Match` → 412; distinct status metric, route unchanged.
- Unexpected 500s, upstream timeouts, and 429 rate limits → never attach exception messages, client IPs, or retry tokens as tags.
- Unsupported HTTP methods and paths with UTF-8/percent-encoding → labels contain no raw encodings or IDs.

With a gateway in front, test **both gateway and app**: a 413 or 401 rejected before reaching the app will not appear in the app's `http.server.requests`, yet must appear in gateway metrics. If dashboards combine both sources, clarify request flow to avoid double-counting.

### 11.4. Build and CI Guardrails

A CI test or config check should fail whenever:

1. HTTP meters include `userId`, `tenantId`, `orderId`, `traceId`, or `requestPath` tag keys.
2. `uri` values contain raw URIs like `/v1/orders/ord_*`.
3. Distinct `uri` values increase proportionally with a batch of random-ID requests.
4. `MeterFilter` hits its tag ceiling without an alert or root-cause investigation.
5. Renaming a route template breaks recording rules or alerts without review.

These checks complement standard REST tests: HTTP status codes, Problem Details bodies, pagination, `ETag`s, and object-level authorization must still hold.

## 12. Hands-On Exercise: Dashboard for a Multi-Tenant Orders API

**Context:** the system serves `GET /v1/orders/{orderId}`, `PATCH /v1/orders/{orderId}`, `POST /v1/orders`, and `GET /v1/orders` (paginated). Callers send thousands of valid or nonexistent IDs; the API uses JWTs, tenant isolation, conditional requests, and retries. Prometheus currently has hundreds of thousands of series with `uri` labels containing IDs.

**Requirements:**

1. Identify the cause of cardinality explosion; estimate series across routes, methods, statuses, instances, and buckets and compare against raw-ID labeling.
2. Switch HTTP instrumentation to matched route templates with a `NOT_FOUND`/`UNKNOWN` fallback; do not replace the router with digit regexes.
3. Configure Spring Boot Actuator/Micrometer and secure `/actuator/prometheus`.
4. Propose a label budget and `MeterFilter` guardrail to prevent regressions; explain why `MeterFilter.deny()` cannot substitute for normalizing upfront.
5. Write PromQL queries for request rate, 5xx ratio, and p95 latency per route; keep 304, 412, and 429 separate from server-error SLOs.
6. Write `RouteLabels` unit tests plus integration tests with 100 order IDs sharing one URI template and 100 unmapped random paths.
7. Test missing tokens, cross-tenant requests, and `404/409/412/429/500` errors, verifying no IDs or tokens appear in labels.
8. Propose how to investigate an individual request via trace ID and filtered logs without putting `traceId` into metric labels.
9. Describe behavior when `POST /orders` is retried with the same idempotency key: HTTP attempt counters increment repeatedly while business `orders.created` increments only once per new order.
10. Reconcile route templates across Spring controllers, OpenAPI `/v1/orders/{orderId}`, and dashboard queries; define a review workflow for renaming path variables.

**Acceptance criteria:** the number of distinct `uri` tag values scales with **deployed route templates**, not orders, users, or requests; zero sensitive data appears in labels; dashboards distinguish latency, 5xx, and business 4xx; and tests catch raw-path label regressions after refactoring.

## 13. Summary

**The route template is the right grouping unit for REST API HTTP metrics.** Raw URIs carrying IDs, query parameters, tokens, or filenames inflate cardinality, risk data leaks, and cripple observability backends. In Spring Boot/Micrometer, prefer built-in instrumentation that reads matched patterns from the router, reinforced by allowlist guardrails, tag budgets, and regression tests.

Keep **method + route template + status** and a few bounded dimensions sufficient for RPS, error rates, and latency. Use **trace IDs and access-controlled logs/traces** to debug individual requests rather than turning metric labels into an ID warehouse. Good observability measures at the **right level of aggregation**, preserves security boundaries, and is verified against real HTTP traffic.
