# Actuator metrics JSON vs. Prometheus text exposition format

Spring Boot Actuator can serve both `/actuator/metrics` and `/actuator/prometheus`. Both endpoints reflect measurements managed by Micrometer, yet they serve two different purposes: looking up meters inside the application and periodically collecting data into Prometheus.

Seeing the right numbers in a JSON response is not enough to conclude Prometheus can scrape that URL. For a proper integration, distinguish paths, response structures, metric names, tags, and the meaning of returned values.

## 1. Two endpoints, two purposes

| Characteristic | `/actuator/metrics` | `/actuator/prometheus` |
|---|---|---|
| Primary purpose | Exploring and diagnosing meters inside the application | Exposing data for Prometheus to scrape |
| Typical response format | Actuator JSON | Supported Prometheus or OpenMetrics exposition format |
| How to view one meter | Request `/actuator/metrics/{meterName}` | Locate the metric family and series in the export response |
| Naming used | Micrometer names, typically dot-separated | Names normalized by the registry for Prometheus |
| Tags | Lists available tags, filterable via query parameters | Labels on each exported sample |
| Historical data | Does not provide Prometheus time-series storage | Snapshot at scrape time; history lives in Prometheus |
| Usable as `metrics_path` for regular scraping? | Do not use this JSON as exposition | Yes, with appropriate access path and security |

The metrics endpoint is a handy diagnostic interface, not a direct JSON drop-in for exposition. Conversely, the Prometheus endpoint is designed for a collector to read many series in a single scrape, not for applications to look up individual meters over a JSON API.

## 2. Preparing a comparable example

Suppose an application tracks orders created across `web` and `mobile` channels.

The project needs Actuator and the Prometheus registry, for example with Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Let Spring Boot's dependency management align compatible versions in the project.

Expose the needed endpoints in a test environment:

```yaml
spring:
  application:
    name: order-service

management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Exposure only makes endpoints publishable over web. If the application uses Spring Security, a separate management port, a context path, or network restrictions, actual URLs and access rights must satisfy those settings.

Example instrumentation:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter webOrders;
    private final Counter mobileOrders;

    public OrderMetrics(MeterRegistry registry) {
        this.webOrders = Counter.builder("orders.created")
                .description("Number of created orders")
                .tag("channel", "web")
                .register(registry);

        this.mobileOrders = Counter.builder("orders.created")
                .description("Number of created orders")
                .tag("channel", "mobile")
                .register(registry);
    }

    public void recordWebOrder() {
        webOrders.increment();
    }

    public void recordMobileOrder() {
        mobileOrders.increment();
    }
}
```

These methods must be called at the business point where order creation is actually confirmed. Merely declaring the bean does not mean orders have occurred.

In the examples below, assume that after startup the app recorded `3` orders from web and `2` orders from mobile. Numbers, field ordering, and formatting are simplified to focus on differences between the two endpoints.

## 3. Reading JSON from the metrics endpoint

### 3.1. Root endpoint lists meter names

Request:

```text
GET /actuator/metrics
```

Response might contain:

```json
{
  "names": [
    "http.server.requests",
    "jvm.memory.used",
    "orders.created"
  ]
}
```

This is a list of meter names, not the full list of Prometheus samples. Calling this URL and seeing `orders.created` does not yet tell you order counts, tags, or Prometheus scrape status.

### 3.2. Named endpoint returns measurements

Request:

```text
GET /actuator/metrics/orders.created
```

Illustrative response:

```json
{
  "name": "orders.created",
  "description": "Number of created orders",
  "baseUnit": null,
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 5.0
    }
  ],
  "availableTags": [
    {
      "tag": "channel",
      "values": ["mobile", "web"]
    }
  ]
}
```

The value `5.0` here is the aggregated count across meters with the same name matching the filter. It is not a separate series carrying `channel="all"` registered inside the application.

`availableTags` shows options for narrowing the query. It does not list every tag combination directly and does not guarantee every Cartesian combination across lists exists.

### 3.3. Filtering by tag to inspect a slice of data

Request:

```text
GET /actuator/metrics/orders.created?tag=channel:web
```

Response contains the measurement for the web channel:

```json
{
  "name": "orders.created",
  "description": "Number of created orders",
  "baseUnit": null,
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 3.0
    }
  ],
  "availableTags": []
}
```

Remaining available tags depend on other tags present on the actual meter. If the application has common tags like `application` or `region`, the response may still list them.

Multiple filters can be passed by repeating the `tag` parameter, for example:

```text
GET /actuator/metrics/orders.created?tag=channel:web&tag=region:ap-southeast-1
```

That is Actuator endpoint query syntax. It differs from PromQL selector syntax `{channel="web"}`.

## 4. Reading Prometheus exposition format

With the appropriate registry and exposure, request:

```text
GET /actuator/prometheus
```

Part of the Prometheus text format response may look like:

```text
# HELP orders_created_total Number of created orders
# TYPE orders_created_total counter
orders_created_total{channel="mobile"} 2.0
orders_created_total{channel="web"} 3.0
```

Each sample line holds the metric name, labels if any, and value. Lines starting with `#` can describe metadata of the metric family.

| Element | Meaning in example |
|---|---|
| `orders_created_total` | Metric name normalized for Prometheus |
| `channel="web"` | A label identifying the series |
| `3.0` | Counter value at read time |
| `# HELP` | Metric description |
| `# TYPE ... counter` | Metadata indicating metric type |

Prometheus stores two series for the two `channel` values. It does not need to call `/actuator/metrics/orders.created` and then call separate URLs filtering each tag.

If common tags exist, they may also appear on samples:

```text
orders_created_total{application="order-service",channel="web",environment="production"} 3.0
```

`job` and `instance` labels are typically added by Prometheus from target configuration during scraping. Thus, a query in Prometheus may show more labels than lines read directly from the application endpoint.

Do not judge validity by label ordering or `3` versus `3.0` formatting. Inspect names, labels, and values according to format semantics.

## 5. Why can't metrics JSON be used for standard scraping?

Suppose a misconfiguration looks like:

```yaml
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/metrics
    static_configs:
      - targets: ['localhost:8080']
```

Prometheus sends a request to the root endpoint and receives JSON containing a list of names. The exposition parser receives no metric samples in a supported protocol, so it cannot treat that list as valid scrape data.

Changing it to `/actuator/metrics/orders.created` does not fix the issue either. Measurement JSON is still not an exported metric family carrying every label combination, metadata, and required components.

Do not try to fix it by changing the JSON response's `Content-Type` to `text/plain`. Both header and body must describe a supported format; relabeling a response does not convert its data structure.

In principle you could write an exporter translating other data into exposition, but with Spring Boot already shipping a Prometheus registry you should use the provided export path. Manually converting aggregated JSON can lose tags, misinterpret units, or fail to reconstruct histogram buckets.

Do not conclude "Prometheus never uses JSON" either. The Prometheus server's own query API, such as `/api/v1/query`, commonly returns JSON. That API queries already-collected data, which is a separate flow from the application scrape protocol.

```mermaid
flowchart LR
    A[Spring Boot: /actuator/metrics] -->|Diagnostic JSON| B[Operator or lookup tool]
    C[Spring Boot: /actuator/prometheus] -->|Exposition on scrape| D[Prometheus]
    D -->|JSON from query API| E[Dashboard or API client]
```

## 6. Metric names and units can change upon export

Micrometer uses a shared naming model and lets each registry convert to the backend's convention. Thus, the same measurement can have two written names.

| Micrometer name for lookup/config | Common Prometheus name |
|---|---|
| `orders.created` as a counter | `orders_created_total` |
| `jvm.memory.used` in bytes | `jvm_memory_used_bytes` |
| `http.server.requests` as a timer | Components starting with `http_server_requests_seconds` |

Exact names depend on meter, unit, and active registry. Always rely on real output when writing PromQL.

A timer might export:

```text
http_server_requests_seconds_count{method="GET",status="200",uri="/orders"} 100.0
http_server_requests_seconds_sum{method="GET",status="200",uri="/orders"} 12.5
```

The sum `12.5` here is in seconds, not milliseconds. Across `100` requests, the average duration from these illustrative values is `0.125 s`, or `125 ms`.

In the JSON endpoint, timers typically show statistics such as `COUNT`, `TOTAL_TIME`, and `MAX`. Inspect `baseUnit` and registry details rather than assuming every timing value is milliseconds. The `MAX` statistic may be a time-windowed max of the meter; do not assume it is the slowest request since the application started.

The two URLs are not two independent measurement systems. Differences in naming or display units come from registry normalization rather than one endpoint being wrong.

## 7. Histograms are a major difference beyond JSON vs. text formatting

Suppose a histogram is enabled on a timer:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,1s
```

With classic histograms, the Prometheus response may include bucket series:

```text
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.1"} 65.0
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.3"} 92.0
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="1.0"} 99.0
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="+Inf"} 100.0
```

The snippet above only illustrates a few boundaries; an auto-generated histogram may contain many more buckets.

Cumulative buckets count observations less than or equal to the `le` boundary. The backend uses that data to compute pass ratios or estimate percentiles over a query window.

Metrics endpoint JSON is not a full dump of all exported buckets. Seeing `COUNT`, `TOTAL_TIME`, and `MAX` in JSON does not mean histograms are enabled; conversely, not seeing a JSON field named `_bucket` does not prove histograms are missing in Prometheus.

When troubleshooting histograms, check:

1. Whether configuration targets the exact Micrometer meter name.
2. Whether the meter and tag combination under inspection has been triggered.
3. Whether actual export output contains the expected buckets.
4. Whether Prometheus scrapes the right target and path.

Bucket illustrations in this lesson use classic histograms. If your system uses native histograms or another supported format, evaluate exported structure and cost based on actual configuration.

## 8. Content-Type, Accept, and OpenMetrics

A traditional Prometheus text response may carry the header:

```http
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

If client and registry support OpenMetrics, content negotiation via the `Accept` header may select OpenMetrics with its corresponding media type, for example:

```http
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8
```

OpenMetrics is still a strictly specified format; it is not Actuator JSON. With OpenMetrics text, you may see a trailing marker:

```text
# EOF
```

Actual headers, versions, and lines depend on formats supported by the client, registry, and application version. Do not require every `/actuator/prometheus` response to end with `# EOF`, because traditional Prometheus text does not use that same end marker.

When debugging, inspect status code, headers, and the start of the response body. Common confusing cases:

- A browser receives an HTML login page after a redirect.
- A reverse proxy returns an error JSON while the URL still contains `prometheus`.
- A proxy alters or strips the media type.
- The client requests a format unsupported by the exporter.

HTTP `200` is not enough to prove a scrape succeeded. An HTML page with status `200` is still invalid metrics data.

## 9. Configuring scraping correctly and verifying from Prometheus

Example where Prometheus and the application run directly on the same machine locally:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets: ['localhost:8080']
```

If Prometheus runs inside a container, `localhost` refers to that container itself. When the application lives in another container or host, replace the target with a DNS/IP and port actually reachable by the Prometheus process.

If the management server uses a different port or base path, `targets` and `metrics_path` must match. If the endpoint is protected, configure authentication and TLS accordingly; use the environment's secret management, never embed credentials in metric labels.

After applying configuration:

1. Check that the target appears on the Prometheus targets status page.
2. Inspect the last scrape error if the target is unhealthy.
3. Query scrape status:

```promql
up{job="order-service"}
```

`up = 1` indicates the corresponding scrape succeeded. It does not prove every business function is healthy; an application can still export metrics normally while a downstream fails.

4. Query the counter by its exact exported name:

```promql
orders_created_total{job="order-service",channel="web"}
```

5. Once enough samples exist in the window, view order creation rate:

```promql
sum by (channel) (
  rate(orders_created_total{job="order-service"}[5m])
)
```

Counters are cumulative and can reset on instance restart. Computing `rate` per series before summing lets Prometheus handle resets per instance. A single counter value from JSON or a one-off exposition read does not by itself show rate over time.

## 10. Why do numbers in JSON and Prometheus sometimes differ?

A discrepancy is not automatically an export bug. Compare over the same scope and timestamp.

| Cause | Example | How to check |
|---|---|---|
| Different read times | JSON read after new orders arrived; Prometheus holds earlier scrape | Check sample timestamp and action timing |
| Different aggregated tags | Unfiltered JSON sums web and mobile; PromQL selects only web | Compare tag/label filters |
| Different instances | Called one instance directly, but queried cluster-wide sum | Filter `instance` or matching target |
| Different units | Confusing seconds with milliseconds | Inspect exported name, `baseUnit`, and metadata |
| Different calculation | Comparing raw count with `rate` | Clarify whether viewing cumulative count or rate |
| Windowed meter stats | Max changed after time elapsed | Understand how timers track max and read timing |
| Restart occurred | Fresh endpoint has low count while old data remains in Prometheus | Check instance lifecycle and reset segments |
| No recent traffic | A meter or tag combination hasn't been triggered yet | Generate representative activity and re-check |

For example, JSON returning `COUNT = 5` across both channels while Prometheus returns `3` for the web series: both results can be completely accurate simultaneously.

Similarly, direct JSON reflects whichever application instance answered. Behind a load balancer, two calls can hit two different instances. Do not use that difference to conclude a counter decremented inside a single process.

## 11. Diagnosing by response type

| Observation | Investigation path |
|---|---|
| `/actuator/metrics` works, `/actuator/prometheus` returns `404` | Check Prometheus registry dependency, exposure, base path, and management port |
| Prometheus endpoint returns `401` or `403` | Check scrape account permissions and security config |
| Endpoint returns `302` to login page | Fix machine auth access; do not treat login page as metrics |
| Endpoint returns `200` with body starting with `{` | Check whether JSON endpoint was called by mistake or proxy returned error JSON |
| Endpoint shows numbers, yet Prometheus target fails | Check from Prometheus's network location: DNS, port, TLS, and auth |
| Target scrapes fine, yet business metric is absent | Check meter registration, tags, filters, exported name, and traffic creating the meter |
| Querying dotted name returns empty | Use actual exported name from the Prometheus endpoint |
| JSON looks right, yet no buckets exist | Check histogram config on export; JSON does not reflect all histogram components |

When an endpoint is missing, do not expose all of Actuator with a wildcard. Expose only needed endpoints and verify dependency, configuration, access, and format layers step by step.

## 12. Hands-on comparison exercise

Using the `orders.created` example:

1. Start a fresh instance and verify both endpoints are exposed under appropriate permissions.
2. Record three web orders and two mobile orders via business code or a controlled test trigger.
3. Read `/actuator/metrics` and locate `orders.created`.
4. Read the unfiltered meter, noting total count and available tags.
5. Read the meter with `tag=channel:web` and confirm the web count.
6. Read `/actuator/prometheus`, locating the exported name and the two channel series.
7. Configure Prometheus to scrape `/actuator/prometheus` and confirm `up = 1`.
8. Generate more orders, wait through scrape cycles, and compare cumulative counts against `rate` queries.
9. In a test environment, deliberately point `metrics_path` to `/actuator/metrics`, observe the error, and then restore the proper config.

Your lab notes should include URL, status code, media type, Micrometer meter name, Prometheus name, tags/labels, and units. Do not place full endpoint dumps containing internal info into public docs.

## 13. Completion criteria

After this lesson, you should be able to explain and perform:

- Using Actuator JSON to explore meters and narrow measurements by tags.
- Using the Prometheus endpoint to expose exposition data for scraping.
- Distinguishing Micrometer names from Prometheus-normalized metric names.
- Reading metric names, labels, values, metadata, and basic histogram components.
- Distinguishing application snapshots from history, rates, and aggregations in Prometheus.
- Verifying access paths, headers, bodies, and target status during integration.

The two endpoints complement each other: JSON helps inspect measurements inside the application, while exposition delivers series to the collection system. Picking the right endpoint and comparing identical data scopes is the foundation for accurate operational metrics diagnostics.
