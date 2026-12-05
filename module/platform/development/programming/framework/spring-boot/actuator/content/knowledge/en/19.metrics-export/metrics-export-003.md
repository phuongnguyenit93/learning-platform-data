# Combining multiple registries and the global composite registry

An application may need to export the same measurements to Prometheus for internal operations and to another backend for organization-wide reporting. Micrometer supports this scenario by letting a single instrumentation layer work with multiple registries. However, applications can simultaneously encounter a Spring-injected `MeterRegistry`, a `CompositeMeterRegistry`, and `Metrics.globalRegistry`, making it unclear where events actually go.

In Spring Boot Actuator, clearly distinguish the container-managed registry, a composite registry distributing to child registries, and the static global registry. These three concepts can connect to one another, yet they are not the same object or responsibility in every application.

## 1. MeterRegistry is where meters are registered and managed

`MeterRegistry` is the interface for working with meters such as `Counter`, `Timer`, `Gauge`, and `DistributionSummary`. The registry determines how those meters are implemented, named, and exported to target systems.

Example:

```java
Counter accepted = registry.counter(
        "orders.accepted",
        "channel", "web");

accepted.increment();
```

Business code does not need to know whether the final backend uses Prometheus, OTLP, or another service to increment a counter. Yet which registry instance is passed determines which backends actually receive the data.

Registries have distinct roles:

| Type | Role |
|---|---|
| Backend-specific registry | Translates Micrometer's model into data for one target system. |
| `SimpleMeterRegistry` | Keeps measurements in memory, useful for development or testing; not an external export path by itself. |
| `CompositeMeterRegistry` | Coordinates child registries so they all receive meter recordings. |
| `Metrics.globalRegistry` | A static composite registry provided by Micrometer for calls through the `Metrics` class. |

Holding a registry object does not mean data is persisted externally. A registry might be in-memory only, have zero child registries, or have a failing exporter.

## 2. CompositeMeterRegistry: one recording point, multiple targets

A composite can be visualized as:

```text
Application code
    |
    v
CompositeMeterRegistry
    |
    +--> Prometheus registry --> scrape endpoint --> Prometheus
    |
    +--> Push registry --------> receiver -------> another backend
```

The application registers meters and records events on the composite. The composite binds corresponding operations to meters inside its child registries.

### 2.1. A composite is not a unified storage backend

A composite does not become a historical database. Nor does it read numbers back from two backends and sum them into a new metric. Its primary role is coordinating registration and recording across child registries.

For example, recording an order event once through a composite increments matching counters in both registry A and registry B. That represents **two exported copies of the same measurement**, not two distinct orders.

If both exported paths later land in the same place and get summed together, you double-count. The flaw lies in data convergence design, not in composite needing to duplicate business events.

### 2.2. Same event does not guarantee identical representation

Child registries can differ in:

- Naming conventions and metric suffixes.
- Base units on export.
- Normalized labels or tags.
- Meter filtering or mapping rules.
- Supported histograms, percentiles, and max behavior.
- Cumulative, delta, or step aggregation.
- Scrape or publish schedules.

Therefore, recording the same timer via a composite does not guarantee two backends return character-for-character identical outputs or identical timing semantics. When comparing, align observation sets and units while understanding each branch's registry.

## 3. Standalone non-Spring example showing fan-out mechanics

The following example uses two `SimpleMeterRegistry` instances to observe mechanics without network export:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class CompositeExample {

    public static void main(String[] args) {
        CompositeMeterRegistry composite = new CompositeMeterRegistry();
        SimpleMeterRegistry first = new SimpleMeterRegistry();
        SimpleMeterRegistry second = new SimpleMeterRegistry();

        try {
            composite.add(first);
            composite.add(second);

            Counter accepted = composite.counter(
                    "orders.accepted",
                    "channel", "web");

            accepted.increment();
            accepted.increment(2);

            System.out.println(first.get("orders.accepted")
                    .tag("channel", "web")
                    .counter()
                    .count());

            System.out.println(second.get("orders.accepted")
                    .tag("channel", "web")
                    .counter()
                    .count());
        } finally {
            composite.close();
        }
    }
}
```

Both child registries receive a total increment of 3. You do not call `increment()` an extra time per backend.

A standalone program that creates and owns all registries is responsible for closing them at shutdown. In a Spring application, never copy this pattern to manually close a container-injected registry inside a business service; lifecycle belongs to application infrastructure.

### Reading from a composite does not sum copies

Do not read a value from a composite expecting the sum of that meter across all child registries. Composite meter read methods do not mean "add both backends," and may delegate to one representative child registry depending on implementation.

To diagnose one branch, inspect that specific child registry or its actual exported output. Never sum counts across two registries just to check how many times an event happened in business logic.

## 4. Empty composites and late registry attachment

A composite can exist before it has child registries. Registering a meter on a composite does not guarantee a destination already exists.

Consider this sequence:

```text
1. Create a composite with no child registries.
2. Register counter orders.accepted.
3. Increment counter once.
4. Add registry A.
5. Increment counter once more.
```

The increment in step 3 is not stored as history to replay into A later. After step 5, A receives recordings made while attached to the composite, not historical events that happened while the composite was empty.

Similarly:

```text
A already received 100 events
add B to composite
record 5 more events

A may see 105
B may see 5
```

This example assumes simple cumulative counters and registries without resets or filters. It illustrates the **no historical backfill** rule when adding registries.

This matters during application startup and early static API calls. A library recording a metric before real registries attach cannot assume all early events will be exported afterward.

A composite is also not a durable queue when a backend fails. If a child registry receives an update yet fails to deliver it, retries or retention belong to that child registry, not to a general guarantee of composite.

## 5. How does Spring Boot coordinate multiple registries?

Spring Boot provides metrics auto-configuration infrastructure via Actuator. Supported backend registries can be created from matching dependencies and configuration. When multiple registries need coordination, the application can operate through an infrastructure-managed composite.

Typical flow:

```text
Registry dependencies and configuration
              |
              v
Spring creates matching backend registries
              |
              v
Metrics infrastructure coordinates registries
              |
              v
Service receives MeterRegistry via dependency injection
```

Exact beans and auto-configuration conditions depend on version, present registries, and user-defined beans. Do not infer exact topology solely by counting dependencies in a build file.

Questions to answer when running multiple backends:

1. Which `MeterRegistry` beans actually exist?
2. Which registry gets injected into services recording metrics?
3. Is there a composite, and what are its child registries?
4. Does each child registry have an active export path?
5. Was any registry instantiated manually outside the container?
6. Is a static global path used alongside the injected path?

A `new SimpleMeterRegistry()` created outside the container does not automatically join Spring Boot's registry. If code writes to that private instance, external dashboards will not see the data even though in-memory meters can be read on that object.

## 6. Prefer injecting MeterRegistry in application code

Example service recording a counter through the provided registry:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderMetrics {

    private final Counter accepted;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.accepted")
                .description("Number of accepted orders")
                .tag("channel", "web")
                .register(registry);
    }

    public void accepted() {
        accepted.increment();
    }
}
```

Here, the service needs only one place to record measurements. If infrastructure evolves from one backend to several, the service does not need loops over individual exporters.

Practical benefits:

- Registry dependency is explicit in the constructor.
- Tests can pass a local registry to verify the class.
- Less static state coupling across tests or application contexts.
- Export configuration stays centralized in infrastructure.

Never instantiate a new registry per service or per request. Registries and meters outlive individual business calls; recreating them repeatedly causes lost data or unneeded state growth.

## 7. What is Metrics.globalRegistry actually?

Micrometer provides the `Metrics` utility class backed by a static composite registry:

```java
Metrics.globalRegistry
```

Calls such as:

```java
Metrics.counter("orders.accepted", "channel", "web")
        .increment();
```

register and record through this global registry.

You can picture it as:

```text
Code calling Metrics.counter(...)
              |
              v
Metrics.globalRegistry
              |
              +--> registries attached to global
```

### 7.1. Global in static scope, not org-wide across services

"Global" here does not mean one shared registry across every machine, pod, or microservice. It is static state within the relevant Java runtime and classloader scope.

Two pods do not share a single `Metrics.globalRegistry`. For a service-wide view, you still export data, attach instance identity, and aggregate properly on the backend.

Within one JVM running multiple application contexts or tests in the same process, static state can outlive boundaries a developer expects. That is why caution is needed when using the global registry in application code and tests.

### 7.2. Global has no backend by itself

Without matching child registries attached, static calls may just populate meters inside an empty composite with no export path. It does not automatically know URLs for Prometheus, collectors, or commercial backends.

Using the static API therefore does not replace registry configuration. Know which registries are attached to global and where they export.

## 8. Relationship between Spring Boot and the global registry

Spring Boot has configuration allowing auto-configured registries to participate in Micrometer's static registry. The relevant property is:

```yaml
management:
  metrics:
    use-global-registry: false
```

When disabled, Spring Boot stops automatically attaching registries via its global-registry integration. Services can still record via the injected `MeterRegistry` per application configuration.

Understand the limits:

- The property does not delete `Metrics.globalRegistry` from Micrometer.
- It does not disable `Metrics.counter(...)` calls inside third-party libraries.
- It does not guarantee removing registries attached to global by other code.
- Metrics recorded solely through the static path may stop reaching backends if global no longer holds child registries.

Before turning it off, audit libraries or code depending on the static API. A change intended to "isolate global state" can make a group of metrics vanish if their instrumentation path wasn't migrated.

Never assume `registry == Metrics.globalRegistry` simply because an app uses Spring Boot. The injected registry may be a composite or another registry; their relationship is configuration topology, not guaranteed object identity.

## 9. One event should have one intentional recording path

Consider this code:

```java
public void recordAccepted() {
    injectedCounter.increment();
    Metrics.counter("orders.accepted", "channel", "web").increment();
}
```

If both paths route to the same backend registry under the same meter ID, one business event can increment the backend counter twice. The cause is code performing two increments, not that two backends require writing twice.

Practical rules:

- Business code records once through the chosen entry point.
- Composite handles fan-out to backends.
- Do not loop over child registries manually to record the same event if already recording through composite.
- Never combine static and injected APIs for the same event just "to be sure metrics get sent."

### Duplicate registration is not duplicate recording

Looking up a counter with the same name and tags twice in one registry normally points to the already-registered meter for that ID. Calling the lookup method twice does not create two events.

However, if both places call `increment()` for one business event, the total reflects two recordings. Distinguish creating/looking up a meter from recording a measurement.

Do not rely on ID deduplication as a safeguard against double instrumentation. Responsibility for which events are recorded and how many times stays with code design.

## 10. Shared policies vs. per-registry policies

### 10.1. Policies that usually stay aligned

Registries may export the same measurement set while needing shared identity metadata:

```yaml
management:
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

Final label names and metadata formats can still differ per backend. The goal is preserving consistent logical meaning, not forcing identical wire formats.

Other shared policies include cardinality limits, naming conventions, and permitted meter scopes. Apply them before relevant meters are registered.

### 10.2. Policies that can differ per backend

Examples:

- Prometheus needs histograms to compute percentiles across instances.
- Another backend may use its own distribution type.
- One registry may need fewer buckets due to series cost.
- One branch receives only a selected subset of metrics.
- Push schedules may differ from pull scrape intervals.

Do not force identical histogram settings on every registry if their capabilities and costs differ. At the same time, document differences so readers do not compare two p95 values with different windows or scopes as if they had to match.

### 10.3. Filters can exclude a metric from one branch

A meter existing inside the app yet missing from backend B can result from a filter, not necessarily a network error. A child registry can deny meters or map tags per its own policy.

When diagnosing, check both meter config and actual output on each branch. Reading a meter via Actuator does not prove every child registry exported that meter cleanly.

## 11. Avoid cyclic topologies or ambiguous paths

Registries and composites form a coordination graph. Keep the design simple with clear lifecycle ownership:

```text
Application recording point
        |
        v
Infrastructure-managed Composite
        |
        +--> registry A
        +--> registry B
```

Avoid ad-hoc operations such as:

- Adding a composite to itself.
- Attaching global to an injected composite when the reverse link already exists.
- Manually adding the same registries at multiple layers without knowing where infrastructure wired them.
- Instantiating a new backend registry just to fix a silent static call.

Do not rely on implementation cycle checks or duplicate guards in place of clean topology design. Know the primary entry point, the leaf registries, and each leaf's export path.

If integrating a library using the static API, choose one managed bridge and document ownership. Avoid scattering `addRegistry` calls across business classes.

## 12. Testing and leaked static state across runs

Tests using a locally created `SimpleMeterRegistry` are far easier to isolate:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
try {
    OrderMetrics metrics = new OrderMetrics(registry);
    metrics.accepted();

    double count = registry.get("orders.accepted")
            .tag("channel", "web")
            .counter()
            .count();

    // In this scenario, count is expected to be 1.
} finally {
    registry.close();
}
```

This snippet illustrates observing a class with a dedicated registry. No external backend or global registry is needed to test that class's event-recording contract.

If a test must attach a registry to `Metrics.globalRegistry`, manage the state owned by that test. Attach in setup and detach in teardown, even when the test fails. Only remove meters or registries the test knows it owns.

Never wipe the entire global registry indiscriminately inside a shared-JVM test suite, as that can break running application contexts or other tests. Parallel tests touching global need explicit isolation rather than relying on method names.

Removing a registry from a composite and closing a registry's resources are separate responsibilities. Do not assume removing handles full lifecycle, nor close a shared registry inside a test that only borrowed it.

## 13. Cost of exporting the same measurements to multiple backends

Composites eliminate duplicate instrumentation code, yet do not eliminate branch costs. Each registry may require:

- Its own meter and histogram structures.
- Buffers or aggregation state.
- CPU cycles to update and format output.
- Publish schedulers or HTTP scrape endpoints.
- Connections, credentials, and backend ingestion quota.

A meter with many tag combinations multiplies cost across each registry. If timers carry histograms across thousands of tag sets, adding a second backend can raise JVM distribution overhead substantially depending on implementation.

Therefore:

- Retain only backends with a clear consumer purpose.
- Bound cardinality right in meter design.
- Consider per-registry filters when one backend does not need the full set.
- Watch exporter errors, scrape durations, or queues on every export path.
- Once a parallel backend evaluation ends, remove the unused branch on schedule.

Do not judge success merely because the application boots. Know what each branch receives and what it costs to run.

## 14. Troubleshooting workflow when a metric misses one backend

When a metric appears in only one of two backends, walk through this sequence:

1. **Identify recording entry point:** does code use injected registry, static `Metrics`, or a custom-built registry?
2. **Verify meter ID:** do name, meter type, and all tags match what you are searching for?
3. **Inspect topology:** does that entry point actually reach the target backend registry?
4. **Check timing:** was the registry attached before events were recorded? Do not expect backfill from late attachment.
5. **Check filters and naming:** was the meter denied, renamed, or altered in tags or units?
6. **Check export mechanics:** was the pull endpoint scraped, or did the publisher send cleanly?
7. **Check final backend:** were labels rewritten, routed to a different tenant, or queried over the wrong scope?
8. **Check double recording:** if counts are higher than expected, are two instrumentation layers recording the same event?

If a metric vanishes right after disabling the global registry, search first for `Metrics.*` calls or libraries using the static path. If a metric reads fine in a `SimpleMeterRegistry` yet never reaches external backends, check whether that instance actually belongs to the export topology or is merely local.

## 15. Practical application scenario

Application `orders-api` currently exports to Prometheus. Operations wants to run a push backend in parallel for two weeks to evaluate it.

A clean design:

- Keep business instrumentation recording once through the injected `MeterRegistry`.
- Configure both backend registries and confirm the app's entry point fans out to both.
- Keep service, environment, and instance meanings consistent; verify how each branch represents metadata.
- Configure histograms or distributions per each backend's capabilities without assuming two p95 implementations match verbatim.
- Compare identical windows, request sets, and units during evaluation.
- Monitor each export path and avoid merging both copies into one business aggregation.
- Remove the unchosen branch after evaluation, with lifecycle managed by infrastructure.

You do not need to edit every service to make two counter calls. That is precisely what composite or coordinated registry infrastructure handles.

## 16. Check your understanding

**A composite holds two child registries. How many times should business code call `increment` per event?**

Normally once through the composite or infrastructure-provided entry point. Child registries receive corresponding updates per configuration.

**If a meter is registered while a composite is empty and a backend is added later, will prior events automatically export?**

No. Never treat a composite as a historical buffer or backfill mechanism.

**Is `Metrics.globalRegistry` shared across all pods of a service?**

No. It is static state within the relevant Java runtime. Multi-pod aggregation belongs to the export pipeline and backend.

**Does setting `use-global-registry` to false guarantee no metrics use the static API?**

No. Code or libraries can still call `Metrics.*`, and other components can attach registries to global. The property controls Spring Boot's integration hook, not removing the static API.

**Why can a meter appear in Actuator yet be missing from backend B?**

The recording path may not reach B, B may filter it, use a different export name, attach too late, or have a broken delivery path. Check every hop rather than assuming a visible meter exists in all backends.

**If two backends both report count 100, did the service process 200 events?**

No. Those can be two exported copies of the exact same 100 events. Only aggregate across sources when you understand provenance and ensure zero double-counting.

An operable metrics architecture needs a clear recording point, simple registry topology, and managed lifecycles. Composites fan out measurements, global provides a static entry point, and Spring Boot coordinates them via configuration. Keeping each piece in its proper role lets you add backends without duplicating business code or losing observability.
