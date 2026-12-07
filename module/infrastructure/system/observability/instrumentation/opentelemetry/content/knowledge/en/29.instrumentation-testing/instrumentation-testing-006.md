# Testing Async Execution, Cancellation, and Scope Leaks

In Java/Spring Boot applications, a request may spawn asynchronous work using an `Executor`, `CompletableFuture`, Spring `@Async`, or a reactive pipeline. OpenTelemetry must preserve the right `Context` when work hops threads, create spans inside the proper execution scope, and end spans when the operation actually finishes. If context is propagated incorrectly, traces break; if a `Scope` is left unclosed, context from a previous request can leak into another task on the thread pool.

Tests must cover all three behaviors: context propagating across asynchronous boundaries, controlled handling of cancellation, and `Scope` always closing whether code returns normally, throws an exception, or is interrupted. This lesson focuses on testing those scenarios with OpenTelemetry API/SDK, JUnit, and an in-memory exporter without depending on external telemetry backends.

## 1. Distinguishing Span, Context, and Scope

These three concepts have related but distinct lifecycles:

- **Span** represents an operation. A span has start time, end time, attributes, events, status, and parent/child relationships.
- **Context** carries the current execution context, typically holding the current Span and Baggage. Context can be captured on the submitting thread and activated on the executing thread.
- **Scope** is the handle activating a `Context` in the current execution. Closing the `Scope` restores the previous `Context` on the current thread.

When creating a span manually, the safe pattern is to start the span, activate it with a `Scope`, and close the `Scope` before ending the span:

~~~java
Span span = tracer.spanBuilder("process-order").startSpan();

try (Scope scope = span.makeCurrent()) {
    processOrder();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

`Scope` should be closed with try-with-resources to guarantee cleanup on all exit paths. `Span` must be ended in `finally` so no span remains open once the operation has finished.

Closing a `Scope` does not end the `Span`. Conversely, calling `span.end()` does not replace closing the `Scope`. The two operations have separate responsibilities and must be tested independently.

## 2. Why does async execution easily lose trace context?

Thread pools reuse worker threads. The thread handling request A may differ from the thread running a background task. Current context does not automatically appear on another thread without a propagation mechanism.

~~~mermaid
flowchart LR
    A["Request thread"] --> B["Capture Context"]
    B --> C["Submit task"]
    C --> D["Worker thread"]
    D --> E["Activate captured Context"]
    E --> F["Create child span"]
    F --> G["Close Scope"]
    G --> H["Restore worker Context"]
~~~

Without capturing `Context`, a span created in the worker can become a root span or attach to the wrong parent. The trace then fails to show the full relationship between the request and background work.

Another bug occurs when `Context` is activated but `Scope` is never closed. The worker thread is reused and the next task sees the previous task's span. This is a context leak, which can attach logs, spans, and baggage to the wrong request.

## 3. Capturing Context at task submission time

With the OpenTelemetry API, capture the current `Context` before handing a task to an executor, then use `wrap` to activate it while the task runs.

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span child = tracer.spanBuilder("background-work").startSpan();

    try (Scope scope = child.makeCurrent()) {
        performBackgroundWork();
    } finally {
        child.end();
    }
}));
~~~

`Context` is captured on the submitting thread. When the `Runnable` runs, the wrapper activates that `Context` and restores the previous `Context` after the `Runnable` finishes.

If a child span is created inside the task, the span builder reads the parent from the active `Context`. Therefore, the new span shares the parent's Trace ID and has a Parent Span ID equal to the Span ID active at creation time.

Do not call `Context.current()` for the first time inside the worker expecting it to know which request submitted the task. Doing so only retrieves the worker's current `Context`, not the originating request's `Context`.

## 4. Do not share a Scope across threads

A `Scope` is tied to the current execution and must be closed on the exact thread that activated it. Never create a `Scope` on the request thread and pass the `Scope` object to a worker thread to close there.

Lifecycle anti-pattern:

~~~java
Scope scope = parent.makeCurrent();

executor.execute(() -> {
    try {
        doWork();
    } finally {
        scope.close();
    }
});
~~~

The `Scope` was created on the submitting thread but closed on the worker thread. This violates thread-scoped `Context` management and can leave thread state inconsistent.

The right pattern is to capture `Context`, then open a dedicated `Scope` inside the worker via `wrap` or `makeCurrent`:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    doWork();
}));
~~~

This example uses `captured.wrap` to activate and restore `Context`. Another approach is submitting a plain `Runnable` and opening a `Scope` with `captured.makeCurrent()` inside the worker. Pick one approach; do not double-activate the same `Context`.

## 5. Testing nested Scopes

Scopes can be nested so a child span becomes current for a block of code, and when the child `Scope` closes, the parent span's `Context` is restored.

~~~java
Span outer = tracer.spanBuilder("outer").startSpan();

try (Scope outerScope = outer.makeCurrent()) {
    Span child = tracer.spanBuilder("child").startSpan();

    try {
        try (Scope childScope = child.makeCurrent()) {
            assertEquals(
                child.getSpanContext().getSpanId(),
                Span.current().getSpanContext().getSpanId()
            );
        }

        assertEquals(
            outer.getSpanContext().getSpanId(),
            Span.current().getSpanContext().getSpanId()
        );
    } finally {
        child.end();
    }
} finally {
    outer.end();
}
~~~

In the example, the child span is created while `outerScope` is active, so the span builder automatically takes `outer` as its parent. Even if an assertion throws, `finally` still ends the child span.

Expectations to verify:

- Inside `outerScope`, the current span is `outer`.
- Inside `childScope`, the current span is `child`.
- After `childScope` closes, the current span reverts to `outer`.
- After `outerScope` closes, the original `Context` is restored.
- Each span is ended exactly once after its operation finishes.

## 6. Testing that Scope closes on exceptions

Cleanup must occur even when business logic throws an exception. Use try-with-resources and assert the current span after the exception exits the `Scope`.

~~~java
Span parent = tracer.spanBuilder("request").startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    assertThrows(
        IllegalStateException.class,
        () -> runInstrumentedOperation()
    );

    assertEquals(
        parent.getSpanContext().getSpanId(),
        Span.current().getSpanContext().getSpanId()
    );
} finally {
    parent.end();
}
~~~

Inside `runInstrumentedOperation`, if it creates its own span, that span's `Scope` must close in `finally` or try-with-resources. When the method throws, the child `Scope` closes and the parent `Context` is restored.

Do not only assert that the exception is thrown. Verify the child span ended, status/error events were recorded per policy, and the current span is no longer the child span once the method returns.

## 7. Testing Context across an Executor

You can use `InMemorySpanExporter` to verify trace relationships without needing a Collector or backend.

Test dependencies typically match the OpenTelemetry SDK version:

~~~kotlin
dependencies {
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
~~~

If the project uses the OpenTelemetry BOM, manage versions consistently through the BOM instead of specifying different versions for API, SDK, and SDK testing.

Example test fixture setup:

~~~java
class AsyncInstrumentationTest {
    private InMemorySpanExporter exporter;
    private SdkTracerProvider tracerProvider;
    private Tracer tracer;

    @BeforeEach
    void setUp() {
        exporter = InMemorySpanExporter.create();

        tracerProvider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        tracer = openTelemetry.getTracer("instrumentation-test");
    }

    @AfterEach
    void tearDown() {
        tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
    }
}
~~~

`SimpleSpanProcessor` fits small tests because it exports spans immediately when they end. For batching tests, use the corresponding processor and call `forceFlush` before reading the exporter.

## 8. Testing parent-child relationships across a worker thread

The following test verifies that a child span running on a worker thread preserves the request's Trace ID and right Parent Span ID.

~~~java
@Test
void propagatesContextToExecutorTask() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Span parent = tracer.spanBuilder("request").startSpan();
    String parentTraceId = parent.getSpanContext().getTraceId();
    String parentSpanId = parent.getSpanContext().getSpanId();

    try (Scope parentScope = parent.makeCurrent()) {
        Context captured = Context.current();

        Future<?> task = executor.submit(captured.wrap(() -> {
            Span child = tracer.spanBuilder("background-work").startSpan();

            try (Scope childScope = child.makeCurrent()) {
                assertEquals(
                    parentTraceId,
                    Span.current().getSpanContext().getTraceId()
                );
            } finally {
                child.end();
            }
        }));

        task.get(5, TimeUnit.SECONDS);
    } finally {
        parent.end();
        executor.shutdown();
        assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
    }

    List<SpanData> spans = exporter.getFinishedSpanItems();

    assertEquals(2, spans.size());

    SpanData child = spans.stream()
        .filter(span -> span.getName().equals("background-work"))
        .findFirst()
        .orElseThrow();

    assertEquals(
        parentTraceId,
        child.getTraceId()
    );
    assertEquals(
        parentSpanId,
        child.getParentSpanId()
    );
}
~~~

This is a structural example; in real tests, save parent Trace ID and Span ID into variables before ending the parent so assertions do not depend on reading state from a `Span` object after it ends. You can also assert directly using the parent and child `SpanData` in the exporter.

Use timeouts on `Future.get` and `awaitTermination` so tests do not hang indefinitely if a worker fails or a task never finishes.

## 9. Verifying worker threads do not leak Context

Thread pools reuse the same worker for multiple tasks. After a task with a `Context` finishes, the next task without its own parent must see the worker's original `Context`, usually having no current span.

~~~java
@Test
void restoresWorkerContextAfterWrappedTask() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Span parent = tracer.spanBuilder("request").startSpan();

    try (Scope parentScope = parent.makeCurrent()) {
        Context captured = Context.current();

        executor.submit(captured.wrap(() -> {
            Span child = tracer.spanBuilder("background-work").startSpan();
            try (Scope childScope = child.makeCurrent()) {
                doWork();
            } finally {
                child.end();
            }
        })).get(5, TimeUnit.SECONDS);
    } finally {
        parent.end();
    }

    SpanContext workerContext = executor.submit(
        () -> Span.current().getSpanContext()
    ).get(5, TimeUnit.SECONDS);

    assertFalse(workerContext.isValid());

    executor.shutdown();
    assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
}
~~~

Use a single-thread executor to ensure the verification task runs on the exact worker that processed the traced task. If using a multi-thread pool, the next task might run on a different worker and fail to detect a leak on the previous worker.

If the application has a valid baseline `Context`, replace the invalid assertion with a comparison against the known baseline `Context`. The goal is to confirm the worker is restored to its pre-task state, not necessarily always the root `Context`.

## 10. Testing cancellation with Future

Cancellation is a signal requesting work to stop; it does not automatically close a `Span` or `Scope`. Executing code must react to interruption and run cleanup.

With a `Future` returned by `ExecutorService.submit`, `cancel(true)` typically requests interrupting the running thread. The task must cooperate by checking interrupt status or using blocking APIs that support interruption.

~~~java
@Test
void cancellationClosesSpanAndScope() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    CountDownLatch started = new CountDownLatch(1);
    AtomicBoolean scopeRestored = new AtomicBoolean(false);
    Span parent = tracer.spanBuilder("request").startSpan();

    try (Scope parentScope = parent.makeCurrent()) {
        Context captured = Context.current();

        Future<?> future = executor.submit(captured.wrap(() -> {
            Span child = tracer.spanBuilder("cancellable-work").startSpan();

            try (Scope childScope = child.makeCurrent()) {
                started.countDown();
                new CountDownLatch(1).await();
            } catch (InterruptedException interrupted) {
                child.addEvent("task.cancelled");
                Thread.currentThread().interrupt();
            } finally {
                child.end();
                scopeRestored.set(
                    Span.current().getSpanContext().getSpanId()
                        .equals(parent.getSpanContext().getSpanId())
                );
            }
        }));

        assertTrue(started.await(5, TimeUnit.SECONDS));
        assertTrue(future.cancel(true));
        executor.shutdown();
        assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
    } finally {
        parent.end();
    }

    assertTrue(scopeRestored.get());

    SpanData cancelled = exporter.getFinishedSpanItems().stream()
        .filter(span -> span.getName().equals("cancellable-work"))
        .findFirst()
        .orElseThrow();

    assertTrue(cancelled.getEvents().stream()
        .anyMatch(event -> event.getName().equals("task.cancelled")));
}
~~~

In real tests, ensure the executor has terminated before reading the exporter. A `Future` may transition to cancelled state as soon as cancellation is accepted while the worker's `finally` block is still running. Therefore, checking `future.isCancelled()` alone does not prove the `Scope` closed or the span ended.

## 11. Cancellation does not equal successful interruption

Some tasks do not respond to interrupts, such as loops that ignore interrupt state or blocking libraries without interruption support. In that case, `Future` may report cancelled while the worker keeps running.

Cooperative handling pattern:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    processNextChunk();
}
~~~

For blocking operations throwing `InterruptedException`:

~~~java
try {
    waitForNextItem();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    return;
}
~~~

`InterruptedException` typically clears the interrupt flag when thrown. If not propagating interruption to the caller, restore the flag via `Thread.currentThread().interrupt()` before exiting.

Never catch `InterruptedException` and ignore it. Doing so makes executors hard to shut down and can keep tasks running past shutdown deadlines.

## 12. CompletableFuture has different cancellation semantics

`CompletableFuture.cancel(boolean mayInterruptIfRunning)` completes the future with a `CancellationException`. The `mayInterruptIfRunning` parameter is not used to control the running thread; `CompletableFuture` cancellation does not guarantee interrupting the underlying computation.

Context propagation example for a supplier:

~~~java
Context captured = Context.current();

CompletableFuture<Result> future =
    CompletableFuture.supplyAsync(
        captured.wrapSupplier(() -> performWork()),
        executor
    );
~~~

If you need the ability to interrupt computation, hold a reference to a `Future` or cancellation token that the executor/task actually honors. Do not rely on `CompletableFuture.cancel(true)` to halt a blocking task.

When a future is cancelled, the computation's span only ends when the executing code actually stops and `finally` runs. If the task keeps running, the span should still reflect the duration while the operation remains active.

## 13. Testing tasks cancelled before starting

A task can be cancelled while still queued in an executor. If the `Runnable` has not started, span creation code inside the `Runnable` never executed and there is no task span to end.

Tests should distinguish two cases:

- **Cancelled before start:** the task never runs, creates no child span, and has no `Scope` to close.
- **Cancelled while running:** the task already created a span; cancellation must lead to cleanup and ending the span after the worker exits.

Use a `CountDownLatch` to control when the task starts. Avoid using `Thread.sleep` to guess scheduling order, as it creates flaky tests.

If business requirements need to track work cancelled before starting, create a span or event at the submission/cancellation coordinator layer; do not create a span inside a task that never ran and expect it to appear.

## 14. Rules for ending a Span when a task is cancelled

Cancellation is not always an error. For example, a user leaving a page or a request timeout making background work unnecessary may be a normal control outcome.

Choose how to record it based on operation semantics:

- Use an appropriate event or attribute to record cancellation if needed for diagnostics.
- Set status `ERROR` only when the operation actually failed per system definition.
- Record an exception if an exception represents an error.
- Never leave the span open after the task finishes.
- Never call `end` multiple times across cancellation and normal completion branches.

If cancellation is a business error or breaks the operation's contract, set status `ERROR` per policy. If cancellation is normal control flow, status can remain `UNSET`. Avoid applying one blanket rule to every task type.

## 15. Spring @Async and TaskDecorator

Spring `@Async` runs methods on a configured executor. To propagate OpenTelemetry `Context`, you can use a `TaskDecorator` that captures `Context` when the task is submitted.

~~~java
@Bean
TaskDecorator openTelemetryContextDecorator() {
    return task -> Context.current().wrap(task);
}

@Bean(name = "applicationTaskExecutor")
ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryContextDecorator) {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(16);
    executor.setQueueCapacity(100);
    executor.setTaskDecorator(openTelemetryContextDecorator);
    executor.setThreadNamePrefix("app-async-");
    executor.initialize();
    return executor;
}
~~~

Test by calling an `@Async` method from an active span, waiting for completion with a latch/future, and verifying the child span has the right Trace ID and parent.

If the Java Agent or Spring/Executor instrumentation already propagates `Context` automatically, do not add a second decorator without verifying the existing mechanism. Tests should verify observable behavior rather than assuming a specific implementation detail.

`TaskDecorator` only ensures `Context` is wrapped for the task. Custom MDC values need separate propagation if logging integration does not handle them automatically; do not equate the MDC map with OpenTelemetry `Context`.

## 16. Testing exceptions in async tasks

An async task can throw an exception after the request thread has already returned. Verify:

- Child span records the exception if required by policy.
- Span status reflects the error.
- `Scope` closes in `finally`.
- Parent `Context` is restored after the task.
- Exception is delivered to the `Future` or appropriate error handler.
- No span is abandoned because the exception did not return to the caller thread.

Example:

~~~java
Context captured = Context.current();

Future<?> future = executor.submit(captured.wrap(() -> {
    Span span = tracer.spanBuilder("async-operation").startSpan();

    try (Scope scope = span.makeCurrent()) {
        performWork();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}));
~~~

The caller should observe the `Future` outcome or error handler. If an exception is silently swallowed inside the worker, telemetry might record an error while the application fails to handle the failure properly.

## 17. Background work outliving the request

Not every task submitted during a request should keep the request span as its parent forever. If work detaches from the request and continues after the request finishes, select an appropriate trace model.

Two common options:

- **Child span:** appropriate when the task is a direct continuation of the request operation and its lifecycle stays within the expected parent-child model.
- **New trace with link:** appropriate when the task is an independent operation, queued, or runs long after the request ends; the new span can link back to the `SpanContext` that initiated the work.

Span links preserve causal relationships without pretending the request span is still active. The choice depends on business semantics and how the system processes background jobs.

Do not hold the request's `Scope` open across queue wait times. Capture `Context` to create a child or link per design; never hold an open `Scope` across thread boundaries.

## 18. Testing MDC leaks separately from OpenTelemetry Context leaks

MDC and OpenTelemetry `Context` are two separate mechanisms. A task might not leak the current span yet still leak an MDC key such as `request.id` or `tenant.id`; conversely, MDC might be cleared while an OpenTelemetry `Scope` remains unclosed.

Therefore, tests must inspect separately:

- `Span.current()` after the task finishes.
- `Context.current()` after the wrapper returns.
- `MDC.getCopyOfContextMap()` on the reused worker.
- Custom context values requiring propagation.
- Cleanup when tasks throw exceptions or are cancelled.

If logging instrumentation automatically syncs trace ID/span ID from the current span into MDC, verify behavior against your agent version and logging framework. Do not substitute MDC assertions for `SpanContext` assertions.

## 19. Testing reactive cancellation

In Reactor/WebFlux, cancellation can happen when a subscriber cancels its subscription or downstream stops requesting items. Threads can switch across schedulers; do not rely on plain `ThreadLocal` to hold `Context`.

Points to test:

- Trace context is preserved across `publishOn`/`subscribeOn` and `flatMap` per active instrumentation.
- Cancellation signal propagates upstream and cleanup runs.
- Spans end when the publisher completes, errors, or cancels per instrumentation.
- Context does not leak between two subscribers running on the same scheduler.
- Custom MDC is restored after signals if the logging bridge uses `ThreadLocal`.

Use `StepVerifier` to control subscriptions and cancellation in reactive tests. Avoid long real delays; use virtual time when operators involve timers and tests need time control.

## 20. Using InMemorySpanExporter to verify SpanData

`InMemorySpanExporter` allows tests to read finished spans. It helps verify:

- Span name.
- Trace ID and Span ID.
- Parent Span ID.
- Start/end timestamps.
- Attributes and events.
- Status code.
- Span kind.

Assertion example:

~~~java
List<SpanData> spans = exporter.getFinishedSpanItems();

SpanData asyncSpan = spans.stream()
    .filter(span -> span.getName().equals("background-work"))
    .findFirst()
    .orElseThrow();

assertEquals(SpanKind.INTERNAL, asyncSpan.getKind());
assertEquals(StatusCode.UNSET, asyncSpan.getStatus().getStatusCode());
assertTrue(asyncSpan.getEndEpochNanos() >= asyncSpan.getStartEpochNanos());
~~~

The exporter only receives spans that have ended and been exported by the processor. If using `BatchSpanProcessor`, call `forceFlush` with a timeout before reading. After each test, reset the exporter or create a new exporter so previous test data does not affect results.

Do not assert specific randomly generated IDs. Compare relationships among Trace ID, Span ID, and Parent Span ID across `SpanData` within the same test.

## 21. Testing Scope cleanup using before-and-after state

A good test records `Context` before activating a `Scope`, then confirms state is restored:

~~~java
Context before = Context.current();
Span span = tracer.spanBuilder("scope-test").startSpan();

try (Scope scope = span.makeCurrent()) {
    assertEquals(
        span.getSpanContext().getSpanId(),
        Span.current().getSpanContext().getSpanId()
    );
} finally {
    span.end();
}

assertSame(before, Context.current());
~~~

Depending on implementation, a `Context` object may be wrapped or value-equivalent; if reference identity assertions do not fit your test setup, compare `SpanContext` or required `Context` values rather than relying on object identity.

To test leaks on an executor, run a follow-up check task on the same worker thread. That task must see the baseline `Context` as it existed before the first task ran.

## 22. Avoiding flaky async tests

Common causes of flaky async tests:

- Using `Thread.sleep` to guess when a task has run.
- Omitting timeouts on `Future.get` or `latch.await`.
- Reading the exporter before spans end or batches flush.
- Using a cached thread pool so the test is not guaranteed the same worker.
- Failing to shut down the executor after the test.
- Failing to await executor termination before checking cleanup.
- Sharing an exporter across parallel tests without resetting.
- Relying on span completion order instead of matching by name/attribute.
- Checking absolute timestamps instead of time relationships.

Use `CountDownLatch`, `Future`, barriers, and single-thread executors when execution order needs control. Timeouts should be generous enough for slow CI yet short enough that failures do not hang the entire test suite.

## 23. Recommended test matrix

| Scenario | Condition | What to verify |
|---|---|---|
| Normal context propagation | Task runs on another worker | Child keeps Trace ID and accurate parent ID |
| Nested Scopes | Activate parent then child | Closing child restores parent |
| Exception | Task throws runtime exception | Scope closes, span ends, exception recorded per policy |
| Cancel before start | Task still in queue | Task body does not run and creates no internal span |
| Cancel while running | Worker receives interruption | Task runs cleanup and ends span |
| Task ignores interrupt | Uncooperative code | Test detects worker still running, does not assume cancel stopped it |
| Thread reuse | Same worker runs next task | Previous task's Context is gone |
| `CompletableFuture` cancel | Future is cancelled | Does not assume underlying computation was interrupted |
| Spring `@Async` | `TaskDecorator`/instrumentation active | Context propagated and cleaned up |
| Reactor cancel | Subscription cancelled | Proper cleanup and span lifecycle |
| MDC cleanup | Worker reused | Custom MDC does not leak across tasks |
| Batch export | Using `BatchSpanProcessor` | `forceFlush` before asserting exporter |

## 24. Checklist before merging async instrumentation

- [ ] Capture OpenTelemetry `Context` where the task is submitted.
- [ ] Activate `Context` on the right worker thread.
- [ ] Never share a `Scope` across threads.
- [ ] Close every `Scope` with try-with-resources or `finally`.
- [ ] End every span when the operation completes.
- [ ] Verify parent-child relationships using `SpanData`.
- [ ] Test exception paths.
- [ ] Distinguish cancel-before-start and cancel-while-running.
- [ ] Understand `Future` cancellation vs. `CompletableFuture` cancellation semantics.
- [ ] Ensure tasks handle interruption cooperatively.
- [ ] Verify thread pool reuse does not leak `Context`.
- [ ] Test MDC cleanup separately.
- [ ] Shut down executors and await termination in tests.
- [ ] Flush/reset `InMemorySpanExporter` properly.
- [ ] Test reactive cancellation if the application uses Reactor/WebFlux.
- [ ] Use a semantically appropriate parent or link for detached background work.

## 25. Conclusion

Async OpenTelemetry testing must verify that `Context` is captured on the submitting thread, activated in the worker, and restored after the task finishes. `Scope` must be closed on the exact thread that opened it; spans must end on all exit paths, including exceptions and cancellation. Cancellation is a control signal—it neither guarantees the computation stopped nor automatically ends a span.

Use JUnit, controlled executors, `CountDownLatch`, `Future`, and `InMemorySpanExporter` to verify trace ID, parent span, events, status, and span lifecycle without relying on a Collector or backend. Test reused worker threads to catch `Context` leaks; test MDC separately to catch log metadata leaking across tasks. When tests cover normal completion, exceptions, cancel-before-start, cancel-while-running, and reactive cancellation, the team has evidence that instrumentation preserves trace relationships without cross-contaminating requests.
