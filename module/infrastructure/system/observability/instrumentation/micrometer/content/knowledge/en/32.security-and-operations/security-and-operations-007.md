# Managing Publishing Schedules, Background Resources, and Closing Registries on Shutdown

Micrometer can create background work to publish metrics periodically, while the application itself can also use schedulers for batch jobs, cache refreshes, or business tasks that record metrics. These jobs need appropriate intervals, bounded executors, and a clear shutdown procedure. If lifecycle management is overlooked, the application may retain threads or network clients after stopping, lose unsent data, run duplicate jobs across multiple replicas, or continue recording meters into a closed registry.

Three mechanisms must be distinguished: push registries schedule publishing themselves; pull registries such as Prometheus wait for the monitoring system to scrape; and `@Scheduled` is the application's job schedule. They can coexist, but they have different owners and shutdown paths.

## 1. Three Types of Schedules to Distinguish

| Mechanism | Who triggers it? | Work performed | Lifecycle |
|---|---|---|---|
| Push registry scheduler | Registry or exporter | Aggregates and sends metrics by step | Belongs to the registry/exporter |
| Pull scrape | Prometheus or collector | Reads a metrics snapshot via an endpoint | Belongs to the monitoring system |
| Application scheduler | Spring or application executor | Runs batches, refreshes, cleanup, polling | Belongs to the application context or service |

With Prometheus pull, the application does not need to create a scheduler solely to push metrics. Prometheus actively calls the scrape endpoint at the interval configured on the Prometheus server. On each scrape, the registry supplies the current snapshot; a `Gauge` is typically read at scrape time.

With push registries, the implementation normally has a step-based publish schedule. The registry aggregates measurements over a time window and sends them to the backend. Some registries manage their own scheduler and threads; others must be started via an implementation-specific API or initialized by the framework.

Spring's `@Scheduled` serves application tasks. For example, an inventory sync job can run every 30 seconds and update a `Counter` and `Timer`. That job schedule is not the registry's metrics export schedule.

## 2. Step, Export Interval, and Scrape Interval

Three related timing concepts are not synonymous:

- **Registry step:** the time window over which a push registry aggregates data before a publish.
- **Export interval:** the cycle on which an exporter sends batches of data to a collector/backend; the name and configuration depend on the registry.
- **Scrape interval:** the cycle on which Prometheus or a collector pulls the endpoint.

For example, if a push registry has a 30-second step, each 30-second window is exported according to the registry's semantics. If Prometheus scrapes the endpoint every 15 seconds, the scrape interval is 15 seconds—it does not automatically change a push registry's step to 15 seconds.

Choose intervals based on observability latency requirements and cost:

- Short intervals surface new data sooner but increase serialization, network, and ingest frequency.
- Long intervals reduce send frequency but make dashboards and alerts update more slowly.
- Scraping too fast can read the exact same state multiple times without adding value.
- Step and scrape intervals do not need to be equal, but you must understand how the backend aggregates data across windows.

Do not assume every registry handles counters, timers, and histograms the same way. Step registries may emit per-window deltas, whereas other registries maintain cumulative state. Check the semantics of the backend in use before interpreting rates or resets.

## 3. Configuring the Push Registry Publish Schedule

For push registries, `step` is typically configured via registry config or properties provided by Spring Boot. Property names differ across Datadog, Wavefront, StatsD, OTLP, and other implementations; consult the documentation for the exact registry and dependency version.

Some implementations provide start/stop APIs or dedicated schedulers. When creating a registry manually, start the publisher according to the implementation's lifecycle requirements and stop it when the registry is no longer used. Do not call start multiple times on the same registry unless the API permits it.

With Spring Boot, prefer letting auto-configuration manage the registry and publisher. Do not create a second scheduler manually just to resend the same meters. If you need to customize the thread factory, step, or export behavior, use the configuration hooks supported by the registry rather than interfering with internal threads.

With Prometheus pull, do not configure a push scheduler on `PrometheusMeterRegistry` just for scraping. Expose the endpoint and configure Prometheus scraping on the server side.

## 4. Managing Shared Schedulers and Executors

Each scheduler or exporter can own threads, queues, timers, sockets, and clients. Manage them with application-level lifecycles:

- Create executors once when the application context starts.
- Size pools according to task count and execution duration.
- Use bounded queues for executors handling submitted work; for schedulers, limit registered triggers and avoid creating unbounded dynamic schedules.
- Set a thread name prefix so threads are easy to identify in thread dumps.
- Define behavior when queues are full or tasks are rejected.
- Stop accepting new tasks and wait for running tasks to complete on shutdown.

Do not create a `ScheduledExecutorService` per request or per metric recording. Do not register new meters with dynamic names/tags on every task execution; register meters once and reuse the references.

If an exporter has its own scheduler, let the exporter manage that scheduler. The application job scheduler should serve only application jobs. Consolidate schedulers only when the library and lifecycle allow it, and ensure a slow task cannot delay metrics publishing.

## 5. Running Application Jobs with Spring `@Scheduled`

Spring supports `@Scheduled` to run work on a fixed delay, fixed rate, or cron schedule. Enable scheduling and use a Spring-managed bean.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
class SchedulingConfiguration {
}
~~~

Example data-refresh job that records outcomes:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class InventoryRefreshJob {
    private final InventoryService inventoryService;
    private final MeterRegistry registry;
    private final Counter completed;
    private final Counter failures;
    private final Timer duration;

    public InventoryRefreshJob(
            InventoryService inventoryService,
            MeterRegistry registry) {
        this.inventoryService = inventoryService;
        this.registry = registry;
        this.completed = registry.counter("inventory.refresh.completed");
        this.failures = registry.counter("inventory.refresh.failures");
        this.duration = registry.timer("inventory.refresh.duration");
    }

    @Scheduled(fixedDelay = 30_000)
    public void refresh() {
        Timer.Sample sample = Timer.start(registry);

        try {
            inventoryService.refresh();
            completed.increment();
        } catch (RuntimeException error) {
            failures.increment();
            throw error;
        } finally {
            sample.stop(duration);
        }
    }
}
~~~

This example measures each run's duration, increments the success `Counter` after the service completes, and increments the failure `Counter` on exceptions. The registry and meters are injected/created in the constructor; each run only updates pre-registered meters.

In a real application, explicitly define how scheduled task exceptions are handled. Log or alert when a job fails; do not silently swallow errors, leaving the job broken or data stale without anyone noticing.

## 6. Fixed Delay, Fixed Rate, and Cron

| Schedule type | Timing reference | Best suited for |
|---|---|---|
| fixedDelay | Measured from when the previous run finishes | Jobs needing a rest interval after each run |
| fixedRate | Based on periodic start timestamps | Jobs needing a steady cadence |
| cron | Based on calendar time expressions | Hourly/daily/weekly jobs |

Examples:

~~~java
@Scheduled(fixedDelay = 30_000)
void refreshAfterPreviousRun() {
    refreshService.refresh();
}

@Scheduled(fixedRate = 60_000)
void sampleAtRegularRate() {
    samplingService.sample();
}

@Scheduled(cron = "0 0/5 * * * *")
void reconcileEveryFiveMinutes() {
    reconciliationService.run();
}
~~~

With a 30-second `fixedDelay`, the next run is scheduled after the previous run finishes plus a 30-second wait. With a 60-second `fixedRate`, the scheduler tries to maintain a periodic cadence; if one run takes longer, the next run may be delayed. Spring/JDK scheduler mechanisms do not by default execute two runs of the same periodic task concurrently, but multiple triggers, multiple beans, multiple replicas, or offloading work to an async executor can still cause overlap.

Use `fixedDelay` for polling or refreshes with variable execution times. Use `fixedRate` when a regular cadence is needed. Use `cron` for calendar-based schedules and time zones. For long jobs, measure duration and control overlap explicitly rather than merely increasing pool size.

## 7. Configuring the Thread Pool for Scheduled Tasks

Spring can use `ThreadPoolTaskScheduler` to run `@Scheduled` methods. The default pool size may be inadequate when multiple jobs run or one job takes a long time.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
class JobSchedulerConfiguration {

    @Bean
    ThreadPoolTaskScheduler taskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(3);
        scheduler.setThreadNamePrefix("application-jobs-");
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        scheduler.setAwaitTerminationSeconds(30);
        return scheduler;
    }
}
~~~

If this bean is the default scheduler for Spring scheduling, all `@Scheduled` methods using that scheduler share the pool. Choose pool size based on total execution time and how many jobs may trigger simultaneously. Too small a pool causes jobs to queue; too large a pool increases thread count, stack memory, and CPU contention.

Do not use scheduler threads for long blocking work if other jobs must run on time. You can have the scheduled method simply trigger work and hand processing off to a separate bounded executor. When doing so, monitor queues and rejections, and ensure async tasks cannot be submitted unboundedly.

`ThreadPoolTaskScheduler` has a Spring-managed lifecycle. Configuring it to wait for tasks to complete on shutdown reduces the risk of mid-flight interruption; the wait duration must fit within the container or orchestrator stop budget.

## 8. Preventing Overlapping Jobs Within a Single Instance

If a job can run longer than its desired period, define the policy when the previous run has not finished:

- Skip the new trigger.
- Wait for the previous run to finish.
- Enqueue the new trigger in a bounded queue.
- Allow concurrent runs if business logic is safe.

Example using `AtomicBoolean` to skip a new trigger while the job is running:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

@Component
public class ReconciliationJob {
    private final ReconciliationService reconciliationService;
    private final AtomicBoolean running = new AtomicBoolean(false);

    public ReconciliationJob(ReconciliationService reconciliationService) {
        this.reconciliationService = reconciliationService;
    }

    @Scheduled(fixedRate = 60_000)
    public void run() {
        if (!running.compareAndSet(false, true)) {
            return;
        }

        try {
            reconciliationService.reconcile();
        } finally {
            running.set(false);
        }
    }
}
~~~

This is a single-JVM lock. It does not prevent two replicas from running the job at the same time. If the task is submitted to an async executor, the flag must cover the entire actual execution time, not just submission time.

If runs are skipped, expose a metric such as `reconciliation.skipped` so operations knows schedules are being skipped. Never increment the success `Counter` for a skipped run.

## 9. Jobs Running Across Multiple Replicas

Each application instance typically runs its own scheduler. If 4 replicas are deployed and each has `@Scheduled(cron = ...)`, the same job can execute 4 times at that moment.

This is appropriate for work that runs independently per instance or per partition. However, for global tasks such as full data reconciliation, daily reporting, or cleaning up a shared dataset, duplicate execution can cause duplicate side effects and higher database load.

Coordination approaches:

- **Distributed lock:** only the single instance holding the lock is allowed to run at a time.
- **Leader election:** only the leader performs global work.
- **Partitioning:** split data by shard so each instance handles its own portion.
- **Idempotency:** design operations to be safe if the same work runs again.

Locks need leases/timeouts and a recovery mechanism if the lock-holding instance crashes. Do not use `AtomicBoolean` or `synchronized` in place of a distributed lock.

If a job truly runs on all replicas, metrics should accurately reflect that scope. For instance, per-instance counters can be summed in the backend to get total processed count; if a job is supposed to run only once globally, a higher-than-expected total `Counter` is a signal to investigate, not merely a display issue.

## 10. Gauges Do Not Need a Dedicated Scheduler to Read Values

A `Gauge` typically reads the monitored object's value when the registry scrapes or when the backend requests the value. There is no need to create a scheduled task just to call a `Gauge` every few seconds if the data source can be read directly.

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicInteger;

@Component
public class QueueMetrics {
    private final AtomicInteger pendingJobs = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "jobs.pending",
                pendingJobs,
                AtomicInteger::get
            )
            .description("Number of jobs waiting to be processed")
            .register(registry);
    }

    public void updatePendingJobs(int value) {
        pendingJobs.set(value);
    }
}
~~~

Keep a strong reference to the object observed by the `Gauge` in a bean with a stable lifecycle. Some gauges hold weak references; if the object is garbage-collected, the `Gauge` may stop returning useful values.

Only use a scheduler to refresh a data source when reading that source genuinely requires periodic execution, such as calling an external API or aggregating state from another system. When doing so, maintain separate metrics for refresh successes, failures, duration, and last refresh timestamp.

## 11. Recording Metrics for Job Status and Background Errors

Metrics help distinguish jobs that are not running, running slowly, failing, or being skipped. A useful meter set can include:

| Meter | Meaning |
|---|---|
| `job.run.completed` | Number of completed job runs |
| `job.run.failed` | Number of failed job runs |
| `job.run.skipped` | Number of runs skipped because a run was active or lock was unavailable |
| `job.run.duration` | Execution duration |
| `job.last.success.timestamp` | Timestamp of last successful run |
| `job.queue.depth` | Number of queued work items |

Use low-cardinality tags such as job name from an enum, outcome, or partition class. Do not put job execution IDs, payload IDs, or exception messages into tags.

The timestamp `Gauge` can trigger alerts when the last success becomes too old. The failure `Counter` tracks error trends; the duration `Timer` detects abnormally long runs. Do not just check whether a `Counter` increments without verifying whether the job is still running on schedule.

With multiple replicas, distinguish metrics by instance if needed for diagnostics, while avoiding creating a free-form tag per run. Instance tags are typically managed by common tags or backend target labels.

## 12. Closing MeterRegistry According to Its Lifecycle

`MeterRegistry` has a lifecycle and may hold resources depending on the implementation. Push registries or exporter-backed registries can manage publishers, schedulers, clients, and buffers. When a registry is no longer used, call `close()` according to its ownership to release resources.

In a standalone program, you can use try-with-resources:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
    registry.counter("demo.operations").increment();
}
~~~

With Spring Boot, `MeterRegistry` is usually a bean managed by auto-configuration. Inject and use that bean; do not call `registry.close()` from controllers, scheduled jobs, or business services. The application context manages destruction according to the bean lifecycle.

If you create a registry manually as a separate bean, declare a destroy method or corresponding lifecycle hook so it closes exactly once:

~~~java
import org.springframework.context.annotation.Bean;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

@Bean(destroyMethod = "close")
MeterRegistry customMeterRegistry() {
    return new SimpleMeterRegistry();
}
~~~

This snippet is only for an application-owned registry. Do not create extra custom registries if the auto-configured registry already meets your needs.

## 13. Graceful Shutdown Order

When the application stops, the registry needs to remain active while the final requests or background tasks may still record meters. A sensible shutdown sequence:

1. Mark the instance out of service for new traffic and stop accepting new work.
2. Cancel new job triggers or stop the application scheduler.
3. Wait for in-flight requests and running jobs to complete within a time limit.
4. If the exporter supports an explicit flush, perform a final flush while the network and collector are still available.
5. Shut down application-owned executors and unused background resources.
6. Close the registry/exporter to stop publishers and release buffers and clients.

The exact order depends on the framework and bean dependency relationships. Ensure scheduled jobs stop writing to the registry before the registry closes. If tasks depend on `MeterRegistry`, ensure task lifecycles finish before the registry lifecycle.

Do not assume `close()` always sends all remaining buffered data. Final flush behavior varies across registries and exporters. If sending the final batch is required, check the implementation's API and call flush where supported; if no guarantee exists, design shutdown around an acceptable loss bound.

Shutdown also needs a timeout. Containers normally give a process only a finite grace period before sending a kill signal. Time spent waiting for jobs, flushing exporters, and closing clients must fit within that budget.

## 14. Stopping a Self-Managed ScheduledExecutorService

If the application creates an executor outside Spring, the application itself must stop it. Shutdown pattern:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

class ExecutorShutdown {
    private static final Logger logger = LoggerFactory.getLogger(ExecutorShutdown.class);

void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                logger.warn("Executor did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
}
~~~

`shutdown()` stops accepting new tasks and gives submitted tasks a chance to complete. `shutdownNow()` requests running tasks to stop via interruption and returns unstarted tasks; tasks stop only if the code cooperates with interruption.

Do not ignore `InterruptedException` and continue as if nothing happened. Restore the interrupt flag so higher lifecycle layers can process the stop signal.

If using a Spring-managed scheduler or executor bean, let Spring manage shutdown via bean configuration. Do not call shutdown manually from multiple components, as that can stop a pool while another component still needs it.

## 15. Checking Background Resources in Operations

Signs to monitor:

- Thread count steadily rising after every deployment or context reload.
- Scheduled tasks starting late relative to their schedule.
- Queues or pending task counts growing continuously.
- Job durations growing, exceeding their period or exceeding the shutdown timeout.
- Push exporters reporting send failures, prolonged retries, or growing buffers.
- Scrape duration increasing as meter/series counts grow.
- Application shutdown dragging out or processes getting killed before completion.
- Registry still being accessed after the context has closed.

Set clear thread names such as `application-jobs-` or exporter-provided names to distinguish threads in thread dumps. You can use an appropriate binder to track executor metrics, while avoiding instrumenting the scheduler itself with an overly frequent job that adds load.

When a job slows down, check processing time, queue wait time, downstream latency, and lock contention. Simply increasing pool size may cause more concurrent work to contend for CPU or the database without fixing the root cause.

## 16. Common Mistakes

- **Confusing scrape interval with push registry step:** the two schedules belong to opposite sides.
- **Creating a separate scheduler per meter:** wastes threads and complicates lifecycles.
- **Creating a registry inside every job:** fragments meters and makes resource cleanup difficult.
- **Letting scheduled tasks run on all replicas when only once is needed:** side effects repeat.
- **Using `fixedRate` for long jobs without an overlap policy:** tasks may fall behind or overlap through another executor.
- **Not monitoring skipped tasks:** schedules may miss their target cadence without dashboards showing it.
- **Using a `Gauge` on an object without a strong reference:** the Gauge value can lose its data source.
- **Closing the registry before jobs stop:** final writes may fail or be lost.
- **Assuming `close()` always flushes:** final data may remain unsent depending on implementation.
- **Shutting down the same executor from multiple beans:** another component may lose a resource still in use.
- **Omitting shutdown timeouts:** the orchestrator may kill the process before flushing and closing resources.
- **Swallowing scheduled task errors:** jobs stop producing results with no clear operational signal.

## 17. Implementation Checklist

- [ ] Distinguish push registry schedules, pull scrapes, and application scheduling.
- [ ] Choose registry step/export intervals based on backend and desired latency.
- [ ] Do not create a push scheduler for Prometheus pull just for scraping.
- [ ] Use schedulers/executors with application-level lifecycles.
- [ ] Choose appropriate pool sizes and queue/rejection policies.
- [ ] Use `fixedDelay`, `fixedRate`, or `cron` according to job semantics.
- [ ] Measure duration, completed, failed, and skipped counts for background jobs.
- [ ] Control overlap within an instance and duplicates across replicas.
- [ ] Use distributed locks, leader election, or partitioning for global jobs.
- [ ] Retain references to Gauge sources and avoid schedulers solely to read Gauges.
- [ ] Let Spring manage Boot's auto-configured `MeterRegistry` bean.
- [ ] Close custom registries exactly once according to ownership.
- [ ] Stop jobs before closing registries and exporters.
- [ ] Perform final flushes only when supported by the implementation and within time budgets.
- [ ] Monitor threads, queues, exporter failures, and shutdown duration.

Managing publishing schedules and background resources is part of metrics operations. Push registries require step-based publishers, Prometheus pull only needs a scrapeable endpoint, and business jobs belong to the application scheduler. Share bounded resources, measure job status, control duplicate execution, and stop work before closing `MeterRegistry` to avoid thread leaks, lost final data, or recording meters after shutdown.
