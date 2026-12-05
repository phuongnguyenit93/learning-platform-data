# Reading `module.events.published` via the Metrics Endpoint

## 1. Objectives and Practice Context

In a Spring Boot application split into multiple application modules, developers often want to answer concrete questions: *Which module is publishing events? How many times has each event type been published? After a business operation, did the counter increment as expected?* Spring Modulith provides the `module.events.published` metric to observe **domain events published**, and Spring Boot Actuator provides the `/actuator/metrics` HTTP endpoint to inspect registered meters in the application.

The lesson **Reading `module.events.published` via the Metrics Endpoint** belongs to the **Hands-on Project** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module uses Spring Modulith to document application module boundaries and observe interactions via the module graph, Actuator, event metrics, tracing, and context propagation.

This lesson walks from a two-module sample application to reading metrics over HTTP. You do not need to set up Prometheus or a tracing backend to achieve the primary objective; you only need a Spring Boot application, Spring Modulith observability, and Actuator with the metrics endpoint opened in your practice environment.

**After completing this lesson, you should be able to:**

1. Trigger an event originating from the `orders` module and distinguish **publish** count from **listener processing** count.
2. Enable Spring Modulith metrics support and expose the `/actuator/metrics` endpoint.
3. Use `GET /actuator/metrics` to discover meter names, inspect `GET /actuator/metrics/module.events.published`, and explain `measurements`, `COUNT`, and `availableTags`.
4. Filter metrics by `module.identifier` and `module.event.type` to inspect a specific event group.
5. Read values **before and after** a controlled action, compute the delta, and explain why a counter may be higher than expected.
6. Distinguish Micrometer names from names exported to Prometheus; know how to check the module graph when a module identifier looks unexpected.

> Scope: focuses on metrics for **published** domain events. Tracking the event publication registry (`FAILED`, `COMPLETED`, retries), listener failures, latency, spans, or context propagation requires other signals and additional setup; `module.events.published` does not replace them.

## 2. Understanding the Exact Metric to Read

According to the Spring Modulith Production-ready Features documentation, observability supports two groups of counters:

| Micrometer meter name | What does it measure? | Purpose |
|---|---|---|
| `module.events.published` | Total published domain events, grouped by tags | View counts by module/event type |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Publications for one specific event type of a specific module | Observe a specific event and optionally add custom tags |

The `$moduleIdentifier` and `$simpleEventTypeName` tokens in the second row are **placeholders**; for example, the name might be `module.events.published.orders.OrderCompleted`. Do not send literal `$` placeholders to Actuator.

The aggregate counter `module.events.published` has low-cardinality tag keys defined by Spring Modulith:

| Tag key | Meaning | Illustrative value |
|---|---|---|
| `module.identifier` | Identifier of the publishing application module | `orders` |
| `module.name` | Display name of the module | `Orders` |
| `module.event.type` | Event type published | `OrderCompleted` or another representation per active convention |

**The value of `module.event.type` must be read from `availableTags` in the running application**, rather than guessing whether it is a simple name or fully qualified class name. Spring Modulith can be customized via `ModulithObservationConvention`, and Spring Boot common tags can also introduce additional grouping dimensions.

Flow diagram:

```mermaid
flowchart LR
  A[HTTP POST /demo/orders/id/complete] --> B[orders.OrderService]
  B --> C[ApplicationEventPublisher]
  C --> D[OrderCompleted domain event]
  C --> E[Spring Modulith instrumentation]
  E --> F[Micrometer MeterRegistry]
  F --> G[Actuator /actuator/metrics]
  G --> H[JSON name / measurements / availableTags]
  D --> L[billing listener]
```

Whether the listener succeeds is a separate concern. If a listener fails after the event was published, the incremented publish counter can still be completely accurate.

## 3. Preparing a Two-Module Application

### 3.1. Sample Package Layout

In this lesson, assume a Spring Boot application named `ModulithDemoApplication` with two application modules, `orders` and `billing`:

```text
src/main/java/com/example/modulithdemo/
  ModulithDemoApplication.java
  orders/
    OrderCompleted.java
    OrderService.java
    OrderDemoController.java
  billing/
    BillingListener.java
src/main/resources/
  application.properties
```

With default application module detection, direct sub-packages under the application's root package typically form modules. Here `orders` publishes events and `billing` consumes them; the architectural dependency can be inspected via the Spring Modulith module graph.

### 3.2. Declaring Dependencies

Gradle snippet illustrating dependencies inside a project **already configured** with the Spring Boot plugin and a compatible Spring Modulith BOM/dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    // Provides actuator and Spring Modulith observability/insight at runtime.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Use a compatible combination of Spring Boot, Spring Framework, Spring Modulith, and JDK managed by your project's BOM. Do not pick arbitrary version numbers for individual artifacts. With Spring Modulith 2.2.0, the official docs describe `spring-modulith-starter-insight` as the convenient way to enable both Modulith Actuator and observability.

You can configure `spring-modulith-actuator`, `spring-modulith-observability-core`, and Spring Boot Actuator manually instead of the starter, though this lesson uses the starter to reduce steps. If the project already has the starter or observability support, simply check the resolved dependencies and avoid adding custom instrumentation that double-counts an existing metric.

### 3.3. Configuring Endpoints for the Practice Environment

In `src/main/resources/application.properties`:

```properties
spring.application.name=modulith-metrics-lab
management.endpoints.web.exposure.include=health,info,metrics,modulith
```

Explanation:

- `metrics`: allows access to `GET /actuator/metrics` and `GET /actuator/metrics/{metricName}`.
- `modulith`: allows inspecting the module graph via `GET /actuator/modulith` when Spring Modulith Actuator/Insight is present.
- `health,info`: useful for basic health checks.

Actuator endpoints must be **exposed** and callers must have **access permissions**. If the application uses Spring Security or custom management access controls, adjust permissions in the lab environment. Never expose all management endpoints to the Internet just for testing. `/actuator/prometheus` is a separate endpoint requiring a Prometheus registry dependency; the core lesson **does not require** enabling it.

### 3.4. Creating the Application Class

```java
package com.example.modulithdemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ModulithDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ModulithDemoApplication.class, args);
    }
}
```

The application scans beans under `com.example.modulithdemo`, covering both module packages.

## 4. Creating a Countable Domain Event

### 4.1. Defining `OrderCompleted`

```java
package com.example.modulithdemo.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
```

Place the event inside the `orders` module so Spring Modulith can attribute it to the publishing module. `UUID` here identifies the business operation in logs; **never put `orderId` in metric tags** because each order has a new value and can cause high cardinality.

### 4.2. Publisher in the `orders` Module

```java
package com.example.modulithdemo.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void complete(UUID orderId) {
        // Minimal lab version: one method call publishes exactly one event.
        events.publishEvent(new OrderCompleted(orderId));
    }
}
```

In a real system, `complete()` typically has `@Transactional`, updates order state, and publishes an event as part of the business workflow. This lab keeps the service minimal without needing a database or transaction manager, because the goal is **reading the publish count**, not testing the event publication registry or retries.

### 4.3. Creating an Endpoint to Trigger Exactly One Publish

```java
package com.example.modulithdemo.orders;

import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/orders")
public class OrderDemoController {

    private final OrderService orders;

    public OrderDemoController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/{orderId}/complete")
    public ResponseEntity<Void> complete(@PathVariable UUID orderId) {
        orders.complete(orderId);
        return ResponseEntity.noContent().build();
    }
}
```

One valid HTTP request to this path calls `orders.complete()` once, which calls `publishEvent()` once. Do not add HTTP retries or multi-event publishing logic to the basic lab.

### 4.4. Adding a Listener in the `billing` Module

```java
package com.example.modulithdemo.billing;

import com.example.modulithdemo.orders.OrderCompleted;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    private static final Logger log =
        LoggerFactory.getLogger(BillingListener.class);

    @EventListener
    public void on(OrderCompleted event) {
        log.info("Billing received OrderCompleted, orderId={}",
                 event.orderId());
    }
}
```

`@EventListener` in this example is a synchronous listener so learners can easily confirm the event was dispatched. When replacing it with `@ApplicationModuleListener`, configure a transaction manager, async executor, and event publication registry if you want to test transactional delivery/recovery. Those additions broaden the scope and are not needed for reading publish metrics.

Note: certain infrastructure and framework events also pass through Spring's `ApplicationEventPublisher`. When checking numbers, **filter specifically for the `OrderCompleted` domain event** rather than treating the sum across all event types as completed orders.

## 5. Running the Application and Exploring the Metrics Endpoint

Start with your project's build tool:

```bash
./gradlew bootRun
```

On PowerShell/Windows, if the project has a Gradle Wrapper:

```powershell
.\gradlew.bat bootRun
```

The following commands use standard `curl`. In Windows PowerShell 5.1, use `curl.exe` instead of PowerShell's `curl` alias. Windows users can substitute `curl.exe` for `curl` in each command.

### 5.1. Verifying Actuator Responds

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
```

Expected result: HTTP success (typically 200 when permitted) and a JSON body from `/actuator/metrics` with a `names` key:

```json
{
  "names": [
    "application.ready.time",
    "http.server.requests",
    "jvm.memory.used"
  ]
}
```

This JSON is a **shortened sample**, not a fixed list for every system. Each application has a different list of meters depending on dependencies, executed actions, and configuration.

**If `module.events.published` is not yet in `names`:** do not rush to conclude instrumentation is broken. Many meters are registered lazily upon real activity. Publish one domain event first, then call the endpoint again.

### 5.2. Publishing a Test Event

```bash
curl -i -X POST \
  http://localhost:8080/demo/orders/123e4567-e89b-42d3-a456-426614174000/complete
```

With the example, expect `HTTP 204 No Content`. Logs will contain `Billing received OrderCompleted`, indicating the synchronous listener ran.

Repeat `GET /actuator/metrics` to look for names starting with `module.events.published`:

```bash
curl -sS http://localhost:8080/actuator/metrics
```

Depending on version/configuration, you may see:

```json
{
  "names": [
    "module.events.published",
    "module.events.published.orders.OrderCompleted"
  ]
}
```

The example above displays only the two relevant names for illustration; the real list will be longer. If your version or convention produces different names, **use the actual names found** instead of hard-coding nonexistent ones.

## 6. Reading `module.events.published` and Explaining the JSON

### 6.1. Querying the Specific Metric

```bash
curl -i http://localhost:8080/actuator/metrics/module.events.published
```

Illustrative response example after publishing one event:

```json
{
  "name": "module.events.published",
  "description": "Published application module events",
  "baseUnit": null,
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 1.0
    }
  ],
  "availableTags": [
    {
      "tag": "module.event.type",
      "values": ["com.example.modulithdemo.orders.OrderCompleted"]
    },
    {
      "tag": "module.identifier",
      "values": ["orders"]
    },
    {
      "tag": "module.name",
      "values": ["Orders"]
    }
  ]
}
```

**This is a mock response for learning how to read the structure**, not live execution output, and does not guarantee `description` or the `module.event.type` format matches every version. Key fields to notice:

| JSON field | Meaning |
|---|---|
| `name` | Micrometer meter name queried by Actuator |
| `description` | Metric description; may be null or vary |
| `baseUnit` | Base unit; Counters typically have no unit |
| `measurements[]` | Meter statistics, such as `COUNT` |
| `measurements[].statistic` | Statistic type (`COUNT` for a Counter) |
| `measurements[].value` | Numeric value of the statistic at read time |
| `availableTags[]` | Tag dimensions and values still available for filtering data |

Key insight: `measurements[].value=1` is a **cumulative value in the current instance/registry**, not a rate of "1 event per second", and it does not prove a listener completed business processing.

### 6.2. Why Can COUNT Be Greater Than 1?

Without filters, Actuator aggregates all meters of the same name matching the current condition. If the `orders` module published two `OrderCompleted` events and the `customers` module published one `CustomerCreated` event, the unfiltered query can return `COUNT=3`. That is not necessarily an error.

In Spring Boot, the HTTP metrics endpoint reports aggregated measurements across meters sharing the same name and tag filter criteria. To narrow down accurately, use `tag=KEY:VALUE` parameters.

### 6.3. Reading and Filtering by `module.identifier`

After confirming `availableTags` includes `module.identifier=orders`:

```bash
curl -sS "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
```

The result aggregates only events belonging to the `orders` module matching that tag value. If `orders` publishes multiple event types, the result is still the **sum across all event types** in that module.

### 6.4. Filtering Further by `module.event.type`

Assuming actual `availableTags` shows `module.event.type=com.example.modulithdemo.orders.OrderCompleted`, supply both tag parameters:

```bash
curl -sS -G \
  --data-urlencode "tag=module.identifier:orders" \
  --data-urlencode "tag=module.event.type:com.example.modulithdemo.orders.OrderCompleted" \
  "http://localhost:8080/actuator/metrics/module.events.published"
```

Here `-G` places the parameters in the query string, and `--data-urlencode` ensures values are properly encoded. If your environment's `availableTags` returns a different value, substitute the exact value returned. Each `tag` parameter adds a filter condition; do not merge all tags into one string.

Important detail: check the **COUNT value after filtering**. Already-selected tags may disappear from `availableTags` because there are no remaining drill-down choices for that dimension; that is valid behavior.

### 6.5. Reading the Dedicated Counter

If `GET /actuator/metrics` lists `module.events.published.orders.OrderCompleted`, you can inspect it:

```bash
curl -sS \
  http://localhost:8080/actuator/metrics/module.events.published.orders.OrderCompleted
```

That name embeds the module identifier and simple event type, making it a **separate** counter from the aggregate counter. Spring Modulith provides both views of the same publish activity; **do not add the COUNT of both meters together** to compute event totals, as that counts the same action twice.

The dedicated counter can be extended with tags via `ModulithEventMetricsCustomizer`, though no customizer is needed to read the aggregate counter.

## 7. Reading the Delta Before and After a Publish

A good lab exercise does not just snapshot a single number. It proves **a controlled action leads to a measurable change**.

### 7.1. Manual Procedure

Assuming a single instance, no background jobs publishing `OrderCompleted`, and no duplicate HTTP requests:

1. Query the metric filtered by `module.identifier=orders` and the exact `module.event.type` for `OrderCompleted`. Record `COUNT_before`.
2. Send **one** `POST /demo/orders/{orderId}/complete` with a new UUID.
3. Query the **exact same metric with the same filters** again. Record `COUNT_after`.
4. Compute `delta = COUNT_after - COUNT_before` and compare against actual `publishEvent()` calls.

```text
Before:
  module.events.published{module.identifier=orders,
    module.event.type=OrderCompleted} = 7

Action:
  POST /demo/orders/<uuid>/complete -> HTTP 204

After:
  module.events.published{same filters} = 8

delta = 8 - 7 = 1
```

The numbers above are purely illustrative. In a real application, the `module.event.type` tag value may be the fully qualified class name; the simplified display in the text block is only to illustrate the math.

### 7.2. Which Assumptions Must Hold for Accurate Math?

| Assumption | If violated |
|---|---|
| Before/after read from the same instance or registry | Counter may reset or be read from a different pod |
| No concurrent publishes with the same tag set | Delta exceeds 1 for reasons unrelated to the test request |
| POST invokes `publishEvent()` only once | Event count grows with actual publication count |
| No HTTP retries from client/proxy | One user action turns into multiple requests |
| Meter already exists or missing-meter state is handled properly | Before the first event, the endpoint may return 404 |
| Exact `module.event.type` tag matched | May unintentionally aggregate multiple event types |

**If the metric endpoint does not exist yet at "before" time:** in a controlled test you may treat the baseline as 0, then publish the event and read the newly created meter. In production, however, 404 can also indicate missing instrumentation/endpoint exposure; distinguish both causes before concluding.

### 7.3. Does an Incremented Counter Prove Business Success?

No. `module.events.published` measures domain event publication. It does not confirm listeners committed their transactions, does not guarantee all subscribers succeeded, and is not a count of events "delivered to a broker". With Spring Modulith's Event Publication Registry (when persistent storage is configured), an event may still have a `FAILED` publication even though the publish counter incremented.

If one event is published once to two listeners, the publish counter increments by the number of **publishes**, not doubling just because there are two listeners. If a listener fails and the registry retries the **processing attempt**, that does not necessarily produce a new domain event publication. Only when business logic actually republishes does it count again.

## 8. Distinguishing Actuator Metrics from Prometheus and Tracing

### 8.1. The Metrics Endpoint Is a Diagnostic Tool

Spring Boot describes `/actuator/metrics` as an endpoint for inspecting available meters, tags, and the effect of a controlled action. It should not be used as a continuous scraping source in production.

For long-term dashboards and alerting, applications typically export metrics to Prometheus or another backend. You need to add the appropriate registry, for example for Prometheus:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

And expose the `prometheus` endpoint in your management configuration:

```properties
management.endpoints.web.exposure.include=health,info,metrics,modulith,prometheus
```

Then you can inspect the raw exporter output:

```bash
curl -sS http://localhost:8080/actuator/prometheus
```

Do not point Prometheus at `/actuator/metrics/module.events.published` as a scrape target instead of `/actuator/prometheus`.

### 8.2. Names and Statistic Types Can Differ After Export

| Environment | Illustrative example |
|---|---|
| Micrometer/Actuator `/actuator/metrics` | `module.events.published` |
| Prometheus exporter | May be `module_events_published_total` |
| Actuator statistic | `measurements: [{statistic: COUNT, value: ...}]` |
| Prometheus sample | A counter series with normalized labels |

**Do not use Prometheus-normalized names** like `module_events_published_total` in `/actuator/metrics/{metric.name}` URLs; Actuator uses original Micrometer names.

If an exporter produces different names/labels depending on version or configuration, read the raw output before writing queries. When building multi-module dashboards, filter by real labels such as module identifier/event type and exporter mapping rules. The PromQL example below should only be used once raw output confirms the corresponding series and labels exist:

```promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
```

`rate` is a per-second average rate, unlike the cumulative COUNT shown in Actuator. In low-volume event systems, `increase(...[10m])` can also be useful; watch out for counter resets when the application restarts.

### 8.3. Traces and the Module Graph Play Distinct Roles

- `GET /actuator/modulith`: shows modules and architectural dependencies. If `orders` is missing from the graph, check package placement and module detection.
- Module entry spans: reveal runtime interactions across APIs/listeners. Require a tracing bridge, exporter, and context propagation when using `@Async`; without an exporter enabled, spans won't show up in a backend.
- Event publication registry: tracks publications for listeners and recovery; it is a separate data source from the publish counter.

Thus, this lab **does not require** a trace ID or span status to verify `module.events.published`. The presence of the meter does not prove tracing is configured.

## 9. Automating Metric Verification with an Integration Test

A useful regression test checks the counter delta when the service publishes one event. This avoids asserting an absolute COUNT value that might have been affected by earlier tests.

Below is a `@SpringBootTest` skeleton. It assumes `ModulithDemoApplication` has an active Spring Modulith Insight runtime configuration and Spring Boot provides a real `MeterRegistry` receiving metrics. Before running, ensure observability dependencies are loaded in the test profile.

```java
package com.example.modulithdemo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.modulithdemo.orders.OrderService;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PublishedEventMetricTest {

    @Autowired OrderService orderService;
    @Autowired MeterRegistry meterRegistry;

    @Test
    void publishingOneOrderEventIncrementsCounterOnce() {
        double before = publishedOrders();

        orderService.complete(UUID.randomUUID());

        double after = publishedOrders();
        assertEquals(1.0, after - before, 0.00001);
    }

    private double publishedOrders() {
        return meterRegistry.getMeters().stream()
            .filter(m -> m instanceof Counter)
            .filter(m -> "module.events.published"
                .equals(m.getId().getName()))
            .filter(m -> "orders"
                .equals(m.getId().getTag("module.identifier")))
            .filter(m -> {
                String type = m.getId().getTag("module.event.type");
                return type != null && type.endsWith("OrderCompleted");
            })
            .mapToDouble(m -> ((Counter) m).count())
            .sum();
    }
}
```

**Design rationale:**

- Before the first event, the meter may not exist yet. `publishedOrders()` returns 0 when no matching meter exists.
- Filtering by the original Micrometer name and `orders` module, then checking that the event type ends with `OrderCompleted`, illustrates handling simple vs. fully qualified names. In real projects, compare against the **exact verified tag value** to avoid accidentally matching another class with the same simple name.
- The test assumes no concurrent test thread publishes the same event type into the same registry simultaneously. When running tests in parallel, isolate contexts or use separate event/test registries.
- Reading `Counter.count()` checks directly in-process. If your goal is testing full HTTP serialization, add a test calling `/actuator/metrics/module.events.published` and asserting the JSON response, with Actuator exposed/accessible in the test environment.

If Spring Modulith observation is not activated in tests, the test above can fail even though `OrderService` publishes the event normally. That signals you need to check the starter, runtime/test classpath, and auto-configuration; never register a manual counter of the same name just to force the test to pass.

## 10. Troubleshooting Unexpected Metric Readings

### 10.1. HTTP 404 When Calling `/actuator/metrics`

Check:

1. Spring Boot Actuator is on the runtime classpath.
2. `management.endpoints.web.exposure.include` contains `metrics`.
3. Management port or base path was not changed, e.g. `management.server.port` or `management.endpoints.web.base-path`.
4. The endpoint was not disabled via Spring Boot version-specific access/configuration settings.
5. Correct URL path: `/actuator/metrics`, not `/metrics` unless the base path was customized.

If HTTP 401/403 is returned, it is an authorization issue; use credentials/roles granted in your internal environment rather than disabling production security to diagnose.

### 10.2. `/actuator/metrics` Works but `module.events.published` Is Missing

Check in order:

- `spring-modulith-starter-insight` or Modulith observability support is actually on the runtime classpath.
- Spring Modulith detects the `orders` package as an application module (check `/actuator/modulith`).
- A domain event has been published **after application startup**; meters can be created lazily.
- The event belongs to an application module tracked by instrumentation; the event class package is in the right location.
- No `MeterFilter` or `management.metrics.enable` configuration disables the metric.
- Spring Modulith/Boot versions are compatible and naming conventions have not changed.
- No custom `ModulithObservationConvention` renames the metric/metadata.

Do not immediately create `Counter("module.events.published")` manually: doing so creates a "fake" meter that masks the fact that Spring Modulith is not instrumenting events.

### 10.3. Meter Exists but COUNT Does Not Increment

Once you verify the HTTP request reaches the controller and `OrderService.complete()` calls `publishEvent()` once, check listener logs, the `ApplicationEventPublisher` bean, read timing, and tag filters. If the query filters `module.event.type=OrderCompleted` while runtime uses the fully qualified class name, the filter will not match the meter.

Call the metric **without filters** first, inspect `availableTags`, and add one tag at a time. Also, if the request hits instance A while metrics are read from instance B behind a load balancer, the two reads may differ; when testing deltas, pin to one instance.

### 10.4. COUNT Increments by Two or More After One POST

Possible causes:

- HTTP client/proxy retried the request; the endpoint was called multiple times.
- Service published multiple events or an aspect/custom listener republished.
- Another background task published the same event type.
- Custom instrumentation increments a counter with the same semantics as Spring Modulith.
- You are reading the count **without filtering by event type**, summing across multiple event types.
- A Prometheus dashboard aggregates two scrape targets for the same instance; in that case, the app's Actuator value may still be accurate.

Use logs keyed by `orderId` to verify how many times `publishEvent()` actually ran. Check the delta at Actuator **first** before investigating exporters/backends. Spring Modulith exposes both aggregate and dedicated counters; never sum both into a "total events" figure.

### 10.5. Metric Disappears After Restart

Counters only hold cumulative counts for the lifetime of the registry/process, not a durable event database. After a restart, a Counter may reset to 0 or stay absent until a new publish occurs; this is normal behavior. For long-term history and charts spanning restarts, use a metrics backend storing time series and query with `rate`/`increase`, which handle counter resets.

### 10.6. `availableTags` Lacks Expected Tags

If you already filtered by `module.identifier=orders`, Actuator may display **only tags still available for further drill-down**; already-filtered tags do not need to be repeated. If `module.event.type` is still missing without filters, verify the meter name: the dedicated counter does not carry the same tag list as the aggregate counter. Additionally, versions and custom conventions can produce different tags.

### 10.7. Published Event Count Differs from Completed Listener Count

This is usually not a metric bug. One event can have multiple listeners; a listener can fail, retry, or be skipped; `module.events.published` does not represent `COMPLETED` in the Event Publication Registry. To observe listener failures/retries, use separate metrics/registry state and correlate logs and traces.

## 11. Lab Test Matrix

| Case | Action | Expected result |
|---|---|---|
| 1. Start application | `GET /actuator/health` | App ready, accessible with proper permissions |
| 2. Inspect endpoint | `GET /actuator/metrics` | JSON contains `names` |
| 3. Publish first event | POST complete with a new UUID | `OrderCompleted` event fires, listener receives event |
| 4. Read aggregate counter | `GET /actuator/metrics/module.events.published` | `measurements` shows `COUNT` once meter is created |
| 5. Inspect tags | Read `availableTags` | Identifies actual module and event type values |
| 6. Filter by module | `?tag=module.identifier:orders` | Summarizes only events published from `orders` |
| 7. Filter by event | Add `tag=module.event.type:<actual value>` | COUNT for `OrderCompleted` specifically |
| 8. Measure delta | Read before, POST once, read after | Delta equals 1 with no other publishes |
| 9. Inspect dedicated counter | Pick suffixed name from `/actuator/metrics` | Recognized as an alternate view of the same event |
| 10. Invalid tag | Supply nonexistent value | Query returns no match or missing meter; not lost instrumentation |
| 11. Restart | Restart app and query | Counter resets or remains absent until next event |
| 12. Compare module graph | `GET /actuator/modulith` | Lists `orders` and `billing` when discovery succeeds |
| 13. Optional tracing | Enable bridge/exporter and publish event | Module spans observable independently of COUNT |
| 14. Listener failure (extended) | Intentionally fail listener in proper setup | Distinguishes published count from processing/registry state |

Do not run the listener-failure case with the synchronous `@EventListener` example in the lab if it causes unexpected HTTP request failures; simulating async failures properly requires configuring transactions, an executor, and the event publication registry.

## 12. Modular Architecture Extension Exercises

**Exercise 1 – Add an event type:** Define `OrderCancelled` in `orders`, published separately from another endpoint. Inspect aggregate `module.events.published` and filter by `module.event.type` to see two event types under the same module. Explain why the total equals the sum of each event type's publications when no other activity intervenes.

**Exercise 2 – Add a module:** Create a `customers` module publishing `CustomerRegistered`. Inspect `availableTags`, filter by `module.identifier`, and verify the module graph. Does the classification reflect actual package/module detection?

**Exercise 3 – Export to Prometheus:** Add `micrometer-registry-prometheus`, enable `/actuator/prometheus` in the lab, and inspect series names/labels. Write a PromQL query computing `rate` per module, and compare it against a manual delta over an interval with events.

**Exercise 4 – Combine with tracing:** Add a Micrometer Tracing bridge and matching exporter, enabling observability for module APIs. Compare module entry spans with `module.events.published`: spans measure module interactions, while the counter measures event publications; the two counts need not be equal.

**Exercise 5 – Context propagation:** Replace the synchronous listener with `@ApplicationModuleListener` in an application equipped with a transaction manager and publication repository. Configure the executor and context propagation, inspect traces under async execution, then compare listener failures against the publish counter. Note that retries can start new traces; correlate using durable event IDs.

**Exercise 6 – Prevent duplicate instrumentation:** Add a custom `Counter` with the same name/tags as `module.events.published` and watch the delta change. Remove the custom counter; document proof that multiple `increment()` calls on the same `Meter.Id` double-count. Perform this only in a lab application.

## 13. Acceptance Evidence

Save a results sheet for your practice run:

```text
Application: modulith-metrics-lab
Spring Boot / Spring Modulith: <resolved versions>
Publishing module: orders
Event type: <module.event.type value from availableTags>
Actuator metric name: module.events.published
Filters: module.identifier=orders; module.event.type=<actual value>

COUNT before: ...
HTTP POST: 204 / error ...
COUNT after: ...
Delta: ...
Listener log: ...
Dedicated counter name: ...
Module graph: ...
Can explain why COUNT != COMPLETED listener count: PASS / FAIL
```

This is a recording template, not executed output. The lab passes when you demonstrate that one `OrderCompleted` publication increments the corresponding counter by exactly 1 under controlled conditions; read tags from live JSON; filter across multiple tags; distinguish aggregate and dedicated counters; and trace 404s, missing meters, or wrong deltas using Actuator evidence.

## 14. Official References

- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `spring-modulith-starter-insight`, `/actuator/modulith`, `module.events.published`, low-cardinality tags, and dedicated counters.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): exposing the metrics endpoint, reading raw meter names, using `tag=KEY:VALUE`, and understanding measurement aggregation.
- [Spring Boot – Actuator Metrics REST API](https://docs.spring.io/spring-boot/api/rest/actuator/metrics.html): `names`, `measurements`, `availableTags` structure, and drill-down queries.
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): configuring exposure, access, and securing management endpoints.
- [Micrometer – Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): `Counter.count()`, cumulative counts, and `rate`.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, the publication registry, and separating publish from processing lifecycle.
- [Prometheus – Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and handling counter resets.

When applying this in your project, verify the **version combination** of Spring Boot and Spring Modulith alongside live Actuator responses. JSON snippets and series names in this article illustrate the diagnostic workflow; conclusions must be grounded in the meters actually emitted by your running application.
