# Using the /actuator/metrics Endpoint to Find and Read Measurements

Spring Boot Actuator provides the `/actuator/metrics` endpoint to discover the names of meters currently registered in the application and read measurements for a specific meter. This endpoint is useful when developing instrumentation, checking automatic metrics created by Spring Boot, and quickly inspecting a value managed by Micrometer.

The endpoint supports two main operations: calling `/actuator/metrics` to view the list of meter names; and calling `/actuator/metrics/{metricName}` to read the measurements of a meter, optionally filtered by tags. The result is JSON reflecting the data currently in `MeterRegistry` at query time.

This endpoint is for inspection and diagnostics. It is not a historical query API like PromQL, nor is it the exposition format that Prometheus scrapes. For Prometheus, the dedicated endpoint is typically `/actuator/prometheus` when the application includes the Prometheus registry.

## 1. Role of the /actuator/metrics Endpoint

In an application belonging to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, components can register `Counter`, `Gauge`, `Timer`, `DistributionSummary`, or function-tracking meters via `MeterRegistry`. Spring Boot can also automatically register meters from the JVM, HTTP server, datasource, cache, and supported components.

The `/actuator/metrics` endpoint lets you observe those meters without writing a custom controller. You can use it to:

- Discover the actual registered metric names.
- Check custom meters after invoking a business flow.
- View the measurement types provided by a meter, such as `COUNT`, `TOTAL_TIME`, `MAX`, or `VALUE`.
- Discover available tag keys and tag values.
- Filter a meter by tags to inspect each data group.
- Detect unregistered metrics, wrong tags, or unexpected metric names.

The endpoint returns a current snapshot from the registry. It does not store history over time and does not replace a monitoring backend.

## 2. Adding Actuator and Exposing the Metrics Endpoint

With Maven, add Spring Boot Actuator to the application:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Micrometer is typically already brought in via Spring Boot's metrics dependency management. If the application uses a specific registry such as Prometheus or OTLP, add the corresponding registry dependency according to the export architecture.

Web endpoints are not automatically exposed simply because Actuator is on the classpath. Configure `application.yml` to expose `metrics`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - info
          - metrics
```

If the metrics endpoint is only needed in development environments, expose that specific endpoint according to your project's policy. Do not expose all actuator endpoints indiscriminately.

With the default configuration, the URL is typically:

```text
http://localhost:8080/actuator/metrics
```

The actual URL also depends on `management.server.port`, `management.endpoints.web.base-path`, context path, and reverse proxy configuration. If the management server runs on a separate port, use that port instead of the application port.

## 3. Listing Meter Names

Send a GET request to `/actuator/metrics` to receive the list of meter names currently provided by the registry:

```bash
curl.exe -i http://localhost:8080/actuator/metrics
```

The response typically has a structure similar to:

```json
{
  "names": [
    "application.ready.time",
    "http.server.requests",
    "jvm.memory.used",
    "process.cpu.usage",
    "shop.orders.created",
    "shop.checkout.duration"
  ]
}
```

The list above is illustrative only. Actual names and counts depend on dependencies, binders, configuration, and the meters registered in the application.

### 3.1. Names in the Endpoint Are Micrometer Names

The metrics endpoint operates on meter names inside `MeterRegistry`. For example, if code registers:

```java
Counter.builder("shop.orders.created")
        .description("Number of successfully created orders")
        .register(registry);
```

then the name to look up in the endpoint is typically `shop.orders.created`.

Do not change the name to `shop_orders_created_total` when calling `/actuator/metrics` merely because Prometheus exports counters with normalized names. The Actuator endpoint and the Prometheus endpoint serve different purposes and use different representations.

### 3.2. Metrics Appear Only When Registered

The list of names reflects meters known to the registry at query time. A custom metric might not appear yet if:

- The bean containing the instrumentation has not been created due to configuration conditions.
- The business path has not initialized the meter in the way the application uses it.
- A `MeterFilter` denied the meter.
- The metric name was typed incorrectly during lookup.
- The meter was registered in a different registry from the one the Actuator endpoint uses.

For meters registered statically in a singleton bean's constructor, they are typically present after the application context starts successfully. For meters created only when a code branch executes, trigger that branch before concluding the metric does not exist.

## 4. Reading a Specific Meter

Once you find the name, call the endpoint with the meter name in the path:

```bash
curl.exe -i http://localhost:8080/actuator/metrics/shop.orders.created
```

Example response for a counter:

```json
{
  "name": "shop.orders.created",
  "description": "Number of successfully created orders",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 42.0
    }
  ],
  "availableTags": [
    {
      "tag": "channel",
      "values": ["web", "mobile"]
    }
  ]
}
```

Common fields:

| Field | Meaning |
| --- | --- |
| `name` | Meter name according to the registry read by the endpoint. |
| `description` | Meter description if declared. |
| `baseUnit` | Base unit if provided by the meter. |
| `measurements` | List of statistics and current values. |
| `availableTags` | Tag keys and values available for filtering the meter. |

A meter can return multiple measurements. Exact meanings depend on the meter type and registry. Do not assume every meter has the same set of statistics.

## 5. Understanding Measurements by Meter Type

The endpoint does not return a single generic `value` field for all meter types. Instead, `measurements` contains `statistic` and `value` pairs.

### 5.1. Counter

A Counter typically provides the `COUNT` statistic, representing the cumulative total increments:

```json
{
  "name": "shop.orders.created",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 42.0
    }
  ],
  "availableTags": []
}
```

If `increment()` is called once more, the next query will show count increased to 43. The endpoint only reports the value at read time; computing a rate of increase over time requires a system that stores samples and functions like `rate()` or `increase()`.

### 5.2. Gauge

A Gauge typically provides the `VALUE` statistic, representing the state at the moment the callback is read:

```json
{
  "name": "app.queue.depth",
  "measurements": [
    {
      "statistic": "VALUE",
      "value": 7.0
    }
  ],
  "availableTags": []
}
```

The value can increase or decrease between endpoint calls. If the queue changes after querying, the previous JSON result does not update on its own; call the endpoint again to get a new snapshot.

### 5.3. Timer

A Timer typically provides statistics such as `COUNT`, `TOTAL_TIME`, and `MAX`:

```json
{
  "name": "shop.checkout.duration",
  "description": "Time spent completing checkout",
  "baseUnit": "seconds",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 3.0
    },
    {
      "statistic": "TOTAL_TIME",
      "value": 0.84
    },
    {
      "statistic": "MAX",
      "value": 0.42
    }
  ],
  "availableTags": []
}
```

In this example, three operations have a total duration of 0.84 seconds and a current max of 0.42 seconds. Micrometer's `MAX` value may be a time-window maximum; it can decrease or return to 0 when older samples expire and no new samples arrive. Do not interpret it as an all-time lifetime max.

### 5.4. DistributionSummary

A DistributionSummary typically provides `COUNT`, `TOTAL`, and `MAX` for recorded values:

```json
{
  "name": "app.payload.size",
  "baseUnit": "bytes",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 4.0
    },
    {
      "statistic": "TOTAL",
      "value": 16384.0
    },
    {
      "statistic": "MAX",
      "value": 8192.0
    }
  ],
  "availableTags": []
}
```

These are example measurements. The actual set of statistics depends on configuration and implementation. If distribution or percentile analysis is needed, configure appropriate histograms and use a metrics storage backend; the Actuator endpoint does not replace historical queries.

## 6. Discovering Tags via availableTags

The `availableTags` field shows the tag keys and values currently available for the queried meter name. Example:

```json
{
  "name": "http.server.requests",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 128.0
    }
  ],
  "availableTags": [
    {
      "tag": "method",
      "values": ["GET", "POST"]
    },
    {
      "tag": "status",
      "values": ["200", "400", "500"]
    },
    {
      "tag": "uri",
      "values": ["/orders", "/orders/{id}"]
    }
  ]
}
```

This list helps discover how a meter is categorized. For example, `http.server.requests` can have `method`, `status`, and `uri` dimensions. You can choose one or more tags to drill down.

`availableTags` is not a permanently declared schema list for all environments. It reflects the tag values currently present in the registry for that meter. If a route or status has never occurred, that value may not be listed yet.

If you see dynamic tag values such as URLs containing order IDs, user IDs, or request IDs, that is a sign to review instrumentation because cardinality could grow rapidly.

## 7. Filtering Meters by Tag

Add the `tag` query parameter in `KEY:VALUE` format to read only meters matching that tag:

```bash
curl.exe "http://localhost:8080/actuator/metrics/http.server.requests?tag=method:GET"
```

Multiple tags can be passed to filter a combination:

```bash
curl.exe "http://localhost:8080/actuator/metrics/http.server.requests?tag=method:GET&tag=status:200"
```

Example reading the checkout timer for the web channel:

```bash
curl.exe "http://localhost:8080/actuator/metrics/shop.checkout.duration?tag=channel:web"
```

If the meter has both `channel` and `result` tags, both can be filtered:

```bash
curl.exe "http://localhost:8080/actuator/metrics/shop.checkout.duration?tag=channel:web&tag=result:success"
```

When values contain spaces, special characters, or delimiters, URL-encode query parameters according to HTTP rules. Use the exact registered tag key/value; the endpoint does not automatically normalize input values according to application business logic.

### 7.1. Filtering Tags to Investigate a Data Group

Suppose the `http.server.requests` metric has `method`, `status`, and `uri` tags. You can proceed as follows:

1. Call the endpoint without tags to inspect available tag values.
2. Pick a method such as `POST`.
3. Add a status such as `500` to focus on failed requests.
4. Add a URI template to locate the problematic route.
5. Compare the filtered group's measurements with the unfiltered result.

Example:

```bash
curl.exe "http://localhost:8080/actuator/metrics/http.server.requests?tag=method:POST&tag=status:500&tag=uri:/orders"
```

If tag values contain `/`, spaces, or `&`, properly URL-encode them using an appropriate HTTP client so parsers do not misinterpret the query string.

## 8. Registering Custom Metrics to Inspect via the Endpoint

Example component registering a counter and timer via constructor injection:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Counter checkoutsCompleted;
    private final Timer checkoutDuration;

    public CheckoutMetrics(MeterRegistry registry) {
        this.checkoutsCompleted = Counter.builder("shop.checkout.completed")
                .description("Number of completed checkouts")
                .tag("channel", "web")
                .register(registry);

        this.checkoutDuration = Timer.builder("shop.checkout.duration")
                .description("Time spent completing checkout")
                .tag("channel", "web")
                .register(registry);
    }

    public void recordCompleted(long durationMillis) {
        checkoutsCompleted.increment();
        checkoutDuration.record(durationMillis, TimeUnit.MILLISECONDS);
    }
}
```

After calling `recordCompleted(280)` three times, both metrics can be read:

```bash
curl.exe "http://localhost:8080/actuator/metrics/shop.checkout.completed?tag=channel:web"
curl.exe "http://localhost:8080/actuator/metrics/shop.checkout.duration?tag=channel:web"
```

The Counter provides the completion count; the Timer provides count, total duration, and max per configuration. Both meters share the `channel=web` tag, allowing results to be correlated within the same business group.

In this example, the tag value is fixed. If `channel` comes from a request, normalize it to a finite set of values before registering the meter to avoid uncontrolled cardinality.

## 9. Distinguishing /actuator/metrics from /actuator/prometheus

The two endpoints are often confused because both read Micrometer data, yet they serve different purposes:

| Criterion | `/actuator/metrics` | `/actuator/prometheus` |
| --- | --- | --- |
| Purpose | Discover and read a single meter for diagnostics | Provide full exposition for Prometheus scraping |
| How it is called | Meter name in path, filtered by tag query params | Prometheus scrapes the endpoint periodically |
| Format | JSON | Prometheus exposition text |
| Scope | One meter per drill-down | Metrics exported by the Prometheus registry |
| History | Does not provide history | Endpoint also only provides a snapshot; Prometheus stores history after scraping |
| Querying | Filter by specific tags | PromQL queries data stored in Prometheus |

For example, a Micrometer meter is named `shop.orders.created`. The Actuator metrics endpoint typically uses that exact name. The Prometheus endpoint may export a normalized name such as `shop_orders_created_total`.

Do not configure Prometheus to scrape `/actuator/metrics` to collect exposition. Use `/actuator/prometheus` when the application has the Prometheus registry and the corresponding endpoint is exposed.

## 10. Reading the Endpoint Properly and Avoiding Misinterpretation

The endpoint returns the current value of a meter, but each statistic has its own semantics:

- `COUNT` on a Counter is a cumulative total, not a requests-per-second rate.
- `VALUE` on a Gauge is the current state, which can change immediately after the response is built.
- `TOTAL_TIME` on a Timer is the cumulative recorded duration, not the duration of the most recent request.
- `MAX` may be the max within a statistics window, not a lifetime maximum.
- `availableTags` shows currently available values for filtering, and does not guarantee all values that may appear in the future.

If you need growth rates, hourly trends, or 5-minute p95, send metrics to a time-series backend and use its query language. The Actuator endpoint does not accept time range parameters to reconstruct history.

## 11. Securing the Metrics Endpoint

The metrics endpoint can reveal route names, request types, dependency states, memory sizes, connection counts, and other operational information. Exposing an endpoint over HTTP does not mean every user should be able to access it.

In production:

- Expose only necessary endpoints.
- Restrict network access to the management port or actuator routes.
- Configure Spring Security to require authentication/authorization if the endpoint is not restricted exclusively to a trusted internal network.
- Do not put tokens, emails, user IDs, or sensitive data into tags.
- Consider separating the management port from the business HTTP port.
- Monitor access logs and unusual requests to actuator endpoints.

Example exposure configuration limiting to only needed endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - metrics
```

Exposure configuration determines which endpoints can be served over the web. Security policies still must be configured separately according to deployment requirements.

## 12. Common Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `/actuator/metrics` returns 404 | Actuator missing or endpoint not exposed | Check dependencies and `management.endpoints.web.exposure.include`. |
| `/actuator/metrics` returns 401/403 | Security policy blocks access | Check SecurityFilterChain, roles, and credentials. |
| `names` list lacks custom metric | Bean not created, meter not registered, or denied by filter | Check bean lifecycle, injected registry, and meter filters. |
| Querying metric name returns 404 | Wrong name or meter does not exist yet | Copy the exact name from the `names` list. |
| Measurement equals 0 | No events yet or gauge currently has state 0 | Trigger the business flow and query again. |
| Expected tag missing | Meter does not register that tag or value has not occurred | Check `availableTags` and how the meter is built. |
| Tag filter returns no results | Wrong key/value or tag combination has not appeared | Remove filters one by one to find which tag filters out all results. |
| Metric missing in Prometheus | Wrong endpoint or Prometheus registry not configured | Check `/actuator/prometheus` and scrape target. |

When investigating, start with the list of meter names, then read the meter without tag filters, and only then add tag filters one by one. This makes clear whether the issue is the meter name, a tag, or unrecorded data.

## 13. Testing the Endpoint with a Spring Boot Integration Test

You can use `MockMvc` to verify that the endpoint is exposed and returns the meter after the component is injected:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
        "management.endpoints.web.exposure.include=metrics"
})
@AutoConfigureMockMvc
class MetricsEndpointTest {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    MeterRegistry registry;

    @Test
    void listsAndReadsRegisteredMetric() throws Exception {
        registry.counter("test.orders.created", "channel", "web")
                .increment(2.0);

        mockMvc.perform(get("/actuator/metrics"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.names").isArray());

        mockMvc.perform(get("/actuator/metrics/test.orders.created")
                        .param("tag", "channel:web"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value("test.orders.created"))
                .andExpect(jsonPath("$.measurements[0].value").value(2.0));
    }
}
```

This is a structural example for a Spring Boot test with an Actuator MVC endpoint. Depending on version and security configuration, you may need to configure test security or import appropriate application components. If using WebFlux, use `WebTestClient` instead of `MockMvc`.

This test verifies the web endpoint and the meter in the integrated registry. It does not check whether a backend stored history or whether Prometheus scraped successfully; those require separate integration tests for the export path.

## 14. Checklist for Using /actuator/metrics

- [ ] Add `spring-boot-starter-actuator`.
- [ ] Expose the `metrics` endpoint via management web exposure configuration.
- [ ] Identify the exact port, base path, and context path of the management server.
- [ ] Call `/actuator/metrics` to discover meter names.
- [ ] Use the exact Micrometer name in `/actuator/metrics/{metricName}`.
- [ ] Read `measurements` according to statistic and meter type.
- [ ] Use `availableTags` to discover tag keys/values.
- [ ] Filter with one or more `tag=KEY:VALUE` query parameters.
- [ ] Do not confuse this JSON endpoint with `/actuator/prometheus`.
- [ ] Do not treat the endpoint as a historical data store or a rate/percentile calculator.
- [ ] Protect management endpoints with appropriate network policies and security.
- [ ] Have an integration test verifying the endpoint returns custom metrics.

`/actuator/metrics` is a quick diagnostic tool to find meters and read their snapshots. Start from the name list, open a specific meter, read the statistics, and use `availableTags` to drill down. When history, rates, histograms, or percentiles over time are needed, rely on a dedicated metrics backend; when Prometheus scraping is needed, use the dedicated exposition endpoint.
