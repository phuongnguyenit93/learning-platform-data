# Server-Side HTTP Metrics and Request Path Normalization

Spring Boot Actuator integrates with Micrometer to automatically record server-side HTTP processing times. The standard meter is `http.server.requests`, a `Timer` that tracks completed request counts and processing durations. Tags such as method, status, outcome, and URI help break down traffic by request group.

Paths must be normalized to route templates, such as `/orders/{orderId}`, rather than keeping literal values like `/orders/12345`. Using raw URLs as tags means every resource ID or arbitrary path can generate a new time series. Rapidly growing cardinality consumes memory, increases ingestion cost, and makes dashboards difficult to use.

## How Are HTTP Server Metrics Generated?

When an application uses Spring Boot Actuator alongside a supported web stack, Spring Boot integrates observations for server-side requests. With Spring MVC, an observation wraps the servlet request lifecycle; with WebFlux, the observation attaches to the reactive processing pipeline. Micrometer converts observations into meters, and the registry exports the data to the backend.

The default meter is typically named:

```text
http.server.requests
```

Because this is a `Timer`, its baseline data includes:

- `count`: total number of completed requests recorded.
- `total time`: cumulative processing duration across requests.
- `max`: maximum duration observed within the registry's current statistical window; this value may expire or decay when no new samples arrive depending on registry configuration.
- Histogram buckets or percentiles if configured and supported by the registry.

Common tags include `method`, `uri`, `status`, `outcome`, and error/exception information. The exact tag set can differ across Spring Boot versions, Spring Framework versions, and web stacks. Inspect the actual meter in Actuator or the exposition endpoint rather than assuming every version emits the identical tag set.

Spring Boot may also export web server or container-specific meters, such as Tomcat thread and connection counts. Those meters complement server resource visibility; they do not replace `http.server.requests`, which measures request duration and volume.

## Request Dimensions

Tags partition aggregate metrics into operationally meaningful groups:

| Tag | Example Values | Questions Answered |
|---|---|---|
| `method` | `GET`, `POST`, `PUT` | Which HTTP method generates the most traffic or latency? |
| `uri` | `/orders/{orderId}` | Which route has high latency or error rate? |
| `status` | `200`, `404`, `500` | Which HTTP status codes occur most frequently? |
| `outcome` | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR` | What are the success and error rates by outcome group? |
| `exception` or equivalent error tag | Exception class name or fallback value | Which error categories correlate with requests? |

Tag names and exception representation depend on the version and conventions in use. `method`, `status`, and `outcome` typically have bounded value sets. `uri` is safe for cardinality only when it contains a route template or a bounded fallback value.

Do not put any of the following into HTTP tags:

- User IDs, order IDs, account IDs, or session IDs.
- Full URLs including query strings.
- User-uploaded filenames.
- Request IDs, trace IDs, or correlation IDs.
- Arbitrary exception messages or error strings containing user input.

Metrics are meant for group-level analysis. When you need to look up a single specific request, use logs or distributed traces with correlation IDs; never create a separate time series per request.

## Normalizing URIs with Route Templates

Suppose a controller declares an endpoint:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    @GetMapping("/{orderId}")
    public OrderResponse getOrder(@PathVariable String orderId) {
        return orderService.find(orderId);
    }
}
```

These two requests match the same route:

```text
GET /orders/10001
GET /orders/10002
```

The `uri` tag value is normalized to the route template:

```text
/orders/{orderId}
```

As a result, both requests are recorded under the same meter ID for that tag combination. Data can still be analyzed by method, status, and outcome without spawning a new series for every order.

Paths with query strings must also be normalized. Requests such as:

```text
GET /orders?page=1
GET /orders?page=2
GET /orders?page=3
```

should map to the `/orders` route; the `page` value is an input parameter, not a default metric dimension. If you need to analyze query parameter values, consider logs or traces, or map them to a finite, well-justified bucket set.

### Unmatched routes

Requests that do not match any handler—such as an arbitrary 404 URL—have no valid route template. Default conventions typically assign a bounded fallback value such as `UNKNOWN` rather than storing the full path. Exact behavior depends on the web stack and Spring Boot version.

This is crucial when an application receives high volumes of invalid requests or scanners. If metrics recorded raw paths for 404 requests, paths like `/random-a`, `/random-b`, and `/random-c` would each create distinct series even though no corresponding endpoint exists. Keep a bounded fallback for unmatched routes.

## Inspecting Meters via Actuator

Add Actuator to the application:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

Expose the `metrics` endpoint in development:

```properties
management.endpoints.web.exposure.include=health,metrics
```

Once the application is running, call:

```text
GET /actuator/metrics/http.server.requests
```

The endpoint returns measurements and available tags for the meter. You can filter by tags, for example:

```text
GET /actuator/metrics/http.server.requests?tag=method:GET&tag=uri:/orders/{orderId}
```

When passing URLs containing braces or special characters, HTTP clients may need to URL-encode the tag values. Tag keys and values must match the meter's actual data exactly. The Actuator endpoint verifies data in the application's registry; it does not prove that Prometheus or another backend has successfully scraped or ingested it.

In production, expose only necessary endpoints and protect them via internal networking, authentication, or appropriate access policies.

## Inspecting Prometheus Exposition

If the application uses the Prometheus registry, add the dependency:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Expose the Prometheus endpoint:

```properties
management.endpoints.web.exposure.include=health,prometheus
```

Inspect:

```text
GET /actuator/prometheus
```

The Micrometer meter `http.server.requests` is typically exported as metrics like:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_max
```

Micrometer tags become Prometheus labels. Illustrative sample:

```text
http_server_requests_seconds_count{
  method="GET",
  uri="/orders/{orderId}",
  status="200",
  outcome="SUCCESS"
} 42
```

Metric names, label sets, and suffixes depend on the registry and version. Always treat the exposition endpoint as the source of truth when writing PromQL.

## Querying Traffic and Errors with PromQL

Once actual names and labels are confirmed, you can calculate request rate by route:

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count[5m])
)
```

Calculate the 5xx request ratio:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
```

The result is a ratio from 0 to 1 for each route with traffic. Multiply by 100 to display as a percentage. Handle zero-traffic intervals properly so a zero denominator is not misinterpreted as a 0% error rate.

Calculate average processing duration by route:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_sum[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
```

The result is in seconds per request. Do not average per-instance means; sum the rates of total time and request count first, then divide to obtain the group-wide average.

## Enabling Histograms for Latency Percentiles

A basic `Timer` provides count, sum, and max. When you need aggregatable p95 or p99 estimates across multiple instances, enable histograms on `http.server.requests`:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms, 250ms, 500ms, 1s
```

`percentiles-histogram` enables publishing histogram buckets. `slo` adds explicit boundaries aligned with operational targets. Exact property names and binding rules depend on the Spring Boot version; check your version's configuration metadata if settings do not take effect.

When histograms are exported in Prometheus classic format, you can query p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Histogram buckets can be summed across instances provided they share identical boundaries. Client-side percentiles computed per JVM cannot be averaged to produce a service-wide percentile. Histograms also multiply series counts—buckets times tag combinations times instances—so enable them only where dashboards or alerts actually require them.

## Bounding URI Cardinality

Cardinality of `http.server.requests` depends on the combinations of method, uri, status, outcome, and any other tags. When `uri` uses route templates, distinct values track declared endpoints. When `uri` contains raw paths, distinct values can grow with resource IDs or invalid requests.

Unsafe example:

```text
/orders/10001
/orders/10002
/orders/10003
```

Normalized example:

```text
/orders/{orderId}
```

With 3 methods, 5 status groups, 4 outcomes, and 30 URI templates, maximum combinations before multiplying by instances are:

\[
3 \times 5 \times 4 \times 30 = 1.800
\]

Across 10 instances, those same combinations can yield 18,000 base series. Enabling histograms further multiplies by the bucket count and related measurements.

You can add a defensive cap using `MeterFilter`:

```java
@Bean
MeterFilter limitHttpUriValues() {
    return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny());
}
```

This cap rejects new meters once distinct `uri` tag values cross the threshold. It does not normalize raw paths into route templates, nor does it alter already-registered meters. The primary defense remains route templates and bounded fallbacks right inside the tag-producing convention.

## When Do You Need a Custom Observation Convention?

Spring Boot's default convention already uses route mappings to emit low-cardinality URI values. Customize it only when your framework or router fails to supply a proper route template, or when you need intentional endpoint grouping.

For Spring MVC/WebFlux built on the Observation API, you can provide a `ServerRequestObservationConvention` bean to customize low-cardinality key values. When doing so:

1. Use the router-resolved route pattern, such as `/customers/{customerId}`.
2. Map unmatched endpoints to a bounded fallback set such as `UNKNOWN` or `NOT_FOUND`.
3. Never use the raw request URI, query string, user ID, or request ID as a low-cardinality value.
4. Preserve useful default dimensions like method, status, and outcome unless there is a clear operational reason to alter them.
5. Test routes with path variables, query strings, 404s, and nested routes to catch unexpected cardinality.

Observation convention customization APIs may differ across Spring Framework versions. Extend the default convention for your version where possible, change only what is required, and verify the web stack actually picks up your bean. Do not use `MeterFilter` to guess routes by stripping numeric substrings from raw paths; that easily corrupts valid routes and misses non-numeric IDs.

## Avoiding Duplicate Request Recording

Since Actuator already creates `http.server.requests`, do not create an additional `Timer` with the same name inside controllers for each request. Doing so can cause meter conflicts or double-count durations.

If you need to time a business segment inside a request, use a distinct metric name such as `checkout.payment.duration` to separate payment processing from overall HTTP handling. The two meters answer different questions:

- `http.server.requests`: how long the request took from the server observation perspective.
- `checkout.payment.duration`: how long the payment step took inside the business flow.

Never reuse the same meter name and tags for two measurements with different timing boundaries.

## Testing Route Normalization

An integration test against a real Spring Boot server verifies that the `uri` tag uses the route template. The example below assumes an endpoint `GET /orders/{orderId}` and `@SpringBootTest(webEnvironment = RANDOM_PORT)`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpServerMetricsTest {
    @Autowired
    TestRestTemplate http;

    @Autowired
    MeterRegistry registry;

    @Test
    void groupsDifferentOrderIdsUnderOneRouteTemplate() {
        Timer before = registry.find("http.server.requests")
                .tag("method", "GET")
                .tag("uri", "/orders/{orderId}")
                .timer();
        long initialCount = before == null ? 0 : before.count();

        ResponseEntity<String> first = http.getForEntity("/orders/10001", String.class);
        ResponseEntity<String> second = http.getForEntity("/orders/10002", String.class);

        assertThat(first.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(second.getStatusCode().is2xxSuccessful()).isTrue();

        Timer after = registry.find("http.server.requests")
                .tag("method", "GET")
                .tag("uri", "/orders/{orderId}")
                .timer();

        assertThat(after).isNotNull();
        assertThat(after.count()).isGreaterThanOrEqualTo(initialCount + 2);
    }
}
```

The test hits two different IDs and verifies that the count for the same route template increases by at least two. In real projects, you may also need `status` or `outcome` tags when looking up the meter if your version's convention requires them. Avoid asserting absolute total counts, because other tests or background calls may share the same registry.

Add a 404 test case hitting multiple arbitrary paths and confirm they collapse into a bounded fallback value. This is a critical check for catching raw paths leaking into the `uri` tag.

## Investigating Unexpected HTTP Cardinality Growth

When `http.server.requests` series counts climb rapidly:

1. Check the count of distinct `uri` label values in the backend.
2. List sample long `uri` values or those containing IDs to spot raw paths.
3. Compare route templates against the application's request mappings.
4. Check unmatched requests and how the convention assigns fallbacks.
5. Inspect custom observation conventions, rename filters, and common tags.
6. Account for method, status, outcome, instance counts, and histogram buckets.
7. Fix the root source of the `uri` tag, then re-verify the exposition endpoint and backend cardinality.

Do not simply lower the `maximumAllowableTags` cap to hide the problem. The filter can drop metrics for legitimate routes once the threshold is reached. Fix URI normalization first, then keep the cap as a guardrail.

## Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| `http.server.requests` missing | Actuator missing, web stack uninstrumented, or registry unconfigured | Check dependencies, web stack, and registry bean |
| `uri` tag contains per-request IDs | Raw path used instead of route template, or faulty custom convention | Use route patterns and bounded fallbacks |
| 404 requests spawn many series | Unmatched paths recorded verbatim | Map unmatched requests to a fixed fallback |
| PromQL finds no meter | Using dotted Micrometer name instead of normalized Prometheus name | Check `/actuator/prometheus` for actual metric names |
| p95 returns no data | Histograms disabled or registry not exporting buckets | Check distribution config and exposition |
| Timer count exceeds expected requests | Requests manually timed twice or overlapping instrumentation layers | Rely on built-in observation and separate names for business steps |
| Limiting filter drops valid routes | URI count exceeded cap or filter applied after meters registered | Normalize routes first and configure filters early |
| HTTP metrics differ across versions | Tags/conventions change by Spring Boot and web stack | Inspect runtime tags and version-specific docs |

## Deployment Checklist

- [ ] `http.server.requests` is generated by Spring Boot instrumentation.
- [ ] Actual tag set for your Spring Boot version and web stack has been verified.
- [ ] `uri` tag uses route templates instead of raw paths.
- [ ] 404 or unmatched requests collapse into a bounded fallback.
- [ ] Query strings, resource IDs, request IDs, and sensitive data never become tags.
- [ ] `method`, `status`, and `outcome` tags suffice for analysis while keeping bounded cardinality.
- [ ] Meters verified via `/actuator/metrics` and backend exposition.
- [ ] Histograms enabled only where p95/p99 or SLO buckets are required.
- [ ] Cardinality calculated across URI, method, status, instances, and buckets.
- [ ] No manual `Timer` duplicates the built-in HTTP request timer.
- [ ] Integration tests verify multiple IDs under one route template share a single metric group.

HTTP server metrics show which requests drive server-side traffic, latency, and errors. The `uri` tag must reflect route templates so all resource IDs for the same endpoint aggregate together. By keeping tags bounded, verifying runtime conventions, and inspecting exposition output, `http.server.requests` supports dashboards, latency alerting, and cardinality control without exploding series per URL.
