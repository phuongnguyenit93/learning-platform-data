# Measuring Methods Returning `CompletableFuture` and Verifying Completion Timing

When a method returns a `CompletableFuture`, calling the method and completing the work happen at two different times. The method may return the future almost immediately, while the underlying task continues running on an executor for milliseconds, seconds, or longer.

If the `Timer` stops right when the method returns, the measurement reflects only the time spent creating or obtaining the future, not the time spent completing the asynchronous work. Micrometer handles this in `TimedAspect`: when the method's return type is `CompletionStage` or a subtype such as `CompletableFuture`, the `Timer` is stopped only when the stage completes normally or exceptionally.

To use this measurement approach, you need `@Timed`, a `TimedAspect` registered in the application, and an AOP mechanism that actually intercepts the method call. This lesson focuses on measurement boundaries, future completion paths, and writing tests that prove the `Timer` has not stopped while the future is still pending.

## 1. Why Does Measuring `CompletableFuture` Differ from Synchronous Methods?

With synchronous methods, when the call returns, the work is finished:

~~~java
@Timed("report.generate")
public Report generate() {
    return reportGenerator.generate();
}
~~~

The `Timer` can stop when the method returns or throws an exception. Duration reflects the execution time of the method.

With asynchronous methods:

~~~java
@Timed("report.generate")
public CompletableFuture<Report> generateAsync() {
    return CompletableFuture.supplyAsync(reportGenerator::generate, executor);
}
~~~

The method often just creates and returns a `CompletableFuture`. The `reportGenerator.generate()` task may not have started yet or may still be running after the call returns.

These are two distinct intervals:

| Measurement Interval | Start Point | End Point | Meaning |
|---|---|---|---|
| Method invocation time | When AOP intercepts the call | When method returns the future | Cost of creating or obtaining the future |
| Async completion time | When AOP intercepts the call | When the future completes | Time from calling the method until the async result finishes |

With `TimedAspect`, the `CompletionStage` return case uses the second interval. This is essential when the goal is measuring how long asynchronous work takes to complete.

## 2. `CompletableFuture` Is a `CompletionStage`

`CompletableFuture<T>` implements the `CompletionStage<T>` interface. Micrometer uses the `CompletionStage` abstraction to detect asynchronous results, so support is not limited solely to `CompletableFuture`.

Recognized return types include:

- `CompletableFuture<T>`.
- `CompletionStage<T>`.
- Other classes implementing or extending `CompletionStage<T>`.

A plain `Future<T>` does not implement `CompletionStage`. If a method declares its return type as only `Future<T>`, `TimedAspect` cannot attach a `whenComplete` callback through this mechanism.

Key point: `TimedAspect` determines asynchronous capability from the **declared return type of the method**, not merely the runtime object type. For example, a method declared to return `Object` that returns a `CompletableFuture` at runtime will not be recognized as a `CompletionStage` method.

~~~java
// Recognized as an asynchronous return type
public CompletableFuture<String> loadAsync() {
    return CompletableFuture.supplyAsync(this::load);
}

// Also recognized
public CompletionStage<String> loadStage() {
    return CompletableFuture.supplyAsync(this::load);
}

// Not recognized by the CompletionStage return type check
public Object loadAsObject() {
    return CompletableFuture.supplyAsync(this::load);
}
~~~

Declare specific return types that accurately match the asynchronous contract of the API.

## 3. Configuring `TimedAspect`

`@Timed` lives in `micrometer-core`, but the annotation does not create an AOP interceptor on its own. You must register `TimedAspect`:

~~~java
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsAopConfiguration {
    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
~~~

With Spring Boot, add the AOP starter to activate proxying:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
~~~

The application also needs the corresponding Micrometer registry, usually already configured via Spring Boot Actuator and an exporter. Do not create a separate `SimpleMeterRegistry` inside `TimedAspect` if your goal is exporting data into the registry used by the application.

For Spring Framework without Spring Boot, configure Spring AOP—such as `@EnableAspectJAutoProxy`—and the corresponding AOP dependencies. If using AspectJ weaving instead of Spring proxies, configure weaving for your environment.

Spring Boot does not automatically apply `@Timed` to arbitrary service methods just because Actuator is present. For regular service methods, register `TimedAspect` or use another configured instrumentation mechanism.

## 4. Annotating a `CompletableFuture`-Returning Method with `@Timed`

Example of an asynchronous report generation service:

~~~java
import io.micrometer.core.annotation.Timed;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

@Service
class ReportService {
    private final ReportGenerator generator;
    private final Executor reportExecutor;

    ReportService(ReportGenerator generator, Executor reportExecutor) {
        this.generator = generator;
        this.reportExecutor = reportExecutor;
    }

    @Timed(
            value = "report.generate",
            description = "Time until an asynchronous report generation completes",
            extraTags = {"component", "reporting"}
    )
    public CompletableFuture<Report> generateAsync(ReportRequest request) {
        return CompletableFuture.supplyAsync(
                () -> generator.generate(request),
                reportExecutor
        );
    }
}
~~~

When the call passes through the Spring proxy:

1. `TimedAspect` starts a `Timer.Sample`.
2. The aspect invokes the underlying method.
3. The method returns a `CompletableFuture`.
4. The aspect attaches a completion callback to the `CompletionStage`.
5. The `Timer` is recorded when the stage completes normally or exceptionally.

Fixed tags in `extraTags` are attached to the `Timer`. `TimedAspect` also records an `exception` tag to distinguish normal from exceptional completion. The default value for no exception is `none`; when an error occurs, the aspect uses the exception class name according to the Micrometer version's implementation.

Do not put request IDs, report IDs, user IDs, or exception messages into tags. Those values have high cardinality; use logs or traces to correlate a specific execution.

## 5. When the `Timer` Starts and Ends

Suppose the method returns the future in 2 ms, while the future completes after 800 ms:

~~~text
T0        AOP starts and Timer.Sample is created
T0 + 2ms  Method returns pending CompletableFuture
T0 + 2ms  TimedAspect attaches completion callback
T0 + 800ms CompletableFuture completes
T0 + 800ms Timer.Sample is stopped and recorded into Timer
~~~

The recorded duration is approximately 800 ms, not 2 ms. The elapsed time from method entry until future completion is captured in one measurement.

This is meaningful for tasks such as:

- Asynchronous external service calls.
- Report generation on an executor.
- Reading from multiple sources and combining via `CompletableFuture`.
- Multi-stage processing pipelines.
- Sending messages and awaiting asynchronous processing results.

If you need to measure future creation time and background execution time separately, create two measurements with distinct names and boundaries. Do not interpret a single `Timer` as measuring only worker CPU time.

## 6. Normal Completion

When the future completes with a result, the aspect's callback stops the sample:

~~~java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> "done", executor);
~~~

After the stage completes:

- `Timer` count increases by one.
- Total time increases by the elapsed time from when the aspect started until stage completion.
- The `exception` tag holds the value indicating no exception.

The result value does not need to be any particular type. The aspect only cares that the `CompletionStage` finished; it does not measure result object size or content unless the application adds extra instrumentation.

## 7. Exceptional Completion

A `CompletableFuture` can complete with an error:

~~~java
CompletableFuture<Report> future =
        CompletableFuture.supplyAsync(() -> {
            throw new ReportGenerationException("source unavailable");
        }, executor);
~~~

When the future completes exceptionally, the callback still runs and the `Timer` is stopped. Thus, errors do not lose the execution's duration.

Micrometer records the exception using a dedicated tag. In this example, the tag may reflect `ReportGenerationException` or the cause class depending on the Micrometer version's implementation. Do not build tags from error messages, as messages can contain constantly changing data.

Exceptional future completion differs from a method throwing synchronously:

- **Exceptional completion:** the method returns the future first, and later the future completes with an error. The aspect stops the `Timer` inside the callback.
- **Synchronous throw:** the method throws an exception before returning a future. The aspect catches the error around `proceed()`, stops the `Timer` immediately, and rethrows the exception.

Both paths need to be tested.

## 8. Future Cancellation and Timeouts

Cancelling a `CompletableFuture` completes the stage in a cancelled state, typically represented by `CancellationException`. Because this is a form of exceptional completion, `TimedAspect`'s callback is still invoked and the `Timer` is recorded.

~~~java
CompletableFuture<Report> future = reportService.generateAsync(request);
future.cancel(true);
~~~

Note that `cancel(true)` does not guarantee the underlying background work actually stops. With `CompletableFuture`, cancellation primarily transitions the future's state; a running task may continue if the executor or task does not support interruption/cancellation accordingly. The `Timer` measures until the future enters a completed state, not proving background resources were released.

Timeouts can be created via:

~~~java
CompletableFuture<Report> timed =
        reportService.generateAsync(request)
                .orTimeout(2, TimeUnit.SECONDS);
~~~

When a timeout completes the future exceptionally, the `Timer` stops at that point. If background work keeps running past the timeout, actual worker runtime can exceed the duration recorded on the timed-out future. If you need visibility into the worker lifecycle as well, instrument the worker separately or use a `LongTaskTimer`.

## 9. Futures That Never Complete

If a `CompletableFuture` stays pending, the callback is not invoked and the `Timer` is not recorded. This matches measurement semantics: the operation has not finished, so there is no completed duration yet.

Operational consequences:

- `Timer` count does not increment for pending futures.
- There is no completed duration sample for hung operations.
- A `Timer` dashboard may look normal even while futures remain stuck for a long time.

To observe in-flight work, combine a `LongTaskTimer` or a `Gauge` counting pending futures. For example, a `LongTaskTimer` can start at submission and stop when the stage completes. Then:

- `LongTaskTimer` shows which tasks are active and how long they have been running.
- `Timer` shows the durations of completed runs.

You can instruct `TimedAspect` to use a `LongTaskTimer` via the `longTask` attribute:

~~~java
@Timed(value = "report.generate.active", longTask = true)
public CompletableFuture<Report> generateAsync(ReportRequest request) {
    return generator.generateAsync(request);
}
~~~

With `CompletionStage`, the `LongTaskTimer` also stops when the stage completes. This meter is useful for tracking active task counts and running durations; once the sample stops, it does not retain the duration distribution of completed runs like a regular `Timer`.

Do not rely on a completion `Timer` as the sole signal for detecting stuck futures.

## 10. Methods Returning `null`

If a method declared to return `CompletionStage` actually returns `null`, the aspect cannot wait on a nonexistent stage. `TimedAspect` records the `Timer` immediately after the method returns `null`.

This usually indicates an inconsistent API contract. Asynchronous methods should always return a valid `CompletionStage`, even when there is no result:

~~~java
return CompletableFuture.completedFuture(null);
~~~

or return a stage completed with an appropriate business state. Do not use `null` to represent an unready future.

## 11. Declared Return Type Determines Behavior

The aspect inspects the method's declared return type:

~~~java
private static boolean stopWhenCompleted(Method method) {
    return CompletionStage.class.isAssignableFrom(method.getReturnType());
}
~~~

Consequently:

| Method Declaration | Runtime Value | `Timer` Stops |
|---|---|---|
| `CompletableFuture<T>` | `CompletableFuture` | When the future completes |
| `CompletionStage<T>` | `CompletableFuture` | When the stage completes |
| A `CompletionStage` subclass | That subclass | When the stage completes |
| `Future<T>` | `FutureTask` | When the method returns |
| `Object` | `CompletableFuture` | When the method returns |

If you need to measure until completion, declare the return type as `CompletionStage` or a subtype. For APIs returning only `Future`, convert to `CompletableFuture`/`CompletionStage` or manage `Timer.Sample` manually.

## 12. Combining `@Async` with `@Timed`

Micrometer demonstrates combining `@Async` with `@Timed`:

~~~java
@Async("reportExecutor")
@Timed("report.generate")
public CompletableFuture<Report> generateAsync(ReportRequest request) {
    Report report = generator.generate(request);
    return CompletableFuture.completedFuture(report);
}
~~~

In this example, Spring `@Async` dispatches the method body onto `reportExecutor`; the method returns an already-completed future holding the computed result. If you replace the body with another `supplyAsync`, avoid accidentally submitting work twice onto two different executors.

Interceptor/proxy ordering affects where the `Timer` starts when multiple advices like `@Async` and `@Timed` are present. Depending on proxy ordering, executor queue wait time may sit inside or outside the measured interval. If your SLA requires including queue wait, verify the actual configuration with a test; if you want to separate queue wait from execution time, instrument the two phases separately.

Do not assume from reading annotations alone whether a `Timer` includes executor queue wait time. Verify with a controllable executor and an intentionally completed future.

## 13. Spring AOP Proxy Boundaries

Annotations only take effect when calls pass through a proxy or are woven by AspectJ. With Spring AOP proxies:

- Methods must be called from another bean through the proxy.
- Self-invocation via `this.method()` bypasses the proxy, so the aspect typically does not run.
- `private` methods are not suitable join points for proxy-based Spring AOP.
- `final` methods cannot be overridden by class-based proxies.
- With JDK dynamic proxies, callers must invoke through an interface exposed by the proxy.

Self-invocation example:

~~~java
@Service
class ReportService {
    public CompletableFuture<Report> start() {
        return generateAsync(); // internal call, bypasses generateAsync's proxy
    }

    @Timed("report.generate")
    public CompletableFuture<Report> generateAsync() {
        return CompletableFuture.supplyAsync(generator::generate);
    }
}
~~~

In the example, `generateAsync()` is called directly on `this`, not through a proxy. Move the measured method into a separate bean or call through an injected collaborator.

~~~java
@Service
class ReportFacade {
    private final TimedReportWorker worker;

    ReportFacade(TimedReportWorker worker) {
        this.worker = worker;
    }

    CompletableFuture<Report> start() {
        return worker.generateAsync();
    }
}

@Service
class TimedReportWorker {
    @Timed("report.generate")
    public CompletableFuture<Report> generateAsync() {
        return CompletableFuture.supplyAsync(generator::generate);
    }
}
~~~

## 14. Avoiding Duplicate Measurements with Framework Instrumentation

Spring Boot and integrations may already instrument points such as HTTP server requests. Adding `@Timed` onto a controller or method already measured by the framework can produce two meters describing overlapping or identical intervals.

Before adding annotations:

1. Check which meters the framework already creates.
2. Identify the boundaries of existing meters.
3. Add `@Timed` only if you need to measure a distinct business operation.
4. Use a different metric name if the meaning or measurement scope differs.

For example, `http.server.requests` measures the server request lifecycle. `report.generate` measures asynchronous report generation inside the request. The two meters complement each other when named and documented clearly.

## 15. Managing `Timer.Sample` Manually Without AOP

If a method does not pass through a proxy, or you need exact control over callbacks and outcome tags, use `Timer.Sample`:

~~~java
public CompletableFuture<Report> generateAsync(ReportRequest request) {
    Timer.Sample sample = Timer.start(registry);
    CompletableFuture<Report> future;

    try {
        future = generator.generateAsync(request);
    } catch (RuntimeException | Error error) {
        sample.stop(registry.timer(
                "report.generate",
                "outcome", "synchronous-error"
        ));
        throw error;
    }

    if (future == null) {
        sample.stop(registry.timer(
                "report.generate",
                "outcome", "no-stage"
        ));
        return null;
    }

    return future.whenComplete((result, error) -> {
        String outcome = error == null ? "success" : "failure";
        sample.stop(registry.timer(
                "report.generate",
                "outcome", outcome
        ));
    });
}
~~~

This example illustrates selecting a tag at completion time. In real applications, normalize `outcome` to a bounded set and decide the `null`-handling contract. If the future can be cancelled, the `whenComplete` callback still receives exceptional completion and stops the sample.

Do not use both `@Timed` and manual `Timer.Sample` for the same measurement boundary, or durations may be recorded twice.

## 16. Testing Completion Timing with a Controllable `CompletableFuture`

A good test should not use `Thread.sleep()` to guess when a future completes. Keep an incomplete `CompletableFuture`, invoke the method through the Spring proxy, verify the `Timer` count has not incremented yet, and then explicitly complete the future.

Service under test:

~~~java
@Service
public class AsyncReportService {
    private final CompletableFuture<String> pending = new CompletableFuture<>();

    @Timed("report.async")
    public CompletableFuture<String> load() {
        return pending;
    }

    void complete(String value) {
        pending.complete(value);
    }
}
~~~

Test configuration must enable AOP and register `TimedAspect`:

~~~java
@Configuration
@EnableAspectJAutoProxy(proxyTargetClass = true)
class TimedTestConfiguration {
    @Bean
    MockClock mockClock() {
        return new MockClock();
    }

    @Bean
    SimpleMeterRegistry meterRegistry(MockClock clock) {
        return new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
    }

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }

    @Bean
    AsyncReportService asyncReportService() {
        return new AsyncReportService();
    }
}
~~~

Test:

~~~java
@SpringJUnitConfig(TimedTestConfiguration.class)
class AsyncReportServiceTest {
    @Autowired
    AsyncReportService service;

    @Autowired
    MeterRegistry registry;

    @Autowired
    MockClock clock;

    @Test
    void recordsTimerOnlyAfterFutureCompletes() {
        CompletableFuture<String> returned = service.load();
        Timer timer = registry.get("report.async").timer();

        assertThat(returned).isNotNull();
        assertThat(returned.isDone()).isFalse();
        assertThat(timer.count()).isZero();

        clock.add(250, TimeUnit.MILLISECONDS);
        service.complete("ready");
        assertThat(returned.join()).isEqualTo("ready");

        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(250.0);
    }
}
~~~

What matters is not the exact duration to the nanosecond. The test must prove that count remains 0 while the future is pending and increases only after the future completes.

Note: the aspect attaches a `whenComplete` callback, so the stage returned through the proxy may be a dependent `CompletionStage` created by `whenComplete`, not necessarily the exact same object identity as the original future. Assert results and completion semantics rather than using `assertSame` to demand the proxy return the exact same reference.

## 17. Testing Exceptional Completion

Use `completeExceptionally` to verify the `Timer` is still recorded:

~~~java
CompletableFuture<String> returned = service.load();
Timer timer = registry.get("report.async").timer();

assertThat(timer.count()).isZero();

service.fail(new IllegalStateException("source unavailable"));

assertThatThrownBy(returned::join)
        .isInstanceOf(CompletionException.class);

assertThat(timer.count()).isEqualTo(1);
~~~

In the example, the service needs a test method or collaborator to complete the future exceptionally:

~~~java
void fail(Throwable error) {
    pending.completeExceptionally(error);
}
~~~

This test confirms that exceptional completion still stops the `Timer`. Do not assert exception tags by error message; assert by exception class if needed and keep the tag vocabulary bounded.

## 18. Testing Synchronous Throws and Cancellation

Two other termination paths need separate testing:

| Case | Expected Behavior |
|---|---|
| Method throws exception before returning stage | Aspect records `Timer` immediately and rethrows the error |
| Future is cancelled | Stage completes exceptionally; callback records `Timer` |
| Future times out | Stage completes exceptionally; callback records `Timer` |
| Future stays pending indefinitely | `Timer` is not recorded yet because there is no completion |
| Method returns `null` | Aspect records `Timer` when method returns `null` |

For cancellation, verify that count increments after the stage transitions to cancelled. Do not assume background work actually stopped; test the cancellation mechanics of your executor or task library separately.

## 19. Observing the `Timer` on the Backend

With a Prometheus registry, a `Timer` typically exports count and sum time series; exact final names depend on naming conventions:

~~~text
report_async_seconds_count
report_async_seconds_sum
~~~

Completion rate:

~~~promql
rate(report_async_seconds_count[5m])
~~~

Average duration of completed futures within the window:

~~~promql
rate(report_async_seconds_sum[5m])
/
rate(report_async_seconds_count[5m])
~~~

If the aspect records an `exception` tag, you can break down completions by outcome type:

~~~promql
sum by (exception) (
  rate(report_async_seconds_count[5m])
)
~~~

Inspect scrape output to confirm actual names and labels. Do not assume metric names always match examples verbatim, as registries may normalize names, append unit suffixes, or change conventions.

A `Timer` only contains data for completed runs. If you need the current number of pending futures, add a `Gauge` or `LongTaskTimer`; do not infer active future counts from `Timer` count.

## 20. Cardinality of Exceptions and Tags

`TimedAspect` adds an `exception` tag to distinguish normal from exceptional completion. Exception info is typically the class name, not the message. Even so, applications might generate many dynamic exception classes or auto-generated proxy classes; monitor actual tag values.

Safer tags:

- `outcome=success|failure|cancelled`.
- `operation=generate|refresh|export`.
- `dependency=inventory|pricing|catalog`.

Avoid:

- Exception messages.
- Stack traces.
- Request IDs or trace IDs.
- User IDs, tenant IDs, or report IDs.
- URLs with dynamic path segments.

Metrics need to group events for aggregation. Logs and traces are the right place to look up an individual execution.

## 21. Common Mistakes

**Stopping the `Timer` when the method returns the future.** Duration only measures future creation time. Let the aspect recognize `CompletionStage` and stop on completion.

**Declaring return type as `Object` or `Future`.** The aspect does not recognize `CompletionStage` from the declared type. Use `CompletableFuture` or `CompletionStage` when the API contract is asynchronous.

**Assuming `@Timed` works by itself.** You need `TimedAspect` and AOP proxying or AspectJ weaving. Spring Boot Actuator does not automatically apply the annotation to every service method.

**Calling methods internally via `this`.** Self-invocation bypasses Spring proxies. Move the method to another bean or invoke through a proxy.

**Handling only the success path.** Exceptional or cancelled futures are still completions. `TimedAspect` records the `Timer` on these paths; with manual instrumentation, attach `whenComplete` or handle every exit path.

**Using sleep in tests.** Wall-clock sleeps make tests slow and flaky. Use controllable futures to assert counts before and after completion.

**Assuming `cancel` always stops background work.** Future cancellation does not guarantee the executor or library aborts the task. Track worker lifecycles separately.

**Not observing pending futures.** `Timer` has no data while a stage is still pending. Use `LongTaskTimer` or `Gauge` to monitor in-flight work.

**Double-measuring the same operation.** Check whether the framework already creates HTTP/server timers and avoid combining `@Timed` with `Timer.Sample` on the same boundary.

## 22. Implementation Checklist

Before introducing annotations into asynchronous services, verify:

- [ ] The method declares a return type of `CompletableFuture` or `CompletionStage`.
- [ ] `TimedAspect` is registered with the `MeterRegistry` exporting metrics.
- [ ] Spring AOP proxies or AspectJ weaving are actually active.
- [ ] Calls pass through the proxy, not self-invocation.
- [ ] `Timer` count stays unchanged while the future is pending.
- [ ] `Timer` count increments when the future completes normally.
- [ ] `Timer` count increments when the future completes exceptionally.
- [ ] Synchronous throws are recorded and the exception is still rethrown.
- [ ] Cancellation and timeout behavior are tested.
- [ ] Uncompleted futures are tracked with `LongTaskTimer` or `Gauge` if needed.
- [ ] `exception` tags and `extraTags` have controlled cardinality.
- [ ] No duplicate recording with framework instrumentation.
- [ ] Dashboards distinguish completed durations from active task counts.

## 23. Conclusion

For methods returning `CompletableFuture`, method return time is not work completion time. `TimedAspect` recognizes methods returning `CompletionStage` or subtypes, attaches a completion callback, and stops the `Timer` only when the stage completes normally or exceptionally. Synchronous throws are also recorded; cancelled or timed-out stages count as exceptional completions.

For measurements to work, register `TimedAspect`, enable AOP proxying, and ensure calls pass through the proxy. Test with a controllable `CompletableFuture`: `Timer` count must be 0 while pending and increment after completion. If you need visibility into incomplete or stuck futures, add a `LongTaskTimer` or `Gauge`, since `Timer` only records finished executions.

## References

- [Micrometer – Timers and @Timed](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – Timed annotation API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/annotation/Timed.html)
- [Micrometer – TimedAspect API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/aop/TimedAspect.html)
- [Spring Framework – Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html)
- [Java – CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
