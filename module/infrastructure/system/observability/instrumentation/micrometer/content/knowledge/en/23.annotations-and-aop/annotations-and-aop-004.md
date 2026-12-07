# `@Timed` with `longTask` and Reading Active Task Data

Micrometer provides the **@Timed** annotation to attach timing measurements to a method or type. When setting the attribute **longTask = true**, the method is measured with a **LongTaskTimer** instead of a regular `Timer`. A `LongTaskTimer` starts when the method is called and continues publishing state throughout the entire time the work is still running. As a result, the monitoring system can detect an unusually long-running task without waiting for it to finish.

To read the data accurately, you must distinguish the three measurements of a `LongTaskTimer`: the number of currently active tasks, the total elapsed duration of all active tasks, and the duration of the longest-running active task. Once a task stops, it disappears from the active set; `LongTaskTimer` does not retain history of completed durations. If you need both active status and completed duration, record an additional regular `Timer`.

## 1. When Do You Need `@Timed` `longTask`?

A regular `Timer` is suited for short operations or requests with clear start and end points. It records count and total time after an execution completes. If a task runs for tens of minutes, a dashboard based on a regular `Timer` cannot tell whether the run is at minute ten or minute twenty; data only appears after the method returns.

`LongTaskTimer` solves this by publishing state while the task is still in progress. Suitable scenarios include:

- Data synchronization jobs from external systems.
- Large report generation or data export tasks.
- Batches processing many records.
- Scheduled maintenance, verification, or cache refresh tasks.
- Long-running migration or reconciliation workflows.
- Background work whose completion time is unknown in advance.

For example, a metadata refresh job usually completes in a few minutes. If an external service slows down and the job drags on for an hour, `LongTaskTimer` enables alerting while the job is still running. With a regular `Timer`, an alert on that run's duration could only be evaluated after the job finishes.

## 2. Distinguishing `Timer` and `LongTaskTimer`

Both meters measure time, but they publish data for different purposes:

| Characteristic | Timer | LongTaskTimer |
|---|---|---|
| When recording starts | When the method starts or `record` is called | When the sample is started |
| When duration is published | After the operation completes | While the operation is still running |
| Execution count | Count of completed executions | `activeTasks` of currently running executions |
| Total duration | Total duration of recorded executions | Total elapsed duration of currently active executions |
| Max | Max value per configuration and statistical window | Duration of the longest-running active task |
| History after completion | Keeps count and total time | Does not retain metrics of completed tasks |
| Primary question | How long did completed executions take? | How many tasks are running right now and how long have they been running? |

Suppose there are two concurrent runs, one running for 30 seconds and the other for 10 seconds:

- `activeTasks` equals 2.
- `duration(TimeUnit.SECONDS)` is approximately 40 seconds.
- `max(TimeUnit.SECONDS)` is approximately 30 seconds.

When the 30-second task finishes, `activeTasks` drops to 1, `duration` drops to approximately 10 seconds, and `max` also becomes approximately 10 seconds. These values describe the set of currently running tasks at read time, not historical totals.

## 3. `@Timed` with the `longTask` Attribute

The annotation resides in the **io.micrometer.core.annotation** package. The **longTask** attribute selects the meter type:

~~~java
@Timed(
    value = "metadata.refresh.active",
    longTask = true,
    description = "Duration of currently running metadata refreshes",
    extraTags = {"job", "metadata-refresh"}
)
public void refreshMetadata() {
    metadataClient.refresh();
}
~~~

Important attributes:

| Attribute | Meaning |
|---|---|
| `value` | Registered metric name |
| `longTask` | `true` to use `LongTaskTimer` |
| `description` | Meter description |
| `extraTags` | Fixed key-value tag pairs |
| `histogram` | Enables percentile histograms for a regular `Timer` |
| `percentiles` | Selects client-side percentiles for a regular `Timer` |
| `serviceLevelObjectives` | SLO thresholds for a regular `Timer` |

With `longTask`, focus on the meter name, description, and tags known as soon as the task starts. Distribution statistics intended for a regular `Timer` should not be treated as a way to configure completion history for `LongTaskTimer`. `LongTaskTimer` has its own set of active measurements.

Tags must have low cardinality. For example, a `job` tag could be `metadata-refresh` or `invoice-export`. Do not use job ID, request ID, arbitrary file name, or user ID as tags; each new value can create a new meter ID.

## 4. `@Timed` Only Takes Effect When an Annotation Processor Is Present

`@Timed` itself is merely metadata attached to a method or type. A framework or aspect must read the annotation and perform the recording. Spring Boot does not automatically apply `@Timed` to every method in every bean.

Two cases must be distinguished:

- **Spring Data Repository**: Spring Boot supports `@Timed` on Repository interfaces and methods. You can use `longTask = true` to create a `LongTaskTimer` for repository invocations.
- **Regular service or bean**: requires configuring Micrometer `TimedAspect` or an equivalent AspectJ mechanism so proxied methods can be intercepted.

Micrometer provides `TimedAspect` in the `micrometer-core` module. With Spring Boot, you can register the aspect as a bean:

~~~java
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsAopConfiguration {

    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
~~~

`TimedAspect` is an incubating aspect in Micrometer. Verify the API and behavior of the Micrometer version your application locks when upgrading.

The application needs Spring AOP proxy infrastructure. With Spring Boot, the `spring-boot-starter-aop` dependency is commonly used to supply the AOP configuration and required libraries:

~~~gradle
implementation("org.springframework.boot:spring-boot-starter-aop")
~~~

Once configured, a Spring bean can use `@Timed`:

~~~java
import io.micrometer.core.annotation.Timed;
import org.springframework.stereotype.Service;

@Service
public class MetadataRefreshService {

    @Timed(
        value = "metadata.refresh.active",
        longTask = true,
        extraTags = {"job", "metadata-refresh"}
    )
    public void refresh() {
        metadataClient.refreshAll();
    }
}
~~~

The method must be invoked through a Spring proxy for the aspect to intercept it. Calling `this.refresh()` internally within the same object bypasses the proxy and the measurement may not be triggered. The method must also be compatible with the proxy strategy in use; avoid placing instrumentation on `private` or `final` methods when the proxy cannot intercept them.

Do not create `TimedAspect` multiple times for the same registry unintentionally. One shared aspect bean is usually sufficient for proxied beans in the `ApplicationContext`.

## 5. Example with Scheduled Tasks

A data refresh job is a classic example for `LongTaskTimer`:

~~~java
import io.micrometer.core.annotation.Timed;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class MetadataRefreshJob {

    private final MetadataRefreshService service;

    public MetadataRefreshJob(MetadataRefreshService service) {
        this.service = service;
    }

    @Scheduled(fixedDelayString = "PT10M")
    public void refresh() {
        service.refresh();
    }
}
~~~

The application also needs scheduling enabled via `@EnableScheduling` or equivalent configuration so Spring registers `@Scheduled` methods.

~~~java
@Service
public class MetadataRefreshService {

    @Timed(
        value = "metadata.refresh.active",
        longTask = true,
        extraTags = {"job", "metadata-refresh"}
    )
    public void refresh() {
        // Call data source, synchronize, and update state.
        metadataClient.refreshAll();
    }
}
~~~

In this example, the scheduler calls a separate service bean. The service call passes through the Spring proxy so `TimedAspect` can start and stop the `LongTaskTimer`. If you place `@Timed` directly on the `@Scheduled` method, confirm that the bean is still proxied and that the scheduler invokes the method through that proxy.

Do not confuse `@Timed` with `@Scheduled`. `@Scheduled` decides when the method is called; `@Timed` measures the method's execution duration. Neither annotation replaces the functionality of the other.

## 6. When Does `LongTaskTimer` Start and Stop?

For synchronous methods, `TimedAspect` starts the `LongTaskTimer` before invoking the method and stops the sample when the method returns or throws an exception. Consequently, error paths still go through cleanup and do not leave the sample active after the method exits.

~~~java
@Timed(value = "reports.export.active", longTask = true)
public void exportReport() {
    reportExporter.export();
}
~~~

The lifecycle can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant Caller
    participant Proxy as TimedAspect
    participant Service
    participant Registry as LongTaskTimer

    Caller->>Proxy: Call exportReport()
    Proxy->>Registry: start sample
    Proxy->>Service: proceed()
    Service-->>Service: Exporting data
    Note over Registry: activeTasks increases and duration keeps rising
    Service-->>Proxy: return or throw
    Proxy->>Registry: stop sample
    Note over Registry: activeTasks decreases
    Proxy-->>Caller: Return result or rethrow exception
~~~

If the method returns a **CompletionStage** or a subtype such as `CompletableFuture`, `TimedAspect` keeps the sample active until the stage completes normally or exceptionally. Thus, `LongTaskTimer` measures the asynchronous work until the final result is complete, rather than only measuring future creation time.

~~~java
@Timed(value = "reports.export.active", longTask = true)
public CompletableFuture<ExportResult> exportAsync() {
    return CompletableFuture.supplyAsync(reportExporter::export);
}
~~~

Note that `TimedAspect` recognizes `CompletionStage`. Do not assume all asynchronous types are tracked until completion. With a `Future` that does not implement `CompletionStage` or reactive types like `Mono`/`Flux`, the method may return before the actual work ends; the aspect does not automatically wait for completion signals of those types. For reactive pipelines, use Reactor/Observation-compatible instrumentation or manually place measurement boundaries on subscribe and terminal signals.

## 7. Reading Active Task Data via `LongTaskTimer`

Once the method is intercepted and the sample starts, the registry holds the `LongTaskTimer` meter under the declared name and tags. You can query it directly:

~~~java
LongTaskTimer timer = registry.get("metadata.refresh.active")
    .tag("job", "metadata-refresh")
    .longTaskTimer();

int activeTasks = timer.activeTasks();

double totalActiveSeconds =
    timer.duration(TimeUnit.SECONDS);

double longestActiveSeconds =
    timer.max(TimeUnit.SECONDS);
~~~

Meaning of the three measurements:

- **activeTasks()**: number of executions that have not yet finished.
- **duration(TimeUnit)**: total elapsed time of all currently active executions.
- **max(TimeUnit)**: duration of the longest-running active execution.

If three jobs have been running for 5, 8, and 12 seconds, `activeTasks` is 3, `duration` is approximately 25 seconds, and `max` is approximately 12 seconds. When the 12-second job finishes, the metrics are recalculated over the remaining two jobs.

When no tasks are running, `activeTasks`, `duration`, and `max` of the active set return to 0. Do not interpret `duration` as total processing time for the day or total time of all completed jobs.

## 8. Reading Data via Spring Boot Actuator

If Actuator is configured and the metrics endpoint is exposed, you can inspect the meter over HTTP:

~~~text
GET /actuator/metrics/metadata.refresh.active
~~~

The endpoint returns the meter name, measurements, and available tags. For `LongTaskTimer`, corresponding measurements typically include active task count, duration, and max. Exact statistic names and response formatting depend on the Spring Boot version and registry.

You can filter by tag:

~~~text
GET /actuator/metrics/metadata.refresh.active?tag=job:metadata-refresh
~~~

The Actuator metrics endpoint is useful for verifying that a meter is registered and checking current values. It does not necessarily display the same series names as an exporter. For example, Prometheus may normalize metric names and units; exact series structure depends on `PrometheusMeterRegistry`.

When checking dashboards, identify which series represent active task count, total active duration, and max active duration. Do not assume every registry uses identical suffixes or series names.

## 9. How to Interpret the Metrics on a Dashboard

`LongTaskTimer` measurements answer several operational questions:

| Signal | Interpretation | Question to Investigate |
|---|---|---|
| `activeTasks` climbs continuously | Multiple runs are overlapping or not finishing | Is the scheduler launching new jobs before previous ones finish? |
| `duration` rises rapidly | Total elapsed time of active tasks is growing | Are there too many concurrent tasks or is each task running slowly? |
| `max` exceeds threshold | At least one task has been running too long | Is an external dependency, lock, or batch stuck? |
| `activeTasks` does not drop | Sample never stopped or work is truly hung | Is there an exit path bypassing cleanup? |
| `activeTasks` equals 0 | No active tasks at scrape time | Did the job finish, not run yet, or skip its schedule? |

An alert can be triggered when `max` active duration exceeds the allowed operational window. With a push registry, the alert surfaces on the next publish; with a pull registry, it surfaces on the next scrape. Therefore, detection latency also depends on the export or scrape interval.

Do not alert solely on total `duration` if the system allows multiple concurrent jobs. Total `duration` increases as task count increases, even when every individual task is running normally. To detect a stalled job, `max` is usually the better signal; combine it with `activeTasks` to understand the degree of overlapping work.

## 10. Combining `LongTaskTimer` with a Regular `Timer`

`LongTaskTimer` only publishes currently running tasks. Once a sample stops, it does not retain the count and total time of completed executions. If you need both perspectives, use separate metric names for the `Timer` and the `LongTaskTimer`.

Spring Boot supports `@Timed` on Spring Data Repositories. For repository invocations, an `@Timed` with `longTask = true` requires a separate metric name and can be combined with a short-task timer. For regular service methods, you can use `@Timed` `longTask` for active state and record a separate `Timer` in the coordinating layer:

~~~java
@Component
public class ReportRefreshCoordinator {

    private final MetadataRefreshService service;
    private final MeterRegistry registry;

    public ReportRefreshCoordinator(
            MetadataRefreshService service,
            MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
    }

    public void runRefresh() {
        Timer.Sample sample = Timer.start(registry);

        try {
            service.refresh();
        } finally {
            sample.stop(registry.timer("metadata.refresh.duration"));
        }
    }
}
~~~

In this example:

- `metadata.refresh.active` is the `LongTaskTimer` created by `@Timed` `longTask`.
- `metadata.refresh.duration` is the `Timer` recording duration after the call completes.
- `Timer.Sample` stops in `finally` so exception cases still record a completed duration.

Do not use the same metric name for `LongTaskTimer` and `Timer`. The two meters have different types and statistical semantics; use distinct names so the backend does not mix them up.

## 11. Tags and Cardinality for `@Timed` `longTask`

`LongTaskTimer` creates a meter per name and tag combination. If each run introduces a new tag value, the registry can create an additional meter ID. Therefore, tags must reflect task groups with a bounded set of values.

Appropriate example:

~~~java
@Timed(
    value = "batch.processing.active",
    longTask = true,
    extraTags = {"batch.type", "invoice"}
)
public void processInvoices() {
    // ...
}
~~~

An inappropriate example is attaching a job ID or file ID to `extraTags`. Those unique identifiers create high cardinality and increase memory usage and backend time-series counts.

A single `LongTaskTimer` can represent multiple concurrent runs sharing the same tags. Active measurements are aggregated onto that meter. If you need to identify exactly which specific job is hung, use logs or traces with unique identifiers; do not put those identifiers into metric tags.

For `LongTaskTimer`, tags must be available when the sample starts. You cannot use the method's final outcome to alter tags on an already active sample. If you need success/failure analysis after completion, record an additional `Counter` or regular `Timer` with a bounded `outcome` tag.

## 12. Limitations of AOP and `@Timed`

When using `TimedAspect`, verify the following conditions:

- The bean must be Spring-managed or woven by AspectJ accordingly.
- Calls must go through the proxy; self-invocation is not intercepted by proxy-based Spring AOP.
- The method should not be `private` or `final` if the proxy strategy cannot intercept it.
- `TimedAspect` does not automatically handle meta-annotations containing `@Timed`.
- Spring Boot does not automatically apply `@Timed` to every service method; configure `TimedAspect` for methods needing measurement.
- If a component is already instrumented by the framework, avoid adding a duplicate `@Timed` for the same operation.
- For `CompletionStage`, the sample is held until the stage completes; other asynchronous types require separate instrumentation.

If a method cannot be intercepted, you can use `LongTaskTimer` directly:

~~~java
LongTaskTimer timer = LongTaskTimer.builder("metadata.refresh.active")
    .description("Duration of running metadata refreshes")
    .register(registry);

public void refresh() {
    LongTaskTimer.Sample sample = timer.start();

    try {
        metadataClient.refreshAll();
    } finally {
        sample.stop();
    }
}
~~~

Manual usage is appropriate when you need precise control over task boundaries or want to avoid AOP dependencies. Every `start` must have a matching `stop` across all controlled exit paths.

## 13. Testing `@Timed` `longTask`

Tests need to prove that the active meter appears while the method is still running and returns to 0 after the method finishes. You can use a `CountDownLatch` to hold the method execution in a controlled window:

~~~java
@Service
public class BlockingRefreshService {

    @Timed(value = "test.refresh.active", longTask = true)
    public void refresh(
            CountDownLatch started,
            CountDownLatch release) throws InterruptedException {
        started.countDown();
        release.await();
    }
}
~~~

An integration test in the Spring context can be written as follows:

~~~java
@Test
void exposesActiveTaskUntilMethodCompletes() throws Exception {
    CountDownLatch started = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);

    ExecutorService executor = Executors.newSingleThreadExecutor();

    try {
        Future<?> invocation =
            executor.submit(() -> service.refresh(started, release));

        assertTrue(started.await(5, TimeUnit.SECONDS));

        LongTaskTimer timer = registry.get("test.refresh.active")
            .longTaskTimer();

        assertEquals(1, timer.activeTasks());
        assertTrue(timer.duration(TimeUnit.MILLISECONDS) > 0);

        release.countDown();
        invocation.get(5, TimeUnit.SECONDS);

        assertEquals(0, timer.activeTasks());
    } finally {
        release.countDown();
        executor.shutdownNow();
    }
}
~~~

This test requires `TimedAspect` to be registered in the test `ApplicationContext` and `service` to be called through a Spring proxy. In the example, the external executor only lets the test observe the method while it waits on the latch; the `LongTaskTimer` is created by the aspect.

Additional checks to perform:

- When the method completes normally, `activeTasks` decreases.
- When the method throws an exception, `activeTasks` still decreases.
- `CompletionStage` stops the sample only when the stage completes.
- Two concurrent calls with the same tags raise `activeTasks` to 2.
- Meter name and `extraTags` match configuration.
- No per-run unique tags are added.
- If using both `Timer` and `LongTaskTimer`, the two metric names are distinct and the `Timer` count increases after completion.

Use timeouts on latches and `Future` calls to prevent tests from hanging if an assertion fails. After each test, always release latches and shut down executors.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `@Timed` automatically runs on every method | No meter because no aspect or framework support exists | Register `TimedAspect` for service methods |
| Calling the method via self-invocation | AOP proxy does not intercept | Call through another bean proxy |
| Using `Timer` when needing to know active tasks | No data until the task finishes | Use `longTask = true` |
| Reading `duration` as completed history | Misinterprets active data | Treat `duration` strictly as the sum of running tasks |
| Using the same metric name for `Timer` and `LongTaskTimer` | Meter type or semantic conflict | Use separate names for active and completed |
| Using job ID as a tag | Cardinality grows per run | Use bounded task groups |
| Assuming `Future`/`Mono` is tracked until completion | `LongTaskTimer` may stop when the method returns | Check return type; use `CompletionStage` or suitable reactive instrumentation |
| Failing to stop the sample on error paths when measuring manually | Active task remains stuck after work ends | Put `stop` in `finally` |
| Treating `activeTasks == 0` as job succeeded | Cannot tell unstarted, completed, or skipped runs | Combine job status, logs, and completed metrics |

## 15. Implementation Checklist

- [ ] Choose `LongTaskTimer` for work that needs visibility while running.
- [ ] Set a separate metric name for active state.
- [ ] Use `@Timed(longTask = true)` on methods handled by the framework or `TimedAspect`.
- [ ] Register `TimedAspect` when measuring regular service methods.
- [ ] Ensure calls pass through a Spring proxy.
- [ ] Use `CompletionStage` if the aspect must wait for asynchronous work completion.
- [ ] Read `activeTasks`, `duration`, and `max` according to active semantics.
- [ ] Use a separate `Timer` if you need count and total time of completed tasks.
- [ ] Keep `extraTags` low-cardinality with stable values.
- [ ] Do not put job IDs or request IDs into metric tags.
- [ ] Verify the Actuator endpoint and backend data.
- [ ] Test success, exception, concurrency, and async completion.
- [ ] Base alert thresholds on `max` active duration and the scrape/publish interval.

`@Timed` with `longTask` helps monitor work while it is still running. `TimedAspect` starts a `LongTaskTimer` when the method is intercepted and stops it when the method or `CompletionStage` completes. Read `activeTasks`, `duration`, and `max` as current active state; use a separate `Timer` to capture completed durations, keep tags low-cardinality, and verify that methods actually go through the AOP proxy before trusting the numbers.

## References

- [Micrometer Long Task Timers](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html)
- [Micrometer Timers and @Timed](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Spring Boot Metrics — Spring Data Repository Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Timed Annotation API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/annotation/Timed.html)
- [TimedAspect API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/aop/TimedAspect.html)
