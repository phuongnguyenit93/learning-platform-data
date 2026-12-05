# ThreadLocal and Its Default Limitations

## 1. Context: Why Doesn't ThreadLocal Automatically Follow a Task?

In a Spring Boot application using **Spring Modulith**, a request can pass through the **order** module, publish an **OrderPlaced** event, and then be handled by the **notification** module after the order transaction commits. When execution transitions from the request thread to an executor, from imperative code to Reactor, or to another process, information such as **trace context**, **correlation ID**, **tenant ID**, and **security context** does not automatically follow simply because it is stored in a `ThreadLocal`.

This lesson belongs to the **Context propagation** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This learning module uses Spring Modulith to document application module boundaries and observe interactions in a Spring Boot application through the module graph, Actuator, event metrics, tracing, and context propagation. The focus here is **ThreadLocal and its default limitations**: understanding how thread-bound data works, why this model runs into issues with async/reactive execution, and how Spring/Micrometer transfer context in a controlled manner.

After this lesson, you will be able to:

1. Explain why each thread has its own `ThreadLocal` copy and why switching threads loses context.
2. Identify risks when using thread pools, `InheritableThreadLocal`, Reactor, and asynchronous tasks.
3. Distinguish **ThreadLocal**, **Reactor Context**, **Micrometer Context Propagation**, and data transmitted over messages/HTTP.
4. Use `ThreadLocalAccessor`, `ContextRegistry`, `ContextSnapshot`, and `ContextPropagatingTaskDecorator`.
5. Configure propagation for `@Async` and Reactor according to your Spring Boot version.
6. Verify trace/log correlation across Spring Modulith async listeners without confusing context propagation with transaction propagation.

## 2. How Does ThreadLocal Store Data Per Thread?

`ThreadLocal<T>` provides a variable where **each accessing thread has an independent copy of the value**. Two threads reading the same `ThreadLocal` object can still receive two different values, because the value is bound to the executing thread rather than to a request, task, user, or application module.

~~~java
public final class RequestContext {

    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    private RequestContext() {
    }

    public static void set(String requestId) {
        REQUEST_ID.set(requestId);
    }

    public static String get() {
        return REQUEST_ID.get();
    }

    public static void clear() {
        REQUEST_ID.remove();
    }
}
~~~

If thread A calls `RequestContext.set("req-101")`, only thread A sees that value. Thread B calling `RequestContext.get()` receives B's own value, typically `null` if uninitialized. When thread A finishes its task, the value does not automatically turn into another thread's data.

~~~mermaid
flowchart TD
    TL["ThreadLocal object: REQUEST_ID"]
    TL --> A["Thread A: req-101"]
    TL --> B["Thread B: null"]
    TL --> C["Thread C: req-303"]
    A --> A1["Code on A reads req-101"]
    B --> B1["Code on B reads null"]
    C --> C1["Code on C reads req-303"]
~~~

This is why `ThreadLocal` is convenient for synchronous, thread-based APIs: code deep in the call stack can read thread-bound information without passing parameters through every method. Several libraries use this mechanism for logging MDC, observation/tracing scopes, locale, or security context.

### Lifecycle of a Value

- `get()` reads the current thread's value; if absent, `initialValue()` or a supplier may be invoked depending on the implementation.
- `set(value)` assigns the value for the current thread.
- `remove()` clears the value for the current thread. The next `get()` may reinitialize the default value.

Clean up data in `finally` or use a closeable scope to restore the previous state:

~~~java
RequestContext.set("req-101");
try {
    handleRequest();
}
finally {
    RequestContext.clear();
}
~~~

If you only call `set()` and forget `remove()`, the value can outlive the intended request—especially when threads are reused in a thread pool.

## 3. Default Limitations of ThreadLocal

### 3.1. Does Not Automatically Propagate to Other Threads

This is the most fundamental limitation. `ThreadLocal` has no default mechanism to copy values from the calling thread to the task-executing thread. For example:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

RequestContext.set("req-101");
try {
    executor.submit(() ->
            System.out.println(RequestContext.get()));
}
finally {
    RequestContext.clear();
}
~~~

The task may execute on another worker thread, so the output is not guaranteed to be `req-101`; if the worker has no value set, it is usually `null`. Do not rely on scheduler timing hoping the value somehow remains visible from the source thread.

### 3.2. Thread Pools Reuse Threads

In a server, thread pools typically reuse workers for many requests/tasks. If a prior task sets a value without clearing it, a later task running on the same worker can mistakenly read the leftover data.

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant W as Worker thread-1
    participant R2 as Request B
    R1->>W: set tenant=tenant-A
    W-->>R1: finishes processing but forgets remove
    R2->>W: runs on reused worker
    W-->>R2: get tenant may still return tenant-A
~~~

The risk is not just inaccurate traces. If the data stored in `ThreadLocal` is a tenant, user, or access permission, leakage between two tasks can become a data-isolation or security bug. Therefore:

- Use `try/finally` to clean up data set by your application.
- When restoring context, save the previous state and restore/clear it when the scope closes.
- Do not store large objects or long-lived resources in worker `ThreadLocal`s.
- Write tests that reuse the same worker to catch context leakage.

### 3.3. InheritableThreadLocal Does Not Solve Thread Pools

`InheritableThreadLocal` copies values from parent thread to child thread **at the moment the child thread is created**. That does not mean values are copied on every task submission.

Thread pools usually pre-create workers and reuse them. If a worker was created before a request set its context, it never receives the new value; if a worker already holds an old value, a later task can see inappropriate state. Hence `InheritableThreadLocal` is not a reliable solution for executor context propagation.

### 3.4. Reactive Pipelines Are Not Pinned to a Single Thread

In Reactor, a `Mono`/`Flux` chain can move across multiple schedulers and threads. Multiple subscriptions can share the same thread at different times. Therefore, **`ThreadLocal` is not a suitable context store for reactive flows**.

Reactor provides **Reactor Context** bound to the subscriber/sequence. It travels along the reactive chain regardless of which thread executes an operator.

~~~mermaid
flowchart LR
    S["Subscriber A + Reactor Context A"] --> O1["operator 1 / thread-1"]
    O1 --> O2["publishOn / thread-7"]
    O2 --> O3["operator 2 / thread-7"]
    S2["Subscriber B + Reactor Context B"] --> O4["operator / thread-1"]
~~~

Thread-1 may sequentially execute code for multiple subscribers. If code only reads a per-thread `ThreadLocal`, it cannot tell whether the value belongs to subscriber A or B.

### 3.5. Does Not Cross Processes or the Network

`ThreadLocal` is meaningful only inside the current JVM and thread. When calling another HTTP service, sending a Kafka/RabbitMQ message, or writing an event to a database, the value does not automatically appear in the receiving process. To cross that boundary, you must use well-defined headers/metadata such as W3C `traceparent`, allowed baggage, or a correlation ID in the message.

### 3.6. Not All Context Types Can Be Safely Copied

Trace context, MDC, tenant context, security context, and transaction context each have their own rules. Copying a value does not automatically make the underlying object thread-safe for concurrent use. Specifically:

- Do not copy an `EntityManager`, JDBC connection, or transaction resource to another thread.
- Do not assume `SecurityContext` is propagated merely because Micrometer observation is propagated.
- Do not put access tokens, cookies, personal data, or sensitive payloads into baggage/trace attributes.
- Only propagate values with defined accessors and lifecycles.

### 3.7. Virtual Threads Do Not Automatically Solve Propagation

A virtual thread is still a `Thread` instance, so each virtual thread has its own `ThreadLocal` values. Creating a new virtual thread does not automatically copy every value from the submitting thread. Virtual threads reduce the need to maintain a large platform-thread pool and avoid some worker-reuse issues, yet **the boundary between two threads still exists**. When trace/tenant context must cross task boundaries, an appropriate propagation mechanism is still needed—while also avoiding storing large objects in `ThreadLocal` across huge numbers of virtual threads.

## 4. Context Propagation Is the Bridge Layer

The **Micrometer Context Propagation** library moves data between different context mechanisms, such as:

- Imperative code using `ThreadLocal`.
- Reactive code using Reactor `Context`.
- Asynchronous tasks running on executors/thread pools.
- Other context types with an appropriate `ContextAccessor`.

When your application directly uses APIs such as `ThreadLocalAccessor`, `ContextSnapshot`, or needs the Reactor bridge, ensure `io.micrometer:context-propagation` is on the classpath. Gradle example, with the version managed by a compatible BOM:

~~~groovy
dependencies {
    implementation 'io.micrometer:context-propagation'
}
~~~

Reactor Core since 3.5 integrates this library's SPI; `ReactorContextAccessor` is discovered via `ServiceLoader` when the required dependencies are present. You do not need to manually instantiate or call Reactor's internal accessor in application code.

Core abstractions:

| Component | Role |
| --- | --- |
| **ThreadLocalAccessor** | Reads, sets, and clears the value of a specific `ThreadLocal`. |
| **ContextAccessor** | Reads/writes data from map-like or other context types. |
| **ContextRegistry** | Registers accessors so the library knows how to retrieve and restore each value type. |
| **ContextSnapshot** | Point-in-time snapshot of context values used to restore them in another scope. |
| **ContextSnapshotFactory** | Creates snapshots according to the registry and capture options. |
| **ContextPropagatingTaskDecorator** | Wraps Spring executor tasks to capture and restore context around task execution. |

~~~mermaid
flowchart TD
    TL["ThreadLocal on request thread"] --> A["ThreadLocalAccessor"]
    RC["Reactor Context"] --> CA["ContextAccessor"]
    A --> REG["ContextRegistry"]
    CA --> REG
    REG --> SNAP["ContextSnapshot"]
    SNAP --> TASK["Task / Executor / Reactive stage"]
    TASK --> RESTORE["Restore values in scope"]
    RESTORE --> CODE["Target code reads context"]
~~~

Context Propagation does not replace the underlying context storage. Imperative code can continue using `ThreadLocal`; Reactor code should continue using Reactor Context. The library **bridges across boundaries** between those storage mechanisms.

## 5. ThreadLocalAccessor: Registering Application-Owned Values

Libraries such as Micrometer provide accessors for their observation/tracing contexts. If your application defines a custom `ThreadLocal`, register an accessor so Context Propagation knows how to read, set, and clear the value.

Example of a simple tenant holder:

~~~java
package com.example.shop.context;

public final class TenantContext {

    private static final ThreadLocal<String> TENANT_ID = new ThreadLocal<>();

    private TenantContext() {
    }

    public static String get() {
        return TENANT_ID.get();
    }

    public static void set(String tenantId) {
        TENANT_ID.set(tenantId);
    }

    public static void clear() {
        TENANT_ID.remove();
    }
}
~~~

Accessor connecting the holder to the library:

~~~java
package com.example.shop.context;

import io.micrometer.context.ThreadLocalAccessor;

public final class TenantContextAccessor
        implements ThreadLocalAccessor<String> {

    public static final String KEY = "shop.tenant";

    @Override
    public Object key() {
        return KEY;
    }

    @Override
    public String getValue() {
        return TenantContext.get();
    }

    @Override
    public void setValue(String value) {
        TenantContext.set(value);
    }

    @Override
    public void setValue() {
        TenantContext.clear();
    }
}
~~~

Register the accessor once during application initialization:

~~~java
import io.micrometer.context.ContextRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ContextAccessorConfiguration {

    @Bean
    TenantContextAccessor tenantContextAccessor() {
        TenantContextAccessor accessor = new TenantContextAccessor();
        ContextRegistry.getInstance()
            .registerThreadLocalAccessor(accessor);
        return accessor;
    }
}
~~~

This is an example accessor for **application-managed** tenant data. In multi-tenant systems, determine the authenticated tenant source and validate the value before putting it into context; never trust an arbitrary tenant ID from an unauthenticated header.

The zero-argument `setValue()` method is responsible for **clearing** the `ThreadLocal` when the key is missing from the snapshot or when the scope ends. Skipping this cleanup can leak the prior task's value into the next task on the worker thread.

## 6. ContextSnapshot: Capturing and Restoring in a Scope

Once an accessor is registered, `ContextSnapshot` can capture current values and restore them on another thread. The scope must be closed so the previous state is restored:

~~~java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

ContextRegistry registry = ContextRegistry.getInstance();

TenantContext.set("tenant-A");
ContextSnapshot snapshot = ContextSnapshotFactory.builder()
    .contextRegistry(registry)
    .build()
    .captureAll();

TenantContext.set("tenant-B");
try (var scope = snapshot.setThreadLocals()) {
    // Within this scope, TenantContext.get() returns tenant-A.
    performWork();
}
// When the scope closes, the previous value tenant-B is restored.
TenantContext.clear();
~~~

A snapshot is a capture **at capture time**, not a live reference to the source `ThreadLocal`. If the source value changes after capture, the snapshot does not update automatically. Capture at the right time and bound the scope's lifetime.

In application code, avoid scattering manual capture/restore logic if Spring already provides a decorator or Reactor integration for that boundary. The example above is useful for understanding the underlying mechanism and testing custom accessors.

## 7. Propagating Context to Executors and @Async

For imperative async execution, a common approach is using **ContextPropagatingTaskDecorator** on the executor. The decorator captures context when a task is submitted and restores it when the task runs, then restores the worker's previous state.

### 7.1. Application-Configured Executor

~~~java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncExecutorConfiguration {

    @Bean("applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("shop-async-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

When using `@Async`, specify the executor your application actually configures:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class ReportService {

    @Async("applicationTaskExecutor")
    public void generateReport() {
        // Registered observation/trace context can be restored
        // within task scope if accessors and decorator are configured.
        generate();
    }

    private void generate() {
        // Background work.
    }
}
~~~

`@EnableAsync` must be enabled in application configuration if not configured elsewhere. Having a decorator bean in the context **does not prove every executor uses it**; verify the actual executor bean chosen by `@Async` and confirm it has the decorator attached.

### 7.2. Configuration Differences Across Spring Boot Versions

Spring Boot documentation varies its opt-in mechanism across versions. Do not copy a property from a newer version into an older application without checking configuration metadata:

| Reference version | Auto-configured executor | Application-created executor |
| --- | --- | --- |
| **Spring Boot 3.5** | Observability docs guide providing a `ContextPropagatingTaskDecorator` bean; verify the auto-configured executor actually receives the decorator. | Attach `new ContextPropagatingTaskDecorator()` via `setTaskDecorator(...)`. |
| **Spring Boot 4.2** | Can opt in via `spring.task.execution.propagate-context=true` for the auto-configured `AsyncTaskExecutor`. | Attach `ContextPropagatingTaskDecorator` to application-managed executors. |

Property example for Spring Boot 4.2:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

If the application defines multiple executors, setting a property for the auto-configured executor does not guarantee custom executors are covered. Audit every bean and executor name in use.

## 8. Reactor Context and Default Propagation Modes

In Reactor, per-subscriber data is stored in **Reactor Context**, not `ThreadLocal`. Operators can run on different threads while still accessing the same subscriber context through Reactor's API.

~~~java
Mono.deferContextual(contextView ->
        Mono.just("tenant=" + contextView.get("shop.tenant")))
    .contextWrite(context -> context.put("shop.tenant", "tenant-A"));
~~~

`contextWrite` adds a value to the subscriber's context; `deferContextual` reads that value when the subscription executes. Context does not automatically turn into a `ThreadLocal` in every operator.

### 8.1. Two Reactor Context Propagation Modes

Since Reactor Core 3.5, Micrometer Context Propagation integration supports two modes:

- **Default/limited mode:** restores `ThreadLocal` only in selected operators, notably `handle` and `tap`, when context has been captured and the corresponding accessor is registered.
- **Automatic mode:** restores `ThreadLocal` from Reactor Context across thread boundaries in the reactive chain. This widens automatic coverage but carries overhead and requires accurate state cleanup.

In Spring Boot, the property controlling the mode is `spring.reactor.context-propagation`. Example enabling automatic mode:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

In the default **limited** mode, code inside an arbitrary `map` or `doOnNext` should not assume `ThreadLocal` has been restored. When reactive code needs data, prefer reading directly from Reactor Context; when calling imperative code that depends on `ThreadLocal`, use an appropriate capture/restore mechanism.

### 8.2. Example Distinguishing Context from ThreadLocal

~~~java
static final ThreadLocal<String> TENANT = new ThreadLocal<>();
static final String TENANT_KEY = "shop.tenant";

Mono<String> pipeline = Mono.deferContextual(context ->
        Mono.delay(Duration.ofMillis(10))
            .map(ignored -> "context=" +
                context.getOrDefault(TENANT_KEY, "missing") +
                ", threadLocal=" + TENANT.get()))
    .contextWrite(context -> context.put(TENANT_KEY, "tenant-A"));
~~~

In default/limited mode, `tenant-A` is present in **Reactor Context** but not implicitly present in `TENANT.get()` inside the `map` operator. In automatic mode, `ThreadLocal` can be restored from Context if an appropriate accessor is registered. Exact behavior also depends on subscription timing, schedulers, operators, and configuration.

### 8.3. When Does Default Mode Need Context Capture?

To capture the current `ThreadLocal` at subscription time into Reactor Context, use `contextCapture()`:

~~~java
TENANT.set("tenant-A");
try {
    Mono<String> result = Mono.deferContextual(context ->
            Mono.just(context.getOrDefault(TENANT_KEY, "missing")))
        .contextCapture();

    String tenant = result.block();
}
finally {
    TENANT.remove();
}
~~~

`contextCapture()` uses Context Propagation to capture `ThreadLocal`s with registered accessors and place their values into Reactor Context. It cannot capture a `ThreadLocal` without an accessor. In automatic mode, some blocking operators may perform context capture automatically; do not add it everywhere manually without understanding the lifecycle.

### 8.4. What Are the Limitations of Automatic Mode?

Automatic mode makes `ThreadLocal`s available across operators, yet it must restore and clear values strictly according to the subscriber's Context. Reactor Context is the source of truth; if a key is absent from Context, its accessor must support clearing the `ThreadLocal` so data from an earlier subscription does not leak.

Automatic mode can also affect performance due to capture/restore across many boundaries. Enable it only after benchmarking representative load and inspecting libraries that rely on `ThreadLocal`. For purely reactive code, using Reactor Context directly is usually clearer than relying on `ThreadLocal`.

## 9. Things Context Propagation Does Not Do

Context Propagation transfers **registered values** across a boundary. It does not make arbitrary JVM state copyable and does not replace dedicated management mechanisms.

| Data type | What ThreadLocal/Context Propagation can do | What must not be assumed |
| --- | --- | --- |
| **Observation/trace context** | Restore registered context to link observations/spans and log correlation. | That every exporter succeeds or traces can never split. |
| **MDC/correlation ID** | Can propagate via a matching accessor, keeping logs contextualized. | That MDC auto-syncs with trace context without configuration. |
| **Tenant ID** | Can propagate if an accessor is registered and the source is authenticated. | That the tenant value has already passed authorization checks. |
| **SecurityContext** | Has dedicated Spring Security mechanisms; appropriate executor/delegating wrappers can be used. | That `ContextPropagatingTaskDecorator` automatically carries all security state. |
| **Transaction/JDBC resources** | Thread-bound resources should not be copied to another thread. | That the publisher's transaction continues inside the worker. |
| **Message metadata** | Allowed subset of context can be serialized into headers/messages. | That `ThreadLocal` automatically crosses Kafka, RabbitMQ, or HTTP. |
| **Business objects** | Can be passed as parameters or payloads if design permits. | That a snapshot is an immutable deep copy of every object in context. |

### Transaction Context Is a Separate Boundary

A request may have a JDBC transaction bound to its thread. When submitting a task to an executor, Context Propagation does not transfer that transaction to the worker thread. With Spring Modulith, `@ApplicationModuleListener` typically runs after commit in the listener's own transaction. This is intentional so the listener does not depend on the publisher's open transaction.

If the worker needs to read data, start a new transaction and reload data by business key; never pass an `EntityManager`, connection, or persistence context across threads.

### Security Context Needs Its Own Policy

Spring Security by default typically stores `SecurityContext` in `SecurityContextHolder` using a `ThreadLocal` strategy. For async calls, consider mechanisms such as `DelegatingSecurityContextExecutor`/wrappers or appropriate Spring Security integrations. Only register a custom accessor if you understand the lifecycle, permissions, and post-task cleanup. Do not propagate raw security context to long-running background tasks if business logic does not require the caller's identity.

## 10. Applying to Spring Modulith Event Listeners

Suppose the **order** module publishes `OrderPlaced` after saving an order, while the **notification** module uses `@ApplicationModuleListener` to create an email request. The listener executes asynchronously after commit:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        // Record notification request with eventId to support idempotency.
        createNotificationRequest(event.eventId(), event.orderId());
    }

    private void createNotificationRequest(String eventId, String orderId) {
        // Business implementation omitted.
    }
}
~~~

When the listener runs on another thread, the `ThreadLocal` holding the request's trace context is not present automatically. If the executor running the listener has Context Propagation properly configured, registered observation context can be restored for the task scope. Verify **the actual executor used by Spring Modulith**; a decorator on an unrelated executor has no effect.

~~~mermaid
sequenceDiagram
    autonumber
    participant HTTP as HTTP request thread
    participant O as Order module
    participant DB as Database
    participant E as Event dispatcher
    participant N as Notification worker
    HTTP->>O: placeOrder()
    O->>DB: save order
    O->>E: publish OrderPlaced
    O->>DB: commit transaction
    O-->>HTTP: response
    E-->>N: schedule listener
    Note over E,N: Context must be captured/restored if trace correlation is needed
    N->>DB: listener's own transaction
    N-->>E: listener complete
~~~

Three things not to confuse:

1. **Event published** does not mean the listener has already executed.
2. **Context propagation succeeded** does not mean the publisher's transaction moved to the worker.
3. **Trace ID preserved** does not mean the event was delivered exactly once or that the notification reached the recipient.

Log the **eventId** in both publisher and listener logs. If a retry happens after an application restart or an event travels via a broker, `eventId` remains the business correlation key even when the old trace is no longer in `ThreadLocal`.

## 11. Verifying Propagation with Logs and Tests

### 11.1. Checking via Logs

Record thread name, `traceId`, and correlation/`eventId` on both sides:

~~~text
INFO thread=http-nio-8080-exec-3
  module=order action=event-published
  eventId=e-102 traceId=4bf92f...

INFO thread=shop-async-2
  module=notification action=listener-started
  eventId=e-102 traceId=4bf92f...
~~~

These two lines are only an example when context has been propagated. If `traceId` in the listener is missing or different, check the decorator/executor, accessors, sampling, and retry mechanism. If `eventId` still matches, the two logs can still be correlated at the business layer.

### 11.2. Test Without Context Propagation

A simple executor test can illustrate `ThreadLocal`'s limitation:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
try {
    RequestContext.set("req-101");

    Future<String> result = executor.submit(RequestContext::get);

    // Worker thread has its own ThreadLocal, does not automatically receive req-101.
    assertNull(result.get());
}
finally {
    RequestContext.clear();
    executor.shutdown();
}
~~~

This test proves that a custom `ThreadLocal` does not automatically propagate to a worker. It does not test Micrometer Context Propagation, since `RequestContext` has no accessor or decorator yet.

### 11.3. Test Restoring with Scope

When using `ContextSnapshot`, a test can verify that the value is restored inside the scope and the prior state is restored once the scope closes:

~~~java
TenantContext.set("tenant-A");
ContextSnapshot snapshot = ContextSnapshotFactory.builder()
    .build()
    .captureAll();

TenantContext.set("tenant-B");
try (var scope = snapshot.setThreadLocals()) {
    assertEquals("tenant-A", TenantContext.get());
}
assertEquals("tenant-B", TenantContext.get());
TenantContext.clear();
~~~

For the test above to be meaningful, `TenantContextAccessor` must be registered with the `ContextRegistry` used by the factory. When testing production wiring, use the exact registry/beans used by the real application rather than creating an isolated registry and assuming the executor is configured.

### 11.4. Verification Matrix for Applications

| Scenario | Preconditions | Passing evidence |
| --- | --- | --- |
| Synchronous on same thread | Observation opened within request scope. | Logs/traces read the current context. |
| Async via decorated executor | Accessors registered, task runs through right executor. | Worker reads snapshot; worker state restored after task. |
| Async via undecorated executor | Custom `ThreadLocal` not propagated. | Test shows worker does not receive source thread's value. |
| Reactor default/limited | Context Propagation and capture active; code in `handle`/`tap`. | `ThreadLocal` restored within supported operators. |
| Reactor automatic | `spring.reactor.context-propagation=auto`. | Context restored across operator boundaries; verify cleanup and performance. |
| Two consecutive subscriptions | Subscribers with distinct contexts share a scheduler. | No stale tenant/trace read from previous subscription. |
| Post-commit listener | Listener scheduled on actual executor. | Correlation via trace/`eventId` per policy; separate transaction. |
| Retry after restart | Event recovered after old thread/trace is gone. | `eventId` still correlates; listener is idempotent. |

## 12. Common Pitfalls and How to Fix Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `TraceId` present in controller but lost in `@Async` | Task runs on another thread, executor does not propagate. | Verify the right `AsyncTaskExecutor` and `ContextPropagatingTaskDecorator`/property. |
| Reactor `map` reads `ThreadLocal` as null | Default/limited mode does not restore in that operator. | Read Reactor Context directly or consider automatic mode after benchmarking. |
| Reactor flow has stale tenant | `ThreadLocal` not cleared/restored or accessor mishandles missing key. | Check zero-arg `setValue()`, scope cleanup, and subscription isolation. |
| Second task sees first task's context | Thread pool reuses worker, `ThreadLocal` not cleaned up. | Use decorator/scope, `remove()` in `finally`, test reusing the same worker. |
| `InheritableThreadLocal` still lacks value | Worker thread created before set or reused. | Do not use thread inheritance for pools; use snapshots/decorators. |
| Security principal lost in async | `SecurityContext` has its own mechanism, not propagated. | Use appropriate Spring Security wrapper/executor and check permissions. |
| Transaction absent on worker | Transaction is thread-bound; propagation does not copy JDBC resources. | Start a new transaction on the worker, reload data. |
| Listener logs exist but trace is missing | Tracer/sampler/exporter or context propagation issue. | Separate listener execution checks from telemetry pipeline checks. |
| Enabling Reactor automatic slows down app | Restoring `ThreadLocal` at many operators adds overhead. | Benchmark load; propagate only needed values or use Context directly. |
| Context data leaks across tenants | Accessor fails to clear on missing key or tenant source is unauthenticated. | Fix accessor/lifecycle, validate inputs, and add negative tests. |

## 13. Performance and Data Safety

**Every capture/restore has a cost.** A snapshot may include multiple accessors; the more contexts and boundaries crossed, the higher the capture/restore work. Only register needed values and benchmark under representative load, especially with Reactor automatic mode.

**Keep context small.** Do not use `ThreadLocal` to store request objects, entity graphs, streams, JDBC connections, or large objects. Only hold IDs or short values with clear lifecycles.

**Do not abuse baggage.** Trace baggage may travel across multiple services and HTTP headers; never include access tokens, passwords, emails, or sensitive data. Whitelist only necessary keys, limit size, and configure backend access controls.

**Do not use `ThreadLocal` as a security boundary.** Tenant/user values must be authenticated at the appropriate layer; propagation only carries existing values and does not verify their validity or permissions.

**Clean up context on every path.** Success, exceptions, cancellations, and timeouts all must release scopes. With Reactor, ensure hooks/context cleanup behave properly when subscriptions complete or cancel.

## 14. Implementation Checklist in Spring Modulith

- [ ] Identify which data truly needs to cross boundaries: observation/trace, MDC, tenant, or correlation ID.
- [ ] Use Reactor Context for reactive subscriber data; avoid reading `ThreadLocal` arbitrarily inside operators.
- [ ] For custom `ThreadLocal`s, register a `ThreadLocalAccessor` and verify the clear operation.
- [ ] For `@Async`, confirm the right executor and decorator/property configuration for your Spring Boot version.
- [ ] For `@ApplicationModuleListener`, confirm the actual dispatching executor and the listener's own transaction.
- [ ] Verify context does not leak to subsequent tasks on reused worker threads.
- [ ] Log `eventId` on both publisher and consumer to correlate when traces split or retry.
- [ ] Do not attempt to pass JDBC transactions, `EntityManager`, or security state without a dedicated mechanism and clear need.
- [ ] Measure overhead before enabling Reactor automatic mode in production.
- [ ] Verify traces/logs/metrics separately; context propagation does not replace exporters or backends.

## 15. Official References

- **Java SE — ThreadLocal:** https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ThreadLocal.html — thread-isolated values, `get`, `set`, and `remove`.
- **Micrometer Context Propagation — Purpose:** https://docs.micrometer.io/context-propagation/reference/purpose.html — `ThreadLocalAccessor`, `ContextAccessor`, `ContextRegistry`, `ContextSnapshot`, and use cases.
- **Micrometer Context Propagation — Examples:** https://docs.micrometer.io/context-propagation/reference/usage.html — how to register accessors and capture/restore `ThreadLocal`.
- **Reactor — Context-Propagation Support:** https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html — limited/automatic modes, `contextCapture`, `handle`, `tap`, and cleanup.
- **Reactor — Adding a Context to a Reactive Sequence:** https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html — subscriber-bound Context and thread-switching issues.
- **Spring Boot 3.5 — Observability:** https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html — context propagation for reactive operators and executors.
- **Spring Boot 4.2 — Observability:** https://docs.spring.io/spring-boot/reference/actuator/observability.html — `spring.task.execution.propagate-context`, Reactor modes, and `ContextPropagatingTaskDecorator`.
- **Spring Framework 7 — Observability Support:** https://docs.spring.io/spring-framework/reference/integration/observability.html — Observation, tracing, and observability integration.

## 16. Summary

`ThreadLocal` binds a value to **the current thread**, not to a request or task. Consequently, when Spring Boot offloads work to an executor, when Reactor switches threads, or when Spring Modulith runs a listener after commit, context does not automatically appear at the new execution point. Thread pools can also reuse workers, leaving stale values behind if not properly cleared/restored.

Micrometer Context Propagation provides **accessors, registries, and snapshots** to move values across `ThreadLocal`, Reactor Context, and async boundaries. In Spring Boot, use `ContextPropagatingTaskDecorator` or the appropriate property for executors; with Reactor, understand the difference between **limited** and **automatic** modes. Always distinguish trace context from transaction/security context, verify cleanup, and use `eventId` for business correlation when listeners retry or traces split. This forms the foundation for reliable inter-module observability in production.
