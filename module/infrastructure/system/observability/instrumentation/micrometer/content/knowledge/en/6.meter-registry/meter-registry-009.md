# Removing Meters, Closing Registries, and Scope of Impact on Exported Data

Micrometer manages meters in application memory through MeterRegistry. During an application's lifecycle, you may sometimes need to remove a registered meter, clear all meters from a temporary registry, or close a registry to release resources. These three operations affect measurement state inside the Java process and subsequent export behavior.

It is essential to distinguish a meter's lifecycle in the application from data already received by the monitoring system. Removing a meter from a registry is not a command to delete historical metrics in the backend. Once a measurement sample has been pushed or scraped successfully, that data belongs to the receiving system and follows the backend's retention, query, and deletion policies.

## 1. Two Data Scopes in the Pipeline

Metrics data can be divided into two scopes:

1. **In-application state:** meters, current measurements, tags, and the registry managing them.
2. **Exported data:** samples that have already been scraped or pushed to the backend and stored by the backend.

~~~mermaid
flowchart LR
    subgraph APP["Inside Application Process"]
        A["Instrumentation"] --> B["Meter"]
        B --> C["MeterRegistry"]
        C --> D["Scrape endpoint / exporter"]
    end
    D --> E["Monitoring Backend"]
    E --> F["Stored Time Series"]
    G["remove / clear / close"] -.-> B
    G -.-> C
~~~

The `remove`, `clear`, and `close` operations act on the registry or meters within the application scope. They do not automatically send requests to delete already-stored samples in the backend scope.

For example, suppose an `orders.created` counter has incremented to 25 and been scraped by Prometheus. If the application removes that counter from the registry, the endpoint will stop exposing that meter in future scrapes. Earlier samples remain part of Prometheus's stored history and are kept according to the system's retention policy.

## 2. Removing a Single Meter with remove

MeterRegistry provides the `remove` operation to detach a specific meter from the registry. You can pass the meter object or its `Meter.Id`. Example:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class TemporaryMetrics {

    private final MeterRegistry registry;

    public TemporaryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void removeTemporaryCounter() {
        Counter counter = registry.counter(
            "jobs.temporary.completed",
            "job_type", "reindex"
        );

        counter.increment();

        // Remove the meter from the current registry.
        registry.remove(counter);
    }
}
~~~

After `remove` completes:

- The registry no longer manages the removed meter and omits it from subsequent collections.
- Existing Java references held to the old meter object may still remain in code. Calling `increment()` on the stale reference does not re-register that meter back into the registry.
- If the application later calls `registry.counter(...)` with the same name and tags, the registry may register a fresh meter. The new meter starts with fresh in-process state—for example, a counter starts back at 0.
- Removing does not retract samples previously received by the backend.

If you need to remove by identity instead of holding the meter object, you can use `Meter.Id`:

~~~java
Counter counter = registry.counter(
    "jobs.temporary.completed",
    "job_type", "reindex"
);

registry.remove(counter.getId());
~~~

Only remove a meter when the application explicitly manages that meter's lifecycle. Do not remove a shared meter while other components are still recording into it. If another thread still holds the old reference, that thread's recordings may keep incrementing an object detached from the registry and never exported.

## 3. Clearing All Meters with clear

`clear()` removes all meters currently managed by the registry. This is a broader operation than `remove`:

~~~java
registry.clear();
~~~

After `clear`, the registry holds none of the previously registered meters. When code registers meters again, the registry creates or returns new meters for the requested names and tags. Values accumulated in old meters are not restored from the backend.

Only use `clear` when you genuinely want to wipe the entire registry, for example:

- At the end of a test run to clean up a test-owned registry.
- At the end of a temporary measurement session with a dedicated registry not shared with the rest of the application.
- Replacing the entire meter set of an independently scoped component when no recordings are currently active.

Do not call `clear` on the application's shared registry just to delete one erroneous metric. Doing so can wipe out JVM, HTTP server, database pool, and business metrics being used by other components. Use `remove` for a specific meter or fix the configuration/registration to prevent unwanted meters.

## 4. Closing a Registry with close

`close()` ends the lifecycle of a registry and releases resources managed by that implementation. Depending on the registry, resources may include periodic export schedulers, connections, or exporter support components.

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();

try {
    registry.counter("batch.completed").increment();
    // Perform work using the temporary registry.
} finally {
    registry.close();
}
~~~

Closing a registry is appropriate for a registry created specifically for a task or a clearly owned scope. After `close`, do not continue using that registry as an active registry. If further measurement is required, create and configure a new registry with a new lifecycle.

In Spring Boot applications, `MeterRegistry` is typically created and managed by the application context. Services should inject the shared registry and let Spring manage bean lifecycles on shutdown. Do not call `close()` yourself on an injected registry from a business service; doing so can disrupt every component using that registry.

In particular, never close `Metrics.globalRegistry` or the application's shared registry from a short-lived component. A shared registry should only be closed by the component owning the entire application lifecycle.

## 5. Comparing remove, clear, and close

| Operation | Scope | Purpose | Impact on Backend |
| --- | --- | --- | --- |
| `remove(meter)` or `remove(meterId)` | One meter | Detach a specific meter from the registry | Stops exporting that meter in future collections; does not delete already-received history |
| `clear()` | All meters in the registry | Clear all registered meters | Stops exporting the removed meters; does not delete already-received history |
| `close()` | Registry lifecycle and its resources | End registry usage and release resources | Stops export/collection activity managed by the registry; does not delete backend data |

Implementation details can vary across registry types. Consult the specific registry's documentation when relying on shutdown behavior, final flushes, or exporter resources. Never treat `close()` as a remote data-deletion mechanism.

## 6. What Happens to Exported Data?

### With Pull Models Like Prometheus

Prometheus actively scrapes the application's metrics endpoint. When a meter is removed or cleared, the registry's endpoint stops emitting that meter in subsequent scrapes.

Prometheus handles a time series disappearing according to Prometheus's own staleness mechanism and query rules. Stored historical samples remain queryable within the retention window. Removing a meter from the application is not equivalent to deleting the time series from the TSDB.

If the meter is registered again with the same name and tags, the backend may see the same time series identity again after a gap. For a Counter, the value in the new lifecycle may start from 0; the query system must handle counter resets according to backend semantics.

### With Push Models

The registry or exporter periodically sends data to the backend. When a meter is removed, subsequent publish cycles will no longer include that meter, depending on the registry's mechanism.

Samples pushed earlier remain in the backend until retention expires or they are removed via the backend's own administrative mechanisms. If a publish or batch send is already in flight, removing the meter will not necessarily recall payloads already built or transmitted.

### With close

Closing a registry usually stops the scheduler or export resources managed by the registry. Afterward, the application no longer maintains its normal scrape/push stream from that registry. However, samples already received in the backend persist according to storage policy.

Do not assume every registry automatically sends a final flush on `close`. If the system must guarantee a flush before shutdown, verify the contract and configuration of the specific registry/exporter.

## 7. What Must You Do to Delete Backend Data?

Micrometer focuses on instrumentation and translating metrics from the application. The `remove`, `clear`, and `close` APIs manage meters and registries on the application side. Deleting stored time series or samples must be done using the receiving system's capabilities.

The typical workflow includes:

1. Identify the backend storing the data, the metric name, tags, and time range to address.
2. Check whether the backend supports deleting series, deleting data by selector, or retention policies.
3. Use the API, admin UI, or operational procedure supported by the backend to perform deletion if truly needed.
4. Verify queries afterward and check whether the application is still emitting that metric again.

For example, if you only remove a meter in the application while instrumentation still re-registers it on every request, data will keep appearing. To stop collection, fix or disable the corresponding instrumentation path. To erase stored history, use the backend's deletion mechanism.

Remote deletion policies typically have broader impact than local removal and may depend on admin permissions, retention rules, or backend tombstone mechanisms. Never infer that a Micrometer operation deletes data across all receiving systems.

## 8. Avoid Using remove to Handle High Cardinality

An inappropriate pattern is creating a meter per request or per user and then removing the meter once processing finishes. This can still create huge numbers of meters at runtime, putting pressure on both the registry and the backend. Continuous removal also makes meter lifecycles unpredictable and introduces gaps in data.

Bound tag values up front:

- Use route templates instead of URLs containing actual IDs.
- Use enums or finite value lists for `result`, `operation`, and `channel`.
- Never put user ID, order ID, session ID, email, or request ID into tags.
- Use `MeterFilter` to cap or deny unexpected meter combinations.
- Put detailed identifiers into traces or logs when tracing a specific request is needed.

For example, instead of creating a separate metric per order ID:

~~~java
// Avoid: orderId produces nearly unbounded cardinality.
registry.counter(
    "orders.processed",
    "order_id", order.getId()
).increment();

// Prefer: use dimensions with a finite set of values.
registry.counter(
    "orders.processed",
    "channel", normalizeChannel(order.getChannel()),
    "result", "success"
).increment();
~~~

## 9. Managing Registry Lifecycle in Spring Boot

In Spring Boot applications, the registry is normally a bean created by auto-configuration based on dependencies and settings. Services receive the registry via constructor injection:

~~~java
@Service
public class PaymentMetrics {

    private final MeterRegistry registry;

    public PaymentMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSuccess() {
        registry.counter(
            "payments.completed",
            "result", "success"
        ).increment();
    }
}
~~~

Because the service does not own the registry's lifecycle, it should not close the registry in its own destroy method. The application context manages bean initialization and shutdown according to Spring Boot configuration.

If you need an independent registry inside a task or test, create it yourself, use it within that scope, and close it at the end:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
try {
    // Register meters and run assertions.
} finally {
    registry.close();
}
~~~

Isolating a separate registry for tests ensures `clear` or `close` does not affect the registry used by other components. In production, prefer the shared framework-managed registry unless there is an explicit architectural requirement for multiple registries with separate lifecycles.

## 10. Testing remove and clear Behavior

`SimpleMeterRegistry` is well suited for testing local state without needing a backend:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter counter = registry.counter(
    "orders.temporary",
    "scope", "test"
);
counter.increment();

assertThat(registry.getMeters()).contains(counter);

registry.remove(counter);

assertThat(registry.getMeters()).doesNotContain(counter);

Counter replacement = registry.counter(
    "orders.temporary",
    "scope", "test"
);

assertThat(replacement).isNotSameAs(counter);
assertThat(replacement.count()).isEqualTo(0.0);
~~~

You can test `clear` separately:

~~~java
registry.counter("test.first").increment();
registry.counter("test.second").increment();

registry.clear();

assertThat(registry.getMeters()).isEmpty();
~~~

These tests only verify the in-memory registry. They cannot prove the backend deleted history or marked time series stale. To verify the full flow, you need integration tests with a real registry/exporter and a test backend.

## 11. Checklist Before Removing Meters or Closing a Registry

Before acting, determine:

- Is this meter used or referenced by other components?
- Do you need to remove a single meter or clear the entire registry?
- Is the registry a shared bean managed by Spring Boot?
- Are business operations actively running and recording into the meter?
- Does the backend use pull or push?
- Does already-exported historical data need to be retained under retention?
- Is the goal to stop exporting metrics or to delete stored history?
- If remote deletion is required, what administrative mechanism does the backend provide?

`remove` is appropriate for detaching one meter from a registry; `clear` is for wiping all meters in a registry; `close` is for ending a registry's lifecycle and releasing resources. All three manage application-side state. Data already received by the backend continues to follow the backend's policies, so choose the right tool for the scope of data you intend to affect.
