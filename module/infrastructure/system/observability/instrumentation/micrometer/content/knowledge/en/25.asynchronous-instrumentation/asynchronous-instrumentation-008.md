# Relationship Between Duration Measurement and Context Propagation Across Thread Boundaries

In a Java application, a task may start on a request thread and finish on a worker thread. Micrometer must measure the task's duration accurately, while tracing and logging must preserve the Observation, trace ID, or related context values when work moves to another thread. These two requirements are related but not identical: **duration measurement** determines when timing starts and stops; **context propagation** carries the current context to where the task continues running.

If you only time the submit method call, dashboards may record a few milliseconds even when the background task takes several seconds. If you measure duration accurately without propagating context, the Timer may still be right, yet child spans lose their parent-child relationship, logs lose trace IDs, and the current Observation is no longer accessible in the worker. For full observability, you must handle both the measurement lifecycle and the context lifecycle separately.

This lesson belongs to the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module. It focuses on ThreadLocal, Observation scope, Micrometer Context Propagation, ExecutorService, Spring `@Async`, Reactor Context, and testing across thread boundaries.

## 1. Two distinct problems: duration and context

Suppose a request generates a report and offloads computation to an executor:

~~~java
public CompletableFuture<Report> generate(String reportId) {
    return CompletableFuture.supplyAsync(
            () -> reportService.generate(reportId),
            executor
    );
}
~~~

There are two operational questions:

1. How long does it take from receiving the request until the report completes?
2. While the worker processes it, does it know the original request's Observation or trace so it can create child spans and log with the trace ID?

The first question is duration measurement. The second question is context propagation.

| Capability | Primary mechanism | Outcome |
|---|---|---|
| Measure full task duration | Timer, Timer.Sample, Observation | Records time from start until task completion |
| Preserve current Observation | Observation scope and Context Propagation | Worker sees the appropriate parent Observation |
| Preserve trace context | Tracing bridge and context accessor | Child spans connect properly to the parent trace |
| Preserve MDC/log context | ThreadLocalAccessor for MDC or logging context | Logs on the worker retain trace ID/correlation fields |
| Carry context into Reactor | Reactor Context and Context Propagation | Operators read the right context even when switching threads |

A Timer does not automatically carry an Observation or trace context. Conversely, propagating context does not decide whether a Timer should stop at submit time, worker start, or task completion.

## 2. Why does ThreadLocal not follow a task automatically?

Many observability libraries store the current state in a ThreadLocal. For instance, when an Observation opens a scope, Micrometer places the current Observation onto the executing thread. Tracing bridges may use a similar context to find the current span.

ThreadLocal attaches data to a thread, not to a Runnable or Future. When a task moves from a request thread to a worker thread, the worker does not automatically see the request thread's ThreadLocal values.

~~~text
Request thread
  Observation A in ThreadLocal
          |
          | submit(task)
          v
Executor queue
          |
          v
Worker thread
  Worker's own ThreadLocal
  Observation A does not appear automatically
~~~

This issue matters even more with thread pools. A worker is reused across many different tasks. If one task sets a ThreadLocal without cleaning it up, the next task may read stale data. If a task needs a parent context that was not propagated, it may start a new root span or log without a trace ID.

Do not use InheritableThreadLocal as a general solution for thread pools. Workers are usually created before requests arrive and are reused; inheritance at thread creation does not solve context propagation per submission.

## 3. Observation scope has its own lifecycle

An Observation typically has three key operations:

- start: begins the Observation and lets handlers record timing or create spans.
- openScope: makes the Observation the current context on the executing thread.
- stop: ends the Observation and notifies handlers.

A scope applies only on the thread where it is opened. When the scope closes, the previous state is restored. An Observation can remain running after its scope on the calling thread closes, but another thread can only see it if context is propagated there.

~~~java
Observation observation =
        Observation.start("report.generate", observationRegistry);

try (Observation.Scope scope = observation.openScope()) {
    // Current Observation on this thread.
    reportService.prepare();
}

observation.stop();
~~~

The example above illustrates a synchronous operation's scope. For asynchronous work, do not stop the Observation immediately after the submit call if you want the Observation to cover the entire task. Keep its lifecycle open until the Future or CompletionStage completes while propagating the necessary context into the worker.

Also distinguish creating a child Observation from propagating a parent Observation. Context propagation preserves the current relationship across thread boundaries; code running inside the worker can create a child Observation to describe its own work.

## 4. Which part does Micrometer Context Propagation solve?

The Micrometer Context Propagation library helps transfer values across different context mechanisms, such as ThreadLocal and Reactor Context. Its main components include:

| Component | Role |
|---|---|
| ThreadLocalAccessor | Reads, sets, and clears a registered ThreadLocal value |
| ContextAccessor | Reads/writes a map-like context such as Reactor Context |
| ContextRegistry | Manages the registered accessors in use |
| ContextSnapshot | Captures context values at a point in time and restores them elsewhere |
| ContextSnapshotFactory | Creates snapshots and restores context using the configured registry |
| ContextExecutorService | Wraps ExecutorService to capture context at submit and restore it when running tasks |
| ContextScheduledExecutorService | Wraps ScheduledExecutorService to propagate context for scheduled tasks |

Context Propagation does not create Observations or spans on its own. It transfers registered values so tasks can continue using that context. Creating Observations, child spans, and measuring duration remain the job of the respective instrumentation.

A ThreadLocal is captured only when a corresponding ThreadLocalAccessor is registered. Custom ThreadLocals are not discovered automatically just because they exist in the application. With Spring Boot and Micrometer Tracing, observability accessors are typically wired via auto-configuration; standalone applications must register the required accessors.

## 5. Wrapping ExecutorService to capture context at submit time

For standard Java executors, you can use ContextExecutorService to capture context at submission time and restore it around task execution.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import io.micrometer.context.ContextExecutorService;
import io.micrometer.context.ContextSnapshotFactory;

public class ContextAwareExecutor {

    private final ExecutorService delegate =
            Executors.newFixedThreadPool(8);

    private final ExecutorService executor =
            ContextExecutorService.wrap(
                    delegate,
                    ContextSnapshotFactory.builder().build()
            );

    public ExecutorService executor() {
        return executor;
    }
}
~~~

When submitting a task while a parent Observation has an open scope, the wrapper captures registered ThreadLocals. When the worker runs the task, the snapshot restores those values. When the task finishes, the snapshot's scope closes and restores the previous state on the worker thread.

Example:

~~~java
Observation parent = Observation.start("invoice.process", registry);

try (Observation.Scope scope = parent.openScope()) {
    contextAwareExecutor.submit(() -> {
        Observation child = Observation.createNotStarted(
                "invoice.calculate", registry
        );

        child.observe(() -> invoiceService.calculate());
    });
}
~~~

The worker sees the parent Observation captured at submission time, allowing the child Observation to be created in the right context. The wrapped executor instance should be reused; do not create a new wrapper per task.

If you only need to wrap a single Runnable or Callable, you can capture a snapshot directly:

~~~java
ContextSnapshot snapshot = ContextSnapshotFactory.builder()
        .build()
        .captureAll();

executor.execute(snapshot.wrap(() -> {
    // Registered ThreadLocalAccessors are restored here.
    doWork();
}));
~~~

A snapshot is a point-in-time capture. Changes to ThreadLocals after capture do not automatically update the snapshot. Capture right at the submission boundary where context needs to cross.

## 6. Measuring an entire asynchronous task until completion

Measuring duration from submission until task completion requires a start timestamp on the calling thread and a stop timestamp when the Future or CompletionStage completes.

You can use Timer.Sample:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.Timer.Sample;

public class ReportService {

    private final MeterRegistry registry;
    private final ExecutorService contextAwareExecutor;

    public ReportService(
            MeterRegistry registry,
            ExecutorService contextAwareExecutor) {
        this.registry = registry;
        this.contextAwareExecutor = contextAwareExecutor;
    }

    public CompletionStage<Report> generate(String reportId) {
        Timer.Sample sample = Timer.start(registry);

        CompletionStage<Report> stage = CompletableFuture.supplyAsync(
                () -> createReport(reportId),
                contextAwareExecutor
        );

        return stage.whenComplete((report, error) -> {
            Timer timer = registry.timer(
                    "report.generate",
                    "outcome",
                    error == null ? "success" : "error"
            );
            sample.stop(timer);
        });
    }

    private Report createReport(String reportId) {
        return reportRepository.generate(reportId);
    }
}
~~~

Timer.Sample starts before submission and stops in the completion callback. Thus, duration includes queue wait time and execution time. If you only want worker execution time, start the sample inside the task rather than before submission.

If `supplyAsync` is rejected immediately at submission, no CompletionStage is created and the `whenComplete` callback never runs. Catch `RejectedExecutionException` at the submit site, stop the sample with a fixed outcome such as `rejected`, and rethrow the error to the caller.

The `whenComplete` callback may run on whichever thread completes the stage. Stopping a Timer does not require the callback to have ThreadLocal context; if the callback needs to read the current Observation, trace, or MDC, dispatch the callback through a context-propagating executor or capture/restore context separately.

If a method is already instrumented with TimedAspect and returns CompletionStage, the aspect may time until the stage completes. In that case, do not add a second Timer.Sample for the same measurement unless you want duplicate metrics. Context propagation still requires separate configuration; TimedAspect does not automatically turn an executor into a context-aware executor.

## 7. Measuring queue wait and execution time separately

A single duration from submission to completion is useful for overall experience, but it does not reveal whether a task was slow due to queue wait or slow processing.

You can split it into two measurements:

- Queue wait: from submission until the worker starts running the task.
- Execution time: from when the worker starts until the task finishes.

~~~java
import java.util.concurrent.TimeUnit;

Timer queueWait = registry.timer("report.queue.wait");
Timer execution = registry.timer("report.execution");

long submittedAt = registry.config().clock().monotonicTime();

executor.execute(() -> {
    long startedAt = registry.config().clock().monotonicTime();
    queueWait.record(startedAt - submittedAt, TimeUnit.NANOSECONDS);

    Timer.Sample executionSample = Timer.start(registry);
    try {
        createReport();
    }
    finally {
        executionSample.stop(execution);
    }
});
~~~

This example uses a monotonic clock to measure duration, avoiding skew when the system clock is synchronized or adjusted. In a concurrent application, each task must hold its own timestamp; never share a single timestamp variable across the executor.

When queue wait increases while execution time stays stable, the pool may lack workers or the submission rate exceeds processing capacity. When execution time increases, investigate task logic or dependencies such as databases, HTTP clients, and external services. The two metrics help pinpoint the right area to address.

## 8. Spring @Async with context propagation

With Spring Boot, if using the auto-configured AsyncTaskExecutor, you can enable context propagation with the property:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

This property is opt-in for the auto-configured AsyncTaskExecutor and depends on your Spring Boot version. Check the configuration metadata of your project's version before using it.

If the application configures ThreadPoolTaskExecutor manually, attach ContextPropagatingTaskDecorator:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class AsyncConfiguration {

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("application-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator()
        );
        return executor;
    }
}
~~~

TaskDecorator wraps Runnable execution, captures context when the task is submitted, and restores registered values when the worker runs. When the task finishes, context is restored to the worker's prior state.

ContextPropagatingTaskDecorator adds overhead from capturing and restoring context. Do not apply it blindly to millions of tiny tasks without measuring the cost. If an executor is configured manually without a decorator, using `@Async` does not automatically guarantee Observation or MDC propagation across threads.

## 9. Measuring async task duration while preserving the parent Observation

The following example combines a parent Observation, a context-propagating executor, and CompletionStage:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class InvoiceWorkflow {

    private final ObservationRegistry registry;
    private final ExecutorService contextAwareExecutor;
    private final InvoiceRepository invoiceRepository;

    public InvoiceWorkflow(
            ObservationRegistry registry,
            ExecutorService contextAwareExecutor,
            InvoiceRepository invoiceRepository) {
        this.registry = registry;
        this.contextAwareExecutor = contextAwareExecutor;
        this.invoiceRepository = invoiceRepository;
    }

    public CompletionStage<Invoice> generate(String orderId) {
        Observation parent = Observation.start(
                "invoice.generate", registry
        );

        CompletionStage<Invoice> stage;
        try (Observation.Scope scope = parent.openScope()) {
            stage = CompletableFuture.supplyAsync(() -> {
                Observation child = Observation.createNotStarted(
                        "invoice.calculate", registry
                );
                return child.observe(() -> calculate(orderId));
            }, contextAwareExecutor);
        }
        catch (RuntimeException submissionFailure) {
            parent.error(submissionFailure);
            parent.stop();
            throw submissionFailure;
        }

        return stage.whenComplete((invoice, error) -> {
            if (error != null) {
                parent.error(error);
            }
            parent.stop();
        });
    }

    private Invoice calculate(String orderId) {
        return invoiceRepository.calculate(orderId);
    }
}
~~~

Sequence in the example:

1. Start the parent Observation.
2. Open the parent Observation's scope on the request thread.
3. Submit the task via the wrapped executor; context is captured at submission time.
4. The worker restores the parent Observation and creates a child Observation.
5. When the stage completes, the callback records any error and stops the parent Observation.

In a Spring Boot application, ObservationRegistry must have appropriate ObservationHandlers so Observations produce metrics and/or spans. If you create an Observation without handlers exporting the corresponding signals, you may not see expected metrics or traces.

If submission is rejected before the stage is created, catch RejectedExecutionException, mark `parent.error(exception)`, and stop `parent` in that error branch. In production, ensure every path ends the Observation exactly once.

## 10. Context Propagation in Reactor

Reactor does not rely on ThreadLocal as its primary context mechanism. Reactor Context is bound to the Subscriber and follows the subscription, even when the pipeline switches schedulers. Starting with Reactor 3.5, Reactor integrates the Micrometer Context Propagation SPI to bridge between Reactor Context and registered ThreadLocals.

There are two main modes:

| Mode | Behavior |
|---|---|
| Default/limited mode | Restores ThreadLocals inside selected operators such as tap and handle when Context Propagation is present and context has been captured |
| Automatic mode | Restores ThreadLocals across operators and thread boundaries based on Reactor Context |

Automatic mode can be enabled via a hook:

~~~java
import reactor.core.publisher.Hooks;

public class ReactorConfiguration {

    public void initialize() {
        Hooks.enableAutomaticContextPropagation();
    }
}
~~~

The hook should be enabled at application startup because this mode applies only to new subscriptions. Spring Boot provides a corresponding configuration property:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

For Spring Boot applications, prefer configuration aligned with your Boot version rather than calling the hook in multiple places. Do not enable the hook repeatedly on every request.

This property is only available in Spring Boot versions that support Context Propagation for Reactor. If your project uses an older version, check its documentation and consider configuring the Hook directly at startup.

Automatic mode is convenient, yet it incurs capture/restore overhead and requires proper ThreadLocal cleanup. Reactor treats Context as the source of truth; keys missing from Context are used to clear the corresponding registered ThreadLocals, preventing a previous subscriber's data from leaking to the next subscriber. Benchmark under representative load before choosing a mode.

## 11. How do contextCapture and contextWrite differ?

These two operators serve two directions for putting data into Reactor Context:

- contextWrite: explicitly writes values into Reactor Context.
- contextCapture: captures registered ThreadLocals at subscription time and places those values into Reactor Context.

Example using contextWrite when data is already available and you want to pass it explicitly:

~~~java
Mono.deferContextual(context -> {
    String correlationId = context.get("correlationId");
    return process(correlationId);
}).contextWrite(context ->
        context.put("correlationId", "corr-123")
);
~~~

Example using contextCapture when invoking a reactive pipeline from imperative code that currently holds ThreadLocals:

~~~java
Mono<Result> result = Mono.deferContextual(context ->
        processWithContext(context)
).contextCapture();
~~~

contextCapture captures values at subscription time, not when constructing the Mono. If ThreadLocals change between pipeline assembly and subscription, the captured values are those present at subscription time.

In a WebFlux application, the framework often already puts request context into Reactor Context. Do not add contextCapture blindly if the framework already manages context; inspect the specific imperative/reactive boundary.

## 12. Passing Observation into Reactor Context

When an Observation is created outside a reactive chain and needs to serve as parent for Observations inside the pipeline, you can place it directly into Reactor Context using Micrometer Observation's accessor key.

With Micrometer Tracing/Observation, use the built-in Spring Boot and Reactor integration whenever possible. If you must manage it manually, ensure the Observation is stopped on the terminal signal:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import reactor.core.publisher.Mono;

Observation parent = Observation.start("catalog.request", registry);

Mono<Product> pipeline = repository.findById(productId)
        .doFinally(signal -> parent.stop())
        .contextWrite(context ->
                context.put(ObservationThreadLocalAccessor.KEY, parent)
        );
~~~

This snippet illustrates putting an Observation into Reactor Context; accessor APIs and registration depend on the Micrometer version. In real pipelines, ensure an Observation is created once per subscription if the pipeline can be subscribed multiple times. Never share an already-stopped Observation across multiple subscribers.

Putting an Observation into Reactor Context does not guarantee ThreadLocals will be restored inside every callback. In default/limited mode, use operators supporting restoration such as tap or handle; if ThreadLocals are needed throughout the pipeline, consider automatic mode and measure its overhead.

If you create the Observation inside Mono.defer, each subscription can have its own lifecycle:

~~~java
Mono<Product> lookup(String id) {
    return Mono.defer(() -> {
        Observation observation = Observation.start(
                "catalog.lookup", registry
        );

        return repository.findById(id)
                .doFinally(signal -> observation.stop())
                .contextWrite(context ->
                        context.put(
                                ObservationThreadLocalAccessor.KEY,
                                observation
                        )
                );
    });
}
~~~

In Spring Boot applications, inspect registered accessors and active ObservationHandlers. Do not access tracing implementations' ThreadLocals directly when Observation/Context Propagation APIs are available.

## 13. Registering a ThreadLocalAccessor for custom context

Context Propagation only knows about ThreadLocals that have been registered. If the application has a custom context, such as a correlation ID, you can provide a ThreadLocalAccessor.

~~~java
import io.micrometer.context.ThreadLocalAccessor;

public class CorrelationIdAccessor
        implements ThreadLocalAccessor<String> {

    public static final String KEY = "app.correlationId";
    private static final ThreadLocal<String> HOLDER =
            new ThreadLocal<>();

    @Override
    public Object key() {
        return KEY;
    }

    @Override
    public String getValue() {
        return HOLDER.get();
    }

    @Override
    public void setValue(String value) {
        HOLDER.set(value);
    }

    @Override
    public void setValue() {
        HOLDER.remove();
    }
}
~~~

Register the accessor with ContextRegistry:

~~~java
ContextRegistry.getInstance()
        .registerThreadLocalAccessor(new CorrelationIdAccessor());
~~~

When a ContextSnapshot is captured, the accessor allows the library to read the correlation ID. When the snapshot is restored, the value is set on the worker thread; when the scope closes, the previous state is restored or removed.

Register only the contexts that are necessary. Do not capture arbitrary application data indiscriminately, do not put large objects into context, and do not use context propagation to pass business payloads instead of method parameters or messages.

## 14. Thread boundaries vs. network boundaries

Context Propagation handles passing context in-process across threads, executors, and reactive pipelines. When calling another service over HTTP or messaging, context must be injected into the protocol carrier, such as the `traceparent` header per W3C Trace Context.

| Boundary | Mechanism |
|---|---|
| Request thread → worker thread | ContextSnapshot, ContextExecutorService, TaskDecorator |
| Imperative code → Reactor | contextCapture or contextWrite |
| Reactor operator → ThreadLocal | Reactor Context Propagation, tap/handle, or automatic mode |
| Service A → Service B over HTTP | Tracing instrumentation injects/extracts trace headers |
| Producer → consumer over message broker | Tracing instrumentation injects/extracts message headers |

Do not copy trace IDs into metric tags when crossing boundaries. Trace context belongs in the tracing system, exemplars, or span metadata; metric labels must remain low-cardinality.

## 15. Common pitfalls and how to spot them

| Symptom | Possible cause | How to check |
|---|---|---|
| Timer records only a few milliseconds | Timer stops when the method returns or at submission time | Check completion callbacks or whether the aspect supports the return type |
| Worker lacks trace ID | ThreadLocals are not captured/restored | Inspect executor wrapper, TaskDecorator, and accessors |
| Child span becomes a new trace | Parent Observation/trace context is missing on the worker | Check context at submission time and inside the worker |
| Logs carry the previous request's trace ID | ThreadLocal/MDC was not cleaned up properly | Use snapshot scopes or finally blocks to reset |
| Reactor operator sees null ThreadLocal | Running in default mode outside tap/handle or missing contextCapture | Check Reactor Context and propagation mode |
| Pipeline emits duplicate identical Timers | Framework auto-instrumentation and manual instrumentation both run | Check registered handlers, aspects, and operators |
| Queue wait rises while execution stays stable | Executor lacks workers or submission rate increased | Monitor queue depth, active threads, and submit rate |
| Observation stops before task finishes | Stopped immediately after submission | Move stop to completion/error/cancel |

Do not work around this by keeping a global ThreadLocal across the lifetime of a worker. Worker threads are reused; context must be captured per task and restored inside a scope with cleanup.

## 16. Testing context and duration across thread boundaries

A good test verifies both things: the parent context appears in the worker, and the Timer/Observation ends only when the work completes.

### Testing ContextExecutorService

You can create a parent Observation, submit a task through the wrapped executor, and verify the worker sees the exact Observation:

~~~java
Observation parent = Observation.start("parent", registry);

try (Observation.Scope scope = parent.openScope()) {
    Future<Observation> result = contextAwareExecutor.submit(
            registry::getCurrentObservation
    );

    assertThat(result.get()).isSameAs(parent);
}
finally {
    parent.stop();
}
~~~

This test verifies context is captured at submission time and restored in the worker. An Observation accessor must be registered in ContextRegistry; in Spring Boot, check auto-configuration before registering an accessor manually.

### Testing duration until completion

Use an incomplete CompletableFuture to keep the task pending:

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> pending = new CompletableFuture<>();
CompletionStage<String> measured = service.measure(pending);

assertThat(timer.count()).isZero();

pending.complete("done");

assertThat(measured.toCompletableFuture().join()).isEqualTo("done");
assertThat(timer.count()).isEqualTo(1);
~~~

Additional cases to cover:

- Task completes exceptionally and the Observation is marked with the error.
- Task is cancelled and measurement ends per the chosen policy.
- A worker thread running the next task does not see the previous task's context.
- Tasks submitted from two different requests do not mix up trace IDs.
- Queue wait and execution time are measured as two separate intervals.
- A completion callback running on a different thread still stops the Timer exactly once.

### Testing Reactor

Use StepVerifier to verify context across schedulers:

~~~java
StepVerifier.create(
        Mono.deferContextual(context ->
                Mono.just(context.get("correlationId"))
        )
        .publishOn(Schedulers.boundedElastic())
        .contextWrite(context ->
                context.put("correlationId", "corr-123")
        )
)
.expectNext("corr-123")
.verifyComplete();
~~~

If a test needs to verify ThreadLocal restoration, register the corresponding accessor and check inside an operator supporting restoration, or enable automatic mode in the test fixture. After the test, reset hooks and context depending on how the test is configured to avoid affecting other tests.

## 17. Implementation checklist

Before deploying context propagation and async timing to production, verify:

- Decided whether measurement starts at submission, worker start, or when an Observation is created.
- Decided whether measurement ends on completion, error, or cancellation.
- Timer or Observation is stopped exactly once when the task completes.
- ThreadLocals that must propagate have a registered ThreadLocalAccessor.
- Executors are wrapped with ContextExecutorService or an appropriate TaskDecorator.
- Context is captured at the exact submission boundary.
- Snapshot scopes restore and clean up ThreadLocals after each task.
- For auto-configured `@Async`, verified the `propagate-context` setting for your Spring Boot version.
- For manually configured executors, attached `ContextPropagatingTaskDecorator`.
- For Reactor, selected default/limited or automatic mode and evaluated performance.
- Distinguished Reactor Context from ThreadLocal.
- Distinguished in-process context propagation from network trace injection/extraction.
- Tested context isolation between two consecutive tasks running on the same worker.
- Avoided creating duplicate Timers/Observations alongside framework auto-instrumentation.

Duration measurement and context propagation must be designed together while keeping their responsibilities distinct. Timer.Sample or Observation defines the measured interval; Context Propagation carries Observations, traces, and logging context across executors or reactive pipelines. When captured at the right boundary, restored inside a scope with cleanup, and stopped on completion/error/cancel, metrics reflect actual processing times while traces and logs maintain continuity across threads.

## References

- [Micrometer Context Propagation - Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html)
- [Micrometer Context Propagation - Usage examples](https://docs.micrometer.io/context-propagation/reference/usage.html)
- [Micrometer Observation - Instrumentation and thread switching](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
- [Spring Boot - Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Framework - ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html)
- [Project Reactor - Context Propagation Support](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html)
