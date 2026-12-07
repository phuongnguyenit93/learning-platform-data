# Virtual Threads and Task Boundaries

Java virtual threads help applications handle a large number of concurrent tasks, especially work that frequently waits on I/O such as HTTP calls, database queries, or message reads. In a Java/Spring Boot application with OpenTelemetry, each task still needs an appropriate trace context, and spans must accurately reflect the work lifecycle. Running a task on a virtual thread does not automatically guarantee that context from the originating request was propagated to it.

Two responsibilities must be distinguished: **execution scheduling** and **observability context propagation**. Virtual threads govern which thread executes a task; OpenTelemetry `Context` determines which span and baggage are active within that task. When crossing an asynchronous boundary, capture `Context` on the sending side, activate it in the target task, and manage spans and `Scope`s until completion.

## 1. Virtual threads in the JVM concurrency model

A platform thread typically maps one-to-one to an operating system thread. Creating and maintaining very large numbers of platform threads carries significant overhead, so traditional applications rely on thread pools to reuse a finite number of threads.

A virtual thread is a lightweight thread managed by the JVM. The JVM can park a virtual thread when it waits on supported blocking operations and reuse its carrier platform thread to run another virtual thread. A blocking task therefore does not have to tie up a platform thread for the entire wait duration.

Visualize it as:

~~~text
Application
  ├── Virtual thread A ──┐
  ├── Virtual thread B ──┼── JVM scheduler ── Platform thread (carrier)
  ├── Virtual thread C ──┤
  └── Virtual thread D ──┘
~~~

Key points:

- A virtual thread is an actual `Thread` object in Java, with its own stack and execution state.
- The JVM schedules virtual threads onto carrier platform threads.
- A virtual thread can suspend and resume on a different carrier.
- Virtual threads fit high-concurrency workloads involving I/O waits.
- Virtual threads do not make the CPU faster; CPU-heavy computation remains bounded by the number of CPU cores.
- Do not build large thread pools of virtual threads just to reuse them; the normal pattern is creating one virtual thread per task.

Virtual threads were finalized in Java 21. Applications must run on a JDK supporting this feature and use compatible frameworks.

## 2. Virtual threads do not automatically propagate OpenTelemetry Context

OpenTelemetry Java stores the current `Context` via context storage, typically bound to the executing thread. Within the same virtual thread, calling `Context.current()` and `Span.current()` works as expected: once a `Scope` is activated, operations inside that thread observe that context.

However, a new virtual thread is a distinct execution thread. Do not assume it automatically inherits the OpenTelemetry `Context` of the thread that created or submitted the task. You must capture context at the task boundary and wrap the task.

Scenario example:

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant C as OpenTelemetry Context
    participant E as Executor
    participant V as Virtual thread
    R->>C: Context.current()
    R->>E: Submit wrapped task
    E->>V: Execute task on virtual thread
    V->>C: Activate captured Context
    V->>V: Create child span and process
    V->>C: Close Scope, restore context
~~~

If a task is submitted without propagation, spans created inside the virtual thread may become root spans. The trace then loses its link to the request that triggered the task. With a platform-thread pool, context also risks leaking to another task if `Scope` is not closed properly; with virtual threads, each task has its own thread lifecycle, yet explicit context propagation is still required.

Do not use `InheritableThreadLocal` or custom variable-passing mechanisms to replace OpenTelemetry `Context`. Use the `Context` API and supported instrumentation.

## 3. Capturing Context at the task submission boundary

The fundamental pattern is to capture `Context.current()` while the originating request or operation is active, then wrap the `Runnable` or `Callable`:

~~~java
Context captured = Context.current();

Thread.startVirtualThread(captured.wrap(() -> {
    Span span = tracer.spanBuilder("report.generate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        generateReport();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}));
~~~

In this example:

1. `Context.current()` is called on the request thread.
2. `captured.wrap(...)` creates a `Runnable` bound to that context.
3. `Thread.startVirtualThread(...)` executes the `Runnable` on a new virtual thread.
4. When the wrapper executes, the captured `Context` is activated.
5. The `report.generate` span is created inside that context, so it can become a child span of the originating operation.
6. The `Scope` closes and the span ends when the task finishes.

Capture context before handing off the task. If you only call `Context.current()` inside the lambda after the virtual thread has started, the code reads the new virtual thread's context rather than the originating request context.

## 4. Using ExecutorService to create a virtual thread per task

In Java 21, `Executors.newVirtualThreadPerTaskExecutor()` creates an `ExecutorService` that launches a new virtual thread for each submitted task. This is a common way to structure concurrent blocking work.

~~~java
@Bean(destroyMethod = "close")
ExecutorService virtualTaskExecutor() {
    return Executors.newVirtualThreadPerTaskExecutor();
}

Quote createQuote(String sku, ExecutorService executor) throws Exception {
    Context captured = Context.current();

    Future<Inventory> inventoryFuture =
        executor.submit(captured.wrap(
            () -> inventoryClient.lookup(sku)
        ));

    Future<Pricing> pricingFuture =
        executor.submit(captured.wrap(
            () -> pricingClient.getPrice(sku)
        ));

    Inventory inventory = inventoryFuture.get();
    Pricing pricing = pricingFuture.get();
    return buildQuote(inventory, pricing);
}
~~~

Both tasks capture the same source context, so spans created inside each task can link back to the operation that initiated them. If you need to observe the two calls separately, create a child span for each task or rely on your HTTP client instrumentation.

Key principles:

- Create the executor at the application level and inject it into services; do not create a new executor per request.
- Close the `ExecutorService` when its owner terminates. As of Java 21, `ExecutorService` implements `AutoCloseable`, allowing `try-with-resources` in short-lived scopes.
- Do not treat virtual threads as infinite resources. Concurrent task counts still must be bounded according to database, downstream service, and system capacity.
- Do not use `Executors.newFixedThreadPool(...)` just to throttle virtual threads. Constrain the actual resources tasks consume using semaphores, connection pools, rate limiters, or appropriate admission control.

## 5. Wrapping an executor to capture context per submission

When an executor is shared across multiple requests, you can use `Context.taskWrapping(...)`:

~~~java
Executor contextAwareExecutor =
    Context.taskWrapping(virtualTaskExecutor);

contextAwareExecutor.execute(() -> refreshInventoryCache());
~~~

Here `virtualTaskExecutor` is the application-managed `ExecutorService` bean from the previous example. Each time a task is submitted through the executor wrapper, the current `Context` at the call site is captured and activated when the task runs. This helps when multiple requests share one executor; the underlying bean remains responsible for shutdown management.

Compare with capturing a specific `Context`:

| Approach | When is Context selected? | Use case |
|---|---|---|
| `captured.wrap(runnable)` | When creating the task wrapper | A single task bound to a specific operation |
| `captured.wrap(callable)` | When creating the callable wrapper | A task returning a result |
| `Context.taskWrapping(executor)` | On each submission through the wrapped executor | An executor shared across multiple requests |
| `Thread.startVirtualThread(captured.wrap(task))` | When creating the wrapper before starting the thread | An isolated virtual thread for one task |

If you create a wrapper from `Context.current()` at application startup and reuse it for all requests, that wrapper may hold the root context rather than each request's context. For shared executors, capture per submission.

## 6. Creating per-task spans and managing lifecycles

A virtual thread is an execution unit; a span is an observability unit. Launching a virtual thread does not require creating a new span every time, though tasks worth investigating independently should have their own spans.

~~~java
Context taskContext = Context.current();

Callable<OrderDetails> task = taskContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.load-details")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return orderService.loadDetails(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
});

Future<OrderDetails> result = executor.submit(task);
~~~

Lifecycle rules:

- Capture `Context` while the source operation is active.
- Start the span when the task actually begins executing; do not start it prematurely for tasks that may sit in a queue.
- Activate the span with `makeCurrent()` during processing.
- Close the `Scope` on the same execution thread.
- End the span when the work the span describes actually completes.
- Record exceptions and error status before ending the span.

If HTTP client or JDBC instrumentation already creates a `CLIENT` span, do not manually create a duplicate `CLIENT` span for the same call. You can create an `INTERNAL` span around the task's business logic if a distinct diagnostic unit is needed.

## 7. Task boundaries: request-scoped work vs. background work

Capturing `Context` does not dictate how long a parent span should stay alive. Clarify the relationship between the task and the request:

- **Task is part of the request:** the request completes only once required tasks finish. The parent span should cover the actual duration of the work.
- **Task runs in the background after the response is returned:** the task has an independent lifecycle. Create a separate root span and add a link to the originating request's `SpanContext`.
- **Task is sent via a broker:** use producer/consumer instrumentation and propagate context in message headers.
- **Periodic task:** typically create a root span per run instead of inheriting a prior request's context.

Example of an independent background task linking to the source span:

~~~java
SpanContext sourceSpan =
    Span.fromContext(Context.current()).getSpanContext();

executor.submit(() -> {
    SpanBuilder builder = tracer.spanBuilder("order.reconcile")
        .setNoParent();

    if (sourceSpan.isValid()) {
        builder.addLink(sourceSpan);
    }

    Span background = builder.startSpan();
    try (Scope scope = background.makeCurrent()) {
        reconcileOrder();
    } catch (RuntimeException exception) {
        background.recordException(exception);
        background.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        background.end();
    }
});
~~~

In this example, the task does not inherit a direct parent-child link. The link shows that the background job was triggered by the source span without extending the request span's lifetime.

Do not end the `SERVER` span immediately on returning an HTTP response if the application still considers async work part of an incomplete request. Conversely, do not hold a `SERVER` span open for minutes just to cover an independent background job.

## 8. Spring Boot and virtual-thread task executors

Spring Framework 6.1+ supports virtual-thread executors via `VirtualThreadTaskExecutor` and `SimpleAsyncTaskExecutor`. Spring Boot 3.2+ supports enabling virtual threads via `spring.threads.virtual.enabled` when running on Java 21+. Exact behavior also depends on the auto-configured executor type and any beans declared by the application.

Example Spring configuration using `SimpleAsyncTaskExecutor`:

~~~java
@Bean
SimpleAsyncTaskExecutor applicationTaskExecutor() {
    SimpleAsyncTaskExecutor executor =
        new SimpleAsyncTaskExecutor("app-vt-");

    executor.setVirtualThreads(true);
    executor.setTaskDecorator(
        task -> Context.current().wrap(task)
    );

    return executor;
}
~~~

On Spring Boot versions supporting the virtual threads property, configuration can start with:

~~~properties
spring.threads.virtual.enabled=true
~~~

Inspect which actual executor `@Async`, scheduling, and other components use. A custom executor bean can replace auto-configuration. If the Java Agent already instruments the executor or framework and handles context propagation, verify that behavior before adding another `TaskDecorator`.

Example using `@Async`:

~~~java
@Async("applicationTaskExecutor")
public CompletableFuture<Void> refreshCache(String key) {
    Span span = tracer.spanBuilder("cache.refresh")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        cacheService.refresh(key);
        return CompletableFuture.completedFuture(null);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
~~~

This example illustrates synchronous work completing inside the method invocation. If a method returns a `Future` whose work continues after the method returns, end the span in the real completion callback rather than in the method's `finally` block.

## 9. ThreadLocal, virtual threads, and OpenTelemetry Context

Virtual threads support `ThreadLocal`, so `ThreadLocal`-based libraries can work inside a virtual thread. Keep these details in mind:

- Each virtual thread has its own thread-local state; do not treat the carrier thread as holding task business context.
- When a virtual thread finishes, its thread-local state goes away with that thread.
- Creating huge numbers of virtual threads alongside heavy `ThreadLocal` usage can increase memory footprint.
- `Context` does not automatically cross into another virtual thread simply because a task is spawned from the current virtual thread.
- `InheritableThreadLocal` has Java-specific semantics; do not rely on it as a substitute for OpenTelemetry `Context` propagation.

OpenTelemetry Java typically stores the current `Context` via thread-local storage. Once a span is activated on a virtual thread, code running on that virtual thread can read the current span. To propagate to a new virtual thread, use `Context.wrap(...)`, `Context.taskWrapping(...)`, or compatible instrumentation.

Do not store large objects, request payloads, or long-lived data in `ThreadLocal`. Keep `Scope`s brief and close them properly to avoid retaining unnecessary references.

## 10. Structured concurrency and child task groups

A request may launch multiple subtasks whose results need coordination. Structured concurrency aims to organize subtasks within the lexical scope of a parent task: the parent starts, awaits, or cancels child tasks, and then closes the scope.

The `StructuredTaskScope` API has gone through preview stages and evolved across JDK versions. When using it, check the API status and syntax of your target JDK. Regardless of the specific API, the telemetry principles remain identical:

1. Capture `Context` before forking each task.
2. Each subtask activates its corresponding context.
3. Create dedicated spans if subtasks carry independent diagnostic value.
4. When a task fails or is cancelled, record the outcome according to the operation's semantics.
5. Await or cancel subtasks before closing the parent span if they belong to the same operation.

For fan-out across multiple independent tasks, each child span can share the request span as its parent. If a task detaches from the request lifecycle, use a root span and link as described earlier.

## 11. Cancellation, timeouts, and errors

Virtual threads support interruption following Java's `Thread` mechanics. When a `Future` is cancelled with `cancel(true)`, the task may receive an interrupt. Code must handle interruption cleanly to halt work and release resources.

Observability principles:

- A caller-side timeout does not necessarily mean the underlying task has stopped.
- If a task is cancelled, record an appropriate status or event per instrumentation policy.
- Do not catch `InterruptedException` and discard the interrupt flag; usually restore state via `Thread.currentThread().interrupt()` unless rethrowing.
- End spans in `finally` so failed or cancelled tasks do not leave spans open.
- Distinguish request timeouts, `Future` timeouts, and downstream call timeouts.
- Avoid recording the same error across multiple spans in a way that produces redundant noise.

Interruption handling example:

~~~java
try {
    downstreamCall();
} catch (InterruptedException exception) {
    span.addEvent("task.interrupted");
    span.setStatus(StatusCode.ERROR, "Task interrupted");
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Task interrupted", exception);
}
~~~

If the application uses custom exceptions for cancellation, map status according to framework semantics and the OpenTelemetry version deployed. Do not assume every cancellation is a system error; cancellation can be a normal outcome of a timeout or orchestration policy.

## 12. Virtual threads do not replace backpressure

Virtual threads let you spawn many concurrent tasks with lower thread overhead, but they do not increase downstream service capacity. If each request spawns hundreds of tasks that all hit a database, connection pool, or external API simultaneously, the system can still overload.

Constrain resources using:

- Semaphores or bulkheads to limit concurrent calls to a dependency.
- Bounded connection pools with explicit timeouts.
- Rate limiters or admission control to reject load beyond capacity.
- Bounded queues when buffering work.
- End-to-end timeouts and deadlines along the call chain.
- Limits on batch sizes and per-request fan-out counts.

Do not rely on thread pool size as a concurrency cap when switching to a virtual-thread-per-task executor. Constrain the scarce resources themselves. Metrics for active task counts, semaphore wait times, connection pool usage, downstream latency, and timeout errors help detect overload.

## 13. Pinning and virtual thread overhead

A virtual thread normally yields its carrier on JVM-supported blocking operations. However, certain execution regions can hold onto the carrier while the virtual thread blocks, known as pinning. This reduces scalability benefits.

On earlier JDK releases with virtual threads, blocking inside certain `synchronized` blocks or native calls could trigger pinning. Behavior has evolved across JDK versions; for example, JDK 24 improved monitor synchronization so virtual threads can unmount in many scenarios that previously pinned. Verify behavior on your target JDK and corresponding diagnostic tools.

Operational considerations:

- Avoid holding monitors across prolonged blocking I/O.
- Check native libraries and drivers for special blocking behavior.
- Use JDK diagnostic tools to detect pinning and carrier saturation.
- Do not convert every `synchronized` block to another lock type without measuring first.
- Measure throughput, latency, CPU, memory, and concurrent task counts under representative load.

Virtual threads suit I/O-waiting workloads. For CPU-bound computation, bound parallelism to available CPU cores instead of spawning unlimited tasks.

## 14. Avoiding duplicate spans with auto-instrumentation

The Java Agent can automatically instrument HTTP servers, HTTP clients, JDBC, messaging, and certain executors/frameworks. When adopting virtual threads, check existing instrumentation before adding manual spans.

Guidelines:

1. Let the agent create `SERVER` spans for requests when the framework is supported.
2. Let HTTP client instrumentation create `CLIENT` spans for outbound requests when supported.
3. Create `INTERNAL` spans for custom business logic that adds diagnostic value.
4. Verify propagation across virtual-thread executors in your agent version.
5. Do not create extra spans merely to record that the JVM spawned a virtual thread, unless that itself is a separately observable activity.
6. Do not instrument the same task with both manual wrappers and automatic instrumentation without understanding the impact.

When upgrading the JDK or Java Agent, re-test context propagation, span parentage, and log correlation. Framework support can vary by version.

## 15. Example: testing Context on virtual threads

A test should prove that a child span on a virtual thread has the right parent and that context does not leak to other tasks. In this example, `executor` is an `ExecutorService` created with `Executors.newVirtualThreadPerTaskExecutor()`.

~~~java
Context parentContext = Context.current();
SpanContext expectedParent =
    Span.fromContext(parentContext).getSpanContext();

Future<SpanContext> childContextFuture =
    executor.submit(parentContext.wrap(() -> {
        Span child = tracer.spanBuilder("test.virtual-child").startSpan();
        try (Scope scope = child.makeCurrent()) {
            return child.getSpanContext();
        } finally {
            child.end();
        }
    }));

SpanContext childContext = childContextFuture.get();

assert childContext.isValid();
assert childContext.getTraceId().equals(expectedParent.getTraceId());
assert !childContext.getSpanId().equals(expectedParent.getSpanId());
~~~

This is an illustrative snippet; in real tests, use your test framework's assertions rather than Java `assert`, since Java assertions may be disabled. Also ensure `parentContext` contains a valid span when the test starts. Verify that workers do not retain context after the wrapper finishes and that a subsequent independent task does not inherit the previous task's span.

Scenarios to include:

- One request spawning multiple child virtual threads.
- Succeeding tasks and tasks throwing exceptions.
- `Future` timeout or cancellation.
- A task detached into a background span with a link.
- Multiple concurrent tasks sharing a semaphore-protected dependency.
- Proper restoration of `Context` and baggage after task completion.

## 16. Checklist for deploying virtual threads with OpenTelemetry

- [ ] Target JDK supports virtual threads and the framework in use is compatible.
- [ ] Executor or virtual-thread creation mechanism is explicitly chosen.
- [ ] `Context` is captured before tasks move onto another virtual thread.
- [ ] Tasks are wrapped with `Context` or run on an executor with appropriate propagation.
- [ ] Spans are created for observable activities without duplicating auto-instrumentation.
- [ ] `Scope`s are closed on the same virtual thread.
- [ ] Spans end when work actually finishes.
- [ ] Background tasks detached from requests use root spans and links when appropriate.
- [ ] Cancellation, timeouts, and interruption are handled explicitly.
- [ ] Downstream resources are protected with semaphores, pools, rate limits, or admission control.
- [ ] `ThreadLocal` usage, pinning, CPU, and memory have been evaluated.
- [ ] Tests cover parent context, baggage, errors, and context leakage.

## 17. Conclusion

Virtual threads help Java/Spring Boot handle high concurrency, especially for blocking I/O workloads. They change how the JVM schedules threads, yet they do not replace OpenTelemetry `Context` and do not solve observability boundaries between tasks automatically.

When spawning virtual threads or submitting tasks through an executor, capture `Context` on the sending side and wrap tasks before execution. Create spans for work worth diagnosing, manage `Scope`s and lifecycles at the proper time, use links for background tasks detached from requests, and protect downstream concurrency with backpressure. Coordinating these pieces ensures traces accurately represent the relationship between requests and tasks running on virtual threads.
