# Spring @Async and Background Task Scheduling

In a Java/Spring Boot application, an HTTP request can trigger work on another thread so it can return a response sooner. Tasks such as sending emails, generating reports, synchronizing data, or running periodic jobs often execute via `@Async`, `TaskExecutor`, or `@Scheduled`. When execution switches threads, OpenTelemetry (OTel) context information must be propagated properly so traces still capture the relationship between the original request and the background work.

Two separate concerns must be addressed: **context propagation** and **span lifecycle**. Context propagation carries trace context and baggage when a task runs on a different thread. Span lifecycle defines where the background operation starts, ends, and records errors. For periodic tasks that do not originate from a request, a new trace should normally be created per run rather than inheriting leftover context on the scheduler thread.

## Why do @Async and schedulers need context handling?

OpenTelemetry Java stores the active context in a mechanism bound to the thread's execution context. When synchronous code calls a helper method on the same thread, that method can read the active span. However, when work is submitted to an executor, the executing thread may differ from the submitting thread. `ThreadLocal` or the calling thread's context does not automatically become the worker thread's context if the executor lacks context propagation.

Example execution flow:

```text
HTTP request thread
  └── SERVER span: POST /orders
       └── submit @Async task
             |
             v
       Executor worker thread
         └── INTERNAL span: order.send-confirmation
```

Without context propagation, the `order.send-confirmation` span can become an independent root trace or lack the intended parent. With proper context propagation, the span can continue the originating request's trace. Baggage in the context can follow along as well, provided the propagator and context propagation mechanism are configured.

Spring `@Async` merely instructs Spring to execute the method through an executor. The annotation itself does not guarantee that OpenTelemetry metadata will propagate across every executor configuration. Actual behavior depends on the Java agent, executor instrumentation, and how Spring is configured by the application.

## Configuring @EnableAsync and TaskExecutor

Spring needs async processing enabled and an executor to run tasks. You can configure a `ThreadPoolTaskExecutor` with a dedicated pool for background work:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean(name = "applicationTaskExecutor")
    public Executor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("app-async-");
        executor.initialize();
        return executor;
    }
}
```

The numbers in this example are illustrative defaults. Pool size and queue capacity should be chosen based on processing duration, load, resource limits, and task rejection policies. An unbounded queue can cause continuous memory growth when submission rate exceeds processing speed.

Declaring an explicit executor identifies which thread pool runs the work. When multiple task categories exist, separate executors with qualifier names help control load and observe each group. Ensure `@Async` methods are invoked through a Spring proxy; self-invocation within the same bean typically bypasses the proxy and may not execute asynchronously as expected.

## Propagating OpenTelemetry Context with TaskDecorator

Spring's `TaskDecorator` allows wrapping a `Runnable` before the executor executes it. You can capture the current context at task submission time and restore it when the worker thread runs:

```java
import io.opentelemetry.context.Context;
import org.springframework.core.task.TaskDecorator;

public class OpenTelemetryTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable runnable) {
        Context capturedContext = Context.current();
        return capturedContext.wrap(runnable);
    }
}
```

Attach the decorator to the executor:

```java
@Bean(name = "applicationTaskExecutor")
public ThreadPoolTaskExecutor applicationTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(12);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("app-async-");
    executor.setTaskDecorator(new OpenTelemetryTaskDecorator());
    executor.initialize();
    return executor;
}
```

`Context.current()` is called while Spring applies the decorator to the task, while the task is still being submitted from the calling thread. `Context.wrap(runnable)` creates a wrapper so the captured context becomes current while the runnable executes and is restored afterward. This propagates context; it does not automatically create a new span for the `@Async` method.

Before adding a manual decorator, check whether your Java agent or instrumentation already propagates context across that executor automatically. If an automatic mechanism is already active, adding a second decorator may be redundant or make behavior harder to follow. Pick one propagation mechanism per executor after verifying behavior.

## Creating a span for an @Async method

Properly propagating context does not mean an async method automatically gets its own span. If you want to measure the duration and outcome of background work, create a span at that method's boundary.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class NotificationService {
    private final Tracer tracer;

    public NotificationService(Tracer tracer) {
        this.tracer = tracer;
    }

    @Async("applicationTaskExecutor")
    public void sendOrderConfirmation(String orderType) {
        Span span = tracer.spanBuilder("order.send-confirmation")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", orderType);
            sendNotification();
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void sendNotification() {
        // Send notification through the configured provider.
    }
}
```

When invoked from a request with an active current span and an executor that propagates context, the `order.send-confirmation` span becomes a child of the request. `try-with-resources` scopes execution on the worker thread; `finally` ends the span even if sending the notification fails.

In practice, errors from an `@Async` method returning `void` cannot be observed by the caller via a `Future`. Configure an `AsyncUncaughtExceptionHandler` or appropriate error-handling mechanism if callers need visibility into failures. For methods returning `CompletableFuture`, errors can be observed through the future; the span must still end only when the work actually finishes.

## @Async returning CompletableFuture

When an async method returns a `CompletableFuture`, do not end the span right after creating the future. The span must cover actual execution time. A straightforward approach is creating the span inside the async method and ending it once computation finishes:

```java
@Async("applicationTaskExecutor")
public CompletableFuture<ReportResult> buildReport(String reportType) {
    Span span = tracer.spanBuilder("report.build")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        ReportResult result = generateReport(reportType);
        return CompletableFuture.completedFuture(result);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        return CompletableFuture.failedFuture(exception);
    } finally {
        span.end();
    }
}
```

This example executes work synchronously on the worker thread and returns an already-completed future; the span ends once `generateReport` completes. If work continues asynchronously via callbacks or another future, keep context and the span alive until that work chain genuinely finishes. Do not close the scope on the calling thread while expecting it to remain current inside callbacks running on another thread.

For `thenApply`, `thenCompose`, or `whenComplete` chains, use context propagation supported by the OTel library/framework or capture context and restore it inside callbacks. Avoid layering multiple wrappers if the Java agent already instruments `CompletableFuture` and propagates context for your runtime version.

## @Scheduled tasks have their own context

`@Scheduled` runs on a schedule and usually does not originate from an HTTP request. Because there is no request context to inherit, each run should typically start its own root span describing that execution. Do not allow scheduler threads to accidentally inherit stale context from a prior task.

Example creating a fresh span per synchronous run:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class InventoryReconciliationJob {
    private final Tracer tracer;

    public InventoryReconciliationJob(Tracer tracer) {
        this.tracer = tracer;
    }

    @Scheduled(fixedDelayString = "${jobs.inventory.delay:60000}")
    public void reconcile() {
        Span span = tracer.spanBuilder("inventory.reconcile")
                .setSpanKind(SpanKind.INTERNAL)
                .setNoParent()
                .startSpan();

        try (Scope scope = span.storeInContext(Context.root()).makeCurrent()) {
            reconcileInventory();
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void reconcileInventory() {
        // Reconcile inventory data.
    }
}
```

`setNoParent()` creates a span that does not inherit any active span. The scope opens from a root context holding the new span, allowing instrumented downstream calls inside the job to become child spans of the job. If a job is triggered by a specific message or request and needs linkage back to that trigger, model parent or span links according to that semantics rather than always starting an unrelated root.

For long-running jobs or jobs processing multiple data groups, you can create child spans per meaningful batch. Do not create a span for every record when counts are large; use metrics to aggregate record counts and events to mark key milestones.

## Separate schedulers and executors

Spring can use a dedicated scheduler for `@Scheduled` and a dedicated executor for `@Async`. When customizing thread pools, assign clear thread names and configure sensible queue/concurrency limits. For schedulers, avoid configuring too many threads if jobs access shared resources or could overlap.

If a scheduled job runs asynchronously inside a scheduler method, clarify which span represents the trigger and which represents execution. You can create an `inventory.reconcile.trigger` span for the trigger and an `inventory.reconcile` span on the worker, connecting them as parent-child if context is propagated or via link if the work has an independent lifecycle.

Never keep a single span alive across the entire application lifetime for a recurring scheduled job. Every run is a separate execution requiring a fresh span so durations, statuses, and errors remain distinct.

## Verifying context propagation in @Async

A useful check begins with a request carrying trace context, invokes another bean through the `@Async` proxy, and verifies that the background task's span shares the Trace ID and has the proper parent span.

Verification steps:

1. Send a request to an endpoint where the Java agent or Spring instrumentation creates a server span.
2. Have the request invoke another bean's `@Async` method backed by the configured executor.
3. Have the async method create an `order.send-confirmation` span.
4. Inspect the trace in the Collector/backend and verify Trace ID, parent span ID, span name, and timing.
5. Temporarily remove `TaskDecorator` in a test environment to determine whether the agent/framework propagates context automatically.
6. Trigger an error inside the task and confirm the span still ends with the right exception/status.

Do not check only that logs share the same Trace ID; verify the parent-child relationship. Two spans can share a Trace ID without a direct parent-child relationship if connected via links or attached to a different parent.

## Common errors and fixes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Async span starts a new trace | Context is not propagated across the executor. | Check agent instrumentation or add a capture/restore `TaskDecorator`. |
| Async span is missing | Method not called through Spring proxy, SDK inactive, or span not created. | Check `@EnableAsync`, bean boundary, executor, and provider. |
| Span ends right when future is created | Span closed before asynchronous work finishes. | End span inside the future's callback/final completion. |
| Context leaks to next task | `Scope` not closed properly or custom `ThreadLocal` mismanaged. | Use `try-with-resources` and context wrappers. |
| Scheduled job has unexpected parent | Scheduler thread held stale context or code failed to force root explicitly. | Use `setNoParent()` for independent jobs and open scope with the new span's context. |
| Duplicate spans around executor | Both agent and `TaskDecorator`/custom instrumentation intervene unnecessarily. | Designate one primary propagation mechanism and avoid duplicate spans. |
| Async error invisible to caller | Method returns `void` or lacks an exception handler. | Use `CompletableFuture` or an appropriate `AsyncUncaughtExceptionHandler`. |

## Operational principles

- Use bounded, clearly named executors for each background workload category.
- Check whether the Java agent automatically propagates context for your executor/framework before adding a `TaskDecorator`.
- Capture context at task submission and restore it on the worker; never carry a `Scope` across threads.
- Create spans at background task boundaries when measuring duration and outcome is useful.
- End spans only after work truly finishes, including exceptions, cancellation, or submission failures.
- For independent `@Scheduled` jobs, create a new root span per run; do not inherit leftover context unintentionally.
- Keep span names stable, attributes selective, and sensitive data out of telemetry.
- Monitor queue depth, task rejections, job runtime, errors, and dropped telemetry.

Spring `@Async` and `@Scheduled` help Java/Spring Boot applications offload work off request threads, but keeping traces accurate requires managing context and span lifecycles across actual execution threads. Verify your executor's propagation behavior, apply `TaskDecorator` when needed, create spans for meaningful tasks, and end spans once work finishes. For independent schedules, start a fresh trace per run so telemetry never picks up stale context from unrelated tasks.
