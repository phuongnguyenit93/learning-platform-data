# Managing Publish Schedules, Connections, and Resources on Application Shutdown

Exporting metrics is not just registering meters and opening an endpoint. A registry may periodically send data to a backend, or wait for Prometheus to actively scrape an endpoint. For push registries, publish schedules, statistical windows, network connections, and stopping schedulers all affect data reliability. For pull registries, endpoint lifecycles and when targets leave service discovery determine whether Prometheus captures the final samples.

When an application shuts down, metrics-related resources must also be handled in order: stop accepting new work, finish or cleanly cancel in-flight tasks, allow a final publish if supported by the registry, and then close the registry and application-owned clients. Do not assume every registry automatically sends a final snapshot on close; that behavior depends on the registry type and implementation version.

## 1. Distinguishing Push and Pull Models

Micrometer supports multiple registries with different data transfer mechanisms. Two common models are push and pull:

| Characteristic | Push registry | Pull registry |
| --- | --- | --- |
| Active initiator | Application sends data to the backend. | Backend such as Prometheus calls the application's endpoint. |
| Collection schedule | Registry typically has a periodic publish schedule. | Prometheus controls the scrape interval. |
| Connectivity | Application needs outbound access to the backend, typically over HTTP or a custom protocol. | Prometheus needs inbound access to the application's metrics endpoint. |
| On application shutdown | Must stop publish schedule and release sending resources. | Must coordinate when the endpoint stops serving and when the target leaves service discovery. |
| Examples | Datadog, Graphite, Influx, or certain push exporters. | Prometheus registry scraped via an endpoint. |

Do not apply a single publish schedule to all registries. With Prometheus pull, the application does not need to push metrics periodically; Prometheus scrapes the endpoint per its own configuration. With push registries, the publish interval is usually configured on the registry or corresponding client.

## 2. Understanding Publish Schedules and Step Windows

Push registries typically send data on an interval. For registries based on StepMeterRegistry, the step setting defines the statistical window over which accumulated data is finalized and published. For example, a 30-second step means the backend receives a publish batch roughly every 30 seconds, depending on startup timing and the registry's synchronization mechanism.

Step is not simply a delay before the first send. It also relates to how the registry computes Counter, Timer, DistributionSummary, and windowed statistics:

- A step-based Counter may reflect the increase during a single step rather than the cumulative total since process startup.
- Timers and DistributionSummaries may publish counts, sums, and distributions for observations within the step.
- A step's values may be finalized upon rolling over to the next window.
- When an application shuts down mid-step, part of the data that has not reached its publish time may not be sent.

Not every registry uses the exact same step model. Check the specific registry's documentation and configuration before interpreting data. In particular, do not assume a push registry's step has the same semantics as Prometheus's scrape interval.

### Choosing an Appropriate Interval

| Interval | Pros | Cost or risk |
| --- | --- | --- |
| Too short | Data reaches the backend faster. | Increases requests, network overhead, ingest costs, and backend load. |
| Too long | Fewer requests and lower overhead. | Dashboards and alerts react slowly; unpublished data may be lost on abrupt process termination. |
| Aligned with operational goals | Balances observability latency and cost. | Must measure load, meter count, and backend capacity before finalizing. |

Choose step based on desired alert latency, series count, backend limits, and application capacity. Do not set an ultra-short step just so charts appear to update continuously.

## 3. Distinguishing Recording Time, Step, and Scrape

The following three points in time have distinct meanings:

1. **Event recording:** code calls increment, record, or updates a Gauge's backing state.
2. **Publish step:** a push registry rolls over the window's data and sends it to the backend.
3. **Scrape:** Prometheus reads data currently exposed on the endpoint.

An event can be recorded immediately yet not appear in a push backend until the next publish. Similarly, with Prometheus pull, the value is already in the registry, but Prometheus only stores it at the next scrape.

Example:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Registry as Micrometer registry
    participant Backend as Metrics backend
    App->>Registry: Counter.increment()
    Note over Registry: Value is updated in memory
    Registry->>Backend: Publish per step
    Note over Backend: Backend stores published sample
~~~

For Prometheus, replace the publish step with a scrape request from Prometheus to the endpoint. When investigating data latency, clarify whether you are referring to recording time, publish time, or scrape time.

## 4. Configuring the Publish Schedule for a Push Registry

Each registry has its own configuration for step, endpoint, authentication, and timeouts. Conceptual configuration example:

~~~yaml
metrics:
  export:
    push:
      enabled: true
      step: 30s
      connect-timeout: 2s
      read-timeout: 5s
~~~

This is an illustrative structure for an application; actual property names must match the registry and Spring Boot integration in use. Do not copy these exact keys into application.yml if the library does not define them.

In Micrometer, registry configuration typically provides properties such as URI/endpoint, step or publish interval, connect timeout, read timeout, and authentication credentials. Place environment-specific values in configuration rather than hardcoding them in binders or business logic.

Some registries start their publish schedule during initialization; some APIs allow separate lifecycle control. Follow the documentation of the implementation in use. Do not create an extra ScheduledExecutorService to call publish if the registry already manages its own scheduler.

## 5. Timeouts and Connection Management

Connections to metrics backends are still standard network connections and can encounter DNS failures, slow TLS handshakes, authentication failures, timeouts, or overloaded backends. Configuring timeouts caps how long a single publish occupies resources.

| Component | Purpose | How to choose |
| --- | --- | --- |
| Connect timeout | Limits time to establish a connection. | Sufficient for DNS, TCP, and TLS in the deployment environment; not so long that the scheduler stalls. |
| Read/response timeout | Limits time waiting for backend response. | Based on actual latency and backend SLA. |
| Publish step | Governs how often data is sent. | Should not be shorter than the backend's sustainable processing capacity. |
| Retry/backoff | Handles transient errors. | Bounded; avoid endless retries or unbounded queues. |
| Connection pool | Reuses HTTP connections if supported by client. | Bound pool size and release when registry/client closes. |

If publishing takes longer than the interval, sends may overlap or the scheduler may be delayed depending on the implementation. Inspect the specific registry's behavior, publish error logs, and send duration metrics. Do not assume all registries skip, queue, or run concurrently in the same way.

## 6. Handling Publish Errors Without Impacting the Application

Metrics are observability data, so metrics delivery errors should not break the primary business flow. A failed publish should be logged or tracked via an appropriate health mechanism, but should not fail business requests just because the metrics backend is temporarily unresponsive.

Principles to apply:

- Set bounded connect/read timeouts.
- Cap retry attempts and use backoff if supported by the client.
- Avoid synchronous retries on business request threads.
- Do not allow send queues to grow without bound when the backend is down.
- Track export errors via logs, health indicators, or an independent metric when possible.
- Avoid recording export errors solely into a meter that also depends completely on the failing export backend.

Not every backend can recover data lost after a failed publish. Check whether the registry retains data for resending, drops the failed window, or continues with the next window. This is an important distinction when evaluating acceptable data loss.

## 7. Closing the Registry and Releasing Resources

A registry may own or reference schedulers, HTTP clients, connection pools, threads, and buffers. If an application creates a registry manually, it must ensure its lifecycle ends cleanly.

Steps commonly requiring consideration:

1. Stop accepting new work so measurements do not continue growing during shutdown.
2. Wait for in-flight requests or jobs to complete within an allowed time limit.
3. Record final states of completed operations.
4. If the registry supports a final flush/publish, invoke it according to the API and order specified in documentation.
5. Stop the scheduler or publisher so no new sends are triggered.
6. Close the registry and any clients/resources owned directly by the application.
7. Confirm the process exits within the deployment environment's termination grace period.

Not every registry performs a final publish on close. Some registries stop the scheduler and release resources; data from an incomplete step may not be sent. If a final flush must be guaranteed, inspect the registry's specific API and execute it before closing network resources.

Do not call close repeatedly from different owning components. Clearly determine whether the registry is created by Spring Boot, custom configuration, or manual code, and let a single lifecycle owner be responsible for closing it.

## 8. Spring Boot Manages Registries via Bean Lifecycle

In a Spring Boot application, the registry is created and managed as a bean by auto-configuration. When the ApplicationContext closes, Spring invokes bean destruction callbacks; the registry can stop background resources and close components belonging to its lifecycle.

When using a Spring Boot auto-configured registry, do not create an extra manual shutdown hook to close the same registry. Closing twice from multiple places can cause errors or make lifecycle ordering unpredictable.

If declaring a custom registry bean yourself, declare an explicit destroy method:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsExportConfiguration {

    @Bean(destroyMethod = "close")
    MeterRegistry customMeterRegistry() {
        return createConfiguredRegistry();
    }

    private MeterRegistry createConfiguredRegistry() {
        // Create and configure the registry for the selected backend.
        throw new UnsupportedOperationException("Provide backend configuration");
    }
}
~~~

This is an illustrative skeleton; replace the registry creation with the actual backend implementation and configuration. If the bean is managed by another auto-configuration or already has its own lifecycle callback, do not add a second close path.

For client beans created separately by the application, let Spring manage those clients with a destroy method or corresponding lifecycle interface. Ensure registry and client have a proper shutdown order: the publisher must stop using the client before the client is closed.

## 9. Shutdown Order When Work Is In Progress

If the registry is closed too early, remaining requests or jobs may attempt to record meters after the exporter has stopped. If the application waits indefinitely for all work, it may exceed the shutdown timeout allowed by the platform.

A general sequence:

~~~mermaid
flowchart TD
    A[Receive shutdown signal] --> B[Stop accepting new work]
    B --> C[Drain in-flight requests and jobs]
    C --> D[Record final outcomes]
    D --> E[Flush if supported by registry]
    E --> F[Close registry and publisher]
    F --> G[Close remaining clients/resources]
    G --> H[Process exits]
~~~

Steps can be adapted to the framework and registry, but the rule is never to close a client before the publisher using that client. Likewise, do not stop MeterRegistry while other components still need to record final measurements.

Set an appropriate drain deadline. If the deadline expires, define a clear policy: cancel remaining tasks, log, finish shutdown, and accept losing unpublished metrics. Metrics should not push the process past the platform's termination deadline.

## 10. Handling the Final Publish

A final publish can be useful when the application exits gracefully and needs to send accumulated data. However, verify three things:

- Whether the registry provides a manual flush/publish API.
- Whether that API sends incomplete-step data or only pushes finalized data.
- Whether the API is synchronous and waits for backend response or only schedules async work.

Do not call an assumed publish method on the generic MeterRegistry interface. Flush/publish APIs are implementation-specific; misusing them may fail to compile or produce unexpected behavior.

If the registry does not support a final flush, pick a step and termination policy so potential data loss on shutdown stays within acceptable bounds. If every individual event must be persisted accurately, metrics do not replace event logs or durable databases.

## 11. Prometheus Pull During Application Shutdown

The Prometheus registry typically has no periodic send schedule from the application. The application exposes an endpoint for Prometheus to scrape. During shutdown, what needs coordination is keeping the endpoint serving while service discovery still considers the target alive.

In an orchestrator environment:

- Mark the instance as no longer accepting new traffic via readiness probes or an equivalent mechanism.
- Allow in-flight requests to complete within the drain deadline.
- Keep the metrics endpoint active for as long as needed if Prometheus may still scrape the target.
- Only then terminate the process and let service discovery remove the target.

Do not rely on a final scrape as an absolute guarantee. Prometheus has its own scrape schedule; the application may exit before the next scrape occurs. If shutdown events need tracking, publish lifecycle state or process start time while the application is running, and rely on up and service discovery to detect stopped targets.

When a target can no longer be scraped, Prometheus marks the target's series as stale and sets up to 0 while the target remains monitored. If the target is removed from service discovery entirely, the corresponding up series may also disappear; alerts must account for both cases.

## 12. Closing CompositeMeterRegistry and Multiple Registries

CompositeMeterRegistry forwards meters to child registries added to the composite. When using multiple backends, determine who owns each child registry and who is responsible for closing them.

Principles:

- Do not close a child registry while the composite or another component still needs to use it.
- Avoid having two beans both responsible for closing a single registry.
- If the application creates child registries manually, declare their lifecycles explicitly.
- Close publishers and clients in dependency order.
- Check how CompositeMeterRegistry handles child registries on close in your Micrometer version; do not assume all child registries are closed automatically under the same policy.

If a registry is shared outside an ApplicationContext, a higher-level owner must manage its lifecycle. Do not close a shared resource just because one individual component finishes.

## 13. Manual Registry Management Example

For Java applications without Spring Boot where code creates the registry itself, use a single lifecycle owner:

~~~java
import io.micrometer.core.instrument.MeterRegistry;

public final class MetricsRuntime implements AutoCloseable {

    private final MeterRegistry registry;

    public MetricsRuntime(MeterRegistry registry) {
        this.registry = registry;
    }

    public MeterRegistry registry() {
        return registry;
    }

    @Override
    public void close() {
        registry.close();
    }
}
~~~

Use within a scope with a clear lifecycle:

~~~java
try (MetricsRuntime metrics = new MetricsRuntime(createRegistry())) {
    runApplication(metrics.registry());
}
~~~

This example demonstrates ownership: MetricsRuntime is responsible for closing the registry passed into it. Only use this pattern when the object truly owns the registry. If the registry is shared or framework-managed, do not wrap it in a second owner that might close resources prematurely.

For applications with asynchronous work, runApplication must complete or drain required tasks before the try block exits. Otherwise, the registry may be closed while workers are still recording meters.

## 14. Avoiding Duplicate Schedulers and HTTP Clients

A design mistake is creating a new scheduler or HTTP client each time a binder or meter is initialized. This can cause threads, connection pools, and socket resources to scale up with the number of components.

Recommendations:

- Let the registry manage its own publish scheduler.
- Use clients configured and managed with a clear lifecycle.
- Reuse connection pools when supported by the implementation.
- Do not create a separate publisher per meter.
- Do not call bindTo or register registries repeatedly just to trigger send schedules.
- Close clients after the publisher has stopped.

A MeterBinder only registers meters; it should not become a place that spawns schedulers, starts background threads, or manages backend connections.

## 15. Testing Publish Schedules and Shutdown

Lifecycle tests should verify observable behavior rather than relying on long sleeps or flaky timing. You can use a fake HTTP server, mock transport, or test registry appropriate for the implementation.

Scenarios to test:

1. Push registry publishes at the configured interval.
2. Publish failures due to timeouts do not fail business requests.
3. Transient errors are handled with bounded retry/backoff.
4. Closing the registry stops the scheduler and generates no new sends after shutdown completes.
5. If a final flush API exists, verify it is called before the client closes.
6. Pull registry continues exposing metrics during the expected drain window.
7. Multiple registries do not accidentally close shared clients or child registries.
8. Shutdown is bounded and does not hang indefinitely when the metrics backend is unresponsive.

Example unit test for manual registry ownership:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;

class MetricsRuntimeTest {

    @Test
    void closesTheRegistryItOwns() {
        MeterRegistry registry = mock(MeterRegistry.class);

        try (MetricsRuntime runtime = new MetricsRuntime(registry)) {
            // Application work uses runtime.registry().
        }

        verify(registry).close();
    }
}
~~~

This is a unit test for resource-closing responsibility. With a real push registry, add integration tests to verify the scheduler, HTTP client, and sending behavior per the implementation's documentation.

## 16. Observing the Publisher Itself

To operate export reliably, monitor the export pipeline itself:

- Duration of each publish.
- Count of successful and failed publishes.
- Connection, timeout, authentication, and backend response errors.
- Retry counts and backoff delays.
- Scheduler status or timestamp of the most recent successful publish.
- Number of meters/series exported.

Do not create dynamic tags from exception messages, URLs containing tokens, or request IDs for export metrics. Use normalized error types such as timeout, connection, authentication, or server_error to keep cardinality low.

If the publisher fails and the metrics backend goes down, ensure alternative diagnostic paths exist such as local logs, health endpoints, or platform telemetry. You cannot rely solely on a failing backend to report that export is failing.

## 17. Common Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Confusing scrape interval with push step | Misinterpreting update latency and statistical windows. | Distinguish Prometheus's scrape schedule from a push registry's publish schedule. |
| Setting step too short | Increases requests, overhead, and ingest costs. | Choose intervals based on operational goals and backend capacity. |
| Unbounded timeouts | Publish threads held indefinitely, slowing shutdown. | Configure finite connect/read timeouts. |
| Unbounded retries | Cascading load or unbounded send queue growth. | Cap retries, use backoff, and bound queues. |
| Assuming close always sends final data | Incomplete-step data may be skipped. | Check the registry's flush API and design a termination policy. |
| Closing HTTP client before registry | Publisher lacks a client to send final data. | Stop/flush publisher before closing the client. |
| Closing registry too early | Running tasks record metrics into a closed registry. | Stop accepting new work and drain tasks first. |
| Closing registry twice from multiple beans | Unpredictable lifecycle and potential errors. | Designate a single owner. |
| Creating schedulers/clients in each binder | Leaks threads, sockets, and resources. | Let the registry or one lifecycle component manage shared resources. |
| Expecting a final scrape after target removal | Prometheus no longer has a target to scrape. | Coordinate readiness, drain, and service discovery. |

## 18. Pre-Release Checklist

- [ ] Determined whether the registry uses push or pull.
- [ ] Step/publish interval is not confused with scrape interval.
- [ ] Publish interval aligns with observation latency and backend costs.
- [ ] Connect timeout and read timeout are finite.
- [ ] Retry/backoff is bounded and does not create an unbounded queue.
- [ ] Understood whether the registry retains data when publish fails.
- [ ] Verified registry close behavior and final flush capability.
- [ ] Only one component owns closing responsibility for each registry.
- [ ] Spring Boot auto-managed registry is not manually closed a second time.
- [ ] In-flight tasks are drained before the registry stops.
- [ ] Publisher stops before HTTP clients/connection pools close.
- [ ] Prometheus endpoint keeps serving while the target still needs to be scraped.
- [ ] Shutdown completes within the platform's allowed termination window.
- [ ] Logs or health signals exist to diagnose export failures.

Proper management of publish schedules and shutdown ensures metrics reflect recorded measurements accurately, limits data loss at end-of-life, and prevents schedulers or connections from lingering after the application stops. Start by identifying push vs. pull, then manage step, timeouts, retries, and lifecycles according to the exact registry in use.
