# Recording Before Component Registries Exist and Adding Registries Later

## Context

Micrometer decouples instrumentation code from the metrics receiving system through the **MeterRegistry** abstraction. Applications create **Counter**, **Gauge**, **Timer**, or **DistributionSummary** instances via the registry; the registry is responsible for holding or forwarding measurements to backends such as Prometheus, StatsD, Graphite, or other monitoring platforms.

In some architectures, an application initializes meters before the exporting registry is ready. For instance, a library uses the metrics API as soon as it is created while exporter configuration completes later; an application might also add a second backend at runtime or migrate monitoring systems in stages.

Micrometer supports this scenario via **CompositeMeterRegistry**. A composite registry allows registering meters first and adding one or more component registries afterward. However, it is critical to understand what happens while no component registry is present: **a composite does not queue recordings for later replay**. Measurements taken while the composite has no child registries are not recorded into a backend added later.

This is an important distinction between creating a meter and preserving a meter's data. The API may be ready before the backend, but that does not mean every event that occurred is retained.

## Role of MeterRegistry and CompositeMeterRegistry

**MeterRegistry** is the registration and access point for meters. A concrete registry is typically tied to a storage or export mechanism:

- **SimpleMeterRegistry** stores measurements in process memory, useful for tests or scenarios without an exporter.
- **PrometheusMeterRegistry** provides data formatted for Prometheus scraping.
- Other registries may send data via push protocols or platform-specific formats.
- **CompositeMeterRegistry** forwards meters and recordings to the component registries added to it.

A composite registry is a coordinating registry. It is not a durable storage backend itself. When multiple component registries are present, the same meter can be forwarded to each registry; each registry applies its own naming rules, filters, export units, and transport mechanism.

Micrometer also provides **Metrics.globalRegistry**, a shared composite registry accessed through the static **Metrics** facade. Calls such as **Metrics.counter(...)** or **Metrics.timer(...)** register meters on the global registry. Component registries can be added to the global registry later using **Metrics.addRegistry(...)**.

Three situations must be distinguished:

| Situation | Recording Behavior |
|---|---|
| Composite registry has no component registries yet | Meters can still be created, but writes are not stored or buffered for replay |
| Composite registry already has one or more component registries | Recordings are forwarded to the corresponding component registries |
| Meter is created directly from a separate no-op registry | That meter remains no-op; adding a registry to another composite does not automatically move the previously created meter to the composite |

The third point is especially important. Adding a registry later only takes effect for meters registered on the corresponding **CompositeMeterRegistry**, such as **Metrics.globalRegistry**. If an application holds a meter from a separate **NoopMeterRegistry**, adding a registry to the global registry does not change that meter.

## Recording Before Component Registries Exist

### An Empty Composite Is Not a Buffer

When a composite has no child registries yet, the application can still request a meter from the composite. The returned meter object belongs to the composite, but no component meter receives the writes yet.

Example:

~~~java
CompositeMeterRegistry composite = new CompositeMeterRegistry();

Counter completed = composite.counter("jobs.completed");

completed.increment(); // No child registry yet: this increment is not stored.

SimpleMeterRegistry simple = new SimpleMeterRegistry();
composite.add(simple);

completed.increment(); // This increment is forwarded to the simple registry.

double count = simple.get("jobs.completed")
    .counter()
    .count();
~~~

In the example above, the value in the **simple** registry is 1.0. The increment before calling **composite.add(simple)** was dropped. The composite did not retain the value 1 to add into the new registry.

When adding a component registry, the composite registers already-known meters with the new registry. Meter handles obtained earlier from the composite can continue to be used; once the component registry is added, subsequent recordings are forwarded to that registry.

Therefore, distinguish between:

- **Registering a meter:** creating the meter identity consisting of name, type, and tags.
- **Recording measurements:** incrementing a counter, recording a duration, or recording a distribution value.
- **Exporting data:** the component registry supplies data to the backend on a scrape or push interval.

Registering a meter first does not mean prior recordings are saved. Once a child registry appears, data starts being recorded only from subsequent observations.

### What Happens to Each Meter Type?

The degree of impact depends on the meter's semantics:

| Meter Type | Before Child Registry Exists | After Adding Child Registry |
|---|---|---|
| Counter | Increments are not retained | Component counter begins receiving new increments |
| Timer | Duration recordings are not buffered | Subsequent recordings are recorded into the component timer |
| DistributionSummary | Recorded values are not replayed | New values are recorded and form a distribution from that point on |
| Gauge | No backend samples from a child registry | The new registry can read the current value from the registered observed object or function |

Gauge has a difference: it reflects current state rather than event history. If a Gauge tracks an object that still exists and the object's value changed while the composite had no child registry, the new registry can read the current value on the next scrape or read. It does not reconstruct the history of intermediate states.

For example, suppose a Gauge tracks the number of pending tasks. If the task count was 2, 5, and then 3 before the registry was added, the backend can only observe the current value returned by the supplier after the registry starts collecting. It does not have the historical sequence 2, 5, 3.

For Counter, Timer, and DistributionSummary, recordings before a component registry exists are lost from the metrics stream. Do not treat an empty composite as a temporary queue.

## Adding Component Registries Later

### Using CompositeMeterRegistry Directly

You can actively manage a composite registry if the application wants to control when backends are added or removed:

~~~java
CompositeMeterRegistry composite = new CompositeMeterRegistry();

Counter processed = Counter.builder("worker.messages.processed")
    .description("Number of processed messages")
    .register(composite);

// Recordings at this point are not exported yet.
processed.increment();

SimpleMeterRegistry inMemory = new SimpleMeterRegistry();
composite.add(inMemory);

// The meter registered on the composite is connected to the new registry.
processed.increment();
~~~

This pattern is useful for illustrating lifecycles or writing tests for dynamic registry addition. In real applications, a component registry is typically an exporter configured with an endpoint, credentials, export interval, and corresponding options.

If multiple backends are needed, multiple registries can be added to the same composite:

~~~java
composite.add(prometheusRegistry);
composite.add(statsdRegistry);
~~~

From this point onward, new measurements are forwarded to both registries. However, the composite does not give the two backends the same data model. Each registry can still apply its own NamingConvention, MeterFilter, histogram conversion, tag rules, and export units.

### Using the Global Registry and the Metrics Facade

For code using the static facade, component registries are added to the global composite:

~~~java
Counter completed = Metrics.counter("jobs.completed");

// If globalRegistry has no child registries yet, this increment is not stored.
completed.increment();

Metrics.addRegistry(prometheusRegistry);

// Meters registered on globalRegistry begin forwarding.
completed.increment();
~~~

A component registry can be removed with:

~~~java
Metrics.removeRegistry(prometheusRegistry);
~~~

After removal, the composite stops forwarding new writes to that registry. If the registry owns background resources such as schedulers, connections, or publishers, resource closing must be managed according to the application lifecycle and how the registry was created. Do not assume that `remove` always replaces closing the registry.

The static facade is convenient for libraries or code that cannot easily receive dependencies via constructor. However, global state persists throughout the process, so caution is needed with tests, multiple application contexts in the same JVM, and registry lifecycles.

## How Does Registry Attachment Timing Affect Data?

Consider a process with three milestones:

1. **T0:** the application creates meters on an empty composite and begins recording events.
2. **T1:** the exporter finishes configuring and the component registry is added to the composite.
3. **T2:** the application continues recording and the backend begins scraping or receiving data.

Between T0 and T1, no Counter, Timer, or DistributionSummary data is stored by the component registry. After T1, the registry receives new recordings. If the backend uses pull, data appears when the backend scrapes afterward; if the backend uses push, data appears according to the registry's send interval.

For a Counter, the value observed in the backend starts from increments received after T1. Consequently, totals in dashboards may be lower than the actual total events since process startup. For Timer and DistributionSummary, distributions also reflect only observations after the registry was connected.

This is a real data gap. It is not a query bug and cannot be fixed by renaming the meter. If complete historical numbers are required, you need another data source capable of persisting events or durable state; Micrometer composite is neither a message queue nor a historical data store.

Do not replay all business events solely to backfill a Counter after adding a registry. Replaying can double-count numbers if some events were already recorded in another backend or processed by another instance. Only perform backfill with a dedicated design, a canonical data source, deduplication rules, and an ingestion mechanism supported by the backend.

## Adding Registries Before the Application Starts Recording

If you want to avoid metrics gaps, the initialization order should be:

1. Read backend configuration and connection details.
2. Create component registries.
3. Add registries to the composite or complete framework-managed registry configuration.
4. Initialize business components that may create meters.
5. Begin accepting requests, running schedulers, or consuming messages.

This order is especially critical when libraries create meters in constructors, when listeners start processing immediately upon initialization, or when schedulers may run background tasks before the exporter is ready.

If that order cannot be guaranteed, clearly document when collection begins and accept the startup data gap. For numbers requiring absolute completeness, metrics should not be the sole data source.

## Integration in Spring Boot

In Spring Boot, applications typically receive **MeterRegistry** via dependency injection. Actuator, Micrometer, and registry exporter dependencies, along with the configuration of the Spring Boot version in use, determine which registry beans are created and how they are combined.

For example, a business component receiving a registry via constructor:

~~~java
@Component
public class JobMetrics {

    private final Counter completed;

    public JobMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("jobs.completed")
            .description("Number of completed jobs")
            .register(registry);
    }

    public void onCompleted() {
        completed.increment();
    }
}
~~~

This approach lets the business component depend on the MeterRegistry abstraction provided by Spring. The registry is configured and managed according to the application context lifecycle. When an application has multiple registry exporters, Spring Boot auto-configuration may combine them using a composite depending on the Boot version and classpath conditions.

Do not assume every Spring Boot application gets the same default registry. The outcome depends on the Spring Boot version, added starters/dependencies, auto-configuration conditions, and exclusion settings. Inspect the actual MeterRegistry bean in the application context and the corresponding exporter configuration.

If a business component is initialized before a real registry is connected, verify what kind of registry it receives. Meters created on a composite can be forwarded once a child registry is added to that composite. Meters created directly on a separate NoopMeterRegistry will not automatically transfer to another registry.

### Limiting Static Global Usage in Applications with Dependency Injection

In Spring Boot applications, prefer injecting MeterRegistry into components or constructors. This helps:

- Make a component's metrics dependency explicit.
- Easily swap the registry in tests.
- Avoid shared global state across application contexts.
- Let Spring manage registry initialization and shutdown by lifecycle.
- Easily configure common tags, filters, and exporters at the configuration layer.

The global registry remains useful for libraries that need metrics integration without forcing users to pass a registry through every API. If using this approach, the library should clearly document how the application adds component registries and when it must be done.

## Adding or Removing Registries While the Application Is Running

A composite registry allows changing the set of component registries at runtime. This can be used when switching backends, enabling an additional export destination, or stopping a failing exporter.

However, dynamic changes require clear lifecycle rules:

- **Adding a registry:** meters already registered on the composite are registered in the new registry; subsequent writes are forwarded.
- **Removing a registry:** subsequent writes are no longer sent to the removed registry.
- **New meters:** continue to be registered on the composite and forwarded to the current component registries.
- **Exporter resources:** must be closed at the right time after stopping use to avoid leaking threads, schedulers, or connections.
- **Backend migration:** during dual export, the same measurement may be sent to two places; inspect cost, cardinality, and data reconciliation.

Do not continuously add or remove component registries per request. Registries typically hold configuration and background resources, so changes must be coordinated at the application level. If using dual export during a migration window, define explicit start and end times and specify which backend is the primary data source after cutover.

Also note that each registry may apply its own filters and naming conventions. A meter rejected by a MeterFilter in one registry can still be accepted in another. Therefore, successfully creating a meter on the composite does not guarantee every backend stores or exports that meter.

## Testing Late Registry Attachment Behavior

You can use **SimpleMeterRegistry** as a component registry to verify when data starts getting recorded:

~~~java
CompositeMeterRegistry composite = new CompositeMeterRegistry();
Counter counter = composite.counter("test.events");

counter.increment(); // No child registry yet: not stored.

SimpleMeterRegistry child = new SimpleMeterRegistry();
composite.add(child);

counter.increment();

assertThat(child.get("test.events")
    .counter()
    .count()).isEqualTo(1.0);
~~~

The test above confirms that the increment prior to adding the registry is not replayed. The increment after adding the registry is recorded in the child registry.

You can extend the test to Timer and DistributionSummary to verify that recordings prior to attachment do not appear in the new registry. For Gauge, check the current value read after the registry is added, while avoiding expecting the backend to hold prior Gauge history.

If testing **Metrics.globalRegistry**, clean up the added registry after each test:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Metrics.addRegistry(registry);
try {
    Metrics.counter("test.global.events").increment();
    assertThat(registry.get("test.global.events")
        .counter()
        .count()).isEqualTo(1.0);
} finally {
    Metrics.removeRegistry(registry);
    registry.close();
}
~~~

Do not let global registries or meters from one test affect another test. With parallel test suites, global state can cause flaky results if multiple tests concurrently add, remove, or write to meters sharing the same identity.

Beyond unit tests, include integration tests verifying that the exporter actually works after the registry is attached: the scrape endpoint exposes the meter, the publisher sends data, names and tags normalize as expected, and connection errors are observed via logs or appropriate monitoring.

## Common Mistakes

**Assuming an empty composite buffers data.** A composite allows creating meters before component registries exist, but it does not store writes for replay. Counter, Timer, and DistributionSummary lose observations during this interval.

**Creating meters from NoopMeterRegistry and then adding a registry to the global registry.** Meters created from a separate no-op registry stay no-op. To support adding backends later, meters must be registered on the composite that will receive the component registry.

**Adding an exporter after schedulers or listeners have started without evaluating the gap.** Events prior to attaching the registry are missing from exported data. Configure exporters before starting workloads if gaps must be avoided.

**Assuming all old meters must be recreated after adding a registry.** Meters registered on a composite can be connected to a newly added component registry. You can keep using the existing composite meter handle; writes after connection are forwarded.

**Using metrics as the sole historical data source.** A composite registry is not a message queue or durable repository. Numbers requiring completeness must have a storage source suited to business requirements.

**Forgetting lifecycle management when removing a registry.** Removing a registry from a composite and closing exporter resources are two responsibilities that must be coordinated. Skipping resource closure can leave unnecessary threads or connections open.

**Assuming component registries export identical data.** A composite only forwards measurements. NamingConvention, MeterFilter, histograms, units, tags, and transport mechanisms still depend on each registry.

## Design Checklist

Before using a registry that may be attached later, verify:

1. Which CompositeMeterRegistry are meters registered on?
2. Which component registries does the composite currently have and when are they ready?
3. Does any component start recording metrics before the exporter is connected?
4. Can recordings made before adding the registry be tolerated if lost?
5. Must the exporter be configured before starting listeners, schedulers, or consumers?
6. If using a Gauge, will the supplier remain valid and accurately reflect state when the registry starts reading?
7. Do all component registries accept the meter after applying their own filters and naming conventions?
8. When adding or removing a registry, how are background resources initialized and closed?
9. Do tests verify data both before and after the registry attachment point?
10. Is there another durable data source if the business requires complete history?

## Conclusion

Micrometer allows creating meters on CompositeMeterRegistry before component registries exist and connecting registries later. This mechanism decouples instrumentation timing from exporter configuration timing while supporting exporting a single meter to multiple backends.

The limitation to remember is that a composite does not buffer and replay recordings that occurred when no child registries were present. Counter, Timer, and DistributionSummary are recorded only from when the component registry connects; Gauge can provide current state once the backend starts reading. To avoid metrics gaps, initialize registries before the application begins processing workloads, prefer dependency injection in Spring Boot, and thoroughly test the add/remove registry lifecycle.
