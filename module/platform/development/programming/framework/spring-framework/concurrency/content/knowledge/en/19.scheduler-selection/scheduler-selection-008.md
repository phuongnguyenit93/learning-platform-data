# Separating Scheduler Pools from Worker Pools for Workload Isolation

A system can emit triggers accurately every second yet process work minutes behind. Conversely, workers can sit idle while a long task occupies the scheduler thread and delays other jobs' startup. These two failures belong to separate responsibilities: **deciding when work becomes due** and **providing resources to execute work**.

In the **Choosing a TaskScheduler** chapter of **Spring Concurrency (`SPRING_CONCURRENCY`)**, this lesson covers when to separate `TaskScheduler` from `TaskExecutor`, how to connect them, and which contracts must be redefined once scheduling only dispatches work. It connects to `@Scheduled`, `@Async`, overload control, timeouts, context propagation, and bean state; those bounds remain necessary whether workers run on platform threads or virtual threads.

## 1. Scheduler and Worker Answer Different Questions

**Scheduler** manages timing: when a task becomes due, when the next callback must fire, and whether a schedule registration is active or cancelled.

**Worker executor** manages execution: whether work is accepted, how long it waits in a queue, and how many units run concurrently.

| Component | Input | Primary Responsibility | Overload Signals to Watch |
|---|---|---|---|
| Scheduler | Timestamp, interval, or cron expression | Invoke callback when schedule is due | Late callback starts, scheduler threads held long |
| Dispatcher | Single callback invocation | Check admission conditions and submit work | Skips, coalescing, rejections, or dispatch failures |
| Worker executor | Admitted unit of work | Queue and execute task body | Deep queues, long waits, rejections, excess concurrency |
| Business resources | Queries, HTTP, CPU, shared data | Complete actual operation | Exhausted connections, slow target APIs, saturated CPU, lock contention |

A dispatcher need not be a separate framework. It can simply be an `@Scheduled` method performing a quick check and calling `executor.execute(...)`.

Separating the two components allows tuning them independently. It does not automatically increase total throughput: scheduler and workers may still share CPU, heap, connection pools, and downstream services.

## 2. Two Execution Models

### 2.1. Scheduler Executes All Work Directly

```text
Scheduler thread:
  due -> read data -> call HTTP -> write result -> method returns
```

A typical synchronous `@Scheduled` method runs all logic on its configured scheduler thread. While waiting on HTTP or JDBC, that thread stays occupied for the run's lifecycle.

Advantages of this model:

- Fewer moving parts, making start and end timestamps straightforward to track.
- Schedule contract binds directly to the method body.
- Fits brief jobs with few schedules and bounded load.

Drawbacks appear when a bounded scheduler serves multiple long jobs. One job can hold a thread for seconds while another job's callback becomes due. Adding scheduler threads reduces trigger contention here, yet simultaneously increases how many business bodies can run concurrently.

### 2.2. Scheduler Only Dispatches, Worker Runs Task Body

```text
Scheduler thread:
  due -> check -> submit -> callback returns
                    |
                    v
Worker executor:
  accept or reject -> optional queue -> process -> write result
```

The scheduler thread is released promptly as long as dispatch is short and non-blocking. Long business tasks are governed by the worker's own limits.

In exchange, callback return no longer proves task completion. From here on, the application must distinguish at minimum:

```text
Schedule due
    != task accepted
    != processing started
    != processing succeeded
```

Logging `success` right after `execute(...)` only reflects that submission did not throw under that mechanism; it does not prove business success.

## 3. When Is Separation Useful?

Consider separating when one or more of these apply:

- Many schedules exist, and some jobs have long or highly variable execution durations.
- Concurrent calls to databases or target APIs must be bounded independently of scheduled callbacks.
- CPU-bound jobs and I/O-waiting jobs need distinct executors.
- Trigger latency and execution queue wait time must be monitored separately.
- Explicit admission policies are needed: skip new runs, coalesce signals, or push into a durable queue.
- Due callbacks must still be observed even while workers are full, so overload can be recorded or skip policies applied.

Not every task needs separation. A brief, low-contention job requiring "finish previous run before pausing and starting the next" is often simpler to run directly on an appropriate scheduler.

A clear warning sign is tuning a scheduler under two conflicting goals: enlarging the pool to prevent late triggers while shrinking it to protect the database. Separation lets you express those two bounds as two separate configurations.

## 4. Timing Contracts Change Immediately Once Callbacks Only Dispatch

### 4.1. fixedDelay Measures Completion of the Scheduled Callback

Consider a direct method:

```java
@Scheduled(fixedDelay = 1_000)
public void run() {
    processBatch(); // Suppose this takes 5 seconds.
}
```

With standard synchronous execution, delay is counted after the method call returns. If a run takes 5 seconds and delay is 1 second, the next run is eligible roughly 1 second later, subject to system scheduling latency.

If changed to:

```java
@Scheduled(fixedDelay = 1_000)
public void dispatch() {
    worker.execute(this::processBatch);
}
```

the callback can return in a few milliseconds. The next delay counts from when `dispatch()` finishes, not when `processBatch()` finishes on the worker. Roughly 1 second later, the system may dispatch another run while the first is still running.

| Property | Direct Execution | Dispatching Callback |
|---|---|---|
| Work observed by schedule | Full business method body | Dispatcher method body |
| Completion point for fixedDelay | Business method returns | Dispatcher returns |
| Multiple bodies active concurrently | Depends on registrations and scheduler model | Possible unless extra controls are added |
| Exceptions directly visible to scheduler | Exceptions escaping callback | Submission errors; worker errors occur on another thread |

If the business contract is **finish processing then wait 1 second**, switching to a dispatcher alone breaks that contract. Keep direct execution or schedule the next run explicitly after the worker truly finishes. Self-rescheduling must also handle errors, shutdown, and schedule ownership.

### 4.2. fixedRate Does Not Guarantee Completion on Cadence

`fixedRate` expresses an intended scheduling cadence. It does not conjure extra CPU, workers, or connections when work runs slower than trigger rate.

When callbacks only submit, the scheduler can emit tasks steadily while the worker queue grows continuously. Anti-overlap properties of a single periodic runnable inside the underlying scheduling executor apply only to that runnable; they do not automatically stop child runnables dispatched to another executor from running concurrently.

For cron schedules, determine how the scheduler and trigger handle missed fire times. Never assume every cron tick turns into a durable business record that automatically catches up after application downtime.

### 4.3. Combining @Scheduled and @Async Needs Equal Caution

Making a scheduled method asynchronous decouples callback return time from task completion time. Overlap, exception, and admission issues remain.

When explicit per-step control is required, a dispatcher calling a named executor expresses the contract more clearly than stacking annotations without clear execution and admission boundaries.

## 5. Choosing a Policy When a New Due Tick Arrives

Before writing code, decide what "one due tick" means to the business.

| Policy | Behavior When Previous Run Is Active | Appropriate When |
|---|---|---|
| Allow overlap | Admit another run if capacity permits | Units are independent and concurrency limits are clear |
| Skip new tick | Create no additional work | A fresh scan will observe the latest state anyway |
| Coalesce signals | Remember to run once more after completion | Multiple ticks merely signal "an update may be needed" |
| Bounded queueing | Hold limited due ticks in memory | Short waits are acceptable and loss on crash is tolerable |
| Durable recording | Persist work unit in durable store or queue | Every business tick must be tracked and recovered |

**Skip new tick** differs from **coalesce signals**. Skipping stores no promise of a follow-up run. Coalescing typically requires a "pending run exists" flag and logic ensuring that pending state executes after the active run finishes.

If each tick represents a distinct reconciliation period, an in-memory `Runnable` queue may be insufficient. Carry the period identifier, state, and business-level deduplication lock; the scheduler then detects or creates periods to process.

## 6. Spring Configuration with Separate Scheduler and Worker

The following example uses platform threads and separates the two beans explicitly:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.SchedulingConfigurer;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.scheduling.config.ScheduledTaskRegistrar;

@Configuration
@EnableScheduling
public class JobExecutionConfiguration implements SchedulingConfigurer {
    @Bean
    public ThreadPoolTaskScheduler triggerScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("trigger-");
        return scheduler;
    }

    @Bean("jobWorkerExecutor")
    public ThreadPoolTaskExecutor jobWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("job-worker-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }

    @Override
    public void configureTasks(ScheduledTaskRegistrar registrar) {
        registrar.setScheduler(triggerScheduler());
    }
}
```

The values 2, 4, and 8 merely illustrate separating configurations. Tune them using real processing durations, arrival rates, downstream limits, and latency requirements.

Here, `SchedulingConfigurer` explicitly assigns the scheduler used for task registrations. `@Bean` methods here are Spring-managed, including initialization and destruction across the application lifecycle. Manual `initialize()` calls are unnecessary inside these bean definitions.

Do not treat scheduler pool size as an admission bound for business execution: callbacks can submit many tasks to workers over time. Likewise, worker queues must be bounded with a saturation policy. Configuring a huge queue only shifts overload symptoms from exceptions to wait times and memory pressure.

## 7. Illustrative Dispatcher: At Most One In-Flight Run per JVM

Assume `ReconciliationService` is a Spring bean providing `runOneBatch()`. That method performs a full reconciliation run synchronously: returning only after the run succeeds or fails.

Chosen policy for this example:

- If a run is already queued or executing, skip the new tick.
- If the worker rejects submission, release the admission flag and record the submission failure.
- If business execution fails, log the error on the worker and release the flag when the task body exits.
- Skipped ticks are not stored for catch-up.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ReconciliationDispatcher {
    private static final Logger LOG =
            Logger.getLogger(ReconciliationDispatcher.class.getName());

    private final AtomicBoolean inFlight = new AtomicBoolean(false);
    private final TaskExecutor worker;
    private final ReconciliationService service;

    public ReconciliationDispatcher(
            @Qualifier("jobWorkerExecutor") TaskExecutor worker,
            ReconciliationService service) {
        this.worker = worker;
        this.service = service;
    }

    @Scheduled(fixedDelayString = "${jobs.reconcile.tick-ms:1000}")
    public void tick() {
        if (!inFlight.compareAndSet(false, true)) {
            // In production: increment skipped_already_in_flight counter.
            return;
        }

        try {
            worker.execute(this::runOnWorker);
        } catch (TaskRejectedException ex) {
            inFlight.set(false);
            // In production: increment rejected counter.
            LOG.log(Level.WARNING, "Worker rejected reconciliation run", ex);
        } catch (RuntimeException ex) {
            inFlight.set(false);
            // Submission failure beyond expected rejection.
            throw ex;
        }
    }

    private void runOnWorker() {
        try {
            service.runOneBatch();
            // Record completed_success only at this point.
        } catch (Exception ex) {
            // In production: increment failed counter and apply retry policy.
            LOG.log(Level.SEVERE, "Reconciliation run failed", ex);
        } finally {
            inFlight.set(false);
        }
    }
}
```

`AtomicBoolean` is required because both scheduler and worker access this state. `compareAndSet(false, true)` acquires the slot before submission; separate check-then-set operations would allow concurrent invocations to admit the same run.

Naming it `inFlight` encompasses queue time too. Even before a worker starts executing, the slot is held so subsequent ticks do not pile up more runs of the same job.

### Limitations of This Example

This enforces **local control on one dispatcher instance within one JVM**. It creates no shared lock across replicas. Each replica can see `inFlight = false` locally and run reconciliation simultaneously.

Additionally:

- If `runOneBatch()` spawns async work and returns immediately, the flag clears too early. The service's synchronous contract is essential to this example.
- If the JVM crashes, both the flag and queued tasks are lost.
- If an admitted task is evicted from the queue before starting, the `finally` block inside its body never executes. Cancellation, shutdown, or task-management logic must account for releasing state in that case.
- If work hangs forever, the flag stays true permanently. Place timeouts on blocking operations and monitor long-running tasks.
- If a serious `Error` occurs outside `Exception`, `finally` still clears the flag as execution unwinds through it; that does not turn a fatal error into a successful outcome.

A system needing crash recovery and multi-instance exclusivity typically needs persistent job-state records in shared storage, proper claiming mechanics, and idempotent business operations. Time-bounded distributed leases must also handle a slow prior owner continuing past lease expiry.

## 8. Two Ways Worker Load Accidentally Reconnects to the Scheduler

### 8.1. CallerRunsPolicy Can Force the Scheduler to Run Task Bodies

If the worker uses `CallerRunsPolicy`, under overload the thread calling submission can end up running the task itself as permitted by the policy.

In this architecture, the calling thread is the scheduler thread:

```text
Workers full
  -> scheduler calls execute(...)
  -> rejection policy runs task directly on scheduler
  -> scheduler thread is held by business JDBC/HTTP/CPU work
```

That mechanism can serve as backpressure in other designs. Yet it breaks the "callbacks always return fast" assumption when pool separation is meant to keep schedules punctual.

The example above chooses `AbortPolicy` so overload surfaces explicitly as a submission failure. The system must record and handle that rejection rather than mistaking rejection for a completed run.

### 8.2. Blocking During Admission Also Holds the Scheduler Thread

A dispatcher can still block without `CallerRunsPolicy`, for instance:

- Calling `put()` on a full blocking queue.
- Calling `semaphore.acquire()` when no permits remain.
- Waiting on `future.get()` or `join()` right after submission.
- Making long database or HTTP calls to check admission conditions.

When fast callbacks are required, bound the duration of admission checks too. Use non-blocking try-acquire or bounded waits followed by a skip or reject policy. Whether to skip or wait must follow the business meaning of a tick.

## 9. Calculate Worker Capacity Independently of Trigger Cadence

Suppose a new work unit arrives every 1 second, each takes an average of 8 seconds on a worker, and the system allows 4 independent runs concurrently.

A basic model shows:

```text
Arrival rate:        1 task/second
Worker capacity:     4 / 8 = 0.5 tasks/second
Backlog growth:      ~0.5 tasks/second
```

These numbers assume stable processing time under concurrency. In practice, connection contention, CPU saturation, or API quotas can push capacity even lower.

Raising scheduler threads from 2 to 10 does not change worker capacity math. Enlarging the queue from 8 to 800 delays rejections while accumulating stale backlog, without fixing the throughput mismatch.

Sound remedies depend on the contract:

- Reduce generated work or widen the schedule interval.
- Reduce processing time per unit.
- Increase concurrency only if downstream resources have headroom.
- Skip or coalesce ticks when only latest-state refresh is needed.
- Persist backlog durably when every unit must run and delayed completion is acceptable.

With an at-most-one-in-flight policy like the dispatcher example, new ticks are skipped while a run is active. In that case, there is no guarantee of one execution per tick. A `skipped` metric must expose this rather than hiding it under a "scheduler still firing normally" metric.

## 10. Exceptions, Timeouts, and Retries Belong to Distinct Stages

### 10.1. Separate Admission Errors from Execution Errors

Two distinct error paths exist:

```text
Admission error:
  scheduler -> dispatcher -> submit rejected

Execution error:
  submit succeeded -> worker executes -> business code throws exception
```

A `try/catch` around `worker.execute(...)` will not catch exceptions thrown later on the worker. Conversely, a `try/catch` inside the task body cannot handle tasks never accepted by the executor.

When using `submit(...)` and holding a `Future`, execution exceptions surface through the future result. If nobody inspects that future, failures can pass unnoticed. Decide explicitly who owns outcome observation: a task wrapper, a job manager, or a completion callback.

### 10.2. Timeout Does Not Mean Task Execution Stopped

A timeout timer can conclude a run exceeded its budget while underlying JDBC or HTTP calls keep running if no cooperative stop mechanism exists.

Never clear `inFlight` simply because a timeout expired while the task body is still running. The next tick could start a second run and create unintended overlap. Keep four states separate:

- Marking the outcome timed out.
- Requesting cancellation or interrupt.
- Underlying I/O actually finishing.
- Releasing connections, locks, and the admission slot.

Configure timeouts on clients, transactions, and resource operations appropriately. Interruption is cooperative; responsiveness depends on code and libraries.

### 10.3. Retries Also Add Load

If each failed tick triggers multiple retries while new ticks keep arriving steadily, workers can be flooded by both fresh work and retries.

Retries need bounded attempt counts, backoff intervals, retryable-error filters, and duplicate prevention. Never place long `sleep()` loops inside a scheduler callback to wait between retries. If an attempt may have caused external side effects before failing, evaluate idempotency before retrying.

## 11. Context and Resources Do Not Follow Task Handoff Automatically

When a dispatcher hands work to a worker, the thread changes. Thread-bound state such as MDC, security context, or transactions does not automatically carry over with the intended semantics.

Periodic tasks rarely have an active HTTP request. Create explicit per-run context instead, such as:

- Job name and run execution ID.
- Intended business period timestamp, if applicable.
- Accepted, started, and finished timestamps.
- Partition or tenant metadata passed explicitly as data.

When using `TaskDecorator` or context propagation, clear context in `finally` after execution finishes so reused workers do not leak prior run data. Never copy every `ThreadLocal` blindly without verifying its validity on a worker thread.

Business transactions should establish clear boundaries on services invoked by workers through an appropriate Spring proxy. Opening a transaction inside the dispatcher callback before submitting work does not enroll the worker thread in that transaction.

With virtual threads, scheduling can support more waiting tasks at lower thread cost. Yet connection limits, CPU capacity, quotas, and per-job concurrency bounds still must be modeled. Separating the two load types is an architectural decision about responsibilities and limits, not merely a choice of thread type.

## 12. Observe Four Timestamps Separately

Distinguish these timestamps when schedule observability matters:

```text
T_due       : scheduled target trigger time
T_callback  : dispatcher actually begins
T_start     : business body actually starts on worker
T_end       : business body actually finishes
```

These yield distinct metrics:

| Measurement | Meaning | Typically Reveals |
|---|---|---|
| `T_callback - T_due` | Trigger delay | Scheduler starvation, JVM pauses, CPU contention |
| `T_start - submit time` | Worker queue wait | Long worker queue or busy workers |
| `T_end - T_start` | Execution duration | Slow business logic, database, HTTP, CPU, or locks |
| `T_end - T_due` | End-to-end completion lag vs. target schedule | Overall impact on business SLA |

`@Scheduled` does not automatically supply all these timestamps to business code. Measuring `T_due` accurately requires tracking or recording expected trigger time in scheduling logic or job-period metadata. Never record callback start time and label it `T_due`, as doing so hides trigger delay completely.

Beyond timings, maintain counters and gauges:

- Observed due ticks.
- Accepted, rejected, skipped-while-in-flight, and cancelled tasks.
- Succeeded, failed, and timed-out runs.
- Active workers, queue depth, and age of the oldest queued task.
- CPU usage, connection pool usage, and downstream error rates.

Metrics and logs should include job names, yet never use unbounded per-run IDs as metric tag values. Put granular run IDs in logs and traces instead.

## 13. Shutdown Also Requires Two Phases

During application shutdown, separate **stopping new triggers** from **finishing admitted work**.

A deliberate shutdown flow typically follows:

1. Stop schedule emitters or close the admission gate for new runs.
2. Decide whether tasks still in the queue are drained, cancelled, or marked for recovery.
3. Give running tasks a bounded window to finish or respond to stop signals.
4. Record unfinished runs according to the system's state-persistence model.

Merely setting a shutdown timeout on the worker executor does not prove this sequence is coordinated across all beans. Verify bean lifecycles, dependencies, and actual application configuration.

During shutdown, submissions can be rejected because the executor no longer accepts work, even if queues never filled under normal operation. Rejection paths must still work cleanly. In-memory queues also do not become durable merely because graceful shutdown is configured; processes can still terminate unexpectedly.

## 14. Common Design Mistakes

| Design | Consequence | Corrective Direction |
|---|---|---|
| Separate worker yet call `join()` inside callback | Scheduler thread remains blocked until completion | Intentionally use direct execution or async completion with clear outcome ownership |
| Unbounded queue to avoid rejections | Unchecked backlog and latency growth | Bound queue, track task age, define admission policy |
| Use CallerRuns while assuming scheduler stays free | Business body falls back onto scheduler thread | Choose a rejection policy aligned with isolation goals |
| Log success right after submission | Reports success before business work runs | Distinguish accepted, started, and completed |
| Move fixedDelay to dispatcher without overlap checks | Multiple runs mutate same data concurrently | Redefine contract and add concurrency controls |
| Use plain boolean for in-flight check | Data races and visibility bugs across threads | Use atomic primitives or proper synchronization |
| Treat AtomicBoolean as a cluster lock | Every replica still runs concurrently | Use shared coordination when required by business rules |
| Clear flag on timeout while task still runs | New run overlaps with old run | Tie flag release to actual completion and cancellation |
| Enlarge scheduler to fix long worker queue | Misses actual bottleneck | Measure workers and downstream capacity before raising load |

## 15. Self-Check on Architectural Decisions

**A job takes 20 seconds, ticks every second, and only needs to scan the latest state.** Keep at most one active run and skip ticks meanwhile. Accept that 20 catch-up runs will not occur afterward.

**Every 5 minutes a distinct period must be processed, with zero missed periods across restarts.** Ticks must tie into persisted period records with detection for incomplete periods. An in-process scheduler and in-memory queue cannot uphold that requirement.

**Multiple schedules fire late while workers sit idle.** Check whether callbacks are running business logic, waiting on locks/futures, or being forced to run tasks by a rejection policy. Do not just add workers when the bottleneck sits on the scheduler lane.

**Callbacks fire on time, yet completion times fall further and further behind.** Compare arrival rate against worker throughput, queue waits, and downstream health. Punctual callbacks do not prove the system keeps up with the work.

Separating scheduler from worker pays off when it clarifies two bounds and two lifecycles. A complete design also specifies which ticks are admitted, which tasks may run together, where errors are observed, and what happens when admission capacity runs out.
