# Scope and the mechanism for restoring the previous context

In a Java/Spring Boot application, OpenTelemetry uses Context to carry current processing context, such as the active span, trace context, and baggage. When a piece of code needs to make a Context the current context, it calls makeCurrent() and receives a Scope. Scope defines the duration during which that Context is applied. When the Scope is closed, the previous context is restored.

This mechanism is especially important when spans are nested, when one method calls another service, or when code runs on a thread pool where threads are reused. If a Scope is not closed properly, context from a previous request can leak into subsequent work. If closed out of order, the parent span may no longer be the current span when code needs it.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module and focuses on Scope and how context is restored within the same Java process. It explains Context.current(), makeCurrent(), Scope nesting rules, exception handling, and how to safely propagate Context across executors or Spring asynchronous tasks.

## 1. Context and Scope solve two different problems

OpenTelemetry Java separates contextual data from the operation of activating that context:

- **Context** is an object carrying contextual values such as the current Span, baggage, and values added by instrumentation. Context is immutable: adding a value creates a new Context rather than modifying the existing object.
- **Scope** is a handle representing the period during which a Context is attached as current in the current execution flow. A Scope is returned when calling Context.makeCurrent() or Span.makeCurrent().
- **Context.current()** reads the Context currently active at the current execution point.
- **Scope.close()** ends the activation period and restores the Context that was previously current.

You can think of Context as the content to carry along, and Scope as the operation of temporarily placing that content at the current execution point. Context can be held and passed to another task; Scope must be opened and closed directly within the execution segment it manages.

~~~mermaid
flowchart TD
    A["Context C0 is current"] --> B["C1.makeCurrent()"]
    B --> C["Scope S1 open<br/>Context C1 current"]
    C --> D["C2.makeCurrent()"]
    D --> E["Scope S2 open<br/>Context C2 current"]
    E --> F["S2.close()"]
    F --> G["Restore C1"]
    G --> H["S1.close()"]
    H --> I["Restore C0"]
~~~

This model is the foundation of nested scopes. Each activation creates a new Scope; when the inner Scope closes, the previous Context is restored. When the outer Scope closes, the original Context is restored.

## 2. Context.current() and makeCurrent()

Context.current() returns the active context for the current execution flow. If no Scope has been opened yet, the value is typically the root Context of the current storage. Reading Context does not create a span and does not emit telemetry on its own.

Example retrieving the current span:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;

Context currentContext = Context.current();
Span currentSpan = Span.fromContext(currentContext);
~~~

If there is no valid span in Context, Span.current() returns a default non-recording span. Therefore, when you need to know whether a real span exists, you can check Span.current().getSpanContext().isValid().

### 2.1 Activating a Span as current

Span.makeCurrent() is a convenient way to place a span into the current Context. Example:

~~~java
Span span = tracer.spanBuilder("checkout.calculate-total")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    // Span.current() returns the newly created span.
    checkoutService.calculateTotal();
} finally {
    span.end();
}
~~~

While the Scope remains open, downstream instrumentation calls can read this span as their default parent. When the Scope closes, the previous Context is restored. The Span remains an independent object and must be ended with end(); closing the Scope does not automatically end the span.

### 2.2 Activating a specific Context

If you already have a Context containing the required values, you can call makeCurrent() directly:

~~~java
import io.opentelemetry.context.ContextKey;

ContextKey<String> requestKey = ContextKey.named("request-category");
Context requestContext = Context.current().with(requestKey, "checkout");

try (Scope scope = requestContext.makeCurrent()) {
    requestHandler.handle();
}
~~~

The with() method creates a new Context containing the added value. It does not mutate the original Context. When the Scope closes, the original Context becomes current again.

Do not store a Scope in a singleton field or share a Scope across requests. Scope represents the temporary activation state of an execution flow, whereas Context is the object that can be passed across task boundaries.

## 3. Mechanism for restoring the previous Context

The key point of Scope is that it restores the exact Context that existed before the Scope was opened, rather than simply resetting Context to empty. This allows nested functions to activate their own Context without disrupting the caller's context.

Suppose the initial Context is C0:

1. Code calls C1.makeCurrent(); current becomes C1.
2. Inside C1, code calls C2.makeCurrent(); current becomes C2.
3. When C2's Scope closes, current returns to C1.
4. When C1's Scope closes, current returns to C0.

This is why try-with-resources should be used. This syntax guarantees close() is invoked even if the block exits via return or throws an exception.

### 3.1 Example of nested scopes with two spans

~~~java
Span parent = tracer.spanBuilder("checkout.process")
    .startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("checkout.validate")
        .startSpan();

    try (Scope childScope = child.makeCurrent()) {
        // Span.current() is child.
        validationService.validate();
    } finally {
        child.end();
    }

    // child's Scope has closed so Span.current() is parent again.
    pricingService.calculate();
} finally {
    parent.end();
}
~~~

When childScope closes, OpenTelemetry restores parent's Context. As a result, pricingService still runs inside the parent span. When parentScope closes, the Context that was current before starting checkout.process is restored.

If childScope.close() is omitted, subsequent calls may continue seeing child as the current span. If parentScope.close() is omitted, the context of checkout.process can persist beyond its intended scope.

### 3.2 Scope closing order

Nested Scopes must be closed in reverse order of opening. The most recently opened Scope must close first. Try-with-resources enforces this rule automatically when resources are declared in order.

~~~java
import io.opentelemetry.context.ContextKey;

ContextKey<String> outerKey = ContextKey.named("outer-value");
ContextKey<String> innerKey = ContextKey.named("inner-value");

Context outer = Context.current().with(outerKey, "outer");
try (Scope outerScope = outer.makeCurrent()) {
    Context inner = Context.current().with(innerKey, "inner");
    try (Scope innerScope = inner.makeCurrent()) {
        performInnerWork();
    }

    performOuterWork();
}
~~~

After innerScope.close(), innerValue is no longer current; the outer Context is restored. After outerScope.close(), the original Context is restored.

Do not close an outer Scope before an inner Scope. Closing out of order breaks the Context stack that nested code relies on and can cause improper restoration.

## 4. Using try-with-resources to guarantee Scope closure

Scope is a resource with an explicit lifecycle. The most readable and safest approach is try-with-resources:

~~~java
import io.opentelemetry.api.trace.StatusCode;

Span span = tracer.spanBuilder("orders.persist")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    orderRepository.save(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Java closes the Scope when exiting the try-with-resources block, before moving to catch or finally. Then finally ends the span. This ensures an outer exception handler does not accidentally run inside the Scope of a span that has already ended.

Another pattern using Context directly:

~~~java
Context context = Context.current().with(span);

try (Scope scope = context.makeCurrent()) {
    orderRepository.save(order);
} finally {
    span.end();
}
~~~

Both approaches share the goal of activating the span in the current Context. Span.makeCurrent() is usually more concise and expresses intent clearly.

### 4.1 Why avoid managing close manually across multiple branches?

An error-prone example:

~~~java
Scope scope = span.makeCurrent();

if (invalidOrder) {
    return;
}

repository.save(order);
scope.close();
~~~

If the method returns early, the Scope is not closed. If repository throws an exception, the Scope is not closed either. A thread in the pool may continue running with the old request's Context.

Replace it with:

~~~java
try (Scope scope = span.makeCurrent()) {
    if (invalidOrder) {
        return;
    }

    repository.save(order);
}
~~~

Try-with-resources handles returns, exceptions, and the normal path alike. There is no need to write multiple close() calls across branches.

## 5. Context storage and thread-local within the same process

OpenTelemetry Java typically uses a thread-local-based ContextStorage to determine Context.current() for the current thread. When a Scope is opened, the Context is activated on that thread. When the Scope closes, the previous thread-local value is restored.

This mechanism fits synchronous code well: controller calls service, service calls repository, all calls happen on the same thread and share the current Context. However, thread-local does not automatically turn Context into data attached to a task when the task moves to another thread.

Thread pools reuse worker threads. If a task opens a Scope and fails to close it, the next task on the same worker can see Context that does not belong to its request. This is a form of context leak that can attach the wrong parent to traces or give logs the Trace ID of another request.

Principles:

- Open a Scope precisely where Context is needed.
- Close the Scope within the same control structure, even when exceptions occur.
- Do not store Scope in static variables, singletons, or objects shared across requests.
- Do not pass Scope to another thread to close it there.
- Propagate Context across task boundaries, then open a new Scope inside the receiving task.
- Assert Context.current() after nested blocks in unit tests if logic depends on restoration.

## 6. Propagating Context across Executors and thread pools

When submitting a Runnable to an Executor, the current Context of the submitting thread is not implicitly carried over to the worker thread. You must capture the Context at submit time and wrap the task with Context.wrap().

~~~java
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    Span span = tracer.spanBuilder("orders.async-enrich")
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        enrichmentService.enrich(order);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
~~~

Context.wrap(Runnable) creates a Runnable that activates the captured Context while the task runs. When the Runnable finishes, the Scope managed by the wrapper is closed and the worker thread's previous Context is restored. The inner span's Scope in turn restores the captured Context.

Do not capture Context too late. Call Context.current() on the submitting thread at task creation or submission time. If the task is queued and Context is read later from the worker, the Context retrieved may belong to an entirely different piece of work.

### 6.1 Callable and CompletableFuture

For a Callable, you can use Context.wrap(Callable) to carry Context across an executor:

~~~java
Context captured = Context.current();

Future<Result> future = executor.submit(
    captured.wrap(() -> calculationService.calculate())
);
~~~

Context is attached while the Callable executes. For CompletableFuture, pay attention to the executor used for each continuation. A callback running on another executor still needs Context captured and wrapped appropriately:

~~~java
Context captured = Context.current();

CompletableFuture.supplyAsync(
    captured.wrap(() -> orderService.load(orderId)),
    executor
).thenApplyAsync(
    captured.wrap(order -> pricingService.price(order)),
    executor
);
~~~

The example uses the same captured Context for both stages. If a continuation needs the Context of a new span created in the previous stage, design the timing of Context capture and the span lifecycle explicitly. Do not assume every CompletableFuture callback runs on the same thread or automatically inherits thread-locals.

### 6.2 Distinguishing Context.wrap and Scope

Context.wrap() wraps a task to automatically activate and then restore Context once the task completes. Scope is the handle of a specific activation. When using Context.wrap(), you generally do not need to create an extra Scope outside the task just to pass context across an executor.

Inside the task, when creating a new span, you still need to open that span's Scope if nested calls need to see the new span as current. The two mechanisms complement each other: wrap carries Context across task boundaries; Scope manages Context within an execution segment.

## 7. Integrating with Spring asynchronous execution

In Spring Boot, @Async methods typically run on a TaskExecutor. Without automatic instrumentation or proper context propagation configuration, the caller's Context may not be propagated to the processing thread.

Spring provides TaskDecorator to wrap a Runnable before the executor executes it. You can use Context.current().wrap(runnable) at decoration time to capture the caller's Context:

~~~java
import io.opentelemetry.context.Context;
import org.springframework.core.task.TaskDecorator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncContextConfiguration {
    @Bean
    TaskDecorator openTelemetryContextTaskDecorator() {
        return task -> Context.current().wrap(task);
    }
}
~~~

Register the TaskDecorator with the TaskExecutor that the application uses for @Async. Specific executor configuration details depend on the Spring Boot version and executor type. If the Java agent or framework integration already propagates Context, avoid wrapping twice unintentionally; verify behavior before adding a decorator.

### 7.1 Example executor with TaskDecorator

~~~java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor(
    TaskDecorator openTelemetryContextTaskDecorator
) {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(16);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("app-async-");
    executor.setTaskDecorator(openTelemetryContextTaskDecorator);
    return executor;
}
~~~

TaskDecorator does not automatically create a span for background work. It only guarantees that the caller's current Context is activated inside the task. If you need a separate span for background work, create the span inside the async method and use try-with-resources to close the Scope.

### 7.2 Boundary between request and background job

There are two design choices depending on the semantics of the work:

- If the async work is a direct continuation of the request and belongs in the same trace, propagate the current Context to the task. Spans inside the task become children of the captured span.
- If the work is decoupled into an independent workflow, you can start a new trace and use a span link to reference the request that spawned the job. This problem differs from simply restoring Scope on the same thread.

Do not keep the request's Scope open until the background job finishes if the request and job have independent lifecycles. The request may finish first; holding the Scope open extends the context unnecessarily and can tie up the request thread.

## 8. Context with parent-child spans and operations without a parent

When creating a new span while the current Context contains a valid span, SpanBuilder uses that span as the parent by default. This makes Scope directly affect trace structure.

~~~java
Span outer = tracer.spanBuilder("checkout.submit").startSpan();

try (Scope outerScope = outer.makeCurrent()) {
    Span inner = tracer.spanBuilder("checkout.reserve-stock").startSpan();

    try (Scope innerScope = inner.makeCurrent()) {
        inventoryService.reserve();
    } finally {
        inner.end();
    }
} finally {
    outer.end();
}
~~~

The checkout.reserve-stock span is a child of checkout.submit because outerScope is open at the time the inner span is created.

If you need to create an independent root span, you can use setNoParent() or set the parent to Context.root() on SpanBuilder. This must be an intentional decision, because dropping the parent can break trace relationships that operators expect.

~~~java
Span independent = tracer.spanBuilder("scheduled.reconcile")
    .setNoParent()
    .startSpan();

try (Scope scope = independent.makeCurrent()) {
    reconciliationService.run();
} finally {
    independent.end();
}
~~~

Scope still behaves by the same rule: when closed, it restores the previous Context even if the new span has no parent.

## 9. Testing Context restoration

Scope can be verified with unit tests without needing a live telemetry backend. The test creates a Context or span, opens a Scope, verifies the current value, and verifies the old Context is restored after closing.

~~~java
import io.opentelemetry.context.ContextKey;

ContextKey<String> testKey = ContextKey.named("test-key");
Context before = Context.current();
Context marker = before.with(testKey, "inside");

try (Scope scope = marker.makeCurrent()) {
    assertThat(Context.current().get(testKey)).isEqualTo("inside");
}

assertThat(Context.current()).isSameAs(before);
~~~

If the test uses an in-memory OpenTelemetry SDK, it can create spans and verify Span.current() inside each Scope region. For nested scopes, check all three states: initial Context, parent Context, child Context, and verify restoration from child to parent and from parent to initial.

Tests should include an exception path:

~~~java
Context before = Context.current();

assertThatThrownBy(() -> {
    try (Scope scope = contextToActivate.makeCurrent()) {
        throw new IllegalStateException("test failure");
    }
}).isInstanceOf(IllegalStateException.class);

assertThat(Context.current()).isSameAs(before);
~~~

This test confirms try-with-resources closes the Scope even when an exception exits the block. In real tests, use keys/values and Contexts matching the APIs in use; the example illustrates restoration behavior.

## 10. Common mistakes and how to resolve them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Child span has the wrong parent | Context of a previous operation remained current | Close Scope in finally/try-with-resources and inspect nested scopes |
| Logs carry the Trace ID of a previous request | Scope was not closed on the worker thread | Use Context.wrap() and ensure the task completes inside the wrapper |
| Span.current() has no span | Context was not activated or span is invalid | Call makeCurrent() within the right execution segment |
| Context lost across Executor | Relying solely on caller thread-local | Capture Context and wrap Runnable/Callable |
| Context lost in @Async | TaskExecutor lacks propagation integration | Configure TaskDecorator or use a compatible integration |
| Scope closed out of order | Outer Scope closed before inner Scope | Use nested try-with-resources |
| Scope closed on another thread | Passing Scope across threads | Pass Context, open a new Scope on the receiving thread |
| Span ended but remains current | Scope not closed or code manages two separate lifecycles | Close Scope then end span with clear structure |
| Context leaks after exception | Error branch skips close() | Use try-with-resources |

Principles to uphold:

- Context is immutable data that can be passed between components.
- Scope is a Context activation period and must be closed.
- Nested Scopes must be closed in reverse order of opening.
- Try-with-resources is the default way to guarantee Context restoration.
- Do not pass Scope to another thread.
- Thread pools require explicit context propagation or equivalent integration.
- Closing Scope and ending a Span are two different operations.
- Do not let observability alter business outcomes.

## 11. Workflow for using Scope in a Spring Boot service

When adding manual instrumentation to a service, you can follow this sequence:

1. Obtain the Tracer injected into the service from OpenTelemetry.
2. Create a span for the unit of work to be observed.
3. Call makeCurrent() and hold the Scope in try-with-resources.
4. Execute service/repository calls inside the Scope.
5. Record exceptions and status when the operation fails.
6. Let try-with-resources close the Scope and restore the previous Context.
7. End the span in finally.
8. If dispatching tasks to an executor or @Async, capture and propagate Context at submit time.
9. Test nested scopes, exception paths, and context propagation on thread pools.

Scope is the mechanism that enables OpenTelemetry Java to temporarily activate a Context and accurately restore the previous context. When Scope lifecycles are managed properly, parent-child spans are created accurately, log correlation retains the right Trace ID, and thread pools do not carry old request context into new tasks. This is the foundation for keeping traces, metrics, and logs in Java/Spring Boot applications contextually consistent within the same process.
