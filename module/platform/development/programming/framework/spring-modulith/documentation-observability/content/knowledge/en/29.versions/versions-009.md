# Running Telemetry Tests Before Upgrading

When upgrading **Spring Boot**, **Spring Modulith**, or the **Micrometer** ecosystem, an application may continue processing orders, publishing events, and returning HTTP 200 while operational observability silently changes: metric names or labels differ from before, modules are no longer recognized as expected, traces lose links between publishers and asynchronous listeners, or Actuator endpoints fail to export data to collectors. These regressions are often discovered only after release—precisely when operations needs telemetry to investigate an incident.

In the **Versions** chapter, the lesson **"Running Telemetry Tests Before Upgrading"** teaches how to establish a baseline, build regression tests, and define acceptance gates for a **Spring Modulith Documentation & Observability** application. The focus covers application module boundaries, the module graph, Actuator, event metrics, tracing, context propagation, and event processing state. This tests **runtime observability**, complementing business unit and integration tests.

## 1. Which Telemetry Must Stay Stable?

**Telemetry** is the data that tells operators what the system is doing: metrics, traces, logs, and state metadata. A successful upgrade must verify two independent layers:

1. **Business behavior:** APIs, transactions, events, listeners, and data remain accurate.
2. **Observability:** the signals used to inspect that behavior continue to be generated, collected, correlated, and interpreted accurately.

| Evidence type | Example in Spring Modulith | Upgrade risk |
| --- | --- | --- |
| Module structure | `ApplicationModules`, `verify()`, module graph, named interfaces | Package detection or dependency rule changes alter the graph |
| Actuator | `/actuator/health`, `/actuator/metrics`, `/actuator/modulith` if present | Endpoint unregistered, path changed, or access blocked |
| Metrics | JVM/HTTP counters; `module.events.published` on supported versions | Metric uncreated, renamed/retagged, missing from registry or exporter |
| Tracing | HTTP spans, module interaction spans, listener spans | Missing tracing bridge, sampling/export loss, span starts a detached root trace |
| Async context | Observation, trace ID, MDC across executors | Parent context lost across thread switch or trace ID leaks between tasks |
| Event processing | Publish, commit, listener completion, failure, retry | Publish counter rises while listeners fail to complete |
| Operations | Dashboards, alerts, scrape targets, retention | Live series exist yet queries/labels no longer match |

**Do not conflate signals.** `module.events.published` reflects instrumented event publication; it **does not prove** an `@ApplicationModuleListener` succeeded. The module graph describes **static dependencies**, whereas a trace depicts **one observed execution path**. Absence of a trace may stem from sampling and is insufficient to claim an event never fired.

## 2. Defining Upgrade Scope and Reference Baseline

Before running tests, record:

| Group | Before upgrade | Target release |
| --- | --- | --- |
| Spring Boot / Spring Framework | Actual running version and patch level | Target version |
| Spring Modulith | Active BOM and starters/artifacts | Target BOM and starters/artifacts |
| Java / build | JDK, Maven/Gradle, compiler target | Target JDK/toolchain and build setup |
| Micrometer | Core/Observation/Tracing bridge, registry | BOM-managed versions after upgrade |
| Tracing | OpenTelemetry or Brave, exporter/collector | Target bridge, exporter, and endpoint |
| Actuator | Port, base path, exposure, security | Properties and policies to apply |
| Async | `@Async` executor, task decorator, queue size | Post-upgrade executor/context propagation |
| Event publication | Registry backend, DB schema, retry policy | Storage, migrations, and recovery behavior |
| Deployment | Container/JVM flags, replicas, scrape labels | Image, profile, service discovery, dashboards |

Compare only across **identical use cases, identical datasets, and identical observation points**. Changing business code, thread pools, and databases simultaneously makes it nearly impossible to isolate where telemetry differences originated.

For each run, keep a concise manifest:

```yaml
experiment:
  commit: "<commit-id>"
  environment: "staging"
  application: "shop"
  springBoot: "<observed-version>"
  springModulith: "<observed-version>"
  java: "<observed-version>"
  tracingBridge: "<otel-or-brave>"
  samplingProbability: 1.0
  eventStore: "<jdbc-jpa-or-other>"
  collector: "<actual-target>"
  testRun: "<run-id>"
```

Values inside `<...>` are placeholders for the test environment. These are **not** pre-recorded measurements. A 100% sampling rate applies only to **small, controlled test traffic**; never copy it to production without evaluating cost.

### Checking Version Compatibility

Spring Boot, Spring Framework, Spring Modulith, Micrometer, and tracing bridges must be managed via BOMs/dependencies **compatible with the target release**. Never bump only the Modulith version while forcing transitive dependencies back to old versions to silence build errors.

Before proceeding, consult release-specific documentation:

- Minimum Java baseline and Spring Framework version of the target Spring Boot release.
- Observability/Insight starters, module Actuator, event publication, and artifact names supported by both the current and target Modulith lines.
- Changes to APIs, auto-configuration, management properties, metric tags, Micrometer Tracing bridges, and exporters.
- Event Publication Registry schema changes (if using durable storage), migration tooling, and startup resubmission policies.

Some automatic event counters were introduced starting in **Spring Modulith 1.4**; do not write a test demanding those metrics on an older baseline and declare the old release broken. Conversely, if the baseline emitted a meter and the target release also claims support, losing that meter is a **regression** requiring explanation.

## 3. Designing the Application Telemetry Contract

Not every span name or tag is a guaranteed stable API. Establish a **telemetry contract** at the level operations actually depends on:

| Must preserve | Example criterion | Severity |
| --- | --- | --- |
| Health/metrics availability | Management endpoints respond properly over authorized paths | Mandatory |
| Module recognition | `orders`, `inventory`, `notifications`, and boundaries accurate | Mandatory |
| Measurable event publishing | Appropriate counter increments after emitting `OrderConfirmed` | Mandatory if supported by release |
| Observable listener outcomes | Logs/metrics/status reflect success, failure, and retries | Mandatory when async events exist |
| Linked traces | Correlation between HTTP request and listener where propagation is required | Mandatory for context tests |
| Stable dashboard labels | Low-cardinality names and labels for alerts remain queryable | Mandatory or migrated |
| Span granularity | May evolve provided operational questions remain answerable | As needed |

Metric or span renames may be intentional framework changes. Even then, **migrate dashboards/alerts and test queries before shifting traffic**, rather than treating a green build as sufficient.

Agree on technical thresholds upfront: availability of critical endpoints, event count deltas, maximum trace ingestion delay, trace correlation rate, listener success rate, and instrumentation CPU/latency overhead budgets. Never draw conclusions about small percentage shifts from tiny sample counts.

## 4. Capturing a Baseline While the Old Version Still Runs

A baseline run must be reproducible and traceable to a build:

1. Deploy the old version to staging with matching test infrastructure (database, collector, registry, reverse proxy) and isolated test traffic.
2. Execute a deterministic scenario suite: health check, API call, order creation, event publication, successful listener handling, and controlled listener failure.
3. Verify the module graph and static constraints; archive generated documentation.
4. Save **meter names, tags, pre/post-event values**, raw exporter output, and Actuator configuration.
5. Save sample traces with IDs, service/module names, parent-child/links, and durations; record sampling/collector configuration.
6. Save publication state before and after listener execution; where supported, run a retry/restart case in test.
7. Save active dashboard/alert queries and their baseline results.

Do not save only dashboard screenshots. Retain **raw metrics**, redacted traces, test configuration, and artifact versions. A panel screenshot cannot diagnose a tag rename or ingestion failure.

### Three-Module Context Illustration

```mermaid
flowchart LR
    H["HTTP POST /orders"] --> O["orders.OrderService"]
    O --> I["inventory.InventoryOperations"]
    O --> E["publish OrderConfirmed"]
    E --> N["@ApplicationModuleListener notifications"]
    O -.-> OBS["Micrometer Observation"]
    E -.-> MET["Event meter"]
    N -.-> TR["Trace + handler status"]
    OBS --> X["Collector / dashboard"]
    MET --> X
    TR --> X
```

In applications using `@ApplicationModuleListener`, listeners run asynchronously after commit in a separate transaction. Thus the HTTP request may finish before the listener; benchmarks must separate **API completion** from **event handling completion**.

## 5. Testing Module Structure Before and After Upgrading

Spring Modulith provides `ApplicationModules` to detect modules and verify boundaries. Run this check on **both baseline and candidate**:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);
        modules.verify();
    }
}
```

If the project uses `@ApplicationModule(allowedDependencies=...)`, named interfaces, or custom module detection, `verify()` also catches violations against those rules. It **does not test runtime metrics**, so this is only the first step.

Generate the module graph via `Documenter` in a dedicated test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {
    @Test
    void generateModuleDiagram() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeModulesAsPlantUml();
    }
}
```

Compare the **module list and meaningful dependency edges**, not raw bytes of generated PlantUML files: print order, comments, or formatting can change across versions without altering architecture. If a new module appears or an old module disappears from the graph, investigate packages/discovery and API changes before proceeding.

## 6. Testing Actuator and Export Pipelines

Seeing a meter inside the JVM is **not enough** to prove the monitoring system can read it. Verify each hop in sequence:

```mermaid
flowchart TD
    A["Spring Modulith / Micrometer"] --> B["MeterRegistry"]
    B --> C["Actuator metrics / Prometheus endpoint"]
    C --> D["Proxy + network + authorization"]
    D --> E["Scrape / collector"]
    E --> F["Metrics backend"]
    F --> G["Dashboard / alert"]
```

Example queries in an authorized local environment:

```bash
curl -fsS http://localhost:8080/actuator/health
curl -fsS http://localhost:8080/actuator/metrics
curl -fsS http://localhost:8080/actuator/metrics/module.events.published
curl -fsS http://localhost:8080/actuator/prometheus
```

These URLs are **examples**. If management port, base path, or security are customized, use your actual addresses. `/actuator/prometheus` exists only when the Prometheus registry is present and the endpoint is enabled/exposed. Never expose sensitive endpoints publicly just to run a test.

Suggested result classification:

| Result | Layer to investigate |
| --- | --- |
| `/actuator/health` unreachable | Deployment, management path/port, proxy, security |
| `metrics` works, event meter missing | Version, Modulith observability, event source, registry |
| `metrics` has event meter, `prometheus` missing | Prometheus registry, exporter, filters, endpoint |
| Raw exporter works, dashboard blank | Scrape target, metric relabeling, label queries, time window |
| Counter appears on only one pod | Which pod received the event, instance labels, aggregation scope |

If using OTLP tracing, add an **exporter/collector connectivity** test independent of Prometheus checks: working metrics do not prove the trace pipeline works. Every check must identify **pod/instance and build ID**, avoiding sending an event to one pod while reading metrics from another.

## 7. Runtime Event Counter Smoke Test

### 7.1. Triggering the Real Event Publication Point

A telemetry test must emit a **real Spring application event** inside a Modulith-recognized module. Instantiating an `OrderConfirmed` object is not enough; it must pass through `ApplicationEventPublisher.publishEvent(...)` or an equivalent framework-supported publication path.

Example event contract and business service in `orders`:

```java
// Package: com.acme.shop.orders
public record OrderConfirmed(java.util.UUID orderId) {}
```

```java
// Package: com.acme.shop.orders
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    public OrderService(ApplicationEventPublisher events, OrderRepository orders) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void confirm(UUID id) {
        orders.markConfirmed(id);
        events.publishEvent(new OrderConfirmed(id));
    }
}
```

`OrderRepository` is an **illustrative** abstraction requiring a real implementation and transaction manager to run. Tests should call `OrderService.confirm()` rather than publishing directly from a test class outside the application module: the publication site can affect how Modulith identifies the **source module**.

### 7.2. Measuring Counter Delta Without Hardcoding Totals

Assuming the version/instrumentation **supports** the `module.events.published` counter, you can test against `MeterRegistry`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import com.acme.shop.orders.OrderService;

@SpringBootTest
class EventMetricSmokeTest {
    @Autowired OrderService orderService;
    @Autowired MeterRegistry registry;

    private double totalPublished() {
        return registry.find("module.events.published")
                .counters().stream()
                .mapToDouble(Counter::count)
                .sum();
    }

    @Test
    void publishesAnObservableEvent() {
        double before = totalPublished();
        UUID knownOrderId = insertTestOrderAndReturnId();

        orderService.confirm(knownOrderId);

        double after = totalPublished();
        assertThat(after).isGreaterThan(before);
    }

    private UUID insertTestOrderAndReturnId() {
        // Use the project's test fixture/DB to create a valid order.
        throw new UnsupportedOperationException("Implement in test fixture");
    }
}
```

This is a **test skeleton requiring fixtures**; it will not run as-is until order creation is implemented. If `confirm()` publishes the event after another async step, wait with a bounded condition rather than reading the counter immediately. If the test shares an environment with background traffic, total counter comparisons can become noisy; use an isolated environment, tag filters, or dedicated test data.

The pass criterion is **post-test counter greater than pre-test counter** with zero exceptions or business errors. An upgrade may rename meters or tags: update the test to the **target version's telemetry contract** and confirm dashboards/alerts migrated; never silently delete assertions.

**Why not assert the count is always 1?** Because the registry may record startup events, events from other tests, multiple event types, or counters retained from previous invocations. Comparing deltas with isolated workloads reduces test flakiness.

### 7.3. Verifying Raw Metrics and the Monitoring System

Read the counter via Actuator after the same event:

```bash
curl -fsS http://localhost:8080/actuator/metrics/module.events.published
```

With Prometheus, the converted counter name typically looks like `module_events_published_total`, though you must read the **actual names and labels from `/actuator/prometheus`**. Sample aggregate query:

```promql
sum(increase(module_events_published_total[5m]))
```

In a test emitting a single event, scrape intervals and query window size can make `rate` appear near zero or lack sufficient samples. Verify the **counter value at the source** before concluding events are unmeasured. Do not guess label names from Micrometer dots once an exporter has normalized them.

## 8. Testing Cross-Module Tracing

For a business path `HTTP → orders → inventory → notifications`, distinguish two execution models:

- **Synchronous Java call** `orders → inventory` usually runs in the same JVM/thread; a module-level span can capture this boundary if instrumented.
- **Async event handler** `notifications` may execute after commit in a new transaction; linking its trace to the publisher requires proper context capture/restoration.

### Defining Expected Traces by Business Flow Without Coupling to Arbitrary Span Names

```text
Sampled trace, illustrative:
  HTTP POST /orders/{id}/confirm
    orders: confirm
      inventory: reserve
      event: OrderConfirmed
        notifications: on(OrderConfirmed)   [correlated]
```

Specific names and nesting are **illustrative**, not span names guaranteed across every Spring Modulith release. In a real tracing backend, verify:

1. The request has a root/server span and trace ID.
2. For an instrumented cross-module call, module/operation metadata explains the execution path.
3. The async listener produces useful spans/observations; when propagation succeeds, causal linkage to the source request remains traceable.
4. When intentionally injecting a fault, error status/exceptions appear accurately in traces or correlated logs.
5. For events replayed after restart, a **durable event ID** locates attempts even when a new span sits outside the original trace.

**Sampling:** a missing trace can result from sampling or a stalled exporter. In small tests, enable a high sampling probability, confirm the collector receives spans, and verify sample counts before concluding instrumentation is missing.

## 9. Testing Context Propagation Across Executors

A Spring Framework/Micrometer upgrade can change how `@Async` selects executors or propagates context across thread pools. `ContextPropagatingTaskDecorator` (Spring Framework 6.1+) propagates `ThreadLocal` values backed by registered Micrometer Context Propagation accessors:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncTelemetryConfiguration {
    @Bean("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-async-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

**Important:** tests must confirm `@ApplicationModuleListener` actually uses the decorated executor. If the application defines an `AsyncConfigurer`, multiple `TaskExecutor` beans, or an explicitly named executor, the `taskExecutor` bean above may not be the one invoked. Some Spring Boot versions support property-driven automatic propagation; enable one clear mechanism and verify with traces/tests rather than assuming.

### Capture/Restore Probe on the Executor

A focused test confirms the active Observation reaches the worker task:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@SpringBootTest
class AsyncContextSmokeTest {
    @Autowired ObservationRegistry observationRegistry;
    @Autowired @Qualifier("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor;

    @Test
    void currentObservationReachesWorker() throws Exception {
        Observation parent = Observation.start(
                "telemetry.upgrade.probe", observationRegistry);
        try (Observation.Scope ignored = parent.openScope()) {
            var seen = new CompletableFuture<Observation>();
            taskExecutor.execute(() ->
                seen.complete(observationRegistry.getCurrentObservation()));

            assertThat(seen.get(5, TimeUnit.SECONDS))
                .isSameAs(parent);
        } finally {
            parent.stop();
        }
    }
}
```

This probe confirms **in-memory current Observation** across the executor boundary; it does not prove traces export or that live listeners use that executor. Pair it with an integration test publishing an event through a transaction, awaiting listener completion with a timeout, and inspecting traces/correlation in the collector. Never require `isSameAs(parent)` for **post-restart event replays**, where the original parent Observation no longer exists.

To detect context leakage, submit **two consecutive tasks to the same worker**, each with a distinct correlation ID, verify values inside each task, and verify scope restoration on completion. Never use `InheritableThreadLocal` to copy trace context into a thread pool without proper cleanup.

## 10. Testing the Event Publication Registry and Retries

A reliable operational system must observe **event handling outcomes** alongside event emission. With `@ApplicationModuleListener`, handlers run asynchronously after commit in separate transactions. If the app uses a durable Event Publication Registry, test **publication recording**, **listener completion**, **failure**, and **resubmission**.

| Test case | Action | Expected evidence |
| --- | --- | --- |
| Happy path | Publish inside transaction and commit | Publish counter rises (if supported), listener completes, publication marked accordingly |
| Transaction rollback | Publish then intentionally roll back | `AFTER_COMMIT` listener does not run as on commit |
| Listener failure | Simulate exception inside handler | Error logged/traced, publication remains actionable per policy and not falsely marked completed |
| Retry | Fail handler once, then reprocess | Distinct attempt observed, final state completes, no duplicate side effects |
| Restart/replay | Stop before completion, boot candidate, trigger configured resubmission | Publication remains recoverable and event ID links attempts |
| Async queue full | Generate controlled load exceeding executor capacity | Errors/rejections observed; queue rejections not misread as lost event metrics |

Different Spring Modulith versions vary in APIs, publication status names, and automatic resubmission options. Read documentation for the **running version**, verify storage schemas, and never assume automatic replay on restart is enabled by default. **The Event Publication Registry does not persist arbitrary `ThreadLocal` values or current Observations across restarts.** Use durable event IDs or business correlation IDs rather than using trace IDs as idempotency keys.

A listener can send an email successfully yet crash before marking the publication completed. On restart, the side effect may execute again. Upgrade tests must verify **idempotency** independently of traces and metrics; complete traces do not guarantee exactly-once delivery.

## 11. Pre-Upgrade Telemetry Test Matrix

Do not test only one happy path. Run the matrix below on both **baseline and candidate** using equivalent datasets:

| ID | Category | Scenario | Required outcome |
| --- | --- | --- | --- |
| T01 | Module | Detect modules and run `verify()` | Valid boundaries; any graph differences explained |
| T02 | Actuator | Health and metrics endpoints | Reachable over authorized management path; valid payload structure |
| T03 | Metrics | HTTP/JVM metrics present | Registry and export pipeline functioning |
| T04 | Event metric | Emit one event from `orders` | Counter increments on supported versions; accurate module/type |
| T05 | Event metric | Emit multiple events and query the target instance | No dropped counts or unexpected duplication; isolated from other pods |
| T06 | Tracing | HTTP request through synchronous modules | Traces/spans and module correlation match sampling |
| T07 | Async | Post-commit event enters listener | Traces/logs/context properly linked; listener completes |
| T08 | Async cleanup | Two events with distinct correlations on same worker | Zero context leakage from previous task |
| T09 | Transaction | Roll back publisher transaction | `AFTER_COMMIT` listener does not execute as on commit |
| T10 | Recovery | Handler throws then retries/replays | Publications/attempts visible; zero duplicate side effects |
| T11 | Export | Query raw Prometheus/OTLP and backend | Data reaches expected collector; labels/queries still work |
| T12 | Operations | Representative dashboards/alerts | Signals render and evaluate properly in test |
| T13 | Performance | Measure CPU, allocation, p95/p99 under identical load | Overhead within agreed budget |
| T14 | Security | Audit span attributes, metric tags, management endpoints | Zero secrets/PII leaked; cardinality bounded; access controls enforced |

For `T07` and `T10`, use **bounded timeouts** instead of fixed `Thread.sleep()`. Save results with timestamps, build IDs, instance identifiers, trace/event IDs, sampling configuration, and registry versions so others can reproduce them.

Not every application uses durable event publications or Prometheus. If a test does not apply, mark it **N/A with justification** and substitute an equivalent test for your actual backend; never mark PASS for unmeasured items.

## 12. Comparing Results, Identifying Regressions, and Release Gates

### 12.1. Classifying Telemetry Differences

| Difference | When acceptable | Action |
| --- | --- | --- |
| PlantUML formatting changed, modules/dependencies intact | When graph semantics are unchanged | Record formatting diff |
| Metric name/tag changed across versions | When mapping, queries, and alert migrations are verified | Update contract/dashboards in lockstep with release |
| Event counter vanishes in candidate despite feature support | Never acceptable without valid cause | Investigate dependencies/instrumentation |
| Sampling reduces trace volume while metrics remain complete | Only when intentional and sufficient for investigation | Document policy, verify collector and trace ratio |
| Listener loses correlation after executor change | Unacceptable if use case requires linked traces | Fix propagation and add regression test |
| Registry migration loses pending publications | Unacceptable when durable processing is required | Inspect schema, migrations, backups, and recovery |
| p95/p99 exceeds overhead budget | Unacceptable if impacting SLOs | Profile instrumentation, exporter, and sampling |
| Dashboard blank while raw metrics exist | Only until updated dashboard ships before traffic shift | Update queries/datasources/labels |

### 12.2. Evidence-Based Comparison Report

Maintain a results table covering each check:

| Criterion | Baseline | Candidate | Decision |
| --- | --- | --- | --- |
| Module count and valid edges | Not yet measured | Not yet measured | Not yet evaluated |
| HTTP/JVM meters | Not yet measured | Not yet measured | Not yet evaluated |
| Event publish counter delta | Not yet measured | Not yet measured | Not yet evaluated |
| Trace/correlation after async | Not yet measured | Not yet measured | Not yet evaluated |
| Publication retry/recovery | Not yet measured | Not yet measured | Not yet evaluated |
| Dashboards and alerts | Not yet measured | Not yet measured | Not yet evaluated |
| p95 latency / CPU overhead | Not yet measured | Not yet measured | Not yet evaluated |

Never fabricate numbers. A "missing trace" finding is meaningful only after verifying sampling/exporter settings and confirming the exact same flow produced traces on the baseline. A "missing metric" finding must specify whether it is absent in **`MeterRegistry`**, **Actuator**, the **exporter**, or the **dashboard**.

Release gates to promote the upgrade:

1. **Module boundaries:** architecture tests pass; all graph changes reviewed.
2. **Core telemetry:** at least health/metrics and essential events/traces work on candidate.
3. **Event correctness:** no lost listener completions or publication/recovery failures; business correctness and idempotency hold.
4. **Propagation:** for tested async events, context/correlation allows lookup by request or event ID with zero thread-pool leakage.
5. **Observability pipeline:** metrics and traces reach the backend; dashboards/alerts use accurate names and labels.
6. **Performance & security:** overhead stays within budget, no cardinality explosion, and no sensitive data leaks.

If any gate fails, preserve logs and raw artifacts, identify the failing layer, and fix it at the source. Never work around failures by disabling tracing, deleting assertions, or relaxing Actuator security.

## 13. Troubleshooting Common Upgrade Issues

### 13.1. Green Build Yet `module.events.published` Disappears

Confirm both versions support the feature. If so, check starter/observability artifacts in the runtime dependency tree, module discovery, the `publishEvent` call site, registry, and `MeterFilter` beans. Trigger a controlled event on **the exact target instance** and inspect `MeterRegistry` before checking the exporter. Never create a synthetic counter with the same name just to make tests pass.

### 13.2. Counter Appears in Actuator Yet Missing in Prometheus

Check `micrometer-registry-prometheus`, endpoint exposure, management port, TLS/auth, scrape targets, and metric relabeling. Dotted Micrometer names typically convert to underscored Prometheus names with a `_total` suffix. Inspect raw exporter names/labels before editing PromQL.

### 13.3. Listener Runs Yet Traces Split into Two Roots

Identify the actual executor in use, inspect `ContextPropagatingTaskDecorator` (or equivalent propagation mechanism), and verify `ThreadLocalAccessor` registration. Check whether an Observation is still active **at task scheduling time**, not merely at HTTP request entry. If events replay after restart, correlate via event ID or span links by design rather than expecting the old current span to remain alive.

### 13.4. Post-Upgrade Publication Count Differs from Publish Count

Check listener counts, transaction commit timing, rollbacks, failures/retries, registry persistence behavior, and completion criteria. One event with multiple listeners can create multiple publication records. The publish counter is not the completed publication count. Test both retries and idempotent side effects before concluding data loss.

### 13.5. Dashboards Change Behavior After Exporter Upgrade

Check datasources, labels, job/instance names, resource attribute changes such as `service.name`, and retention windows. If metric semantics changed, update **alert expressions, thresholds, and runbooks** alongside chart queries.

### 13.6. Flaky Tests in CI

Common culprits: shared environments with noisy traffic, uningested fake collectors, low tracing sampling, async tests asserting before commit/handler completion, automatic test-transaction rollbacks, or cold JVMs. Fix with isolated test data, bounded timeouts, controlled environments, event ID tracking, and separating unit/integration tests from end-to-end exporter checks. Never use `sleep(5000)` instead of observable wait conditions.

## 14. Comprehensive Capstone Exercise

### Prompt

The `shop` application uses Spring Modulith with three modules: `orders`, `inventory`, and `notifications`. The team is preparing to upgrade Spring Boot and Spring Modulith. Currently dashboards display event publication metrics, HTTP traces, and async listener tracking. Build a **telemetry regression suite** to catch discrepancies between the old and candidate releases before approving deployment.

### Steps

1. **Create manifest:** record commit, JDK, BOMs, starters, `MeterRegistry`, tracing bridge, exporter, event registry, sampling, port, and Actuator auth mechanism.
2. **Capture baseline:** from the old build, generate the module graph, capture raw `/actuator/metrics`, exporter output, a use-case trace, and correlated logs.
3. **Write structure tests:** run `ApplicationModules.verify()`; explain every dependency edge across the three modules.
4. **Write event tests:** emit a valid event via `orders`'s public service and assert the counter delta without equating listener completion to publish count.
5. **Write async tests:** add an `@ApplicationModuleListener` and verify traces/correlation, worker threads, and separate post-commit transactions, including a context cleanup test.
6. **Test failures/retries:** roll back the publisher, fail the listener once, and replay via the registry when configured; verify attempts, event IDs, and idempotency.
7. **Test export pipeline:** verify Actuator and backend receive meters/traces; run at least one existing dashboard query.
8. **Upgrade in a test branch:** keep test data and workloads identical, re-run the entire suite, and populate the comparison table.
9. **Analyze diffs:** classify expected API/metric/trace changes, true regressions, alert impacts, and remediation steps.
10. **Make gate decision:** publish PASS/FAIL/N/A per criterion with links to logs/metrics/traces and recommend approve or block rollout.

### Minimum Deliverables

| Artifact | Contents |
| --- | --- |
| Version manifest | Telemetry-related versions and settings across both builds |
| Module graph | Before/after module structure and dependency edge analysis |
| Regression tests | Structure, event counter, async context, and publication/retry tests |
| Raw telemetry | Sanitized Actuator/Prometheus/trace samples |
| Dashboard/alert checks | Verified queries working on the candidate build |
| Comparison report | Measurements and evidence for T01–T14 |
| Release decision | Gate pass/fail status, residual risks, and rollback plan |

**Completion criteria:** learners can use a single telemetry suite to answer both **"does the application still process correctly?"** and **"can operators still see it clearly?"** An upgrade is ready for release only when event flows, publication states, module graphs, metrics, traces, and context propagation are verified—or approved changes are measured and dashboards/alerts migrated accordingly.

## Version Cross-Reference Resources

- [Spring Modulith — Reference Documentation](https://docs.spring.io/spring-modulith/reference/): module model, events, observability, and documentation tooling.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, Actuator, and version-specific event metrics.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and the Event Publication Registry.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, tracing, and context propagation.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): meter registries, Actuator metrics, and exporters.
- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): capturing/restoring `ThreadLocal` context across thread boundaries.

In multi-module systems, **running telemetry tests before upgrading** ensures version changes never blind operations to faults or inter-module interactions. Maintaining a baseline, tracing an event end-to-end, and verifying the full path from `MeterRegistry` to dashboards turns a Spring Modulith upgrade into an evidence-based, auditable, and reversible decision.
