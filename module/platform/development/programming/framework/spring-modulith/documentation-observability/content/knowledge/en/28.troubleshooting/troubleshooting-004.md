# Event Metric Not Appearing

In a Spring Boot application using **Spring Modulith**, operations may see HTTP requests succeeding, events reaching `@ApplicationModuleListener`, and logs showing `traceId`, yet the dashboard fails to display **event metrics**. Another scenario: `/actuator/metrics` returns regular metrics, yet `module.events.published` is missing. These two symptoms have different causes; you must locate where data disappears along the chain **publish event → detect module → record counter → export via Actuator → monitoring system**.

This lesson belongs to the **Troubleshooting** chapter of **Spring Modulith Documentation & Observability**. The goal is to diagnose the **"Event metric not appearing"** scenario using reproducible evidence combining the module graph, Actuator, Micrometer, event publication, tracing, and context propagation. This approach applies to multiple application modules running inside the **same Spring Boot application**; it does not assume modules are microservices or that every event passes through a message broker.

## 1. Identify Exactly Which Metric Is Missing

Before changing configuration, determine whether the expected metric is a **published-event counter**, a **listener activity metric**, or **trace data**:

| Data | Question Answered | Automatic Modulith Event Metric? |
| --- | --- | --- |
| `module.events.published` | How many Modulith-recognized domain events has the app published? | Yes in versions supporting event metrics |
| `module.events.published.<moduleIdentifier>.<SimpleEventTypeName>` | How many times was a specific event type published? | Yes in versions supporting event metrics |
| Completed/failed listener count | Did the handler actually process the event successfully? | Cannot be inferred directly from the two publish counters |
| Pending/retrying publications | What state does the Event Publication Registry record? | Publication infrastructure state; not equivalent to publish counters |
| Span `orders → notifications` | Within a sampled trace, which module called/received processing? | Belongs to tracing/Observation, not event counters |
| HTTP/CPU/GC metrics | Is the app experiencing load, errors, or resource pressure? | Spring Boot/JVM metrics, providing context only |

According to Spring Modulith **2.2** documentation, the two automatic counters are:

- `module.events.published`: aggregate published events, with low-cardinality keys `module.event.type`, `module.identifier`, and `module.name`.
- `module.events.published.<moduleIdentifier>.<SimpleEventTypeName>`: per-event-type counter, which can be enriched with tags via `ModulithEventMetricsCustomizer` using the appropriate API and version.

Automatic event counters were introduced alongside observability enhancements in **Spring Modulith 1.4**. If the project uses an older release, **do not assume a configuration bug just because these two counters are absent**; first verify what that release supports. Micrometer metric names can also be **transformed** by the backend: for example, Prometheus formatting converts dots to underscores and adds a counter suffix. Inspect the actual exported names before writing dashboard queries.

**Critical boundary:** an increasing publish counter **does not prove** an `@ApplicationModuleListener` completed. A listener might run after commit, fail, retry, or not have started yet; that status must be checked separately via the Event Publication Registry, business metrics, or traces.

## 2. Metric Flow Map and Potential Drop-off Points

```mermaid
flowchart TD
    A["orders: ApplicationEventPublisher.publishEvent"] --> B["Event dispatched by Spring"]
    B --> C["Spring Modulith identifies source/module/event"]
    C --> D["Micrometer MeterRegistry: event counter"]
    D --> E["Actuator /metrics or /prometheus"]
    E --> F["Prometheus/collector scrape"]
    F --> G["Dashboard/alert query"]
    B --> H["Listener / @ApplicationModuleListener"]
    H --> I["Event Publication Registry and business processing"]
    H --> J["Observation / trace / log"]
```

The diagram illustrates **two separate branches**: the metric branch recorded at event publication and the listener processing branch. Your diagnostic task is to locate the **last point with evidence**:

1. Is the event actually published inside the measured application?
2. Do the Spring Modulith version and observability module support capturing that event?
3. Does Micrometer store the meter in the active `MeterRegistry`?
4. Does Actuator expose the metrics/prometheus endpoint and return that meter?
5. Does the monitoring system scrape/ingest, store, and query the right time series?

If `MeterRegistry` already holds the counter but the dashboard shows nothing, inspect the **export path** first. If the registry lacks the counter despite verified event publication, inspect **dependencies, version, module detection, and instrumentation** first.

## 3. Quick 10-Minute Triage Procedure

Do not edit code immediately. In an **accessible test environment**, follow this sequence:

| Step | Check | Outcome and Next Direction |
| --- | --- | --- |
| 1 | Confirm commit, profile, instance/replica, and running Spring Modulith version | Avoid viewing a dashboard for another instance or older build |
| 2 | `GET /actuator` and `GET /actuator/health` if permitted | Endpoint unreachable: check port, base path, firewall, authentication |
| 3 | `GET /actuator/metrics` | Unreachable: check Actuator and endpoint exposure; if other meters appear, proceed to step 4 |
| 4 | `GET /actuator/metrics/module.events.published` | 404/absent: check version, observability, events, and MeterRegistry |
| 5 | Publish **one valid controlled event**, re-read the metric | Counter increments: instrumentation works; unchanged: inspect event source |
| 6 | If counter exists, read `/actuator/prometheus` (if using Prometheus) | Present in Actuator but absent on Prometheus endpoint: check registry/filter/exporter |
| 7 | If exporter has it, inspect scrape target, raw query, and dashboard | Fix ingest path, labels, metric name, time range |

Example commands when the app runs locally and is accessible:

```bash
curl -i http://localhost:8080/actuator
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/module.events.published
curl -i http://localhost:8080/actuator/prometheus
```

**Illustrative** response from the metrics endpoint after an event is published:

```json
{
  "name": "module.events.published",
  "description": "Event publications",
  "baseUnit": null,
  "measurements": [
    { "statistic": "COUNT", "value": 3.0 }
  ],
  "availableTags": [
    {
      "tag": "module.identifier",
      "values": ["orders"]
    }
  ]
}
```

This is not empirical output. Descriptions, tags, counts, and actual payload format depend on the application and version. HTTP `404` can mean the endpoint/metric does not exist **or** is hidden by a proxy/security layer; do not diagnose the root cause from the status code alone.

When running multiple replicas, publishing an event on pod A and reading metrics on pod B may show no increment: counters in each `MeterRegistry` are **per-instance**. Record the pod/instance ID and request timing before concluding a counter is lost.

## 4. Check Version and Dependencies Before Touching Event Code

### 4.1. Version Requirements

Observability capabilities differ across Spring Modulith releases:

| State | Action |
| --- | --- |
| Spring Modulith prior to 1.4 | Check version docs; automatic 1.4+ event counters may not exist yet |
| 1.4.x line | Check observability module name/coordinates for 1.4; verify exact patch release |
| 2.x line | Check production-ready docs for the running release; verify compatible insight starter or observability core |
| BOM and artifacts from mixed lines | Resolve version skew before analyzing instrumentation |
| Tests run one version, live process runs another | Check dependency tree, manifest, build ID, and running container image |

Maven example using the convenient `spring-modulith-starter-insight` starter to bundle actuator and observability together:

```xml
<dependencies>
    <!-- Manage versions via a compatible Spring Modulith BOM. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

This starter also relies on your application's Maven/Gradle version management. With split dependencies, Spring Modulith 2.2 docs describe `spring-modulith-observability-core`, whereas 1.4 docs use `spring-modulith-observability`. **Do not guess artifact names**, because dependencies only take effect when Spring Boot/Spring Modulith are compatible. If using separate Actuator and observability artifacts, ensure `spring-boot-starter-actuator` is present to access management endpoints.

You can check runtime dependencies with Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.modulith
mvn dependency:tree -Dincludes=io.micrometer
mvn dependency:tree -Dincludes=org.springframework.boot
```

Run these on the actual project repo and compare against the **running artifact's classpath**, especially when builds use multiple profiles or containers hold stale JARs. The commands above are diagnostic guides, not executed output from this lesson.

### 4.2. Distinguish Observability Starter, Actuator, Metrics, and Tracing

| Component | What It Does | What Happens If Missing |
| --- | --- | --- |
| Spring Modulith observability | Instruments module interactions and supported event metrics | Module/event counters may not be registered |
| Micrometer MeterRegistry | Holds and aggregates meters | No counter in the appropriate registry |
| Spring Boot Actuator | Exposes the `/actuator/metrics` management endpoint | No endpoint to inspect meters |
| Prometheus registry (if used) | Translates meters to Prometheus format | `/actuator/metrics` has the meter, `/actuator/prometheus` does not |
| Tracing bridge/exporter | Records and exports Observation spans | No traces, yet event counters **can still** appear |
| Event Publication Registry | Tracks publications for supported transactional listeners | No persistent publication state; not a prerequisite for event counters |

For example: adding Micrometer Tracing without module observability will not create `module.events.published`. Conversely, disabling tracing sampling does not stop Micrometer event counters from incrementing. **Metrics and traces are two distinct observability channels**.

## 5. Inspect Actuator and the Internal Registry

### 5.1. Endpoint Does Not Appear

In a local/lab environment, selectively expose the required endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    metrics:
      enabled: true
    prometheus:
      enabled: true
```

This example only applies when the project includes **Actuator**, and `/actuator/prometheus` additionally requires `micrometer-registry-prometheus`. `/actuator/metrics` and `/actuator/prometheus` are two distinct endpoints; listing `prometheus` in exposure does not supply a missing registry.

With Spring Boot customized via `management.server.port`, `management.endpoints.web.base-path`, context path, Spring Security, or a reverse proxy, the URL may not reside on the app port and `/actuator` as in the example. If `metrics` returns 401/403, resolve environment access permissions; do not publicly expose all management endpoints to "fix" observability.

To inspect meter names registered at the endpoint:

```bash
# Each line in names is only a meter name known to the endpoint.
curl -s http://localhost:8080/actuator/metrics

# Look up by the Micrometer name, not the Prometheus-converted name.
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

A counter may not be registered until **the first event publication** recognized by instrumentation. Therefore, trigger a controlled request and re-read rather than starting the app and immediately concluding it is missing.

### 5.2. Debugging from `MeterRegistry` Without Relying on HTTP Endpoints

If the metrics endpoint is hidden behind a proxy, inspect the registry inside a **test or diagnostic profile**:

```java
package com.acme.shop.diagnostics;

import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Comparator;
import org.springframework.stereotype.Component;

@Component
class EventMeterInspector {
    private final MeterRegistry registry;

    EventMeterInspector(MeterRegistry registry) {
        this.registry = registry;
    }

    void printEventMeterNames() {
        registry.getMeters().stream()
            .map(Meter::getId)
            .map(id -> id.getName())
            .filter(name -> name.startsWith("module.events.published"))
            .distinct()
            .sorted(Comparator.naturalOrder())
            .forEach(System.out::println);
    }
}
```

This is an illustrative diagnostic snippet. The method must be called **after** publishing an event; the class does not automatically print metrics at startup. If the app uses multiple `MeterRegistry` beans, check whether the injected registry contains the event meter, whether a composite registry exists, and whether filters drop meters. Avoid leaving debug code in production environments.

Conclusions:

- **Meter exists in registry, absent in Actuator:** check endpoint enablement/exposure, port, and which bean/registry the endpoint reads.
- **Meter exists in Actuator, absent in Prometheus:** check Prometheus registry dependency, meter filters, exporter, and name translation.
- **No meter in registry despite sending events:** move to Section 6 to verify **actual events and module instrumentation**.

## 6. Verify Events Are Published from a Modulith-Recognized Module

### 6.1. Do Not Confuse a Business Method Call with Event Publication

Calling `OrderService.confirm()` or a method named `publishOrder()` does not automatically emit a Spring application event. An actual publish call is required, for example:

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderAccepted(UUID orderId) {}
```

```java
package com.acme.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.ResponseEntity;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("event-metrics-lab")
@RequestMapping("/__lab/events")
class EventMetricsProbeController {
    private final ApplicationEventPublisher publisher;

    EventMetricsProbeController(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/order-accepted")
    ResponseEntity<Void> publishOnce() {
        publisher.publishEvent(new OrderAccepted(UUID.randomUUID()));
        return ResponseEntity.accepted().build();
    }
}
```

Both Java snippets are **samples for a lab project**, with `ShopApplication` in `com.acme.shop` so `orders` is detected as a module under the default package model. Do not deploy diagnostic endpoints to production. When profile `event-metrics-lab` is active, you can publish an event:

```bash
curl -i -X POST http://localhost:8080/__lab/events/order-accepted
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

The sample above **has no mandatory listener** for `OrderAccepted`: the goal is to publish an application event and inspect the **publish** counter, not prove a handler executed. If the counter still does not appear, inspect process logs, module detection, the recognized event model, and instrumentation version. An HTTP `202` response from the sample endpoint only confirms the synchronous publish call did not fail; it does not assert every subscriber succeeded.

If the project publishes events via `AggregateRoot` and `@DomainEvents`, `@TransactionalEventListener`, or a custom mechanism, locate the **actual handoff to `ApplicationEventPublisher`**. Constructing `new OrderAccepted(...)` without publishing it will not be counted. Events sent directly to Kafka/RabbitMQ without passing through Spring's application event publisher do not automatically increment Spring Modulith's counters either.

### 6.2. Check Boundaries and Runtime Module Metadata

Suppose the structure is:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderAccepted.java
│   ├── EventMetricsProbeController.java
│   └── internal
│       └── OrderService.java
└── notifications
    └── internal
        └── OrderNotificationListener.java
```

If you customized application module detection (nested modules, explicit modules, named interfaces, build-time generated metadata, etc.), check which module **runtime** assigns to the publisher's package. An architecture test configured differently from runtime may analyze modules differently.

Example structural test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {
    @Test
    void verifiesApplicationModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The `verify()` test checks static boundaries and dependencies; **it does not prove event counters are created in the production process**. You can compare the module graph documentation or `/actuator/modulith` (if Modulith Actuator is enabled) to verify the `orders` module exists. `/actuator/modulith` covers **module structure**, whereas `/actuator/metrics` covers meters; data in the former does not prove the latter works.

Per Spring Modulith documentation, module detection customizations must be placed in **production sources** if runtime features rely on them. Do not configure discovery solely in tests and expect production instrumentation to pick it up automatically.

### 6.3. When Events Publish but Metrics Are Not Created

Check in order:

1. The event actually goes through Spring's `ApplicationEventPublisher` inside the measured process.
2. Publish code runs after required observability beans have initialized; do not rely solely on events emitted very early during bootstrap.
3. The module containing the publisher is recognized by Spring Modulith at runtime; check packages, metadata, and boundaries.
4. No duplicate/mismatched versions of Spring Modulith and Micrometer cause auto-configuration to be skipped.
5. No `MeterFilter` denies or inappropriately renames meters, and no config explicitly disables metrics.
6. Emit an event from another module already confirmed working (if available) to distinguish a system-wide issue from an event/type-specific issue.

**Do not add a manual counter with the same name `module.events.published` to mask the problem:** running automatic instrumentation and a custom counter simultaneously can double-count or reuse the same metric name with different semantics.

## 7. Distinguish "Missing Metric" from "Filtered Along Export Path"

Once the counter exists in `/actuator/metrics`, several components lie between it and the dashboard:

```mermaid
flowchart LR
    A["MeterRegistry"] --> B["Actuator /prometheus"]
    B --> C["Service/Pod endpoint"]
    C --> D["Prometheus scrape target"]
    D --> E["Time series ingestion"]
    E --> F["PromQL / dashboard filters"]
```

### 7.1. Match Names and Tags in Prometheus

In Micrometer, a counter is named `module.events.published`. In Prometheus, the metric is usually translated into `module_events_published_total`; confirm the actual name/labels from **`/actuator/prometheus`**. Labels derived from `module.identifier` may be normalized according to registry rules; queries must use the **exported** labels, rather than copying dot-separated keys verbatim from Micrometer reference tables.

**Illustrative** PromQL query once the actual metric name is confirmed:

```promql
sum(rate(module_events_published_total[5m]))
```

If the actual label is `module_identifier`, you can group by module:

```promql
sum by (module_identifier) (rate(module_events_published_total[5m]))
```

Do not apply the second query if your exporter uses a different label name. The counter reports the **number of published events**, whereas `rate(...[5m])` measures the average per-second rate over 5 minutes. For a one-off event in a lab with no subsequent events, the rate curve may approach 0 even though the total counter incremented.

### 7.2. Exporter/Scrape Checklist

| Symptom | Check | Action |
| --- | --- | --- |
| `/actuator/metrics` has counter, `/actuator/prometheus` is 404 | Prometheus registry dependency, exposure, management port | Configure proper registry/endpoint and access permissions |
| Prometheus endpoint shows event counter line, target DOWN | URL/port/path, TLS, authorization, network policy, service discovery | Fix scrape target for the environment |
| Target UP but series missing | Relabel rules, sample/metric limits, exporter errors, scrape interval | Inspect metrics retained after relabeling/ingestion |
| Counter exists, dashboard empty | Metric/label name, datasource, environment/pod filters, time range | Run raw query in storage backend before editing panels |
| Only one replica has counter | Event was only published on one instance; dashboard filters another replica | Aggregate series with appropriate labels and instance scope |
| `rate` query returns 0 | Time window has no new events or too few samples | Check total counter, query window, and scrape interval |
| Query disappears after deploy | Counter not created until an event occurs, or name/labels changed | Send a valid test case and inspect current metrics |

Do not expose all management endpoints to the Internet to fix scraping. Provide a secured management access path, apply TLS/authentication, and configure appropriate scrape targets.

## 8. How Are Async Events, Transactions, and Processing Errors Related?

Publish metrics and event handlers operate at different **points in time**:

```mermaid
sequenceDiagram
    autonumber
    participant O as orders
    participant P as Event infrastructure
    participant M as Publish counter
    participant R as Publication Registry
    participant N as notifications
    O->>P: publish OrderAccepted
    P->>M: record event publication
    P->>R: store publication for transactional listener (if configured)
    O-->>O: transaction commit/rollback
    P-->>N: listener after commit and async
    N-->>R: success/failure
```

This diagram illustrates logical relationships, not an absolute thread ordering across all implementations. **Publication** can be recorded by instrumentation before the transaction completes; if the transaction rolls back, an `AFTER_COMMIT` listener does not run as it would on commit. Do not subtract listener successes from publish counts and immediately label the difference "lost events", because there can be multiple listeners per event, retries, rollbacks, or events without transactional listeners.

To diagnose handlers separately, record:

- Is it a synchronous `@EventListener` or an asynchronous after-commit `@ApplicationModuleListener`?
- Is the listener registered in the Spring context, and does the event type match the method parameter?
- Did the originating transaction commit? If published outside a transaction, `@TransactionalEventListener` may not run by default.
- If using Event Publication Registry, what storage and publication states does it have? Spring Modulith 2.x introduces a more detailed publication lifecycle; do not apply newer states mechanically to older releases.
- Did the listener throw or swallow exceptions? Did the registry record failures, and are retry/resubmission policies enabled?

If your actual goal is a **metric for completed listeners**, design meters for handler success/failure or collect publication status metrics through appropriate mechanisms. Do not expect the `module.events.published` counter to provide that.

## 9. Tracing and Context Propagation: Related, Not a Substitute for Event Metrics

An event can appear in `module.events.published` while traces omit `orders → notifications` because:

- Tracing lacks a configured bridge/exporter or the request was not sampled.
- The listener runs on an `@Async` executor thread without propagation.
- The source Observation was no longer active when the post-commit task was scheduled.
- The publication was replayed after a restart; the original `ThreadLocal`/trace scope was lost.
- The listener is not instrumented or module detection differs from expectations.

Conversely, a trace containing an event listener span **does not prove** publish metrics are being exported to Prometheus. When troubleshooting "event metric not appearing", you can use traces to **prove the execution path**, but you must inspect the registry/counter/exporter separately.

In Spring Framework supporting `ContextPropagatingTaskDecorator`, an executor used for `@Async` can restore captured Micrometer observation/tracing context:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class EventExecutorConfiguration {

    @Bean("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(
            new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

This example targets Spring Framework **6.1+** and assumes this is the executor the listener uses. For other async configurations, attach the decorator to the **actual executor** and ensure Micrometer Context Propagation and appropriate accessors are present. This helps restore trace/log context; **it does not directly create event counters** and does not propagate the originating transaction onto the listener thread.

To correlate parts of a business flow across restarts/retries, use a **persistent event ID/correlation ID** in the payload or intentionally stored metadata. Do not treat `traceId` as a business key and do not persist a raw `ContextSnapshot` across restarts.

## 10. Symptom-Based Diagnostic Table

| Observed Symptom | Possible Cause | Decisive Verification Step |
| --- | --- | --- |
| No `/actuator/metrics` | Missing Actuator, endpoint unexposed, wrong port/path/auth | Check `/actuator`, management properties, and security |
| JVM/HTTP meters exist, event counter missing | Unsupported version, missing Modulith observability, module/event uninstrumented | Check version/dependencies, send sample event, inspect `MeterRegistry` |
| Event log exists, no counter in registry | Log only records object creation or publishes via another mechanism; wrong module discovery | Observe at `ApplicationEventPublisher.publishEvent`, compare module graph/runtime |
| One event type lacks its own counter | Event type never published on that instance, different module/type name | Check actual meter names and emit sample event |
| Counter increments in registry, Actuator omits it | Different endpoint/registry/filter/port | Compare `MeterRegistry` with endpoint on the same process |
| Actuator has meter, Prometheus lacks it | Missing exporter, scrape/metric filter/label mismatch | Inspect raw `/actuator/prometheus` then scrape target |
| Prometheus has raw series, dashboard empty | Wrong query, time range/labels/namespace mismatch | Run raw query then compare panel variables |
| Publish counter increases, listener does not run | Rollback, missing listener, executor/transaction error, pending publication | Investigate listener and registry separately |
| Counter exists, no cross-module trace | Sampling, exporter, propagation, span instrumentation | Check active Observation/trace ID and executor |
| Metrics jump after restart or pod change | Process-local counter reset or new pod | Use appropriate `rate`/`increase` and instance labels; do not sum naively |

Before applying a fix, write down a testable hypothesis, for example: "The event is published in pod A and the counter exists in Micrometer, but pod A's Prometheus endpoint omits the meter." This hypothesis leads straight to checking exporters/filters and avoids unrelated edits in event handlers.

## 11. Practice Lab: Reproducing and Fixing Missing Event Metrics

### Context

The `shop` application has two application modules: `orders` and `notifications`. `orders` publishes `OrderAccepted`; `notifications` consumes it via `@ApplicationModuleListener`. Operations sees logs confirming notifications were sent, yet `module.events.published` is missing from the dashboard.

### Tasks

1. **Lock test conditions:** record JDK, Spring Boot, Spring Modulith, commit/build, active profiles, container image, replica/pod, and the metrics source being queried.
2. **Verify supportability:** confirm the Modulith release provides event metrics, and the observability starter/dependencies and Actuator are configured compatibly. Do not start by adding a custom counter with the same name.
3. **Verify module graph:** use `ApplicationModules.of(...).verify()` and module docs/Actuator to confirm `orders` is detected properly at runtime.
4. **Emit a controlled event:** trigger the lab endpoint `POST /__lab/events/order-accepted` or a repeatable business command. Record the instance handling the request and the publish log.
5. **Inspect three layers:** the `MeterRegistry` list in-process, `/actuator/metrics/module.events.published` on the same instance, and `/actuator/prometheus` if using Prometheus.
6. **Classify the fault:** if the registry lacks the counter, check instrumentation/version/module/event; if the registry has it but the exporter lacks it, check registry/filter/endpoint; if the raw exporter has it, check scrape/PromQL/dashboard.
7. **Verify the listener independently:** confirm the listener runs after commit, event publication completion/failure, trace ID across async, and context propagation. Do not use this result as a substitute for checking the counter.
8. **Apply one minimal change**, re-run the exact same test case, and prove the counter increments when the event is published, the exporter shows the series, and the dashboard query returns expected results.
9. **Regression testing:** ensure HTTP/JVM metrics still appear, listeners behave properly, metrics are not duplicated, business IDs are not placed in metric tags, and management endpoints remain secured.

### Investigation Sheet Template

| Check Point | Evidence | Result |
| --- | --- | --- |
| Version supports event metrics | Dependency tree and matching version docs | Not checked |
| Event actually published | Request ID, log, code path, pod | Not checked |
| `orders` module present at runtime | Module graph or Modulith Actuator | Not checked |
| `MeterRegistry` has `module.events.published` | Meter/counter list before and after event | Not checked |
| Actuator returns counter | HTTP response and meter name | Not checked |
| Prometheus/exporter returns series | Raw metrics and scrape target | Not checked |
| Dashboard queries properly | Query, labels, time range | Not checked |
| Listener completed or failed | Registry status/trace/log | Not checked |
| Effect of change | Counter delta, errors, and regression test | Not checked |

Do not fill fabricated numbers into the sheet: every conclusion must cite inspected logs/metrics/traces. If a data source is inaccessible, mark **Not checked** and explain the limitation.

### Completion Criteria

Learners should be able to distinguish **counter not created** from **counter created but not exported/ingested**, explain why an event with a completed listener can still lack a dashboard metric, and prove the root cause with evidence gathered from the **same build and same instance**. A solution meets requirements when the event counter increments at runtime and displays accurately in the monitoring system without disrupting event logic, transactions, tracing, or application module boundaries.

## References

- [Spring Modulith — Production-ready Features (2.2)](https://docs.spring.io/spring-modulith/reference/production-ready.html): `module.events.published` counters, customizers, Actuator, and observability.
- [Spring Modulith — Production-ready Features (1.4)](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): artifact names and support in the 1.4 line.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, publication registry, and replay.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, meter registries, and exporters.
- [Spring Boot — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint enablement/exposure and security.
- [Spring Blog — Spring Modulith 1.4 released](https://spring.io/blog/2025/05/28/spring-modulith-1-4-1-3-6-and-1-2-13-released/): introduction of event counters into observability.

When an event metric does not appear, the **first point of investigation** is which data is missing and where it drops in the pipeline. Combining the module graph, event source, Micrometer/Actuator, tracing, and publication status clarifies whether the fault lies in **instrumentation**, **export**, **querying**, or **event execution**, enabling you to fix the true root cause and continue verifying modular architecture in production.
