# Fixed-Delay Execution Constraints in SimpleAsyncTaskScheduler

`SimpleAsyncTaskScheduler` fits a thread-per-task execution model and is often considered when adopting virtual threads. However, **fixed-delay is an important exception: task bodies execute on a shared scheduler thread for fixed-delay tasks on that instance**. One slow job can delay other fixed-delay jobs, even when CPU is idle and virtual threads are enabled.

In the **Choosing a TaskScheduler** chapter of `SPRING_CONCURRENCY`, this lesson helps identify that constraint, distinguish it from worker starvation, and select alternatives that preserve business pause semantics between runs. The primary focus is imperative Java tasks with synchronous execution bodies.

## 1. What Interval Does Fixed-Delay Measure?

Suppose one run starts at second 0, finishes at second 8, and is configured with `fixedDelay = 5000`:

```text
0 s                      8 s             13 s
|------- run job body ----|-- pause 5 s ---| next run becomes eligible
```

The delay is measured from **the completion of the previous run** to the start of the next run, not from the previous start time. Without external interference, the observed cycle approximates job duration plus delay.

For a schedule registration where the scheduler directly executes the entire synchronous body, this can be expressed as:

```text
start(k + 1) >= finish(k) + delay
```

The `>=` symbol matters: becoming due does not guarantee immediate execution. The scheduler may be busy with another task, the process may pause, or system resources may be contended.

`@Scheduled(fixedDelay = 5000)` applies this semantics to the method invocation observed by the scheduler. If that method merely dispatches work elsewhere and returns, "finish" means finishing dispatch, not necessarily finishing the underlying business work. Attribute definitions and scheduler options are described in the [Spring 6.2.0 @Scheduled API](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/scheduling/annotation/Scheduled.html).

A classic fit for fixed-delay is polling: fetch a batch, finish processing, pause briefly, then poll again. This avoids piling up fixed-start-rate polls when a prior batch runs long.

## 2. Why Does SimpleAsyncTaskScheduler Have This Exception?

On its thread-per-task path, the scheduler can trigger and hand execution off to another thread. If that handoff were applied to fixed-delay and completion of handoff counted as completion, the scheduler would not know when the actual work ended in order to compute the pause.

`SimpleAsyncTaskScheduler` preserves traditional fixed-delay semantics by running fixed-delay tasks on a scheduler thread. Its Javadoc recommends preferring fixed-rate or cron for this scheduler model when those fit the business need. See the [SimpleAsyncTaskScheduler API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/SimpleAsyncTaskScheduler.html).

Visualizing the two execution paths:

```text
Fixed-rate / cron:
    due -> scheduler triggers -> hand off to execution thread -> run job

Fixed-delay:
    due -> scheduler thread runs job -> job finishes -> compute next delay
```

The constraint is **a single logical execution lane for fixed-delay bodies**, not just thread-creation overhead. This path does not become a multi-worker pool merely because the class name contains `Async`.

### Virtual Threads Do Not Change Sequential Ordering

A virtual thread waiting on I/O lets the JVM use its carrier thread for other work. Yet that virtual thread is still in the middle of executing the job; it has not returned to the scheduler's loop to pick up the next task.

Distinguish clearly:

- Reclaiming a carrier thread for other JVM work is an execution-resource utilization concern.
- Whether the next fixed-delay job on the same scheduler is invoked is an ordering and logical-scheduler-lane concern.

Enabling `setVirtualThreads(true)` does not turn one scheduler lane into multiple parallel fixed-delay workers. Likewise, raising the async concurrency limit does not multiply threads on this fixed-delay path.

## 3. Which Jobs Are Affected by One Slow Job?

Suppose two jobs A and B are registered on the same `SimpleAsyncTaskScheduler` instance:

| Job | Run Duration | Fixed Delay | Expected First Run |
|---|---|---|---|
| A: partner sync | 2 seconds | 1 second | Second 0 |
| B: status refresh | 0.1 seconds | 1 second | Second 0.1 |

An illustrative execution timeline:

```text
Time          0          2  2.1       3          5  5.1
Delay thread  [---- A ----][B]  idle  [---- A ----][B]
B due           ^ 0.1 s                  ^ 3.1 s
B actually runs            ^ 2 s                    ^ 5 s
```

B is tiny yet must wait because when B becomes due, the fixed-delay thread is busy running A. After B finishes around 2.1 s, B's next eligible time is 3.1 s, where it can run into A again.

Operational consequences can include:

- Status data stays stale longer than designers expected.
- Lease renewal, cleanup, or internal health checks lag behind an unrelated job waiting on the network.
- CPU and connection counts remain low while schedule latency climbs.
- Job A retrying or waiting on a long timeout delays B even when B does not talk to A's downstream service.

This is a case where one task holds a shared execution lane and stalls queued tasks behind it. If A makes a call that never terminates, other fixed-delay jobs on the same lane may never get another turn. Timeouts on calls inside jobs therefore protect other jobs as well.

### Version Distinctions Matter for Fixed-Rate and Cron

Do not overgeneralize this into "a slow fixed-delay always blocks every schedule on `SimpleAsyncTaskScheduler`." Internal implementation details evolved:

| Compared Version | Relevant Internal Structure | Key Consequence |
|---|---|---|
| Spring Framework 6.1.0 | A single `scheduledExecutor` handles both triggers and fixed-delay | A long fixed-delay job can hold the thread needed to trigger other schedules |
| Spring Framework 6.2.0 | Separate `triggerExecutor` and `fixedDelayExecutor`, each single-threaded | Fixed-delay jobs still block each other; do not infer that they also block the separate trigger thread |

This comparison is grounded in the [SimpleAsyncTaskScheduler 6.1.0 source](https://github.com/spring-projects/spring-framework/blob/v6.1.0/spring-context/src/main/java/org/springframework/scheduling/concurrent/SimpleAsyncTaskScheduler.java) and [SimpleAsyncTaskScheduler 6.2.0 source](https://github.com/spring-projects/spring-framework/blob/v6.2.0/spring-context/src/main/java/org/springframework/scheduling/concurrent/SimpleAsyncTaskScheduler.java). It compares two specific versions rather than promising identical internals across all patch or future releases.

Having a separate trigger thread also does not isolate CPU, databases, or downstream services. Both job groups can still affect each other through those shared resources.

## 4. Demonstrating with Two Fixed-Delay Tasks

The following example uses Java 21+, Spring Framework 6.1+, and `spring-context` on the classpath. Neither Spring Boot nor `@EnableScheduling` is required since schedules are registered directly via API. `Thread.sleep` is used here solely to produce observable duration.

```java
import java.time.Duration;
import java.time.Instant;
import org.springframework.scheduling.concurrent.SimpleAsyncTaskScheduler;

public class FixedDelayDemo {
    private static final long ORIGIN = System.nanoTime();

    public static void main(String[] args) throws InterruptedException {
        try (SimpleAsyncTaskScheduler scheduler =
                     new SimpleAsyncTaskScheduler()) {
            scheduler.setThreadNamePrefix("delay-demo-");
            scheduler.setVirtualThreads(true);

            Instant firstStart = Instant.now();
            scheduler.scheduleWithFixedDelay(
                    () -> runJob("A", 2_000),
                    firstStart,
                    Duration.ofSeconds(1));

            scheduler.scheduleWithFixedDelay(
                    () -> runJob("B", 100),
                    firstStart.plusMillis(100),
                    Duration.ofSeconds(1));

            Thread.sleep(6_500);
        }
    }

    private static void runJob(String job, long durationMillis) {
        log(job, "START");
        try {
            Thread.sleep(durationMillis);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } finally {
            log(job, "END");
        }
    }

    private static void log(String job, String event) {
        long elapsedMillis =
                (System.nanoTime() - ORIGIN) / 1_000_000;
        Thread thread = Thread.currentThread();
        System.out.printf("%5d ms %s %s thread=%s virtual=%s%n",
                elapsedMillis, job, event,
                thread.getName(), thread.isVirtual());
    }
}
```

The key observation is that B starts only after A returns control to the scheduler thread, and both jobs share the same execution thread name during the observed window. Do not treat millisecond timestamps as scheduler precision guarantees: JVM startup, logging, and OS scheduling introduce variance.

An illustrative log sample, not a benchmark result:

```text
   30 ms A START thread=delay-demo-1 virtual=true
 2032 ms A END   thread=delay-demo-1 virtual=true
 2033 ms B START thread=delay-demo-1 virtual=true
 2134 ms B END   thread=delay-demo-1 virtual=true
 3033 ms A START thread=delay-demo-1 virtual=true
 5034 ms A END   thread=delay-demo-1 virtual=true
 5035 ms B START thread=delay-demo-1 virtual=true
```

Exiting the `try` block closes the scheduler; a waiting run may be interrupted. The `END` label in this example only indicates entering `finally`, not that a business operation succeeded. Production code must track success, failure, and cancellation separately.

Changing `setVirtualThreads(true)` to `false` does not eliminate serialization between A and B. It only changes the thread type used, while the single fixed-delay lane still runs one task body at a time.

## 5. Configuration Changes Easily Misunderstood

| Change | Adds Fixed-Delay Execution Threads on Same Instance? | Distinction to Keep Clear |
|---|---|---|
| Enable virtual threads | No | Lighter threads do not alter the sequential execution path |
| Increase `setConcurrencyLimit(...)` | No | Limits on async execution do not turn the fixed-delay lane into a pool |
| Attach a multi-worker `setTargetTaskExecutor(...)` | Not a direct fix for fixed-delay | Check actual scheduling paths; not every schedule type delegates to the target executor |
| Increase a Boot pool property | Cannot conclude from the property alone | Inspect the actual scheduler bean and which scheduler type the property applies to |
| Switch fixed-delay to fixed-rate | Changes execution path and semantics | Business runs may overlap; requires limits and overload policy |
| Switch to `ThreadPoolTaskScheduler` with sized pool | Provides multiple scheduler workers | Independent jobs can run concurrently, still bounded by pool size |

In the 6.2.0 source, `scheduleWithFixedDelay` executes runnables on `fixedDelayExecutor`; delegation via `execute(...)` and the target executor applies to other branches. Thus, attaching a 20-worker target executor does not automatically run two direct fixed-delay jobs across two of those workers. When checking another version, verify the implementation rather than assuming behavior from an injected `Executor` type.

Also keep `SimpleAsyncTaskScheduler` and `ThreadPoolTaskScheduler` distinct. Both implement `TaskScheduler`, yet their configuration and threading semantics cannot be swapped simply through a "pool size" number.

## 6. Preserving Fixed-Delay with a Pooled Scheduler

If business logic requires each job to pause after completion while independent jobs must not wait behind a single thread, consider `ThreadPoolTaskScheduler`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
@EnableScheduling
public class PollingConfiguration {
    @Bean("pollingScheduler")
    public ThreadPoolTaskScheduler pollingScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(3);
        scheduler.setThreadNamePrefix("polling-");
        return scheduler;
    }
}
```

`@Scheduled` methods should specify this scheduler explicitly, especially when multiple scheduler beans exist. The `scheduler` attribute on `@Scheduled` was introduced in Spring Framework 6.1:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class PollingJobs {
    private final PartnerPollingService partnerPolling;
    private final StatusRefreshService statusRefresh;

    public PollingJobs(PartnerPollingService partnerPolling,
                       StatusRefreshService statusRefresh) {
        this.partnerPolling = partnerPolling;
        this.statusRefresh = statusRefresh;
    }

    @Scheduled(scheduler = "pollingScheduler", fixedDelay = 1_000)
    public void pollPartner() {
        partnerPolling.pollOnce();
    }

    @Scheduled(scheduler = "pollingScheduler", fixedDelay = 1_000)
    public void refreshStatus() {
        statusRefresh.refreshOnce();
    }
}
```

`PartnerPollingService` and `StatusRefreshService` are application beans to supply. The methods in this example must complete their full unit of work before returning so fixed-delay reflects the true business pause.

`ThreadPoolTaskScheduler` executes work on its scheduler workers, and defaults to only one worker as well. Explicitly set pool size above 1 if independent jobs need concurrent execution. See the [ThreadPoolTaskScheduler API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskScheduler.html).

A pool size of 3 does not guarantee an important job runs immediately: if three long jobs occupy all three workers, a fourth job still waits. Size the pool based on concurrent jobs, durations, timeouts, and downstream capacity. Over-sizing the pool simply moves contention to the database.

For a single direct fixed-delay registration, raising pool size lets different jobs run concurrently; it does not let two consecutive runs of that same registration overlap. Multiple annotations, multiple bean instances, or multiple application replicas create separate registrations that must be evaluated independently.

## 7. When Should You Keep SimpleAsyncTaskScheduler?

### Few Fixed-Delay Jobs with Short, Bounded Durations

Sequential execution may be acceptable when jobs are brief, independent in data, and cross-job delay stays within tolerance—for instance, lightweight maintenance tasks without strict timing requirements.

Evaluate this using worst-case duration, not averages. A job averaging 20 ms that occasionally blocks 30 seconds on the network can still stall the entire fixed-delay group significantly.

### Business Logic Genuinely Fits Fixed-Rate or Cron

If requirements call for cadence-based or calendar-time triggers, fixed-rate or cron works naturally with this scheduler. That is a semantic change and must be confirmed against business rules.

For example, "after finishing a batch, pause at least 5 seconds" differs from "launch a run every 5 seconds." In a thread-handoff model, a new run can begin while the previous business run is still active. Shared data, connection limits, and concurrent trigger behavior must be redesigned.

Never change annotations just to mask schedule delays. Before switching, explicitly choose a policy: allow overlap, skip when busy, bounded queueing, or coalescing triggers. Each choice carries different business semantics.

### Isolating Specific Schedule Groups

You can dedicate a separate scheduler to a job group to limit cross-impact. Two `SimpleAsyncTaskScheduler` instances have two separate fixed-delay lanes; the single-lane constraint applies per instance.

This creates additional components whose lifecycles and metrics must be managed. As groups proliferate, a pooled scheduler or dedicated job orchestrator may be easier to manage. Even with separate schedulers, total load on CPU, connections, and downstream services must still be summed.

## 8. Why Adding @Async or Manual Dispatch Alters Semantics

A common change is keeping `@Scheduled(fixedDelay = 1000)` while making the method merely submit the job to an executor:

```text
scheduler invokes -> submit to worker -> method returns
                               |
                               +------ real work still running ------+

scheduler sees completion -> waits 1 second -> may submit another run
```

This frees the scheduler thread quickly, yet the pause is now measured from when submission finished. If the worker takes 10 seconds and ticks submit every 1 second, multiple runs can become active at once or a backlog can grow.

`@Async` only applies when calls pass through the appropriate proxy in default mode; self-invocation on the same bean may fail to create the intended async boundary. Scheduling and asynchronous execution interaction must be traced along the real call path. See the [Spring documentation on scheduling and @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

Conversely, submitting to a worker and calling `future.get()` or `join()` to wait for completion holds the scheduler thread during the wait. That preserves "finish then pause," yet fails to release the shared fixed-delay lane causing cross-job blocking.

If you need a handoff model that still guarantees one active run and pauses after actual completion, schedule the next run explicitly from a completion signal alongside error, cancellation, and shutdown handling. Do not assume combining two annotations provides all those guarantees automatically.

## 9. Diagnose Properly Before Replacing the Scheduler

A report that "the job does not run every second" is not enough to blame CPU or thread-pool shortage. Collect the following evidence:

| Data | Purpose |
|---|---|
| Actual scheduler bean type and Spring version | Identify the implementation driving schedules |
| Job name, run ID, start and finish timestamps | Measure durations and detect cross-job impact |
| Thread name, thread state, and stack traces during slowdowns | Verify whether jobs share one fixed-delay thread |
| Network call durations, timeouts, and connection-acquire waits | Find steps holding the thread |
| Success, failure, cancellation counts, and last success timestamp | Avoid confusing "still triggering" with "still succeeding" |
| Active run counts and downstream resource usage | Assess impact before expanding concurrency |

For fixed-delay, never compare every start time against a rigid grid like `0, 1, 2, 3...`. Eligibility of the next run depends on the previous run's finish time. Extra waiting delay can be estimated as:

```text
eligible(k + 1) = finish(k) + delay
extraWait(k + 1) = start(k + 1) - eligible(k + 1)
```

If B's own duration is tiny yet `extraWait` grows alongside A's duration while both share a fixed-delay thread, that evidence matches the constraint described in this lesson. Still cross-check measurements against GC logs, machine load, and environment limits before blaming the scheduler alone.

Timeouts should be configured at the layer executing real I/O. A "job timed out" warning does not stop an in-flight HTTP request or JDBC query. Cancellation also requires cooperation and assessing partial side effects; never automatically retry a write operation whose outcome is uncertain.

## 10. Scheduler Decision Exercise

An application has three fixed-delay jobs sharing one `SimpleAsyncTaskScheduler`:

- A syncs with a partner, taking up to 25 seconds, pausing 5 seconds between runs.
- B renews an internal state, must complete steadily, and takes ~100 ms.
- C cleans up data, takes 1 second, and has no strict timing constraint.

Evaluate three options:

| Option | Assessment |
|---|---|
| Only enable virtual threads | Does not stop A from holding the logical fixed-delay lane; B can still be delayed |
| Convert everything to fixed-rate | Requires changing overlap and overload policies; does not preserve pausing after A completes |
| Use a pooled scheduler and isolate job B if needed | Preserves direct fixed-delay execution and reduces cross-impact with enough workers; still needs timeouts and resource budgets |

One viable design moves polling jobs to `ThreadPoolTaskScheduler` with a measured, bounded pool while dedicating separate capacity to B if B's latency requirement is strict. Job A still needs timeouts, retry bounds, and a policy when the partner is slow. Across multiple instances, also decide whether A or B may run on every instance or requires a single cluster-wide owner.

The selection criteria are preserving business completion timing, isolating jobs from cross-impact, and bounding resources during failures. Scheduler names or virtual threads are only part of that decision.
