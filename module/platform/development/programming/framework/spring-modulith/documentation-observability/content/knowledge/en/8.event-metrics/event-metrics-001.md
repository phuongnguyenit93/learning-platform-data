# Spring Modulith registers metrics for domain events

> **Chapter:** Event metrics  
> **Learning Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`  
> **Direction:** Use Spring Modulith to generate application module boundary documentation and observe interactions between parts of a Spring Boot application. Learn module graph, Actuator, event metrics, tracing, and context propagation to verify modular architecture while the system is running.  
> **Focus:** Registration mechanism, contents, query methods, and accurate interpretation of counters measuring **domain event publication** provided by Spring Modulith observability.

## 1. Why do we need metrics for domain events?

In a modular Spring Boot application, `order` might publish `OrderCompleted` so that `inventory` updates stock and `notification` sends alerts. When processing a large wave of orders, the operations team needs to know:

- Which modules are publishing events, and what event types are appearing?
- Is the publication rate of `OrderCompleted` spiking unexpectedly or dropping to 0?
- Does the number of events published over a time window match business traffic?
- After deploying a new version, is the system still publishing the event types that other modules depend on?

Spring Modulith supports registering **Micrometer Counters** for domain event publication activity. Counters help observe **the volume and trend of published events**, both at an aggregated level and per event type. This serves as a runtime evidence layer complementing the module graph and Actuator.

However, a publish counter is **not** the number of completed listeners, committed transactions, messages received by a broker, or ultimately accurate business records. This guide consistently distinguishes those concepts before interpreting numbers.

### Learning Objectives

After studying this topic, you can:

1. Explain how Spring Modulith records event publication using Micrometer.
2. Correctly identify the two metrics `module.events.published` and `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`.
3. Understand the tags `module.event.type`, `module.identifier`, `module.name` and why cardinality must be bounded.
4. Configure dependencies, Actuator, run an event-publishing scenario, and read the results.
5. Customize the counter for an event type using `ModulithEventMetricsCustomizer` without creating unbounded tags.
6. Distinguish published events from consumed or completed events, and correlate metrics with traces, logs, and the Event Publication Registry.

## 2. Domain events and observation scope

### 2.1. What is a domain event?

A **domain event** describes a meaningful business occurrence that has happened or is happening: `OrderCompleted`, `InvoiceIssued`, `PaymentReceived`. It differs from routine technical operations such as an internal framework call, a connection state change, or Spring creating a bean.

In Spring Modulith, modules can collaborate via Spring Framework's application event mechanism:

~~~java
package com.acme.shop.order;

import java.util.UUID;

public record OrderCompleted(UUID orderId, Channel channel) {

    public enum Channel {
        WEB, MOBILE, PARTNER
    }
}
~~~

The `OrderCompleted` type resides in an API that consuming modules are allowed to reference, rather than the internal `order.internal` package. The `orderId` field helps correlate the event with a business transaction; `channel` is an enum with a finite set of values, which will be used in the metric customization example.

A simple publisher:

~~~java
package com.acme.shop.order;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher events;

    public OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId, OrderCompleted.Channel channel) {
        // In a real application: validate conditions and update the order in the DB.
        events.publishEvent(new OrderCompleted(orderId, channel));
    }
}
~~~

This snippet **illustrates a publication point**; a real running application requires persistence, transaction handling, and wiring the corresponding business APIs. `@Transactional` in the example does not by itself prove that data was committed if the data write part is omitted.

### 2.2. Consumers may belong to other modules

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.order.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Perform inventory update based on event.orderId().
    }
}
~~~

An event can be handled by multiple listeners. Spring Modulith's `@ApplicationModuleListener` supports transactional and asynchronous listener execution according to the framework's mechanism. Publishing an event **does not mean** every listener has run or succeeded.

### 2.3. Which events are recorded?

Spring Modulith documentation describes metric registration for **domain events published within the application** when observability support is active. The actual scope depends on the module model, which events the instrumentation recognizes, and the version in use. Therefore:

- Do not assume every technical Spring `ApplicationEvent` is a domain event that gets a metric.
- Do not assume a new entry appears immediately upon declaring an event class without publishing an event.
- Do not assume every HTTP request produces exactly one event; business logic may publish 0, 1, or many events.

To verify your project's instrumentation scope, use a real business event type, publish it through an actual flow, and inspect the resulting meters and corresponding tags.

## 3. Which metrics does Spring Modulith register?

According to **Spring Modulith 2.2.0 – Production-ready Features** documentation, observability support provides **two types of counters** for domain event publication:

| Metric | Type | Meaning | Classification labels |
|---|---|---|---|
| `module.events.published` | Counter | Records instrumented event publications; can be aggregated or filtered by event/module | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter | Dedicated counter for a specific event type within a module; can carry additional business tags | `module.identifier`, `module.name` and configured custom tags |

For example, if the `OrderCompleted` event is recognized as belonging to the `order` module, the dedicated counter name can be:

~~~text
module.events.published.order.OrderCompleted
~~~

The name `order` is the **module identifier** determined by Spring Modulith; it does not have to match a class name, filesystem directory name, or database table name.

### 3.1. Aggregated counter `module.events.published`

Its purpose is to know **how many event publications the instrumentation has recorded**. When labels separate modules and event types, multiple time series can share the same metric name.

Illustrative example:

| Module | Event type | Observed publications |
|---|---|---:|
| `order` | `OrderCompleted` | 12 |
| `order` | `OrderCancelled` | 3 |
| `payment` | `PaymentReceived` | 7 |
| **Total** | **Within observation scope** | **22** |

The number `22` is just an example summing observed publications. It does **not** prove that 22 events were processed successfully or that 22 transactions committed.

**Note:** A counter in `MeterRegistry` is a cumulative count since the series was created within a process/instance. It typically resets when the process restarts. To get a 5-minute rate, compute `rate` or `increase` over the time series using what your backend supports.

### 3.2. Dedicated counter per module and event type

With `module.events.published.order.OrderCompleted`, dashboards can directly track a critical business event. Because each event type has its own meter, you can also add labels with **few distinct values** such as sales channel when genuinely needed.

This counter and the aggregated counter are **two representations of the same publish activity at two classification levels**, not evidence that the event was published twice. **Do not add these two counters together to compute total events**: a single publication is recorded in both metric types by the instrumentation mechanism.

## 4. Tags and their meanings

### 4.1. Tags of the aggregated counter

According to Spring Modulith documentation:

| Tag | Meaning | Interpretation example |
|---|---|---|
| `module.event.type` | Type of event published | Distinguishes `OrderCompleted` and `OrderCancelled` |
| `module.identifier` | Application module identifier | `order` |
| `module.name` | Display name of the module | `Order` |

The names in this table are **documented logical low-cardinality keys**. How an exporter represents them as labels—for instance, when exporting to Prometheus—may be normalized according to backend conventions.

The exact value of `module.event.type` depends on how the instrumentation describes the event in the running version and actual model; check `availableTags` in Actuator or actual series before writing filters. Do not assume the value must be a fully qualified Java name or simple class name.

### 4.2. Tags of the dedicated counter

The per-event-type counter already includes `module.identifier` and `module.name`. The meter name itself identifies the event type; a customizer can add bounded business labels.

**Avoid high cardinality**: do not put `orderId`, `customerId`, email, UUID, timestamp, trace ID, or free-form text into tags. Each new value can create a new time series, increasing memory, storage, and query cost.

Recommended examples:

- `channel=WEB|MOBILE|PARTNER`: finite enum.
- `region=APAC|EMEA|AMER`: finite region group if appropriate for the domain.
- `result=ACCEPTED|REJECTED`: finite status group, only when the metric carries that exact meaning.

Examples to avoid:

- `order.id=2574f1...` or `customer.id=...`.
- `error.message=<free-text-error-message>`.
- `payment.amount=<continuous-value>`.

When you need to link to **a specific order**, use correlated logs/traces with appropriate data protection policies.

## 5. Enabling observability so metrics are registered

### 5.1. Adding dependencies

In a Spring Boot application already using Spring Modulith and managing compatible versions via a BOM, the convenient approach is `spring-modulith-starter-insight`. Gradle example:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

The Insight starter brings in the components supporting Spring Modulith Actuator/observability and the corresponding Spring Boot Actuator foundation. If you only want the observability piece, in the Spring Modulith 2.2 line there is a dedicated artifact:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

Maven example with a version-managed BOM:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

**The two Gradle configurations above are alternatives**, not an instruction to declare both simultaneously. When you already use the Insight starter with the appropriate dependency tree, you do not need to also declare `spring-modulith-observability-core`.

If the project uses another Spring Modulith 1.x/2.x line, check artifact names, Spring Boot version, and the actual dependency tree. Do not copy hardcoded versions from another article into a project using a different BOM.

### 5.2. Configuring endpoints for inspection

In a test environment, allow access to the metrics endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith"
~~~

When the Spring Boot web application is running on `localhost:8080` and access/security configuration allows it:

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/modulith
~~~

The three endpoints serve different purposes:

- `/actuator/health`: health status published by registered indicators.
- `/actuator/metrics`: lists and inspects Micrometer meters currently in the registry.
- `/actuator/modulith`: structural metadata of application modules for the running build; **not** an event publication log.

Spring Boot typically exposes only `health` over HTTP by default; `metrics`/`modulith` may require explicit exposure. In applications with Spring Security, a management port, context path, or proxy, the path and HTTP result depend on current configuration.

### 5.3. Checking at runtime

If the application uses Gradle, you can verify the dependency's presence in `runtimeClasspath`:

~~~bash
# In a Gradle repo, using ./gradlew on Unix environments.
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-modulith-observability-core \
  --configuration runtimeClasspath
~~~

On Windows, use `gradlew.bat` accordingly. **Having the artifact on the runtime classpath only confirms the dependency prerequisite**; it does not guarantee that counters have been registered or incremented. To confirm, you need to publish an event and read the meters.

## 6. Hands-on workflow: publishing an event and viewing counters

### Step 1 – Pick a reproducible scenario

Run the sample application with a controlled call to `OrderManagement.complete(orderId, WEB)`. Use test data and ensure no other users are concurrently publishing the same event type in the test environment.

Note: if the operation is retried or the app has another publication source, one HTTP request **may correspond to multiple publications**. Log separately to know the exact actual count; do not assume request = event.

### Step 2 – List available meters

~~~bash
curl -s http://localhost:8080/actuator/metrics
~~~

An illustrative payload:

~~~json
{
  "names": [
    "http.server.requests",
    "jvm.memory.used",
    "module.events.published",
    "module.events.published.order.OrderCompleted"
  ]
}
~~~

The actual list varies in length depending on the application, Micrometer registry, and which events have been instrumented. The two `module.events.published` names only appear once instrumentation has actually recorded them.

### Step 3 – Inspect the aggregated counter

~~~bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
~~~

Example payload:

~~~json
{
  "name": "module.events.published",
  "description": null,
  "baseUnit": null,
  "measurements": [
    { "statistic": "COUNT", "value": 4.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["order"] },
    { "tag": "module.name", "values": ["Order"] },
    { "tag": "module.event.type", "values": ["order.OrderCompleted"] }
  ]
}
~~~

**This is illustrative data, not a guaranteed response**. In practice, the `COUNT` value, tag values, and metadata depend on recorded events, module names, and the running version's export behavior.

### Step 4 – Filter by returned tags

For example, when runtime returns `module.identifier=order`:

~~~bash
curl -G \
  --data-urlencode 'tag=module.identifier:order' \
  http://localhost:8080/actuator/metrics/module.events.published
~~~

You can add `tag=module.event.type:<actual-value>` after inspecting `availableTags`. Use actual values from the application instead of guessing the event type format.

Filtering by tag helps distinguish events from `order` versus other modules. **The filtered COUNT is the recorded publication count for that tag combination**, not the number of completed listeners.

### Step 5 – Inspect the event-specific counter

~~~bash
curl -s \
  http://localhost:8080/actuator/metrics/module.events.published.order.OrderCompleted
~~~

The path above is an example with `moduleIdentifier=order` and `simpleEventTypeName=OrderCompleted`. If the name differs, take the exact name from `/actuator/metrics`.

Try publishing one more event of the same type and compare before/after values. Without concurrent traffic or process restarts, the delta typically corresponds to the number of event publications the meter received during the test window. **A counter is definitely not the number of pending items awaiting processing**.

## 7. Counting accurately: publish, listener, commit, retry

A domain event can follow this flow:

~~~mermaid
flowchart LR
    Order["order: publish OrderCompleted"]
    Count["Counter: module.events.published"]
    Registry["Event Publication Registry\n(if configured)"]
    Inventory["inventory listener"]
    Notification["notification listener"]
    Outcome["Data outcome"]

    Order --> Count
    Order --> Registry
    Registry --> Inventory
    Registry --> Notification
    Inventory --> Outcome
~~~

This is a **conceptual** diagram: the registry only participates when configured and the listener is within its tracking scope; application events can also reach listeners via other mechanisms. The arrows do not depict detailed transaction/commit ordering.

### 7.1. One publish can have multiple listeners

For example:

- `OrderCompleted` is published once.
- `inventory` has a listener that updates stock.
- `notification` has a listener that sends an email.
- `billing` has a listener that prepares an invoice.

The publish counter may increment **once** for that event; listener invocations may be three. If one listener fails, the counter still reflects **publish**, and does not automatically turn into “event failed”.

### 7.2. Publish does not mean transaction commit

When publishing occurs inside `@Transactional`, the transaction can roll back after the publish call executes. Depending on when instrumentation records it, the counter may reflect the publish call rather than **proof of final committed state**.

To verify that an order truly completed, inspect the transaction/data source, persisted data results, domain logs, and corresponding processing evidence.

### 7.3. Retry and duplicate publish are two different questions

**Listener retry**: the same event publication may be reprocessed after an error; the counter **does not increment by default on every listener retry** unless there is a new publish.

**Re-publish**: business code calls `publishEvent(...)` again (for example, retrying the entire request); the counter may increment for the new publication if instrumented.

**Multiple instances**: each instance maintains its own process meter; multi-instance backend aggregation must account for instance/pod labels, restarts, and measurement windows. Do not sum series that have already been pre-aggregated by a recording rule and aggregate them again.

### 7.4. What does the Publication Registry add?

The Spring Modulith Event Publication Registry, if backed by JDBC/JPA/MongoDB and configured appropriately, stores publication records dispatched to tracked transactional listeners. Depending on the version, it can distinguish pending, processing, completed, failed, or resubmitted states.

| Question | Appropriate evidence source |
|---|---|
| How many times was an instrumented event published? | `module.events.published` and dedicated counter |
| Which transactional listeners had the event dispatched to them? | Registry when configured and listeners are in scope |
| Did the listener run, fail, or complete? | Registry lifecycle, logs, listener traces/spans |
| Did the order transaction commit? | Transaction outcome and business data |
| Why did the event have high latency? | Timers/spans, correlated logs, publication/consumption timestamps |
| Which modules did the flow traverse? | Traces and module tags, cross-checked against module graph |

**Key point:** The Insight starter for observability **does not automatically mean** a persistent Event Publication Registry backend is configured. Check dependencies and registry state separately.

## 8. Customizing metrics per domain event type

Spring Modulith provides the `ModulithEventMetricsCustomizer` SPI to add tags or alter how the **per-event-type dedicated counter** is built.

Per Spring Modulith 2.2.0, if you want to use the customization API from application source code, add `spring-modulith-observability-api` to the compile classpath. With Gradle and the BOM in place:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

Do not declare `runtimeOnly` for an API that Java code needs to import at compile time.

### 8.1. Example: adding a tag with a finite set of values

In `OrderCompleted`, `Channel` was defined as an enum containing `WEB`, `MOBILE`, `PARTNER`. We can split metrics by channel:

~~~java
package com.acme.shop.config;

import com.acme.shop.order.OrderCompleted;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
                OrderCompleted.class,
                (event, builder) -> builder.tags(
                        "channel",
                        event.channel().name().toLowerCase(java.util.Locale.ROOT)
                )
        );
    }
}
~~~

Meaning:

- Customizes only the counter dedicated to `OrderCompleted`.
- Each time the event is instrumented, the `channel` tag comes from an enum with **three values**.
- Dashboards can compare event rates from WEB, MOBILE, and PARTNER once the backend exports those series.

**Do not** add `orderId` as a tag to track an individual order: that creates too many series and can expose unnecessary data. If an enum grows uncontrollably or tag values come from external text, you must still evaluate cardinality.

### 8.2. A customizer is not a “listener succeeded” callback

`ModulithEventMetricsCustomizer` participates in configuring the counter for recorded events. It **does not** confirm:

- How many listeners finished processing.
- How many retries actually occurred.
- Whether final inventory/order state is accurate.
- Whether the event reached a message broker or was acknowledged by external consumers.

If you need business metrics for completion or SLAs, define separate measurements at the actual completion point, or use registry/storage data and appropriate observation workflows. Do not rename a `published` counter to `processed` when its semantics remain publication.

### 8.3. How does customizing ObservationConvention differ?

Spring Modulith also supports `ModulithObservationConvention` to customize observations at the module-interaction level. This is **a different extension point** from `ModulithEventMetricsCustomizer`.

| Extension point | Scope |
|---|---|
| `ModulithEventMetricsCustomizer` | Dedicated counter for domain event publication |
| `ModulithObservationConvention` | Convention describing module entry observations, keys, and names within the corresponding API scope |
| Application custom business counter | Another business event defined by the team; you must define where it increments |

Do not alter the module-entry span convention solely to add a tag to an event counter if the dedicated SPI already fits the requirement.

## 9. Bringing event metrics to dashboards and alerts

### 9.1. From Micrometer to storage systems

A typical operational architecture:

~~~mermaid
flowchart LR
    Publisher["Spring event publisher"]
      --> Modulith["Spring Modulith\nEvent instrumentation"]
    Modulith --> Registry["Micrometer MeterRegistry"]
    Registry --> Actuator["Actuator /metrics"]
    Registry --> Export["Prometheus/OpenTelemetry/monitoring export\n(if configured)"]
    Export --> Dashboard["Grafana or other dashboard"]
    Export --> Alert["Rate/increase-based alerts"]
~~~

`/actuator/metrics` is an endpoint for inspecting meters inside the application, **not** a multi-month historical store. To observe long-term trends, the system needs a configured exporter/registry and a time-series backend.

For example, Prometheus requires the `io.micrometer:micrometer-registry-prometheus` dependency, exposing `prometheus`, and a scraping setup. The Insight starter **does not stand up a Prometheus server by itself**.

### 9.2. Querying by rate instead of only absolute values

Once the backend translates names into Prometheus style (for example, `module_events_published_total`), you can use a query pattern such as:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
~~~

This is an **illustrative pattern**, not a guarantee that metric/label names match identically across every exporter. Inspect the actual `/actuator/prometheus` output or metric browser because dots, underscores, `_total` suffixes, and tag keys can be normalized according to backend rules.

- `rate(...[5m])`: estimates the per-second average rate of increase over 5 minutes, handling counter resets per Prometheus semantics.
- `increase(...[15m])`: estimates the counter increase over 15 minutes.
- `sum by (...)`: groups by module after confirming actual label names.

Taking a simple difference between two consecutive counter samples can be wrong when an instance restarts or the pod set changes; time-series backends typically provide appropriate functions.

### 9.3. Which alerts are useful?

Examples of scenarios with **clear traffic expectations**:

- The `OrderCompleted` rate drops near 0 during hours when the system must definitely be processing orders.
- `PaymentReceived` volume spikes abnormally relative to valid transactions.
- After a deployment, the dashboard still shows events from `order` but loses events from `payment`.

Alerts must be evaluated against **business traffic**, time windows, seasonality, batch jobs, and version changes. A period with zero events may simply be normal if no orders completed.

To alert on consumer errors or backlogs, you need metrics or state **specific to listeners/registry**; do not rely solely on the published counter.

## 10. Relationship with module graph, Actuator, and tracing

### 10.1. Module graph speaks to structure; metrics speak to activity

Suppose the module graph shows `inventory` referencing `OrderCompleted` in `order`'s API:

~~~text
inventory --> order  (static dependency: uses OrderCompleted)
~~~

At runtime, the event flow can be described in the opposite direction:

~~~text
order --publish OrderCompleted--> inventory (event flow)
~~~

In the static diagram, **the consumer depends on the event type in the publisher**. In the runtime flow, **the publisher emits the event toward the consumer**. Both opposite arrows can be simultaneously true because they carry different semantics.

The `module.events.published` counter provides evidence that the event was published within the observed scope, but **is not sufficient to confirm which consumer received the runtime edge execution**.

### 10.2. Actuator `modulith` and `metrics` are not the same kind of data

| Source | Question answered | Limitation |
|---|---|---|
| `/actuator/modulith` | Which modules and dependencies exist in the deployed build? | Does not record call/event counts |
| `/actuator/metrics` | Which meters has the application registered and what are their current values? | Does not give a trace for a specific order |
| `/actuator/prometheus` | In what scrape format are metrics exported? | Needs a registry and backend for history |
| Trace/span | Within an instrumented execution, which steps ran? | Sampling/instrumentation can leave data incomplete |
| Event Publication Registry | How far have publications dispatched to in-scope listeners progressed? | Only available if an appropriate registry mechanism is enabled |
| Business data | Did the order complete / did inventory change accurately? | Requires consistency and transaction checks |

### 10.3. Context propagation is not an event counter

If a listener runs on another thread, traces may lack a link back to the publisher when `trace context` is not propagated across the executor. The publish counter **can still increment** even if the trace lacks the consumer span.

Therefore, when encountering “metric exists but trace is missing”, check:

1. Whether the event actually reached the listener.
2. Whether tracing/exporter and sampling are active.
3. Whether the listener falls within Modulith's instrumentation scope.
4. Whether context propagation across threads or executors is configured.
5. Whether timestamps, build ID, and correlation ID in the query are accurate.

Do not conclude a listener never ran solely from a missing trace.

## 11. Practical scenario: published increases while inventory does not change

An e-commerce system receives 100 order completion commands. The dashboard shows `module.events.published.order.OrderCompleted` increasing by around 100 during the test window. However, inventory changed for only 93 orders.

**Investigation question:** Were the remaining 7 orders lost events, listener failures, rolled-back operations, or data update bugs?

| Step | Check | What can be concluded |
|---|---|---|
| 1 | Confirm the 100 completion commands were 100 real committed transactions with corresponding order IDs | Avoid confusing requests with commits |
| 2 | Check module/event metric tags and before/after delta | How many publications were instrumented |
| 3 | Inspect the Event Publication Registry if enabled | Current state of publications to each transactional listener |
| 4 | Inspect correlated traces/logs and exceptions | Whether listeners were invoked, retried, or failed at which step |
| 5 | Inspect inventory rows and update transactions | Whether actual business side effects are correct |
| 6 | Check duplicate event handling and idempotency | Whether valid events were skipped or processed repeatedly |

**Examples of different conclusions:**

- **Registry shows 7 failed publications:** suspect listener processing; look for exceptions, recovery/retry, and idempotency.
- **Registry reports all 100 completed, yet inventory is only correct for 93:** inspect handler logic, secondary transactions, data, consistency, and skipped cases.
- **Metric increased by 100 on one instance, while requests hit multiple pods:** query across all instances and labels to avoid skewed counts.
- **Traces show only 60 events:** could be due to sampling or propagation; do not deduce 40 events were never published.

**Do not use `100 - 93 = 7` to automatically label “7 lost events”**. The two numbers describe **two different stages** and can diverge due to causes outside event delivery.

## 12. Common configuration and reading mistakes

| Symptom | Possible cause | How to check |
|---|---|---|
| No `module.events.published` right after startup | No instrumented event published yet or observability support not active | Trigger a test publish, inspect dependencies/classpath and meter registry |
| Calling `/actuator/metrics` returns 404 | Endpoint not exposed, wrong port/base path, missing Actuator | Check `management.endpoints.web.exposure.include`, access rules, Boot starter |
| Metric exists but value is lower than HTTP request count | Not every request publishes or modules/events differ | Log actual publish calls and filter by the right event type |
| Counter resets or drops after deploy | Process/pod restarted, new series | Use `rate`/`increase` and instance metadata in the backend |
| Aggregated metric exists but expected event counter is missing | Different module ID/event name or event not instrumented | Check `/actuator/metrics` list, dependencies, module detection |
| Two counter names increment together on one event | Aggregated counter and dedicated counter reflect two measurement levels | Do not sum both to get event count |
| Adding `orderId` tag slows down dashboard | High cardinality creates too many series | Remove unique ID tags; move correlation to logs/traces |
| Published counter increases while listener fails | Publish metric does not measure consumer success | Inspect registry lifecycle, traces, logs, and final data |
| No Prometheus data despite Actuator having metrics | Missing Prometheus registry/scrape config or access permissions | Check `/actuator/prometheus` and backend |
| Metric exists but event trace is missing | Tracing unconfigured, sampling, or lost context | Check tracer/exporter, async executor, and context propagation |
| Dashboard numbers differ from one JVM's Actuator | Dashboard aggregates multiple instances or uses different time/labels | Verify query, instances, scrape interval, and range |

## 13. Verification lab

Use a Spring Boot project with two modules `order` and `inventory`. Prepare a test endpoint calling `OrderManagement.complete()` and a listener handling `OrderCompleted`. Run only in a development or test environment:

1. Add the Insight starter or appropriate observability dependencies and expose `metrics`.
2. Start up, record current counter values after an event occurs; if the meter does not exist yet, that can be normal before the first publication.
3. Publish 3 `OrderCompleted` events sequentially: 2 with `channel=WEB` and 1 with `channel=MOBILE`.
4. Inspect `module.events.published` with the right module/event filters.
5. Inspect the dedicated counter `module.events.published.order.OrderCompleted`.
6. If a customizer is configured, compare series by `channel`. Do not use `orderId` as a tag.
7. Intentionally cause a listener failure in a test and observe that the publish counter still does not act as proof of processing success.
8. If a registry is present, cross-check publication state against metrics; if tracing is present, inspect listener spans and context propagation.
9. Restart the application and verify that the counter in the new process can reset; use a time-series backend if continuous analysis across deployments is needed.
10. Record results along with Spring Modulith version, build ID, number of events published, measurement window, and instance scope.

### Suggested results recording table

| Run | Expected publishes | Aggregated counter by event | Dedicated counter | Listener status |
|---|---:|---|---|---|
| Before test | 0 new publishes | Record baseline | Record baseline | Scenario not yet executed |
| After 2 WEB events | +2 | Verify increment | Verify increment | Check logs/registry |
| After 1 MOBILE event | +1 | Verify increment | Verify increment | Check logs/registry |
| After triggering listener error | +1 if newly published | Still measures publishes | Still measures publishes | May be failed or require retry |

The cells above represent **expectations under a controlled scenario**, not absolute values applicable to every application. If instrumentation fails to recognize the event or the listener is not part of the registry, record the actual result and cause rather than concluding the system worked properly.

## 14. Self-check questions

**Question 1.** `module.events.published` increases by 10. Can we say 10 listeners completed successfully?

**Answer:** No. The metric reflects instrumented event publications. One event may have multiple listeners, failing listeners, or listeners not yet triggered.

**Question 2.** Both `module.events.published` and `module.events.published.order.OrderCompleted` increment by one after a single event. Was the event published twice?

**Answer:** No. These are two counters at different classification levels recorded for the same publish activity. You need logs/traces/registry to determine whether a duplicate publish truly occurred.

**Question 3.** Should `orderId` be used as a metric tag to easily look up a specific order?

**Answer:** No. That is a high-cardinality value that grows time series per order. Use correlation in logs/traces for tracking individual orders.

**Question 4.** How do `/actuator/modulith` and `/actuator/metrics` differ?

**Answer:** The Modulith endpoint publishes structural module metadata; the metrics endpoint provides registered runtime meters. Static graphs do not prove events were published.

**Question 5.** A listener retries an old event three times; must the publish counter increment three times?

**Answer:** No. Listener retry and a new publish are two distinct operations. The publish counter does not necessarily increment if no new event is published.

**Question 6.** The publish counter increases, but traces lack the listener span. Is it reasonable to conclude the listener did not run?

**Answer:** Not enough evidence. Check instrumentation scope, tracing backend, sampling, async context propagation, logs, and the registry.

**Question 7.** To add a finite `channel` tag to the per-event-type metric, which extension point should be used?

**Answer:** `ModulithEventMetricsCustomizer`, with the API artifact on the application's compile classpath and controlled tag values.

## 15. Takeaways

- Spring Modulith registers **two counter groups** to measure domain event publication: `module.events.published` and a counter per `moduleIdentifier`/`simpleEventTypeName`.
- The aggregated counter carries tags for event type, module identifier, and module name; the dedicated counter can add business tags via `ModulithEventMetricsCustomizer`.
- **An event being published does not mean the event was processed successfully**, the transaction committed, or the final data is correct.
- Do not add the aggregated counter and dedicated counter together to get total publishes, and do not use individual IDs as metric labels.
- Use Actuator to inspect current meters; use an appropriate backend/exporter for history, rates, and alerting.
- Cross-reference **module graph/Actuator** with **metrics/tracing/registry** matching the exact build, environment, time window, and investigation goal.

## References

1. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Two domain event counters, low-cardinality keys, and `ModulithEventMetricsCustomizer`.
2. [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — Event publication, transactional listeners, and the Event Publication Registry.
3. [Spring Modulith – Observability API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/package-summary.html) — `ModulithEventMetricsCustomizer` SPI and supporting classes.
4. [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Actuator metrics, Micrometer registry, and export.
5. [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — Endpoint exposure/access.
6. [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Micrometer Observation and the link between metrics and tracing.
7. [Micrometer – Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html) — Counters, time series, and tag cardinality.
