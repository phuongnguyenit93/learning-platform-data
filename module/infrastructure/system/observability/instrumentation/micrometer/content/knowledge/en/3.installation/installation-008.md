# Managing Registry Closing and Resources on Application Shutdown

An application using Micrometer needs to manage the lifecycle of its MeterRegistry and auxiliary resources created during metrics export. If a registry or scheduler continues running after the application has stopped business processing, the process may retain unnecessary threads, connections, or background tasks. If the registry is closed too early, in-flight requests finishing up may fail to record their final measurements.

The core principle is that **every resource must have a clear lifecycle owner**. The component that creates and manages a resource is responsible for closing it when its usage scope ends. In Spring Boot, the ApplicationContext is typically the owner of registry beans and closes them when the context stops. For registries created manually in a standalone Java application, the code that creates the registry must close it accordingly.

## 1. Which Resources Need to Be Managed?

MeterRegistry is the entry point for meter recordings. Depending on the implementation, a registry may manage additional resources such as a scheduler used for periodic data export, clients, or buffers for sending metrics. Not all registries behave identically: pull-based registries generally wait for the monitoring system to read data, whereas push or step registries may run background tasks to send data periodically.

Beyond the registry, an application may own related resources:

| Resource | Examples | Responsibility on Shutdown |
|---|---|---|
| MeterRegistry | SimpleMeterRegistry, registries for Prometheus or other backends | Close registries created and owned by the application |
| Export scheduler | Scheduler of a push/step registry or a custom scheduler | Stop scheduling and wait for in-flight tasks within a reasonable bound |
| Executors and workers | Thread pools used for custom metrics tasks | Stop accepting new tasks, finish or cancel remaining tasks |
| Custom clients or exporters | HTTP clients or exporters instantiated by the application | Close if the application owns that resource |
| Server serving scrape endpoints | Standalone HTTP server serving metrics | Stop the server according to the server's lifecycle |
| Objects observed by Gauges | Queues, caches, pools, or business data structures | Keep objects alive while measurement is needed and release per business lifecycle |

Registering a meter does not mean each individual meter needs to be closed separately. Normally, MeterRegistry manages registered meters; when the registry's lifecycle ends, the registry performs cleanup belonging to its implementation. Resources external to the registry, such as application-created executors, still require separate management.

### Pull Registries vs. Push Registries

In the pull model, the monitoring system actively reads measurements from an endpoint. The registry usually holds meter state to answer scrapes. If the endpoint is served by a separate HTTP server, that server's lifecycle belongs to the component managing the server.

In the push or step model, the registry may export measurements periodically. The scheduler and export tasks need to stop when the registry closes. Closing a registry should not be assumed to guarantee every backend receives a final push; final flush or publish behavior depends on the implementation and configuration. If operational requirements call for a final send, use a flush mechanism supported by the backend and verify the behavior of the deployed version.

## 2. Identifying the Owner of MeterRegistry

Before writing registry-closing code, determine where the registry is created and who owns its lifecycle.

- A registry created and registered as a bean by Spring Boot auto-configuration is generally managed by the Spring ApplicationContext.
- A registry manually created inside a Spring configuration should be declared as a lifecycle-managed bean so Spring closes it when the context ends.
- A registry created in a standalone Java program must be closed within the scope of the code that created it.
- A registry shared across multiple services or components should only be closed by its shared owner. Components receiving a registry via dependency injection must not close a shared resource on their own.

This rule prevents duplicate closing or premature closing. For example, a service receiving MeterRegistry via its constructor only needs to register Counters or Timers. The service does not own the registry, so it should not call close in its own shutdown method. If multiple components share one registry, one component closing it can prevent the remaining components from recording measurements.

## 3. Spring Boot Managing the Registry via ApplicationContext Lifecycle

In a Spring Boot application, use the configured MeterRegistry and inject it into components. When ApplicationContext stops, Spring runs bean destruction and invokes destruction callbacks on beans that support them. A MeterRegistry managed as a bean can therefore be closed according to the context lifecycle.

Example of a component that only uses the registry:

~~~java
@Component
public class CheckoutMetrics {

    private final Counter completedOrders;

    public CheckoutMetrics(MeterRegistry meterRegistry) {
        this.completedOrders = meterRegistry.counter("checkout.orders.completed");
    }

    public void recordCompletedOrder() {
        completedOrders.increment();
    }
}
~~~

CheckoutMetrics only uses the injected registry. The component does not need to close the Counter or MeterRegistry itself. When the application stops, Spring manages the registry bean lifecycle and performs the appropriate destruction step.

If the application creates a custom registry itself, declare the registry as a bean so Spring manages it:

~~~java
@Configuration
public class MetricsConfiguration {

    @Bean(destroyMethod = "close")
    MeterRegistry reportingMeterRegistry() {
        return new SimpleMeterRegistry();
    }
}
~~~

Declaring a destroy method makes explicit that the custom registry must be closed when the bean is destroyed. Before creating a bean like this example, check whether the application already has an appropriate registry from auto-configuration. Creating unnecessary extra registries can cause meters to be recorded into one registry while the monitoring system reads another.

Do not call close on an injected registry inside short-lived components such as controllers, business services, or request handlers. Also avoid creating a new registry per request. A registry is typically an application-scoped shared resource and must outlive individual requests.

## 4. Closing the Registry in Standalone Java

When there is no Spring or container managing lifecycles, the code creating the registry must define its scope clearly and close it upon leaving that scope. If MeterRegistry is used within a bounded block of work, try-with-resources can be used:

~~~java
public class MetricsExample {

    public static void main(String[] args) {
        try (MeterRegistry registry = new SimpleMeterRegistry()) {
            Counter counter = registry.counter("batch.jobs.completed");

            runBatch(counter);
        }
    }

    private static void runBatch(Counter counter) {
        // Process batch and update metrics.
        counter.increment();
    }
}
~~~

When the try block exits, the registry is closed even if processing throws an exception. This fits bounded tasks, command-line tools, or one-shot programs.

For long-running applications, place the registry at application scope and close it during the application's shutdown sequence. Avoid creating a registry on every method call and letting it lose references without an explicit close step. Simply losing references does not replace resource management and can leave threads or connections alive.

## 5. Stopping Application-Owned Schedulers and Executors

Some push/step registries have an internal scheduler and manage it within the registry's lifecycle. When using a built-in registry, let the implementation stop its own resources through the supported registry close mechanism.

Applications may also create their own scheduler to compute or export custom measurements. That resource needs its own lifecycle. The example below shows a bean managing a ScheduledExecutorService:

~~~java
public final class MetricsBackgroundTask implements AutoCloseable {

    private final MeterRegistry registry;
    private final ScheduledExecutorService executor =
            Executors.newSingleThreadScheduledExecutor();

    public MetricsBackgroundTask(MeterRegistry registry) {
        this.registry = registry;
        executor.scheduleAtFixedRate(
                this::collect,
                0,
                30,
                TimeUnit.SECONDS
        );
    }

    private void collect() {
        registry.counter("metrics.background.collections").increment();
    }

    @Override
    public void close() {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException exception) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This object can be registered as a Spring bean:

~~~java
@Configuration
public class BackgroundMetricsConfiguration {

    @Bean(destroyMethod = "close")
    MetricsBackgroundTask metricsBackgroundTask(MeterRegistry registry) {
        return new MetricsBackgroundTask(registry);
    }
}
~~~

When the context stops, Spring calls close on the bean. The executor stops accepting new scheduled runs and waits for a bounded period for any running task to finish. If time expires, shutdownNow requests cancellation of remaining tasks. Restoring the interrupt flag preserves the interruption signal for the thread executing the shutdown sequence.

Do not create an executor solely to replace a scheduler already managed by a registry. Before writing custom export scheduling, check whether the chosen registry already provides a publishing mechanism. Every additional scheduler adds threads and another lifecycle to control.

## 6. Safe Shutdown Order

Shutdown order affects the ability to record measurements for final operations. Closing the registry while requests or workers are still recording meters can cause final data to be missed or writes to fail depending on the implementation.

A sound shutdown sequence includes these steps:

1. **Stop accepting new work**: stop accepting new requests, messages, or scheduled runs according to your application's mechanism.
2. **Wait for in-flight work**: allow active requests and workers to finish within the configured graceful shutdown window.
3. **Stop custom producers and schedulers**: prevent new background tasks from generating measurements once the application enters shutdown.
4. **Complete data export if needed**: invoke a final flush or publish only when supported by the registry/backend and explicitly required by the application.
5. **Close the registry and auxiliary resources**: close registries owned by the application, then close custom clients or resources in proper dependency order.
6. **Exit the process**: confirm background threads have stopped and no tasks keep the process alive unexpectedly.

In Spring Boot, many of these steps are coordinated by the lifecycle of the ApplicationContext, web server, and beans. Configure graceful shutdown according to actual processing times. If a worker records into MeterRegistry, inject the registry via constructor so Spring recognizes the dependency relationship; the worker bean will then be destroyed before the registry it uses. For applications manually managing threads or exporters, declare lifecycles for them and establish a stop order so workers do not record metrics after the registry has closed.

Do not rely solely on a custom JVM shutdown hook in a Spring Boot application. Shutdown hooks can run at times that are hard to coordinate with the context lifecycle and dependent beans. Use the framework's lifecycle when the framework owns the application. For standalone Java programs without a container, try-with-resources or a centralized shutdown point can manage resources cleanly.

## 7. Composite Registries and Multiple Backends

CompositeMeterRegistry allows a group of meters to be forwarded to multiple child registries. This pattern is useful when an application needs to export the same measurements to multiple systems or swap target registries by configuration.

When using multiple registries, list every created registry and its owner. The composite registry connects the meters; adding a child registry into a composite should not be treated as replacing the child registry's resource-ownership contract. If the application creates child registries with their own schedulers, clients, or connections, clearly designate which bean or component is responsible for closing them. Avoid having multiple components call close on a shared registry.

Conceptual structure example:

~~~java
CompositeMeterRegistry composite = new CompositeMeterRegistry();
MeterRegistry primary = createPrimaryRegistry();
MeterRegistry secondary = createSecondaryRegistry();

composite.add(primary);
composite.add(secondary);
~~~

In this example, the application creates all three registries. Therefore, the lifecycle design must clearly specify where the composite and each child registry are closed according to the contract of the implementation in use. If registries are declared as beans, let the container manage bean destruction according to dependencies and lifecycle configuration. Do not close child registries from a business component merely because that component records meters into the composite.

## 8. Gauges and Observed Object Lifecycle

A Gauge typically observes the current value of an object rather than storing a cumulative counter. Many Gauge implementations hold a weak reference to the observed object. Therefore, the application must maintain a strong reference to the object for as long as it wants to monitor it.

~~~java
@Component
public class QueueMetrics {

    private final Queue<Job> pendingJobs = new ConcurrentLinkedQueue<>();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "jobs.pending",
                pendingJobs,
                Queue::size
        ).register(registry);
    }

    public void enqueue(Job job) {
        pendingJobs.add(job);
    }
}
~~~

In this example, QueueMetrics holds a reference to pendingJobs for the component's entire lifecycle. If you create a queue in a local variable, register a Gauge, and retain no reference, the object may be garbage-collected and the Gauge will no longer reflect the expected value.

When a short-lived business object ends its lifecycle, consider removing the corresponding dynamic meter if it is no longer meaningful. Registering a new meter per object and keeping every meter indefinitely in the registry can cause meter counts to grow without bound. For application-wide meters such as request counts, error counts, or shared queue sizes, the lifecycle usually aligns with the registry and the bean owning the object.

## 9. Common Lifecycle Pitfalls

| Error | Consequence | Resolution |
|---|---|---|
| Not closing an application-created registry | Schedulers, threads, or export resources may remain active | Bind the registry to a lifecycle bean or use try-with-resources |
| Closing an injected registry from a business component | Other components lose the ability to record metrics | Only the registry owner should close the registry |
| Closing the registry before workers finish | Measurements from final work may be lost | Stop accepting work, wait for workers, then close the registry |
| Creating a registry or executor per request | Increases thread and resource count, hard to control | Use application-scoped shared resources |
| Assuming close always sends a final publish | Final data may not reach the backend | Check the contract and use supported flush if needed |
| Closing the same resource repeatedly from multiple beans | May cause errors or implementation-dependent behavior | Design a single owner |
| Gauge referencing an object no longer strongly held | Measured values may become invalid | Keep the object alive for the meter's lifecycle |
| Creating dynamic meters without removing them | Meter count grows over time | Define meter lifecycles and remove meters when appropriate |

Another issue is shutdown timeout. Waiting indefinitely on a hung executor or exporter can prevent the process from exiting. Stopping immediately can cut off in-flight tasks mid-execution. Set bounded wait timeouts, log when forced termination is required, and pick limits based on your system's actual processing times.

## 10. Testing Resource Shutdown

Lifecycle tests must verify that both the registry and auxiliary resources stop. Do not test only that the application starts up and records meters.

Scenarios that should be tested include:

- Manually created registries close when a try block ends or when the Spring ApplicationContext closes.
- Components using a registry do not close the shared registry themselves.
- Schedulers stop running after the bean managing the scheduler is destroyed.
- In-flight tasks are awaited for a bounded duration; timeout cases trigger forced shutdown.
- Errors in background tasks do not bypass the shutdown sequence.
- For push/step registries, verify the scheduler stops running and separately test final publish behavior if the backend requires it.
- For Gauges, observed objects stay alive for the right duration and dynamic meters are removed when the business lifecycle ends.

You can use a simple in-memory MeterRegistry to test meter-recording code, while testing scheduler or exporter shutdown requires observing the corresponding resource itself. With Spring Boot, closing the ApplicationContext in a test verifies bean destruction callbacks. Avoid testing solely by sleeping for a fixed duration; check executor state or use synchronization signals to confirm tasks have stopped.

## 11. Deployment Checklist

Before releasing instrumentation to production, verify:

- [ ] Every MeterRegistry has an identified lifecycle owner.
- [ ] Spring Boot-created registries are managed within the ApplicationContext.
- [ ] Manually created registries are closed via bean lifecycle or try-with-resources.
- [ ] Business components only use injected registries and do not close shared registries.
- [ ] Application-created schedulers, executors, clients, and servers have explicit stop steps.
- [ ] The application stops accepting new work and waits for in-flight work before closing the registry.
- [ ] Any final flush requirement has been verified for the specific registry/backend.
- [ ] Gauges retain observed objects throughout the measurement lifecycle.
- [ ] Dynamic meters have removal rules to prevent unbounded growth.
- [ ] Tests confirm background resources actually stop after shutdown.

Lifecycle management is part of quality instrumentation. A registry needs to stay alive long enough to record application activity, yet close at the right time to release resources. When ownership is clearly defined, resources are bound to Spring's lifecycle or try-with-resources scopes, and workers stop before the registry, the application can shut down cleanly while preserving the reliability of operational metrics.
