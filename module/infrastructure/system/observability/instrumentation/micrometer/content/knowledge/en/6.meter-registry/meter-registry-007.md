# Metrics.globalRegistry and the Impact of Shared Static State

Micrometer offers two common ways for applications to record metrics: receiving `MeterRegistry` via dependency injection, or calling static methods on the `Metrics` class. These static methods record values into `Metrics.globalRegistry`, a shared `CompositeMeterRegistry`.

The convenience of the static API carries an architectural consequence: the registry holds shared state scoped to the class loader. Components that use the `Metrics` class can all write into a single global registry, and any child registry attached to it can receive those same meters. This affects application lifecycle, configuration, testing, multiple Spring contexts, and metric isolation.

## 1. What Is Metrics.globalRegistry?

`Metrics.globalRegistry` is a static instance of `CompositeMeterRegistry`. The `Metrics` class provides utility methods such as `Metrics.counter(...)`, `Metrics.timer(...)`, `Metrics.summary(...)`, and `Metrics.gauge(...)`. These methods forward meter registration and recording to the global registry.

You can visualize the data flow as:

```text
Module A ── Metrics.counter(...) ──┐
Module B ── Metrics.timer(...) ────┼──> Metrics.globalRegistry
Module C ── Metrics.gauge(...) ────┘              |
                                                  |
                              ┌───────────────────┼───────────────────┐
                              v                   v                   v
                       Prometheus registry   OTLP registry       Simple registry
                              |                   |                   |
                              v                   v                   v
                         Prometheus          Metrics backend       Test
```

The global registry acts as a coordinator. It does not itself transform data for a specific backend. The child registries are what convert meters into the corresponding format or monitoring system.

For example, an application can attach a Prometheus registry to the global registry:

```java
Metrics.addRegistry(prometheusMeterRegistry);

Metrics.counter("orders.created").increment();
Metrics.timer("orders.payment.duration")
    .record(() -> paymentGateway.charge(order));
```

Subsequent static calls are routed through the global registry. If multiple child registries exist, the composite can forward the same meter to each attached registry.

## 2. Adding and Removing Child Registries

Micrometer provides APIs to manage child registries:

- `Metrics.addRegistry(registry)`: adds a registry to the global registry.
- `Metrics.removeRegistry(registry)`: removes an added registry from the global registry.
- `Metrics.globalRegistry`: accesses the shared composite registry directly.

Minimal example, assuming the application has created and configured a backend registry:

```java
Metrics.addRegistry(registry);

Metrics.counter("jobs.started").increment();
```

In a real application, attaching the registry should happen once during initialization. When the application shuts down, remove the registry from the global registry before closing the registry so static calls do not keep targeting an inactive destination.

```java
public final class GlobalMetricsLifecycle {
    private final MeterRegistry registry;

    public GlobalMetricsLifecycle(MeterRegistry registry) {
        this.registry = registry;
    }

    public void start() {
        Metrics.addRegistry(registry);
    }

    public void stop() {
        Metrics.removeRegistry(registry);
    }
}
```

This is a lifecycle illustration. In Spring, let the container manage initializing and closing the registry, while ensuring the detach operation runs before the registry closes. Do not call add/remove per request, as changing the target registry set on the hot path makes behavior hard to control and adds operational overhead.

### What Happens When No Child Registry Exists Yet?

A `CompositeMeterRegistry` can exist before any backend registry is attached. When no child registry is attached, meters recorded through the composite are not exported to any backend; recording is not a buffer that stores events for later replay.

If a backend is attached later, meters already registered in the composite can be connected to the new registry to receive subsequent recordings. Events that happened prior to attaching the registry cannot be recovered from a historical buffer in the global registry.

Therefore, complete target registry configuration before the application begins processing work that needs observation. Do not rely on the assumption that the global registry saves every counter increment while no backend is attached.

## 3. Within What Scope Is Static State Shared?

The `static` keyword means state belongs to the class rather than to each instantiated object. With `Metrics.globalRegistry`, components referencing the same Micrometer class definition within the same class loader share the same global registry.

In a typical Java application, that means:

- Multiple services can write to the same global registry.
- Multiple packages or modules can register meters with the same name.
- Spring application contexts in the same class loader can all affect the registry.
- A library calling `Metrics.counter(...)` can produce metrics without knowing which registry receives the data.
- Configuration or lifecycle changes in one component can impact other components.

The sharing scope depends on the class loader. Two applications loaded by separate class loaders can have two separate copies of static state, even when running in the same JVM. However, within a single application or multiple contexts sharing Micrometer classes, treat the global registry as shared state.

### Not a Per-Request or Per-Tenant Registry

The global registry does not automatically create separate boundaries per request, user, or tenant. If one request adds a registry, common tag, or filter to the global registry, that change can affect other concurrently running requests.

Do not use the global registry to store business state or per-user state. Metrics are aggregated observability data. If tenant separation is needed, only use tags when the tenant set has a suitable bound and cardinality has been evaluated; never create a global registry entry per request or per tenant.

## 4. Impact on Module and Library Design

The static API reduces the number of parameters to pass, but it hides dependencies. A class calling:

```java
Metrics.counter("orders.created").increment();
```

does not reveal where the registry comes from, who configures it, or who is responsible for closing it.

This leads to several consequences:

- Difficult to substitute the registry with another implementation in unit tests.
- Difficult to tell which module added a meter to the global registry.
- Metric names and tags can collide across modules.
- A library can inadvertently write metrics into the host application's backend.
- Mutating global state can affect other tests or contexts.

For application modules, dependency injection usually makes boundaries clearer:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
            .description("Number of created orders")
            .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }
}
```

The registry is passed into the constructor, so the dependency is visible, replaceable, and testable. Spring Boot can provide a `MeterRegistry` bean matching the backend registry configured in the application.

For libraries reused across multiple applications, prefer accepting `MeterRegistry` via constructor or an explicit configuration API. This lets the host application decide which registry is used and avoids the library unilaterally mutating the process's global state.

### When Is the Static API Still Useful?

The global registry can fit scenarios such as:

- A small utility needing to record a metric without threading a registry through many layers.
- Legacy integration code already using the static API that needs compatibility.
- An application with an intentionally configured global registry and a clear lifecycle.
- A standalone component deployed in an environment with a uniform convention for managing the global registry.

Even when using the static API, wrap calls in a small facade owned by the application. This keeps control over metric names and tags and provides a replacement point if migrating to dependency injection later.

## 5. Integrating Metrics.globalRegistry with Spring Boot

Spring Boot Actuator configures Micrometer and backend registries via auto-configuration. The `MeterRegistry` bean injected into application constructors is the clearest integration point for ordinary instrumentation.

Distinguish Spring's registry bean from `Metrics.globalRegistry`. Do not assume that every `MeterRegistry` bean is automatically added to the global registry across all versions or configurations. If application code uses static `Metrics` methods, explicitly verify that the backend registry is attached to the global registry in the running configuration.

Attachment can be performed via `Metrics.addRegistry(meterRegistry)` at a managed initialization point. Ensure:

1. The backend registry has been created and configured before attachment.
2. Each registry is managed under a defined lifecycle.
3. The registry is removed from the global registry when the application stops or the context is destroyed.
4. You do not accidentally attach an intermediate or composite registry in a way that creates a circular reference.
5. You do not attach the same backend multiple times across different configuration paths.

If an application has multiple backend registries, the composite can send meters to each child registry. That may be intentional—for example, exporting to both Prometheus and OTLP. Clearly identify which backend receives data, avoid redundant configuration, and verify scrape/export output at each destination.

### Configuring Common Tags

Common tags should follow the same convention across target registries. When configuring the global registry and child registries, inspect the actual tags in the output to avoid missing tags or adding the same tag twice.

Example of a stable tag set:

```text
application=orders-service
environment=production
region=ap-southeast-1
```

Do not use common tags for per-request values such as request ID or user ID. Those values increase cardinality and do not belong in application-wide metadata.

## 6. Risks of Using the Global Registry

### State Leakage Between Tests

The global registry outlives a single test method. If a test adds a registry without removing it, subsequent tests may keep sending metrics to the old registry. If multiple tests use the same name and tags, meters may be shared or test results may depend on execution order.

Common symptoms:

- A counter has a larger value than expected even though the test only incremented once.
- A test passes when run alone but fails when running the full suite.
- One test writes metrics into another test's registry.
- An already-closed registry remains referenced in the global registry.
- Parallel tests interfere with one another.

The fix is to prefer an isolated injected registry for unit tests. Only tests verifying static API behavior need to attach a registry to the global registry, and they must detach it after the test finishes.

### Registry Leakage Across Spring Context Lifecycles

In environments with multiple Spring contexts, attaching context A's registry to the global registry can cause context B to also send measurements to registry A. When context A is destroyed without removing the registry, the global registry may hold a reference to the stale registry.

This occurs easily in tests using context caching, plugin applications, development environments with reloads, or servers hosting multiple applications in the same class loader.

Attach the registry in step with the context lifecycle and detach it when the context closes. Do not assume that Spring closing a bean automatically removes it from every static structure the application manually registered it in.

### Duplicate Registration or Duplicate Export

If multiple modules call `Metrics.addRegistry` for backend registries they created themselves, a meter can be forwarded to multiple unintended destinations. This increases scraping and storage costs and can create duplicated dashboard data if backends are aggregated.

Choose one component to own attaching registries. Business modules should only register meters, never unilaterally add or remove backend registries.

### Name and Tag Collisions

Because the global registry is a shared point, two modules can accidentally use the same name and tags for two different meanings. The registry then treats them as the same meter identity, even if the authors thought they were independent.

Establish clear naming conventions by business domain or namespace, for example:

- `orders.created`
- `payments.charge.duration`
- `inventory.reservation.failed`

Tags must have consistent semantics for the same metric. Do not let one module use `status=success` in an HTTP sense while another module uses the same tag key for order status within the same meter identity.

## 7. Testing with the Static API and Shared Registry

Most unit tests should use an independent registry:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderMetricsTest {

    @Test
    void recordsCreatedOrders() {
        MeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        try {
            metrics.recordCreated();

            assertEquals(
                1.0,
                registry.get("orders.created").counter().count()
            );
        } finally {
            registry.close();
        }
    }
}
```

This tests instrumentation behavior without mutating global state.

If you need to verify that the static API actually writes to an attached registry, write a dedicated test and always remove the registry in `finally`:

```java
import io.micrometer.core.instrument.Metrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GlobalMetricsTest {

    @Test
    void staticApiPublishesToAttachedRegistry() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Metrics.addRegistry(registry);

        try {
            Metrics.counter(
                "test.global.registry.invocations",
                "suite", "global-registry"
            ).increment();

            assertEquals(
                1.0,
                registry.get("test.global.registry.invocations")
                    .tag("suite", "global-registry")
                    .counter()
                    .count()
            );
        } finally {
            Metrics.removeRegistry(registry);
            registry.close();
        }
    }
}
```

In real tests, use test-specific metric names, avoid running tests that touch the global registry in parallel, and do not use `Metrics.globalRegistry.clear()` as a default cleanup method. `clear()` can wipe meters being used by other components in the same class loader.

An additional integration test can verify that the backend registry receives meters from the static API and exports the expected names, tags, units, or histograms. Unit tests with `SimpleMeterRegistry` do not replace endpoint tests against Prometheus or a real backend.

## 8. Observing and Diagnosing the Global Registry

When static metrics do not appear, check in order:

1. Are calls using `Metrics.counter` / `Metrics.timer` or an injected registry?
2. If using the static API, has the backend registry been added to `Metrics.globalRegistry`?
3. Did registry attachment happen before or after the business flow began recording metrics?
4. Was the registry removed or closed while the application was still running?
5. Did a filter reject the meter or transform its name/tags?
6. Is the backend scraping/exporting the right endpoint at the right time?

You can inspect the number of child registries in the composite during diagnostics:

```java
int attachedRegistryCount =
    Metrics.globalRegistry.getRegistries().size();
```

This is diagnostic information and should not drive business logic. The count of child registries does not prove every meter is configured properly or that the backend is successfully receiving data.

If a meter is present in the global registry but missing in the backend, check child registries, filters, export configuration, and scraping. If there are no child registries, the static API has nowhere to export data.

## 9. Selection Guide

| Need | Suitable Choice |
|---|---|
| Spring service needing to record metrics | Inject `MeterRegistry` |
| Unit test needing meter isolation | Create a dedicated `SimpleMeterRegistry` |
| Legacy code already using the static API | Use global registry with managed lifecycle |
| Library reused across multiple applications | Accept `MeterRegistry` from the host application |
| Single application exporting to multiple backends | Use a composite with explicitly configured child registries |
| Multiple Spring contexts in the same class loader | Avoid global state or manage add/remove per context |

Practical workflow when deciding to use the global registry:

1. Identify which module owns the backend registry lifecycle.
2. Identify which components need the static API and why dependency injection is not used.
3. Attach the registry before recording metrics and verify the static API forwards data to the right backend.
4. Define metric name namespaces and shared tag sets.
5. Remove the registry when the application or context terminates.
6. Write tests verifying both the static write path and test isolation.

## 10. Operational Checklist

- [ ] Understand that `Metrics.globalRegistry` is a shared composite registry.
- [ ] Know that the static API writes to the global registry, rather than automatically selecting an arbitrary Spring bean.
- [ ] Backend registry is attached before the application needs to export metrics.
- [ ] Do not assume measurements prior to attachment are buffered and replayed.
- [ ] One component owns adding/removing registries.
- [ ] Registry is detached before closing or destroying the context.
- [ ] Do not add or remove registries on every request.
- [ ] Meter names and tags do not collide across modules.
- [ ] Do not use the global registry as storage for per-tenant or per-request state.
- [ ] Unit tests prefer dedicated registries; static API tests always clean up.
- [ ] Do not call `clear()` to clean up one test while other components use the global registry.
- [ ] Actual metrics have been verified in the receiving backend.

`Metrics.globalRegistry` is useful when a shared static metrics entry point is needed, but it elevates registry state and lifecycle to global scope. Clearly managing who attaches the registry, when recording starts, how tests are isolated, and when registries are detached helps prevent state leakage, duplicate exports, and hard-to-interpret numbers.
