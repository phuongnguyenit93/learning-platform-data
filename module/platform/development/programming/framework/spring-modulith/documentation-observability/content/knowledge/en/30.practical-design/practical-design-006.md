# Designing a Graph Endpoint for Operations

## 1. Goal: From Module Diagram to an Interface Usable at Runtime

Spring Modulith helps structure a Spring Boot application into **application modules** with controlled APIs and dependencies. During architectural checks, we want to know whether `orders` is permitted to call `payments`; during operations, we also need to know whether events from `orders` to `notifications` are slowing down, failing, or backing up.

A module diagram generated at build time answers **"how was the application designed?"**. Metrics, traces, and the Event Publication Registry reflect **"how did interaction paths behave over a given time window?"**. A **graph endpoint for operations** is a machine-readable API contract exposing *module structure and relationships*, ready to combine with runtime data to visualize the graph and investigate incidents.

In the **Practical Design** chapter of module **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, we design this endpoint with an explicit, versioned, access-controlled contract that integrates cleanly with Actuator/Prometheus/tracing without altering boundaries between application modules.

**After this lesson, you will be able to:**

1. Distinguish which nodes/edges come from the Spring Modulith model and which measurements come from runtime.
2. Design a JSON contract for the graph; understand the roles of `generatedAt`, `buildId`, `kind`, `source`, and `window`.
3. Generate the graph at build or startup time and expose it via a read-only **custom Actuator endpoint**.
4. Combine the graph with event metrics, HTTP metrics, traces, and context propagation for operations.
5. Constrain security, sensitive data, cardinality, and load impact from the graph endpoint.
6. Test graph correctness, access permissions, data freshness, and degraded behavior when telemetry is unavailable.

### 1.1. Practical Scenario

The `order-platform` application consists of three application modules:

- `orders`: manages orders; publishes `OrderPaid` after a payment transaction is recorded.
- `payments`: provides business APIs to verify/query payments.
- `notifications`: receives `OrderPaid` events to notify customers.

A developer can read the package/module graph to understand dependencies. Operators also need to see whether `notifications` listeners are keeping up with publications, the error rate over the last 5 minutes, and trace durations between publisher and listener.

```mermaid
flowchart LR
    subgraph app["order-platform: architecture graph"]
        orders["orders"]
        payments["payments"]
        notifications["notifications"]
        orders -->|"API dependency"| payments
        orders -.->|"OrderPaid event contract"| notifications
    end
    notifications -->|"HTTP outbound"| provider["Notification provider"]
    runtime["Metrics / traces / event registry"] -.->|"Runtime state layer"| orders
    runtime -.-> notifications
    graph["GET /actuator/modulegraph"] -.->|"Build version structure"| app
    dashboard["Operations UI"] --> graph
    dashboard --> prometheus["Prometheus"]
    dashboard --> tracing["Tracing backend"]
```

The edges above are **illustrative assumptions for this system**; do not claim Spring Modulith automatically discovers a publisher–subscriber edge merely because an event is sent via `ApplicationEventPublisher`. The `orders → payments` edge can be derived from static module dependencies; the `orders → notifications` event edge must be derived from an appropriate source (event metadata/catalog, registry, or explicit instrumentation). Never mark an edge as "observed in the last 5 minutes" based solely on the static graph.

## 2. Distinguish the Static Graph from the Operational Graph

### 2.1. Nodes, Edges, and Data Provenance

| Element | Definition | Appropriate Source | What Cannot Be Concluded |
| --- | --- | --- | --- |
| `module node` | An application module with a stable ID | Spring Modulith `ApplicationModules` | That the module is "healthy" merely because it exists in the model |
| `dependency edge` | A has a framework-analyzed source dependency on B | Module model / build verification | That interactions between A and B are actively running at runtime |
| `event edge` | A publishes an event consumed by B | Explicit event contract or instrumentation | That every event was processed successfully |
| `observed interaction` | An actual interaction measured within a time window | Micrometer counters/timers or spans | That all interactions were observed if sampling/filtering is active |
| `publication backlog` | Incomplete publications for a specific listener | Event Publication Registry with durable storage | That backlog is 0 solely from published-event counts |
| `health/status` | Operational inference from defined signals and thresholds | SLOs, metrics, backlog, health checks | Exact equivalence to default `/actuator/health` semantics |

**Module ID is the primary key:** use `orders`, `payments`, and `notifications` consistently across build artifacts, metric tags, and the UI. Never use arbitrary display labels like "Orders Department" as keys, because UI localization changes would break linkage to recorded metrics.

Spring Modulith analyzes application modules by package structure and module configuration. Certain relationships—such as two modules depending on the same external library—**are not necessarily an edge between two application modules**. Do not fabricate edges by guessing from package names or HTTP URLs.

### 2.2. Two Layers and Three Freshness States

A practical design keeps two layers independent:

1. **Architecture snapshot**: generated alongside the build version, defining module nodes and dependency edges. Usually changes only on deploy.
2. **Runtime overlay**: measures a recent window (e.g., 5 minutes); contains request count, error rate, latency, pending publications, and collection timestamp. Changes continuously.

Include **data-state metadata**: `observed` (measurements present), `no_data` (no data yet), `stale` (outdated data), `unsupported` (not instrumented). Do not label all sample-less cases as `healthy` or `0`. For example, 0 errors across 0 requests in 5 minutes **does not prove** the system is healthy.

The static graph should have an independent loading path: if Prometheus loses connectivity, operators can still view expected modules and dependencies. The runtime overlay may be absent, but should clearly state why.

### 2.3. Choose Where to Expose the Graph

| Option | Pros | Limitations | When to Use |
| --- | --- | --- | --- |
| **Build artifact** `module-graph.json` | Immutable per build, testable in CI | Must package artifact in deploy; no runtime state on its own | Source of truth for architecture |
| **Custom Actuator endpoint** `/actuator/modulegraph` | Shares management port, readable by ops tooling | Must implement endpoint, security, and exposure controls | App wants to self-serve its graph |
| **Protected internal REST endpoint** `/internal/ops/module-graph` | Explicit URL versioning, content negotiation, caching | Extra route and security to operate | Need a separate API contract outside Actuator |
| **Standalone Graph UI** | Visually combines architecture + metrics + traces | Depends on backends and refresh policy | Multi-app / multi-environment dashboards |

Some Spring Modulith versions and dependency combinations include Actuator integration to expose application module metadata. **Check the actual endpoint provided by your version before building a custom one.** The example below uses a **custom endpoint with ID `modulegraph`**; this name is chosen by this exercise, **not guaranteed built-in by Spring Modulith**.

Do not assign every application module a separate HTTP port. The graph is an operational API at the application boundary, not a replacement for dependency injection or in-process events with network calls.

## 3. Design the Graph Endpoint JSON Contract

### 3.1. Contract for the Architecture Snapshot

Define a versioned JSON document so clients do not have to scrape PlantUML or guess package names:

```json
{
  "schemaVersion": "1.0",
  "application": "order-platform",
  "buildId": "2026.11.27-7f31d2a",
  "generatedAt": "2026-11-27T03:00:00Z",
  "nodes": [
    {
      "id": "orders",
      "displayName": "Orders",
      "packageName": "com.example.orders"
    },
    {
      "id": "payments",
      "displayName": "Payments",
      "packageName": "com.example.payments"
    },
    {
      "id": "notifications",
      "displayName": "Notifications",
      "packageName": "com.example.notifications"
    }
  ],
  "edges": [
    {
      "from": "orders",
      "to": "payments",
      "kind": "static_dependency",
      "source": "application_modules"
    },
    {
      "from": "orders",
      "to": "notifications",
      "kind": "event_contract",
      "source": "explicit_event_catalog",
      "eventType": "OrderPaid"
    }
  ]
}
```

This is an **illustrative JSON example for a hypothetical app**. The `event_contract` edge is declared from a team-maintained event catalog; **it is not automatically inferred from `ApplicationModules`**. If no reliable catalog exists yet, emit only verified `static_dependency` edges and show event interactions as a separate runtime layer.

Meaning of key fields:

| Field | Rule | Why Needed |
| --- | --- | --- |
| `schemaVersion` | Bump major on breaking structural/semantic changes | UI/automation knows how to parse |
| `application` | Stable application ID | Merge multiple services without module-name collisions |
| `buildId` | Digest or release version | Match graph against the running image |
| `generatedAt` | ISO-8601 UTC | Shows when snapshot was generated |
| `nodes[].id` | Unique within app, stable across builds | Key to join edges/metrics |
| `nodes[].packageName` | Internal info, authorized viewers only | Debug source/module mapping |
| `edges[].from/to` | Always reference existing nodes | Avoids "orphan edges" |
| `edges[].kind` | Bounded vocabulary (`static_dependency`, `event_contract`…) | Avoids mixing relationship types |
| `edges[].source` | Provenance of the relationship | Separates derived dependencies from manual catalog entries |
| `edges[].eventType` | Present for event contracts when verified | Trace producer/consumer |

**Never include in the graph:** credentials, environment variables, event payloads with customer data, private endpoint URLs, database DSNs, or CI secrets. Package names and inter-module relationships are internal architectural details, so even without secrets, the endpoint still requires access control.

When upgrading versions and renaming a module, consider `aliases`/migration mapping in the UI layer to compare graphs across releases; avoid arbitrary ID changes. Never use a per-request random UUID as a node ID.

### 3.2. Contract for the Operational Overlay

The overlay does not have to live inside the graph API itself; it is usually fetched from Prometheus and trace backends. If a controlled aggregation service is needed, use a separate contract such as:

```json
{
  "schemaVersion": "1.0",
  "application": "order-platform",
  "buildId": "2026.11.27-7f31d2a",
  "environment": "prod",
  "window": {
    "from": "2026-11-27T03:55:00Z",
    "to": "2026-11-27T04:00:00Z",
    "seconds": 300
  },
  "generatedAt": "2026-11-27T04:00:10Z",
  "edges": [
    {
      "from": "orders",
      "to": "notifications",
      "kind": "event_delivery",
      "measurements": {
        "invocations": 240,
        "errors": 3,
        "p95DurationMs": 180
      },
      "state": "observed",
      "source": "micrometer_prometheus"
    },
    {
      "from": "orders",
      "to": "payments",
      "kind": "api_call",
      "measurements": null,
      "state": "no_data",
      "source": "micrometer_prometheus"
    }
  ]
}
```

**This is synthetic sample data for illustration**, not JSON produced automatically by Spring Modulith. Clients must clearly distinguish runtime edges from static edges. In real systems, `p95DurationMs` can only be computed when **histograms/SLO buckets or an appropriate quantile source are enabled**; you cannot derive p95 from average `sum / count`. If only Timer count/sum exist, display `meanDurationMs` or an `unsupported` status for p95.

Overlay fields should include data quality (`state`), provenance (`source`), window (`from/to`), and build/environment so prod metrics from an old version are never merged onto a staging graph from a new version. `invocations=240` means 240 **listener invocations** if instrumentation defines it that way; do not assume 240 unique orders or 240 published events.

### 3.3. Evolution and Compatibility

On every release, verify that:

- There are no duplicate `node.id` values.
- Every `edge.from`/`edge.to` references an existing node.
- `kind` and `source` belong to allowed value sets.
- `buildId` matches the running artifact; `generatedAt` is validly formatted.
- The current wall-clock timestamp is not injected into the static snapshot on every API call, which would churn caches and diffs.
- Runtime data sources declare when they were measured instead of fabricating `0` on timeout.

Publish a JSON schema or a contract test for version `1.x`, even if the UI initially draws only three modules. A stable API schema supports scripting, cross-deployment diffs, and architectural checks.

## 4. Generate the Graph and Verify Boundaries with Spring Modulith

### 4.1. Source of Truth Is the Application Modules Model

In your build/test pipeline, use Spring Modulith to verify code structure:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules.of(OrderPlatformApplication.class)
                .verify();
    }
}
```

`verify()` checks framework-supported dependency rules against the application's module model. When the test fails, fix package/API/allowed-dependency structure per design rather than editing the JSON graph to hide violations.

Static documentation can be generated from `ApplicationModules` in tests or builds using Spring Modulith's documentation module, e.g., on versions providing `Documenter`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {

    @Test
    void generatesArchitectureDiagram() {
        var modules = ApplicationModules.of(OrderPlatformApplication.class);
        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml();
    }
}
```

The `org.springframework.modulith:spring-modulith-docs` dependency is usually needed only in test/tooling scope; verify output locations and `Documenter` method names against the Spring Modulith version locked in your BOM. **PlantUML diagrams are human-readable documentation**, not something to regex-parse as the sole source for a JSON endpoint.

### 4.2. Produce the JSON Snapshot Repeatably

A practical workflow:

1. `ApplicationModules.of(...).verify()` passes in CI.
2. A **build-time exporter** built against the official model API of your exact chosen version lists module IDs and dependencies; appends reviewed `event_contract` entries if available.
3. Write `module-graph.json` following schema `1.0` into deployment resources/artifacts, with `buildId` from build metadata and a fixed `generatedAt`.
4. Run a schema/consistency test comparing the artifact against current modules to block stale graphs.
5. Package it in the **same image** as the application. The runtime endpoint merely reads this snapshot instead of scanning the entire classpath on every request.

Step 2 deliberately specifies **implementing the adapter/exporter for your project's Spring Modulith version**. Detailed APIs for traversing modules and dependencies can vary; do not ship a snippet using guessed methods assuming copy-paste works across all versions. If your product already uses an official Actuator endpoint providing the metadata you need, use that standardized source rather than building a second exporter.

### 4.3. Why Not Derive the Graph from Traces?

Traces reflect paths *that were sampled* during a time interval. A rare dependency or unexecuted code path may be absent. Tail sampling, exporter failures, and retention also drop edges. Therefore, **never use tracing to prove a dependency does not exist**. Tracing is meant for highlighting observed edges and analyzing latency and errors.

Conversely, a static dependency edge does not tell you whether a partner endpoint is working; metrics, health checks, and real traces are needed to establish that. An operational graph is valuable precisely because it links both views while preserving the provenance of each datum.

## 5. Build a Read-Only Actuator Endpoint for the Graph

### 5.1. Endpoint Scope

We will expose the **build-generated, build-verified snapshot** at `GET /actuator/modulegraph`. Reading only accesses a classpath resource; it does not query a database or fetch metrics directly from the endpoint. Thus the graph still responds even if Prometheus or a collector fails.

For example, the JSON document from Section 3 is packaged into `src/main/resources/ops/module-graph.json` by the build process (or generated into build output resources). Never place access tokens or sensitive internal endpoints in this file.

Spring Boot Actuator lets you declare custom endpoints with `@Endpoint` and `@ReadOperation`:

```java
package com.example.ops;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Component;

@Component
@Endpoint(id = "modulegraph")
public class ModuleGraphEndpoint {

    public record Node(
            String id,
            String displayName,
            String packageName) {
    }

    public record Edge(
            String from,
            String to,
            String kind,
            String source,
            String eventType) {
    }

    public record Snapshot(
            String schemaVersion,
            String application,
            String buildId,
            String generatedAt,
            List<Node> nodes,
            List<Edge> edges) {
    }

    private final Snapshot snapshot;

    public ModuleGraphEndpoint(
            ObjectMapper mapper,
            @Value("classpath:ops/module-graph.json") Resource resource)
            throws IOException {

        // Read once at startup; fail fast if the file is missing.
        try (InputStream input = resource.getInputStream()) {
            this.snapshot = mapper.readValue(input, Snapshot.class);
        }
    }

    @ReadOperation
    public Snapshot graph() {
        return snapshot;
    }
}
```

The example uses Spring Boot's configured Jackson `ObjectMapper` and Java records (Java 17+). If the resource contains extra fields from a newer schema version, the app needs an explicit compatibility policy rather than silently reading a mismatched graph. This is a **custom endpoint**; it does not call Spring Modulith internal APIs to compute dependencies on the fly. Generating `module-graph.json` belongs to the build/exporter step in Section 4.

Note: `Edge.eventType` can be `null` for `static_dependency` in the Java record; you can configure Jackson to omit nulls when serializing or keep `null` as a schema-defined value. Lock down one convention and contract-test it instead of letting the frontend guess between "absent" and "null."

### 5.2. Enable Controlled Exposure

Example `application-prod.yml`:

```yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,info,prometheus,modulegraph
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

With these settings, the endpoint is reachable at `/actuator/modulegraph` **if the bean is registered and security permits it**. If the app uses a different `management.endpoints.web.base-path`, compute the URL using the actual base path. Port `8081` is an example; in Kubernetes, configure the Service, readiness probes, Prometheus targets, and network policies accordingly.

**Exposure is not authorization.** The endpoint reveals application topology/packages, so only authorized operations clients may read it. Enforce Spring Security or ingress policies per organization standards—such as an `ops.graph.read` scope, mTLS, or workload identity—and keep rules for health probes and Prometheus scrapers separate. Never disable security or expose `modulegraph` publicly just for dashboard convenience.

Example check from an authenticated operations network:

```bash
# URL/port are examples. Command may return 401/403 if unauthorized.
curl -i https://ops.example.internal/actuator/modulegraph
```

If you receive `404`, check the endpoint bean, ID `modulegraph`, exposure config, base path, and proxy routing. If you receive `401/403`, verify client identity rather than "fixing" it by opening permissions. If startup fails with `500`, verify the snapshot artifact was packaged on the classpath and parses cleanly.

### 5.3. Response Size and Freshness

The graph generally changes only per release and does not need continuous recomputation. Principles:

- Generate the snapshot **once at build time** and load it once at app startup; the result is immutable over the release's lifetime.
- Keep JSON compact and sort `nodes`/`edges` deterministically on export so diffs between two builds remain meaningful.
- Clients can cache by `buildId`, or gateways can use `ETag`/`Cache-Control` if configured; any graph update must change the build/digest.
- Bound document size and node/edge counts. In large systems, paginate or serve graphs scoped to authorized module groups, but **never** drop edges arbitrarily in ways that distort the dependency map.
- Keep graph read latency minimal; the endpoint should never synchronously call Prometheus, collectors, or downstream databases per request.

**Never embed real-time status into a static snapshot response** without separate timestamps and cache policies. A `status=healthy` field cached for 10 minutes can severely mislead on-call responders.

## 6. Design Overlay Metrics for Operational Edges

### 6.1. Measure the Right Quantity

For the `orders → notifications` event path, decide **when to increment metrics**: when publishing the event, when the listener starts, when the listener finishes, or when the publication is marked completed. These moments can differ due to async dispatch, retries, and replays.

Reference definitions:

| Meter | Unit Measured | Increment/Record Point | Notes |
| --- | --- | --- | --- |
| `app.module.event.published` | Domain event publish | Publisher emits event | Does not prove listener handled it |
| `app.module.event.invocations` | Completed listener execution | Listener success/error | Replays can raise count above unique events |
| `app.module.event.duration` | Duration of one invocation | Listener finishes | Includes backoff if retried internally |
| `app.module.event.attempts` | Downstream call attempt | Each HTTP attempt | Retries can raise count above invocations |
| `app.module.event.outstanding` | Uncompleted publications | Query/gauge from event publication registry | State gauge; cannot be derived from counters |
| `app.module.http.requests` | Actual HTTP calls | Client adapter | Distinct from static module dependencies |

These are **suggested custom metrics**, not all names/meanings emitted automatically by Spring Modulith. A project may also leverage Spring Boot HTTP client metrics, tracing bridges, or existing observability instrumentation; avoid double-recording the exact same call.

### 6.2. Example: Instrumenting a Listener with Stable Module Tags

A minimal class illustrating invocation counting and duration measurement:

```java
package com.example.notifications;

import com.example.orders.OrderPaid;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentNotificationListener {

    private final NotificationDelivery delivery;
    private final MeterRegistry meters;

    public PaymentNotificationListener(
            NotificationDelivery delivery,
            MeterRegistry meters) {
        this.delivery = delivery;
        this.meters = meters;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        Timer.Sample sample = Timer.start(meters);
        String result = "success";

        try {
            delivery.send(event);
        } catch (RuntimeException exception) {
            result = "error";
            // Let the event publication registry recognize listener failure.
            throw exception;
        } finally {
            meters.counter(
                    "app.module.event.invocations",
                    "from", "orders",
                    "to", "notifications",
                    "result", result).increment();

            sample.stop(meters.timer(
                    "app.module.event.duration",
                    "from", "orders",
                    "to", "notifications"));
        }
    }
}
```

The example assumes `OrderPaid` is an event contract in an allowed API of `orders` and `NotificationDelivery` is a service in `notifications`. The counter increments only when **a listener invocation finishes** (success or failure). If a publication is replayed, the new invocation adds another sample; it does not represent a new business event.

`@ApplicationModuleListener` typically combines transactional and async listener behavior in Spring Modulith, while durable publication persistence and replay depend on repository/version/configuration. If a listener catches an exception and returns normally after a side effect failed, the meter reports success and the framework may mark the publication completed—that is a **semantic bug in code**, not a dashboard bug.

### 6.3. Query Per-Edge Metrics from Prometheus

With Micrometer's Prometheus registry, the `app.module.event.invocations` counter is typically normalized to `app_module_event_invocations_total`. Verify the exact name on `/actuator/prometheus` before adding it to dashboards.

```promql
# Listener completions per second, grouped by module pair
sum by (from, to) (
  rate(app_module_event_invocations_total{
    environment="prod"
  }[5m])
)

# Invocation error ratio over 5 minutes
sum by (from, to) (
  rate(app_module_event_invocations_total{
    environment="prod",
    result="error"
  }[5m])
)
/
clamp_min(
  sum by (from, to) (
    rate(app_module_event_invocations_total{
      environment="prod"
    }[5m])
  ),
  0.001
)
```

Be careful when samples are sparse or traffic is zero. Plotting an error ratio of `0` when both numerator and denominator lack data is **evidentially misleading**; the UI layer should distinguish `no_data` from a true 0% error rate under real traffic. Include the time window and sample count in tooltips.

For p95 duration, the Timer must emit histogram buckets:

```java
Timer.builder("app.module.event.duration")
        .tag("from", "orders")
        .tag("to", "notifications")
        .publishPercentileHistogram()
        .register(meters);
```

Enabling histograms adds time-series cost. If you enable histograms on this meter, ensure listener code **uses the exact same registered timer with identical tags** and adds no variable labels. Corresponding PromQL query:

```promql
histogram_quantile(
  0.95,
  sum by (le, from, to) (
    rate(app_module_event_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

The output of `histogram_quantile` is in **seconds** if the Timer exports `_seconds_bucket`; convert to milliseconds in the dashboard if desired. If histograms are not enabled or samples in the window are too sparse, do not present p95 as an accurate guaranteed metric.

### 6.4. Control Cardinality and Edge Semantics

`from`, `to`, `result`, `kind`, and `environment` should come from **bounded, predefined value sets**. Never put `orderId`, `eventId`, emails, exception messages, full URLs, or per-invocation IDs into labels; Prometheus can spawn unbounded time series.

Suppose there are 12 modules, at most 30 interaction pairs, 3 outcomes, and 4 environments: `pair × result × environment` alone can generate 360 series for a single meter, before multiplying by instances and histogram buckets. With millions of `eventId` values, charts become prohibitively expensive.

Define explicit rules for joining runtime edges:

- Only metrics with normalized `from/to` pairs attach to the graph.
- If a runtime interaction is missing from the static catalog, display it as an **observed-unmapped edge** for investigation rather than treating it as an approved dependency.
- If a static edge has zero traffic, display **`no_data`** for the window rather than concluding the edge is dead or broken.
- External calls—such as HTTP from a module to an outside partner—need a distinct **external node/edge type**; never label an external partner as a Spring Modulith application module.
- Measure backlog from active listener/publication persistence state; cumulative counters never decrease when publications complete.

## 7. Tracing and Context Propagation to Investigate Individual Edges

Graph metrics answer **which edge has high traffic, errors, or latency**; tracing lets you follow **a single specific execution**. With asynchronous events, trace spans do not always maintain a parent-child link back to the original request, especially across restarts and replays.

An expected trace path when context propagates in-process:

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant O as orders
    participant E as Event executor
    participant N as notifications
    participant P as Provider
    U->>O: POST /orders/pay
    O->>E: publish OrderPaid(eventId)
    E-->>N: async dispatch + context
    N->>P: HTTPS send
    P-->>N: Response
    N-->>E: completed / exception
    O-->>U: HTTP response
```

On Spring Framework versions supporting `ContextPropagatingTaskDecorator`, you can decorate the executor used by `@Async` to carry Micrometer observation/tracing context across threads. However, verify that the listener actually uses that executor; merely defining a new executor bean does not guarantee every task uses it.

```java
package com.example.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class EventExecutorConfig implements AsyncConfigurer {

    @Override
    public Executor getAsyncExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("modulith-events-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Context propagation also depends on your observation/tracing bridge, exporter, and sampling settings. When a publication is replayed after a restart, the original thread context is gone: keep a stable `eventId`/`correlationId` in the event payload or metadata. That identifier can be used in **logs or trace attributes per data policy**, never in high-cardinality metric labels.

**Do not treat span counts as exact invocation counts:** head/tail sampling, filters, and retention can omit interactions. Invocation/attempt counts must come from properly instrumented meters; traces are for diagnosing root causes of slowness or failures in concrete examples.

## 8. Dashboard Architecture: Joining the Graph with Operational Data

### 8.1. Who Should Query Telemetry Backends?

To render the graph in an operations console, separate responsibilities:

1. **The Spring Boot application** serves the graph snapshot from `/actuator/modulegraph` (or the chosen official artifact/endpoint).
2. **Prometheus** stores metrics with normalized tags; the tracing backend stores sampled spans; the application's registry holds publication states if persisted.
3. **The operations service/UI** fetches the graph, queries metrics/traces under its own identity, and joins results by `application + environment + module IDs + buildId`.
4. The UI renders static edges and overlays runtime metrics with explicit timestamps and `observed/no_data/stale/unsupported` states.

Do not have the application's graph endpoint synchronously call Prometheus or the tracing backend on **every** request. If a telemetry backend slows down or hits quota limits, a simple architectural endpoint becomes slow or unavailable while adding load to a struggling system.

```mermaid
flowchart TD
    A["Build CI<br/>ApplicationModules.verify + graph snapshot"] --> B["Spring Boot artifact"]
    B --> C["Custom Actuator modulegraph<br/>Read-only static snapshot"]
    B --> D["Micrometer + Observation"]
    D --> E["Actuator Prometheus endpoint"]
    D --> F["OTLP exporter"]
    G["Prometheus"] -->|"Scrape metrics"| E
    F --> H["Collector + trace storage"]
    C --> UI["Ops UI / Aggregator"]
    G --> UI
    H --> UI
    UI --> J["Graph view + linked investigation"]
```

If an application module graph comes from **a different release artifact** than the instances whose metrics are queried, the UI must warn about the mismatch instead of silently merging nodes. During rolling deployments, two `buildId`s may run simultaneously; the UI should let operators select a version or render distinct versions.

### 8.2. What Data Should Appear on Nodes and Edges?

An operations UI can display:

| Graph Element | Displayed Information | Rule |
| --- | --- | --- |
| Node `orders` | Module ID, build, owner, invocation count, data health | Owner supplied by approved catalog; health has explicit semantics |
| Dependency `orders → payments` | `static_dependency`, presence/absence of observed traffic | Static edge exists even at 0 traffic |
| Event `orders → notifications` | Throughput, invocation error ratio, p95 if enough samples | Separate event publish, listener invocation, and downstream retry |
| External API edge | DNS/service alias, timeout/error ratio | Redact URLs/tokens; never treat external partners as application modules |
| Runtime overlay | `window=5m`, `lastCollectedAt`, source, state | Never mark `healthy` when data is missing |
| Trace drill-down | Query link filtered by `service.name`/time | Never attach `eventId` to metric labels |

The UI **must not infer dependency direction from HTTP span direction** when the real mechanism is an async event or callback. Edge kinds must be explicit data. If an observed edge is absent from the graph, render it separately as an *unmapped interaction* so developers can audit instrumentation or architecture.

### 8.3. Sample Refresh and Stale-Data Policy

The thresholds below are **illustrative choices only** and should be tuned to your SLOs and costs:

| Source | Suggested Refresh | When Used |
| --- | --- | --- |
| Static graph | Once on load, after deploy, or when `buildId` changes | Architecture is constant within a release |
| Runtime counters | Every 30–60 seconds with a 5-minute window | Tracking throughput/error rate |
| Publication backlog | Every 30–60 seconds or per registry policy | Inspecting unfinished work |
| Trace links | On operator demand | Investigating an interaction path |
| Alert status | Per rule evaluation frequency | Distinguishing active vs. resolved alerts |

If the overlay's last collection time is too old—for example, **over 90 seconds** past an application-defined threshold—display `stale` and the last timestamp. Never keep a green status from a 10-minute-old sample. If a service has not instrumented `p95`, show `unsupported`, not `0 ms`.

## 9. Security and Reliability of the Graph Endpoint

The graph endpoint is an operational API and must follow the same controls as Actuator and observability systems.

### 9.1. Access Control and Environment Isolation

- Expose `modulegraph` only on the operations network, or behind a proxy/gateway enforcing authentication and authorization.
- Protect the management port with network policies and TLS/mTLS across networks; do not rely solely on `management.server.port=8081`.
- Separate identities and permissions among **graph viewers**, **Prometheus scrapers**, and **trace viewers**; graph viewers do not need access to secrets.
- Isolate `dev`, `staging`, and `prod` at both endpoint access and backend queries. Never leak prod topology into a public dev dashboard.
- Audit administrative access requests, but never log bearer tokens or raw queries containing sensitive data.
- Return only metadata needed for operations; omit `packageName` at lower privilege tiers or emit a redacted JSON variant.

`/actuator/health` returning `UP` does not mean a user is authorized to view the module graph, and `/actuator/modulegraph` returning `200` does not prove Prometheus or collectors are working.

### 9.2. Mitigating Drift and Load Risks

The graph endpoint is a **read-only** API; do not place actions like "retry event," "restart module," "edit dependency," or "clear registry" on the same route. State-mutating operational actions require separate approvals and permissions.

Control the following:

- **Response latency:** read an in-memory snapshot; never scan the classpath, render Graphviz, or query databases per request.
- **Size limits:** reject malformed documents or exporter loops generating excessive nodes/edges; keep node/edge formats lean.
- **Stale graphs:** bundle the snapshot inside the image; verify `buildId` in CI and at deploy time.
- **Caching:** version by build and manage `ETag` or TTL if HTTP caching is used; never cache runtime state like a static graph.
- **Data security:** export only approved module/relationship names; never export keys, connection strings, or raw stack traces.
- **Backend access:** if an aggregator queries Prometheus or tracing, use a least-privilege service identity, timeouts, and rate limits; never pass backend credentials through the browser.

Do not add a `buildId` tag to every metric if build/replica churn creates unnecessary cardinality. When analyzing rolling deployments, use a bounded version label within retention limits and manage series count; joins still need verification.

### 9.3. When a Component Is Unavailable

| Incident | Expected Endpoint/Graph Behavior | What to Investigate |
| --- | --- | --- |
| Prometheus loses scrape | Static graph still responds; overlay shows `stale` or `no_data` | Target, credentials, `/actuator/prometheus` |
| Tracing collector fails | Graph and metrics remain available; trace drill-down reports missing data | OTLP endpoint, TLS, token, ingest |
| Event registry unqueryable | Do not conclude backlog is 0; display `unavailable` | DataSource, transaction/repository |
| JSON snapshot missing on classpath | Startup or contract test fails fast clearly | Build/packaging pipeline |
| UI joins wrong `buildId` | Warn of graph/metrics version mismatch | Rolling deploy, cache/CDN |
| Actuator returns 403 | Client lacks permission; do not open route to everyone | RBAC, proxy, network policy |
| Metric missing `from/to` | Cannot map runtime edge | Instrumentation and tag conventions |

## 10. Test the Design Before Deployment

### 10.1. Architecture and Snapshot Contract Tests

Beyond `ApplicationModules.of(...).verify()` in Section 4, verify the graph resource has valid nodes, edges reference only existing modules, IDs are stable, and the schema version is supported.

JUnit 5 + Jackson example:

```java
package com.example.ops;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleGraphContractTest {

    @Test
    void snapshotContainsResolvableDependencies() throws Exception {
        try (InputStream input = getClass()
                .getClassLoader()
                .getResourceAsStream("ops/module-graph.json")) {

            assertNotNull(input, "Graph snapshot missing from classpath");

            JsonNode root = new ObjectMapper().readTree(input);
            assertEquals("1.0", root.path("schemaVersion").asText());

            Set<String> moduleIds = new HashSet<>();
            for (JsonNode node : root.path("nodes")) {
                String id = node.path("id").asText();
                assertTrue(!id.isBlank());
                assertTrue(moduleIds.add(id), "Duplicate node: " + id);
            }
            assertTrue(!moduleIds.isEmpty());

            for (JsonNode edge : root.path("edges")) {
                String from = edge.path("from").asText();
                String to = edge.path("to").asText();
                assertTrue(moduleIds.contains(from),
                        "Unknown source module: " + from);
                assertTrue(moduleIds.contains(to),
                        "Unknown target module: " + to);
            }
        }
    }
}
```

This tests **internal consistency** of the JSON; to catch stale graphs, the pipeline must also compare the snapshot against the `ApplicationModules` model built from the same commit's source, or ensure the official exporter runs before packaging. A test checking only valid JSON **does not prove** the graph matches source code.

If the graph includes event contract edges, add matching contract tests verifying producers/consumers or approved metadata. Do not assume that because a publisher emits `OrderPaid`, every module importing that event type is an active consumer.

### 10.2. Endpoint and Authorization Tests

Minimum integration test suite:

| Case | Setup | Expected Result |
| --- | --- | --- |
| Authorized client reads graph | Boot context with Actuator, endpoint exposed, valid ops identity | `200`, matching JSON schema version/`buildId` |
| Unauthorized client | Missing graph-viewer scope/role | `401` or `403` per policy |
| Wrong URL/path | Hit business port or unexposed path | Expected failure behavior, clearly diagnosable |
| Missing snapshot | Boot with test artifact omitting resource | Fail-fast or explicit error before deploy |
| Two deployments with different builds | Each image carries its own build snapshot | Graph `buildId` matches each instance's release |
| Telemetry backend down | Deny queries to Prometheus/collector | Static endpoint still serves snapshot |
| Zero runtime samples | UI queries window with no requests | `no_data`, never renders misleading "0% error" |

With a separate management port in Spring Boot, HTTP tests must bind the **actual management port** (e.g., `local.management.port` when random management ports are supported by your version), not confuse it with the business server's `@LocalServerPort`.

### 10.3. Event Metrics and Context Propagation Tests

Use `SimpleMeterRegistry` to verify a successful listener invocation increments `result=success` once, while a failure increments `result=error` and still rethrows the exception. If an event is replayed, the `invocations` metric increments again; **unique domain event counts must not be inferred from invocation counts**. When durable event publication persistence is configured, write integration tests for faults/replays and real backlogs.

Inside a Spring Boot context, publish an event within a transaction and commit. Await the listener using a bounded timeout condition to avoid `@Async` race conditions; do not invoke the listener directly and assume the event dispatcher/registry works. When tracing is enabled, verify observation context crosses the configured executor, and test replay after restart with a durable correlation ID.

To test p95 overlays, generate enough samples and verify histogram buckets exist before computing `histogram_quantile`. When buckets are missing, UI tests must assert the `unsupported` status rather than a fabricated p95.

### 10.4. Smoke Tests Across Environments

A repeatable verification sequence:

1. **CI:** verify module boundaries, export graph with `buildId`, and run JSON contract checks.
2. **Dev:** read `/actuator/modulegraph` with an authorized identity, verify nodes/edges, and confirm unauthorized clients are rejected.
3. **Staging:** emit `OrderPaid` with synthetic data; verify listener completion, `/actuator/prometheus` metrics, Prometheus scraping, and sampled traces.
4. **Dashboard:** join overlay by module ID; check which edges have data, which show `no_data`, and drill-down links to traces.
5. **Production canary:** compare snapshot `buildId` against the running image, verify read permissions, environment metric labels, and valid trace visibility; never trigger real side effects just to test dashboards.
6. **Post-rollout:** while multiple versions run side by side, confirm old-version graphs are not joined with new-version runtime data; refresh caches/UI.

Never expose the graph endpoint to the public internet to test it; use authorized administrative paths or isolated test environments.

## 11. End-to-End Practical Scenario

**Context:** Release `2026.11.27-7f31d2a` of `order-platform` has modules `orders`, `payments`, and `notifications`. Valid graph snapshot:

- `orders → payments`: `static_dependency`.
- `orders → notifications`: `event_contract` for `OrderPaid` from an approved catalog.
- Runtime observability tracks notification listener completions, errors, duration, and incomplete publication backlog.

Over the last 5 minutes, measurements show:

| Edge | Invocations | Errors | P95 Duration | Backlog | State |
| --- | ---: | ---: | ---: | ---: | --- |
| `orders → notifications` | 200 | 20 | 320 ms | 8 | `observed` |
| `orders → payments` | Not instrumented | Unknown | Unknown | N/A | `unsupported` |
| Another interaction outside catalog | 5 | 0 | Histograms disabled | N/A | `observed-unmapped` |

These figures are examples. With a listener error ratio of `20 / 200 = 10%`, the dashboard can highlight the `orders → notifications` edge, but **must not claim 20 domain events were lost** because listeners may replay and complete later. A backlog of 8 is the count of incomplete publications at measurement time and must not be added arbitrarily to the 20 errors.

Suddenly Prometheus fails to scrape for 3 minutes while the app stays healthy. The UI must handle it as follows:

- **Architecture graph** still renders 3 nodes and 2 edges from the release artifact.
- **Overlay** displays the last collection timestamp and switches edges lacking fresh samples to `stale`.
- **Alerts** do not assume `errors=0` due to missing data; operators inspect scrape targets and management endpoints.
- **Traces** can still support drill-down if the collector remains up, though exact error rates cannot be derived from sampled traces.
- Once the backend recovers, refresh the overlay and check `buildId` and environment before updating displayed states.

### Hands-On Steps

1. Generate the module graph from source using Spring Modulith and verify `ApplicationModules.verify()`.
2. Lock down JSON schema `1.0` and provenance for each edge; separate static dependencies from event contracts.
3. Produce `ops/module-graph.json` with `buildId`, and add tests guaranteeing edges point to existing nodes.
4. Implement a custom `@Endpoint(id="modulegraph")` serving only the snapshot resource on the management path with ops permissions.
5. Instrument listener metrics with low-cardinality tags `from`, `to`, `result`; enable histograms only if p95 is genuinely required.
6. Build PromQL throughput/error-ratio queries and verify exact tag names in `/actuator/prometheus`.
7. Join the graph with an overlay carrying time window, last updated timestamp, and data state; never convert `no_data` to `0`.
8. Test traces across async executors and design correlation for post-restart replays.
9. Simulate losing Prometheus, the collector, and a missing snapshot; verify graph fallbacks and explicit error reporting.
10. Document operational handoff: ownership of the graph exporter, Actuator security, metrics/trace backends, and contract tests.

### Self-Assessment Questions

1. Why can't the static `ApplicationModules` graph prove 100% of edges are carrying live traffic?
2. Why shouldn't you infer all edges from sampled traces, especially for rare code paths?
3. What metadata prevents a dashboard from merging one release's graph with another release's metrics?
4. If the Actuator graph endpoint returns 200 while Prometheus fails to scrape, which components remain valid and which must report `stale`?
5. Why separate `static_dependency`, `event_contract`, `event_delivery`, and external HTTP edges?
6. When there are 0 requests in a 5-minute window, is it valid to report 0% errors and "healthy"?
7. Why are histogram buckets required when computing p95 in Prometheus?
8. If a listener fails, swallows the exception, and returns normally, how does the runtime graph become misleading?
9. Why is `eventId` useful for log/trace lookup yet unsafe as a metric tag?
10. Which test proves JSON snapshot consistency, and which tests prove proper endpoint access control and alignment with code?
11. How do you interpret an `observed-unmapped edge` without jumping to the conclusion that the static module graph missed a dependency?
12. When an event is replayed after restart, why can't `TaskDecorator` alone restore the old parent trace?

**Expected outcome:** A useful operational graph endpoint provides **reliable per-release module structure**, clearly separates **time-windowed runtime data**, and guarantees **security, freshness, provenance, and testability**. Combined properly with Spring Modulith documentation, Actuator, Micrometer event metrics, tracing, and context propagation, the graph helps development and operations teams identify interactions, diagnose incidents, and verify Spring Boot architectural boundaries.
