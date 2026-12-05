# Testing Context Propagation

> **Chapter:** Testing  
> **Learning Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`  
> **Direction:** Use Spring Modulith to generate documentation of application module boundaries and observe interactions across parts of a Spring Boot application. Learn module graph, Actuator, event metrics, tracing, and context propagation to verify modular architecture in production.

## 1. Why Must We Test Context Propagation?

In a Spring Boot application, context typically holds information that correlates a request with operations spawned from it:

- Trace ID and span ID to connect spans within the same trace.
- Observation context to continue measuring an operation.
- MDC values so logs contain correlation IDs.
- Tenant, locale, or security context managed by the application.
- Baggage configured to pass metadata across processes.

In synchronous flows, these values may reside in `ThreadLocal`. When work moves to another thread, the new thread's `ThreadLocal` does not automatically inherit values from the calling thread. In reactive pipelines, context usually lives in Reactor `Context`; it is likewise not identical to `ThreadLocal`.

In Spring Modulith, an event can be handled by `@ApplicationModuleListener`. This listener runs asynchronously after the event-publishing transaction commits. If context is not propagated through the executor, the listener may lose the trace tied to the original request. If context is not restored properly, the thread pool also risks retaining data from a previous request and contaminating subsequent requests.

The goal of this lesson is to build tests proving that context is propagated accurately, restored after tasks complete, and never leaked across requests.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish context propagation across threads, Reactor pipelines, and HTTP boundaries.
2. Write tests for `ThreadLocalAccessor` and `ContextSnapshot`.
3. Test `ContextPropagatingTaskDecorator` on a real thread pool.
4. Test trace IDs across `@Async` and `@ApplicationModuleListener`.
5. Use Spring Modulith `@ApplicationModuleTest` and `Scenario` to test asynchronous events.
6. Verify W3C `traceparent` on downstream HTTP calls.
7. Test context propagation in Reactor.
8. Detect context leakage, race conditions, and false-positive tests.

## 2. Boundaries That Need Testing

Context propagation is not a single operation. Each boundary has its own mechanism and contract:

| Boundary | Context before transfer | Propagation mechanism | What to verify |
|---|---|---|---|
| Thread A → thread B | ThreadLocal | Context Snapshot, task decorator | Value is restored inside the task |
| Request → async executor | Observation/trace context | Micrometer Context Propagation | Trace ID preserved, scope closed |
| Module A → async event listener | Transactional event and trace context | Event listener + executor | Listener belongs to the right trace after commit |
| Reactor → imperative code | Reactor Context | Context Propagation accessor | ThreadLocal restored inside the operator |
| Service A → service B | Trace context | W3C Trace Context via HTTP headers | Downstream receives the right trace ID |

Do not confuse three concepts:

- **Context propagation:** carrying context values across execution boundaries.
- **Trace propagation:** transmitting trace context between services, typically via headers like `traceparent`.
- **Business event delivery:** ensuring events are received and processed by listeners according to transaction/publication policy.

A test showing that an event listener completed does not prove trace context was propagated. Conversely, matching trace IDs do not prove the listener completed business work. Separate assertions are needed for each contract.

## 3. Designing the Test Contract Before Writing Tests

First, define what the tests must prove:

| Contract | Recommended assertion |
|---|---|
| Context value is propagated | Worker reads the exact value from the caller |
| Snapshot is captured at the right moment | Mutating context after submit does not alter the captured snapshot |
| Worker context is restored | After the task, worker reverts to its pre-task value |
| No leakage across tasks | Subsequent task does not see the previous task's context |
| Context remains sound when task fails | Cleanup/restore still runs when an exception is thrown |
| Trace is connected | Downstream trace ID matches the parent's trace ID |
| Spans have the right relationship | Span IDs may differ, but parent/child or link must be valid |
| Event listener ran | Listener completes after transaction commit |
| HTTP propagation works | Downstream request carries a valid trace context header |

A trace typically contains many spans. Therefore, when testing tracing, **compare trace IDs**, and do not require the listener's span ID to equal the request's span ID. The listener or module instrumentation may create a child span with a new span ID within the same trace.

Do not check thread names alone. A different thread name does not prove context propagated, and the same thread name does not prove context was lost.

## 4. Preparing Test Dependencies

With Gradle, example dependencies:

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
~~~

The Spring Modulith test starter provides support for testing application modules and `Scenario`. Micrometer Context Propagation, Spring Framework, and tracing bridge dependencies are usually already in the runtime graph when the application enables observability; keep versions managed by a compatible BOM.

Tracing tests require an implementation of Micrometer Tracing, such as the OpenTelemetry bridge. If using Observation only without configuring a tracer, inspect observation lifecycle with a test handler rather than assuming a trace ID is always present.

## 5. Testing ThreadLocalAccessor and ContextSnapshot

Micrometer Context Propagation uses these abstractions:

- `ThreadLocalAccessor` reads, sets, and resets a `ThreadLocal` value.
- `ContextRegistry` registers accessors.
- `ContextSnapshot` holds a snapshot of context.
- `ContextSnapshotFactory` creates snapshots from registered accessors.

Applications with custom `ThreadLocal`s, such as a tenant context, must register a corresponding accessor. The library does not automatically propagate arbitrary ThreadLocals simply because Context Propagation was added.

Example holder:

~~~java
final class TenantContext {

    private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

    static String get() {
        return TENANT.get();
    }

    static void set(String tenant) {
        TENANT.set(tenant);
    }

    static void clear() {
        TENANT.remove();
    }
}
~~~

Accessor for the holder:

~~~java
import io.micrometer.context.ThreadLocalAccessor;

final class TenantThreadLocalAccessor implements ThreadLocalAccessor<String> {

    @Override
    public Object key() {
        return "tenant";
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

A unit test verifying that the snapshot retains the value at capture time:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;
import io.micrometer.context.Scope;
import org.junit.jupiter.api.Test;

class ContextSnapshotTests {

    @Test
    void capturesAndRestoresTenantContext() {
        ContextRegistry registry = new ContextRegistry();
        registry.registerThreadLocalAccessor(new TenantThreadLocalAccessor());

        ContextSnapshotFactory factory = ContextSnapshotFactory.builder()
                .contextRegistry(registry)
                .build();

        TenantContext.set("tenant-42");
        ContextSnapshot snapshot = factory.captureAll();

        TenantContext.set("tenant-99");

        try (Scope ignored = snapshot.setThreadLocals()) {
            assertEquals("tenant-42", TenantContext.get());
        }

        assertEquals("tenant-99", TenantContext.get());
        TenantContext.clear();
    }
}
~~~

This test proves the snapshot retained `tenant-42`. When the scope closes, the value prior to opening the scope (`tenant-99`) is restored.

Use an isolated registry in unit tests to avoid mutating the global registry for other tests. If registering an accessor into `ContextRegistry.getInstance()`, unregister it during cleanup so tests do not become order-dependent.

## 6. Testing ContextPropagatingTaskDecorator on a Thread Pool

Testing on the same thread can hide propagation bugs. Use an executor with a separate worker thread and reuse the worker to catch context leakage.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshotFactory;
import org.junit.jupiter.api.Test;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

class TaskDecoratorTests {

    @Test
    void propagatesContextAndRestoresWorkerThread() throws Exception {
        ContextRegistry registry = new ContextRegistry();
        registry.registerThreadLocalAccessor(new TenantThreadLocalAccessor());

        ContextSnapshotFactory factory = ContextSnapshotFactory.builder()
                .contextRegistry(registry)
                .build();

        ContextPropagatingTaskDecorator decorator =
                new ContextPropagatingTaskDecorator(factory);

        ExecutorService executor = Executors.newSingleThreadExecutor();
        AtomicReference<String> observed = new AtomicReference<>();

        try {
            executor.submit(() -> TenantContext.set("worker-before")).get();

            TenantContext.set("tenant-42");
            Runnable decorated = decorator.decorate(
                    () -> observed.set(TenantContext.get())
            );
            TenantContext.clear();

            String afterTask = executor.submit(() -> {
                decorated.run();
                return TenantContext.get();
            }).get();

            assertEquals("tenant-42", observed.get());
            assertEquals("worker-before", afterTask);
        } finally {
            TenantContext.clear();
            executor.shutdownNow();
        }
    }
}
~~~

In this test, the worker is pre-populated with `worker-before`. The caller creates a snapshot with `tenant-42` and the decorator wraps the task. While the task runs, the worker observes `tenant-42`; once the task finishes, the worker reverts to `worker-before`.

This is a critical assertion for thread pools: a task must receive the caller's context, but must never leave that context behind on the worker after finishing.

### 6.1. Adding a Failing Task Test

You can add a test using a task that throws an exception inside the decorator. After the Future completes exceptionally, submit another task to the same single-thread executor and verify that the worker no longer sees the failed task's context.

This tests cleanup on the exception path. Do not test only the happy path, because exceptions are one of the easiest ways to leave stale thread-local state behind.

### 6.2. Testing Two Concurrent Requests

Use two tasks with distinct contexts, e.g., `tenant-A` and `tenant-B`, and synchronize them with a latch/barrier so their execution overlaps. Each task must read only its own tenant.

This test catches using a shared mutable variable instead of thread-scoped context. Avoid using sleep to induce race conditions; use a latch, barrier, or synchronization primitive with a timeout.

## 7. Executor Configuration That Must Be Tested

`ContextPropagatingTaskDecorator` wraps tasks and uses Context Snapshot to restore context while the task runs. The decorator only takes effect when attached to the executor that actually runs the task.

### 7.1. Spring Boot 4.x with Auto-Configured Executor

For the `AsyncTaskExecutor` auto-configured by Spring Boot, you can enable context propagation:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

This property opts into propagation for task execution on the auto-configured executor. The default value is false.

### 7.2. Spring Boot 3.5 or Custom-Configured Executor

Boot 3.5 documentation recommends registering `ContextPropagatingTaskDecorator` on the executor. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncExecutionConfiguration {

    @Bean("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

In this example, `taskExecutor` is the executor Spring selects for `@Async` per executor bean rules. If the application has multiple executors or declares an `AsyncConfigurer`, identify which executor handles listeners and attach the decorator to that exact executor.

If you define a custom executor on Boot 4.x, the property for the auto-configured executor does not configure custom executors automatically. Attach the decorator directly as shown in the example.

### 7.3. What to Verify in Wiring

- `@EnableAsync` is enabled in application configuration.
- `@ApplicationModuleListener` is actually executed via the async executor.
- The executor with the decorator is the one used by the listener.
- No other `AsyncConfigurer` or `taskExecutor` bean overrides the chosen executor.
- Custom ThreadLocals have registered accessors.
- The executor is not replaced by a direct/synchronous executor in tests.

A test that merely checks the decorator bean exists is insufficient. You must execute a task on a real executor and observe values on a different thread.

## 8. Testing Traces Across @ApplicationModuleListener

`@ApplicationModuleListener` is a shortcut for an async transactional event listener: the listener runs after transaction commit and in its own transaction. Therefore, it is a natural boundary for testing trace context from an event-publishing module to a receiving module.

Example listener in the `notification` module:

~~~java
import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;
import org.springframework.modulith.events.ApplicationModuleListener;

@Component
class NotificationListener {

    private final Tracer tracer;
    private final AtomicReference<String> lastTraceId = new AtomicReference<>();

    NotificationListener(Tracer tracer) {
        this.tracer = tracer;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        Span current = tracer.currentSpan();
        lastTraceId.set(current == null ? null : current.context().traceId());
    }

    String lastTraceId() {
        return lastTraceId.get();
    }

    void clear() {
        lastTraceId.set(null);
    }
}
~~~

Module test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.TestPropertySource;
import java.time.Duration;

@ApplicationModuleTest
@TestPropertySource(properties = "spring.task.execution.propagate-context=true")
class NotificationModuleTests {

    @Autowired
    NotificationListener listener;

    @Autowired
    Tracer tracer;

    @Test
    void propagatesTraceToAsyncModuleListener(Scenario scenario) {
        listener.clear();

        Span parent = tracer.nextSpan()
                .name("test.order-completed")
                .start();

        try (Tracer.SpanInScope ignored = tracer.withSpan(parent)) {
            scenario.publish(new OrderCompleted("order-42"))
                    .andWaitAtMost(Duration.ofSeconds(5))
                    .andWaitForStateChange(listener::lastTraceId)
                    .andVerify(traceId ->
                            assertThat(traceId)
                                    .isEqualTo(parent.context().traceId())
                    );
        } finally {
            parent.end();
        }
    }
}
~~~

The example uses the Boot 4.x property for the auto-configured executor. For Boot 3.5, configure the test executor with `ContextPropagatingTaskDecorator` as shown earlier and ensure the listener uses that executor.

`Scenario` executes event publication inside a transaction callback so transactional listeners trigger after commit. The API waits for listener state to change, so the test avoids `Thread.sleep` or guessing execution duration.

The test compares the listener's trace ID against the parent trace ID. If the listener creates a child span, the span ID may differ; what matters is that it still belongs to the same trace.

If the listener updates a database, clean up test data. The transaction created by `Scenario` to trigger the event does not mean every side effect inside the listener automatically rolls back with the test transaction.

### 8.1. Testing When There Is No Parent Span

Add another scenario without opening a parent span, then verify the listener does not receive a stale trace ID from an earlier test. If instrumentation starts a fresh root span for the listener, its trace ID may be non-null and distinct; the assertion should verify the old trace ID is not reused.

Combine this with a ThreadLocal accessor test to verify that tenant/request context actually has no value when the caller supplies no context.

## 9. Testing HTTP Trace Propagation

In-process context propagation differs from trace propagation between two services. Over HTTP, client instrumentation must inject W3C Trace Context headers, typically `traceparent` and optionally `tracestate`.

An HTTP test should:

1. Create a parent span in the test.
2. Call an HTTP client auto-configured by Spring Boot, such as `RestClient.Builder` or `WebClient.Builder`.
3. Receive the request with a mock HTTP server.
4. Read the `traceparent` header.
5. Parse the header according to the W3C format.
6. Compare the trace ID in the header with the parent span's trace ID.

The `traceparent` version 00 format looks like:

~~~text
00-<32-hex-trace-id>-<16-hex-parent-id>-<2-hex-flags>
~~~

The trace ID must match the parent trace. The parent ID in the header is typically the span ID injected for the outbound operation, not necessarily the initial server span's span ID if client instrumentation creates a client span.

Use builders auto-configured by Spring Boot to ensure tracing instrumentation is applied. If you manually instantiate an HTTP client bypassing those builders, the test can catch missing header propagation.

Do not check only that the header exists. Validate version, length, hex characters, and trace ID. A malformed header or one carrying a different trace ID is still a propagation failure.

## 10. Testing Reactor Context Propagation

In WebFlux, Reactor `Context` is the primary context carrier for reactive chains. ThreadLocals are not automatically restored across every operator.

Spring Boot supports the configuration:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

To test reactive propagation:

- Register an accessor for the ThreadLocal that needs propagation.
- Put the value into the Reactor Context.
- Run an operator that reads the ThreadLocal.
- Use `StepVerifier` to confirm the operator sees the expected value.
- Verify the ThreadLocal is restored/cleared once the pipeline finishes.

An illustrative test example:

~~~java
@Test
void restoresTenantFromReactorContext() {
    Mono<String> result = Mono.defer(() ->
            Mono.just(TenantContext.get())
    ).contextWrite(context ->
            context.put("tenant", "tenant-42")
    );

    StepVerifier.create(result)
            .expectNext("tenant-42")
            .verifyComplete();
}
~~~

This test only proves propagation when the application enables the appropriate Reactor mode and the accessor key matches the key in the Reactor Context. If tests run under default settings different from production, they can give misleading results.

Do not rely on a pipeline coincidentally executing on the same thread. Use a thread-switching scheduler in a dedicated test when the goal is verifying propagation across scheduler boundaries.

## 11. Testing Observation and Trace Lifecycle

If the application uses Micrometer Observation, you can check:

- Observations start and stop.
- Observation scope is opened inside the task.
- Current context is restored when the listener runs.
- Errors are attached to the corresponding observation/span.
- Observation is no longer current after the task finishes.

For tests verifying observation names, key-values, or lifecycle handlers, use Micrometer's test observation registry/handler. For end-to-end tracing tests, use a test tracer or configured tracing bridge and compare trace IDs and parent relationships.

Do not merely assert that an observation was created. Verify that the observation belongs to the right request, has a valid parent, and finishes when the task completes.

## 12. Negative Tests: Verifying Context Does Not Leak

Negative tests often uncover bugs that happy-path tests miss.

| Scenario | Expected outcome |
|---|---|
| Caller has no tenant context | Worker does not receive tenant from a previous request |
| Caller changes tenant after submit | Task uses the snapshot from submit time |
| Task throws an exception | Worker context is restored |
| Two tasks run concurrently | Each task sees only its own context |
| Worker thread is reused | Subsequent task does not see previous task's context |
| Listener runs without a parent span | Does not mistakenly attach to a prior trace |
| HTTP client has no current span | Does not attach a stale trace ID to the request |
| Reactor chain completes | ThreadLocal is not retained on the scheduler thread |

An important test is reusing the same single-thread executor:

1. Submit task A with tenant `tenant-A`.
2. Wait for A to complete.
3. Submit task B where the caller has no tenant context.
4. Assert B does not read `tenant-A`.
5. Submit task C with `tenant-C`.
6. Assert C reads `tenant-C`.

If task B sees tenant A, the worker thread has been contaminated with stale context.

## 13. Common Testing Mistakes

### 13.1. Using a Synchronous Executor

`SyncTaskExecutor` or an executor that runs tasks immediately on the caller thread creates no thread boundary. Tests may pass even when propagation is completely unconfigured.

Use a thread pool or an executor that actually executes tasks on worker threads.

### 13.2. Using Thread.sleep

Sleep merely guesses that a task has finished. It makes tests slow and flaky. Use Future, CountDownLatch, Awaitility, or Spring Modulith Scenario with an explicit timeout.

### 13.3. Checking Only Span ID

Child spans must have their own span IDs. Check trace ID and parent relationships; do not require the child's span ID to equal the parent's.

### 13.4. Ignoring the Exception Path

Context may be restored when a task succeeds yet leak when a task throws an exception. Test both branches.

### 13.5. Not Resetting ThreadLocal After Tests

ThreadLocal is mutable state. Always reset it in `finally` or lifecycle cleanup. For the global ContextRegistry, unregister accessors added during tests.

### 13.6. Testing Listeners Before Transaction Commit

`@ApplicationModuleListener` is a transactional event listener that runs after commit. If a test wraps the entire test method in a transaction that never commits, the listener may not run. Use Spring Modulith `Scenario` or a transaction template to control commits.

### 13.7. Using the Wrong Executor

An application may have multiple executors. A decorator attached to executor A does not help a listener running on executor B. Check bean names, `AsyncConfigurer`, qualifiers, and the actual executor in use.

### 13.8. Assuming Every ThreadLocal Propagates Automatically

Only contexts with an appropriate accessor are managed by Context Propagation. Register accessors for application-specific contexts; do not use a mutable static field as global context.

### 13.9. Using a Trace Exporter as the Sole Assertion

Trace backends involve sampling, export delays, and network failures. Unit/integration tests should verify context at the execution point via a tracer or direct probe; checking exporters/backends is a separate operational test.

## 14. CI Testing Strategy

A pipeline can split tests by cost and scope:

| Layer | Tests | When to run |
|---|---|---|
| Unit | ContextSnapshot, ThreadLocalAccessor, decorator | Every commit |
| Component | Custom executor and async service | Every commit |
| Module integration | `@ApplicationModuleTest` + `Scenario` | Every module/event-related change |
| Application integration | Traces across multiple modules and transactions | Pull request or main CI |
| HTTP integration | Check traceparent across client/server | Pull request or main CI |
| Reactive integration | Reactor context across schedulers | When service uses WebFlux/reactive |
| Operational smoke | Export traces to test Collector/backend | Integration environment pipeline |

Set timeouts on every async assertion. Use small thread pools in tests to increase worker reuse and expose leakage. Always close executors, mock servers, and transaction resources in cleanup.

When a test fails, minimal logs should include:

- Test case and module.
- Caller thread and worker thread.
- Expected trace ID and actual trace ID.
- Context key under test.
- Executor bean used.
- Non-sensitive event ID or business correlation ID.

Never log access tokens, personal information, or full baggage if those values may be sensitive.

## 15. Pre-Merge Checklist

- [ ] Tests run across a real thread boundary.
- [ ] Context accessors are registered for custom ThreadLocals.
- [ ] Snapshots capture the exact value at submit time.
- [ ] Worker context is restored after tasks complete.
- [ ] Task exceptions do not leave context on workers.
- [ ] Two concurrent tasks do not misread each other's context.
- [ ] The real async executor has ContextPropagatingTaskDecorator attached or the appropriate property enabled.
- [ ] `@ApplicationModuleListener` is tested after transaction commit.
- [ ] Scenario includes a timeout and cleans up generated data.
- [ ] Listener trace ID matches parent trace when propagation is enabled.
- [ ] Tests allow child spans to have a different span ID from the parent.
- [ ] HTTP client injects a valid W3C traceparent.
- [ ] Reactor context is tested if the application uses reactive pipelines.
- [ ] Global registry/accessors are cleaned up after tests.
- [ ] Executors, latches, servers, and resources are all closed.
- [ ] No sleep or synchronous executors are used to simulate async behavior.

## 16. Takeaway

- Context propagation must be tested at execution boundaries: threads, Reactor, HTTP, and async event listeners.
- Context Propagation does not automatically propagate every ThreadLocal; applications must register a `ThreadLocalAccessor` for custom contexts.
- `ContextPropagatingTaskDecorator` must be attached to the right executor and scopes must be restored after each task.
- With Spring Boot 4.x, `spring.task.execution.propagate-context` enables propagation for the auto-configured executor; custom executors need the decorator.
- With Spring Boot 3.5, documentation instructs registering the decorator on the executor.
- `@ApplicationModuleListener` runs asynchronously after transaction commit; use `Scenario` to test events deterministically.
- Compare trace IDs and parent/child relationships rather than requiring a child's span ID to match its parent.
- Test context leakage, exception paths, and worker thread reuse to avoid bugs that only appear under real load.

## References

1. [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Context propagation for async executors and Reactor in current Boot.
2. [Spring Boot 3.5 — Observability](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html) — ContextPropagatingTaskDecorator and propagation in Boot 3.5.
3. [Spring Framework — ContextPropagatingTaskDecorator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html) — How the decorator wraps tasks and restores logging/observation context.
4. [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html) — ThreadLocalAccessor, ContextRegistry, ContextSnapshot, and context boundaries.
5. [Micrometer Context Propagation — Examples](https://docs.micrometer.io/context-propagation/reference/usage.html) — Examples of registering accessors and capturing/restoring ThreadLocals.
6. [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html) — @ApplicationModuleTest, Scenario, and testing transactional asynchronous event handling.
7. [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — @ApplicationModuleListener, transactions, and async event handling.
8. [W3C Trace Context](https://www.w3.org/TR/trace-context/) — traceparent/tracestate format and rules for propagating trace context between services.
