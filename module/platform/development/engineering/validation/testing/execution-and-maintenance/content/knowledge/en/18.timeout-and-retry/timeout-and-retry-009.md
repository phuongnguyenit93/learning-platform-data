# Setting Execution Budgets So Hung Tests Do Not Hold Resources Indefinitely

A hung test can hold threads, database connections, browsers, containers, ports, and CI workers without making progress. Relying solely on individual HTTP request timeouts leaves deadlocked test code or never-completing futures occupying runners forever. Setting timeouts only at the CI job level can kill an entire suite without revealing which test caused the hang and without leaving time to collect evidence.

Execution budgets must be layered across individual operations, tests, test classes/suites, worker processes, and CI jobs. Each layer needs its own time limits, resource caps, and stop mechanisms. When a layer exhausts its budget, it must cancel child work, release resources within a bounded cleanup window, and capture diagnostics before the process is forcibly terminated.

## 1. What Is an Execution Budget?

An execution budget is a predefined cap on the time and resources a unit of testing is allowed to consume. Budgets tell test runners when to stop waiting, when to cancel tasks, and when to terminate hung processes.

A comprehensive budget typically covers:

- **Time:** timeouts for operations, test methods, classes/suites, workers, and CI jobs.
- **CPU:** concurrency limits, worker counts, and allowable CPU usage.
- **Memory:** heap/process/container memory limits and near-exhaustion handling.
- **Threads/tasks:** allowed threads, executor queues, and background tasks.
- **Network:** connection pools, sockets, ports, and network wait times.
- **Database:** connection pools, transaction lifetimes, lock waits, and query timeouts.
- **Storage:** temp file sizes, browser profiles, reports, and artifacts.
- **Cleanup:** time reserved to close resources, save evidence, and reclaim environments.

Timeouts are only one slice of the budget. A test finishing in 10 seconds that leaks 500 connections or gigabytes of temporary files can still break subsequent tests.

## 2. Layering Budgets Across Execution Levels

A test suite spans multiple execution levels. Lower-level timeouts should be short enough to localize errors; higher-level timeouts must be wide enough for setup, test execution, evidence collection, and cleanup.

```text
CI job deadline
  |
  +-- Provision / setup budget
  |
  +-- Test worker process budget
  |     |
  |     +-- Test suite / class budget
  |     |      |
  |     |      +-- Test method budget
  |     |      |      |
  |     |      |      +-- HTTP / DB / browser operation timeout
  |     |      |      +-- Condition-wait deadline
  |     |      |
  |     |      +-- Per-test cleanup budget
  |     |
  |     +-- Worker shutdown / diagnostics budget
  |
  +-- Final evidence upload and environment cleanup
```

Illustrative budget for a test job:

| Layer | Example budget | Purpose |
|---|---:|---|
| Single HTTP call | 5 seconds | Bound one service call. |
| Single condition wait | 20 seconds | Wait for a job or event to complete. |
| Single test method | 35 seconds | Cover setup, action, wait, assertion, and teardown. |
| Single test class | 3 minutes | Prevent a multi-test class from holding a worker too long. |
| Single worker process | 12 minutes | Bound the test process and its owned resources. |
| CI job | 20 minutes | Cover provisioning, all workers, reporting, and cleanup. |

Numbers are illustrative only. Real values depend on normal latency, SLAs/SLOs, CI variance, test counts, concurrency, and cleanup durations.

### 2.1. Relationship Between Deadlines

A sound configuration usually ensures:

\[
T_{operation} \leq T_{test} < T_{worker} < T_{job}
\]

Here \(T_{operation}\) is an operation timeout; \(T_{test}\) is the test deadline; \(T_{worker}\) is the worker/process deadline; \(T_{job}\) is the CI job deadline. For condition waits, the deadline must fit inside the test budget, and each poll request timeout must fit inside remaining condition-wait time.

Do not simply sum test timeouts to derive a CI job timeout when suites run in parallel. Wall-clock duration depends on worker counts, contention, setup, retries, and shared resources. Measure real suite runtime at your target concurrency and add margins for evidence and cleanup.

### 2.2. Reserving Time for Cleanup

Never let a test consume the worker's entire deadline. If a test method is allowed 30 seconds and the test runner timeout is also 30 seconds, the runner may kill the process before `@AfterEach` or fixture teardown closes browsers, connections, and containers.

Structure the budget as:

\[
T_{test} = T_{work} + T_{diagnostics} + T_{cleanup}
\]

For instance, within 35 seconds you might allocate at most 27 seconds to main work, 3 seconds to gathering diagnostics, and 5 seconds to cleanup. This is an internal budget; hard worker timeouts must be larger so final steps can execute.

## 3. Soft Timeouts vs. Hard Timeouts

Distinguish two limit types:

- **Soft timeout:** signals that work exceeded expected time, requests a stop or emits interrupt/cancellation, and allows cleanup to run.
- **Hard timeout:** the final boundary; when expired, the runner or OS forcibly terminates the thread/process/container.

Soft timeouts work well when code cooperates with stopping. Hard timeouts are required when code deadlocks, ignores interrupts, or blocks inside native calls. Avoid hard-killing immediately upon crossing a time limit, as that forfeits reports, thread dumps, and cleanup.

```text
Test starts
   |
   v
Running within work budget
   |
   | Soft deadline expires
   v
Request cancellation / interrupt
   |
   +--> Work stops and cleanup finishes --> Record timeout outcome
   |
   +--> Fails to stop within grace period
              |
              v
       Collect thread dumps / logs
              |
              v
       Hard deadline expires
              |
              v
       Terminate worker process/container
```

Soft timeouts do not guarantee work stopped. Hard timeouts do not guarantee cleanup code ran. Systems need both, paired with out-of-process resource reclamation.

## 4. Thread Timeouts Differ from Process Timeouts

In Java, interruption is a request asking a thread to stop, not a command forcibly killing it. A thread stops promptly only if waiting in an interruptible API or polling interrupt status regularly.

Cooperative cancellation example:

```java
void processItems(List<Item> items) throws InterruptedException {
    for (Item item : items) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Test work was cancelled");
        }
        process(item);
    }
}
```

If `process(item)` calls a hanging library that ignores interrupts, the loop cannot break itself. `Future.cancel(true)` likewise only sends an interrupt to the running thread; it cannot forcibly stop uncooperative code.

### 4.1. Using `Future` with Bounded Timeouts

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

void runWithBudget() throws ExecutionException, InterruptedException {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Future<Result> future = executor.submit(this::runOperation);

    try {
        Result result = future.get(5, TimeUnit.SECONDS);
        verify(result);
    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new AssertionError("Operation exceeded 5 seconds", timeout);
    } finally {
        executor.shutdownNow();
        try {
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                // Worker still alive; log diagnostics and let process-level
                // watchdog handle it if it cannot terminate safely.
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
```

This illustrates a `Future` timeout, not a hard kill. If the task ignores interrupts, the executor may fail to terminate. In test runners, executors must belong to tracked fixtures; never spawn fresh thread pools per retry without reclamation.

### 4.2. Never Use `Thread.stop()`

Never use `Thread.stop()` to terminate hung tests. It is unsafe because it can halt threads mid-object-mutation or while holding locks, corrupting process state. Use cooperative cancellation; if code cannot be controlled, isolate work in a separate process and kill that process upon hard-deadline expiration.

### 4.3. `assertTimeoutPreemptively` and `ThreadLocal`

JUnit provides `assertTimeout` and `assertTimeoutPreemptively`. Preemptive timeouts run the executable on a separate thread so they can return early before the executable finishes. This can disrupt `ThreadLocal`, transaction context, security context, or framework request context.

For Spring/JPA tests or thread-bound transactions, evaluate these side effects before using preemptive timeouts. Neither `@Timeout` nor assertion timeouts replace a process watchdog if code ignores interrupts.

## 5. Setting Timeouts for Test Methods and Lifecycle

JUnit Jupiter supports `@Timeout` at method or class level:

```java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class PaymentFlowTest {
    @Test
    @Timeout(value = 20, unit = TimeUnit.SECONDS)
    void completesPaymentFlow() {
        // Arrange, act and assert.
    }
}
```

Default timeouts can be set by test category via JUnit configuration parameters, with controlled overrides for special tests. Never set default timeouts so low that valid tests routinely abort in CI.

### 5.1. Timeouts Do Not Clean Up All Resources Automatically

When a timeout triggers, the runner may interrupt the test thread. However, cleanup runs properly only if the fixture/framework retains control and teardown does not block. Teardown itself needs a dedicated timeout or protection by a process-level deadline.

Resources to register immediately upon creation:

- Browser contexts and WebDriver sessions.
- HTTP response bodies and streaming responses.
- JDBC connections, transactions, and statements.
- Executors, scheduled tasks, and background threads.
- Containers, temporary directories, file handles, and port leases.
- Queue subscriptions, message consumers, and webhook receivers.

Registering cleanup immediately upon allocation minimizes leaks when subsequent setup steps fail.

### 5.2. Teardown Must Be Bounded

Never let `@AfterEach` wait indefinitely while closing browsers, stopping containers, or joining threads. Every cleanup step needs an appropriate timeout. If cleanup fails to finish, record resource IDs and hand off to out-of-process worker/job cleanup.

## 6. Timeouts at the Test Suite and Worker Process Level

A test method can exit while the worker process still holds background threads or native resources. Worker processes need their own deadlines to protect the suite and allow runners to reclaim all process-owned resources.

### 6.1. Forking Processes to Isolate Tests

Running tests in dedicated forked JVMs allows a process-level watchdog to kill the entire JVM if threads hang. It also bounds static state, system properties, and singletons to the process lifetime.

The trade-off is extra JVM startup, framework warm-up, and container/browser provisioning time. You can reuse forks across a batch of tests and recycle after a fixed number of classes, weighing speed against state-leakage risk.

### 6.2. Maven Surefire / Failsafe

Maven Surefire/Failsafe provides configuration options to manage forked JVMs and process timeouts depending on plugin version. When forking is enabled, define:

- Timeouts for test methods/frameworks.
- Grace time waiting for forked JVMs to exit normally.
- Hard timeouts to kill hung forks.
- Concurrent fork count and per-fork resource limits.

Illustrative configuration showing common Surefire parameters; check your exact plugin version since names, defaults, and support vary:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.x.y</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <forkedProcessTimeoutInSeconds>300</forkedProcessTimeoutInSeconds>
        <forkedProcessExitTimeoutInSeconds>20</forkedProcessExitTimeoutInSeconds>
    </configuration>
</plugin>
```

`forkedProcessTimeoutInSeconds` limits how long a forked process may run; `forkedProcessExitTimeoutInSeconds` bounds waiting for the process to exit after a shutdown request per plugin semantics. This protects the worker layer; in-test timeouts are still needed to pinpoint which test method hung.

### 6.3. Gradle Test Workers

Gradle executes tests in worker JVMs. You can manage concurrency and worker lifecycles via test task settings like `maxParallelForks` and `forkEvery`. `maxParallelForks` caps concurrent workers; `forkEvery` recycles workers after a set number of test classes.

```kotlin
tasks.test {
    maxParallelForks = 2
    forkEvery = 50
}
```

This is not a hard timeout for a hung test. Configure timeouts in the test framework alongside CI/build-runner time limits or a suitable process watchdog. Do not mistake worker recycling for a timeout; `forkEvery` will not terminate a test running forever.

## 7. Resource Budgets Beyond Time

Hung tests often hold resources simultaneously. Tracking only time can still let runners exhaust memory, file descriptors, or database connections before timeouts trigger.

### 7.1. CPU and Concurrency

Maximum workers should reflect CPU, memory, and shared downstream pools. Raising concurrency speeds up suites yet increases contention on databases, browsers, mock servers, and test services.

Cap concurrency using worker counts, thread pool sizes, or semaphores on exclusive resources. Do not scale workers blindly by CPU core count if every test launches heavy browsers and database containers.

### 7.2. Memory and Heap

Size heap and process memory appropriately per worker. Monitor heap usage, GC pauses, native memory, and container memory. One OOM worker can fail every test sharing that process; split suites into smaller processes when tighter isolation is needed.

Do not endlessly raise heap sizes to hide memory leaks. If memory climbs across tests, inspect static caches, retained browser contexts, unclosed response bodies, and unreleased fixture objects.

### 7.3. Threads and Executors

Each test must terminate background tasks and executors it spawned. Use bounded thread pools and bounded queues; avoid spawning unbounded threads during retries or polling. Log active thread counts and thread names to spot leaks.

### 7.4. Connections and Database Locks

Enforce connection pool limits, query timeouts, transaction timeouts, and lock wait timeouts per DBMS. On test timeout, roll back transactions and close connections. If connections remain held by unstopped threads, process termination and server-side idle/statement timeouts act as final safeguards.

### 7.5. Files, Ports, and Containers

Cap temporary directory and artifact sizes; name paths by run/worker ID. Allocate ports dynamically or via leases and reclaim them when tests end. Tag containers with run IDs so cleanup jobs find exact resources without deleting another worker's containers.

## 8. Managing Resources with Leases and Ownership

When multiple workers share accounts, browser grid slots, database schemas, or environments, every mutable resource needs an explicit owner.

Leases should include:

- Resource ID and resource type.
- Owning run ID, worker ID, and test ID.
- Grant timestamp and lease expiry.
- Heartbeat/renewal for longer work.
- Reclamation rules when the owner disconnects or crashes.
- Cleanup status and reclamation evidence.

TTLs and lease expiry reclaim abandoned resources after crashes. Yet TTLs do not replace normal cleanup; overly short TTLs can revoke resources still actively in use. Renewals must have total caps and heartbeats tied to real progress rather than just an alive timer thread.

Never run cleanup scripts deleting all old resources solely by age without verifying ownership. Cleanup must filter by labels/run IDs and support dry-runs or audit logs when touching shared environments.

## 9. Retries Must Fit Inside the Execution Budget

Retries must never create a fresh unbounded budget on every attempt. Total time across initial attempts, backoff, retries, diagnostics, and cleanup must stay inside the test/worker deadline.

Example:

| Component | Example budget |
|---|---:|
| Attempt 1 | 3 seconds |
| Backoff 1 | 0.5 seconds |
| Attempt 2 | 3 seconds |
| Backoff 2 | 1 second |
| Attempt 3 | 3 seconds |
| Diagnostics and cleanup | 2.5 seconds |
| Total | 13 seconds |

With a 15-second test deadline, you cannot add a 5-second retry and honor the cap. As the deadline nears, stop retrying and return the latest error with attempt history.

### 9.1. Do Not Infinitely Retry Hung Tests in the Same Process

If a test hangs due to a deadlock or leaked global state, re-running inside the same worker compounds the problem. Cancel the test, capture diagnostics, and recycle the worker process before retrying.

### 9.2. Retries Must Not Double Side Effects

If a test sent a data-creation command and timed out awaiting the response, retrying can produce duplicate records. Use idempotency keys or reconcile by business key before resending. Cleanup of prior attempts must know which resources were created.

### 9.3. Record Attempts and Retry Reasons

Reports must capture test ID, attempt number, timeout phase, elapsed time, prior error, and retry decision. Never collapse attempts into a single pass hiding an initial hang; retry passes still signal flakiness requiring tracking.

## 10. Watchdogs and Handling Hung Tests

A watchdog monitors deadlines and triggers termination when tests or workers exceed budgets. Watchdogs can live in the test framework, build tool, process supervisor, or CI platform.

A sound watchdog workflow:

1. Record test/worker start and deadline.
2. Monitor heartbeats or progress indicators.
3. When the soft deadline expires, send cancellation/interrupt.
4. Wait through a bounded cleanup grace period.
5. If still running, capture thread dumps, process metrics, and logs.
6. When the hard deadline expires, terminate the worker process/container.
7. Run out-of-process cleanup by run ID/ownership.

Heartbeats should update only upon meaningful progress or checkpoints. A deadlocked thread can still have another timer thread emitting heartbeats; combine heartbeats with absolute deadlines and resource checks rather than trusting heartbeats alone.

### 10.1. Thread Dumps Before Hard Kill

On the JVM, thread dumps expose held locks, monitor waits, blocked socket reads, or tight loops. Taking a few dumps spaced slightly apart separates deadlocks from slow processing.

Diagnostic commands where permitted:

```bash
jcmd <pid> Thread.print
```

Or:

```bash
jstack <pid>
```

Run commands on the target host/container with proper process permissions. Scrub tokens or sensitive CLI arguments from artifacts. Tag dumps with worker ID, PID, test ID, and timestamp.

### 10.2. Gathering Evidence Before Terminating Processes

Time permitting, save:

- Currently running test and active stack traces.
- Thread dumps and deadlock reports.
- CPU, memory, heap/GC, and container metrics.
- Connection pool counts, active transactions, and lock waits.
- Redacted browser screenshots/traces or request journals.
- Job ID, correlation ID, attempt number, and last observation.
- List of owned resources needing cleanup under the run ID.

Bound collection size and duration. Diagnostics must never push workers indefinitely past hard deadlines.

### 10.3. Hard Kill Is the Last Resort

Forced process termination can bypass `finally`, shutdown hooks, and fixture teardown. After hard kills, run out-of-process cleanup: container runtimes, database lease managers, browser grids, temp-directory janitors, and credential revokers. Never assume JVM cleanup code runs when a process is killed.

## 11. Configuring Budgets in CI/CD

The CI job timeout is the final outer safeguard. It must allow setup, worker runs, evidence gathering, and cleanup, yet remain bounded so hung runs do not tie up runners forever.

GitHub Actions example:

```yaml
jobs:
  integration-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Run integration tests
        run: ./mvnw -B verify
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: target/surefire-reports/
```

`timeout-minutes` bounds the job; `if: always()` lets report upload run after test failure/timeout whenever the runner can still execute steps. If the platform hard-kills the job, later steps may not run; pair critical runs with log/artifact streaming and out-of-job cleanup.

### 11.1. Splitting Suites into Focused Jobs

Split unit, integration, browser, and stress tests into separate jobs when their resource profiles differ. Browser tests need higher memory and startup overhead; integration tests require databases/services; stress tests need isolated environments. One global timeout across everything tends to be too loose for light suites and too tight for heavy ones.

### 11.2. Concurrency Must Fit Within Resource Budgets

If each worker needs 1 GB of memory and 2 DB connections, running 12 workers on an 8 GB runner risks OOMs or pool exhaustion. Estimate:

\[
Workers_{max} \leq \min\left(
\frac{Memory_{available}}{Memory_{per\ worker}},
\frac{DBConnections_{available}}{Connections_{per\ worker}},
\frac{CPU_{cores\ available}}{CPU_{cores\ per\ worker}}
\right)
\]

This is a planning estimate; reserve headroom for the OS, build daemons, browsers, and helper services. Measure actual resource usage on target runners before raising worker counts.

### 11.3. Cleanup Even When Jobs Are Cancelled

Tag containers, schemas, account leases, and temp files with labels/run IDs. Run janitor jobs or TTL sweepers to reclaim resources from killed jobs. Janitors must verify ownership/expiry and avoid touching active jobs' resources.

## 12. Diagnosing and Classifying Hung Tests

| Symptom | Possible causes | Evidence to inspect |
|---|---|---|
| High sustained CPU, no new logs | Busy loop, unbounded retries, or heavy serialization. | Thread dumps, CPU profiles, attempt counters. |
| Low CPU, threads in `WAITING` | Uncompleted future/latch or logical deadlock. | Thread dumps, lock owners, task lifecycles. |
| Threads in `BLOCKED` | Waiting on monitor/lock held by another thread. | Deadlock reports and lock-owner stacks. |
| Threads stuck in socket read | Remote service or network not replying. | HTTP phase, read timeouts, server traces. |
| Worker out of memory | Leak, unbounded queue, unclosed browser context, or cache bloat. | Heap/GC/container memory metrics. |
| Database pool exhausted | Unclosed connections/transactions or hung queries. | Pool metrics, active transactions, lock waits. |
| Passes alone, hangs in suite | Global state, resource contention, or cleanup races. | Worker/thread dumps, shared resource ownership. |
| Job killed yet containers persist | Cleanup relied on dead in-process teardown. | Container labels, run IDs, janitor logs. |
| Retries push suite past expectations | Per-attempt timeouts detached from total deadline. | Attempt timelines and retry budgets. |

During analysis, determine which phase the test is stuck in, which thread/process holds resources, and which deadline expired. Never simply bump timeouts without knowing what the thread is waiting on.

## 13. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Alternative |
|---|---|---|
| Only having a CI job timeout | Long delay before identifying the hung test. | Layer timeouts from operations to tests/workers/jobs. |
| Setting test timeout equal to worker timeout | Leaves zero room for teardown and diagnostics. | Separate work, diagnostics, and cleanup grace. |
| Relying solely on thread interrupts as hard kills | Uncooperative threads keep holding resources. | Process isolation and hard deadlines. |
| Using `Thread.stop()` | Corrupts process state and locks. | Cooperative cancellation or killing isolated processes. |
| Retrying inside the same worker after deadlock | State and resource leaks accumulate. | Capture dumps, recycle worker, then retry. |
| Scaling concurrency without memory/DB math | OOMs, pool exhaustion, and slower runs. | Resource budgets and admission control. |
| Cleaning up all resources purely by age | May delete resources of live runs. | Verified ownership, leases, run IDs, and expiry checks. |
| Unbounded teardown waits | Test failed yet worker refuses to exit. | Cleanup timeouts and external janitors. |
| Skipping evidence capture before hard kill | Loses stack traces and root causes. | Watchdog captures diagnostics in grace period. |

## 14. Example Execution Budget for a Test Worker

Suppose one worker runs up to 20 integration tests, each calling APIs and databases and using a browser context when needed.

Illustrative budget:

| Component | Limit |
|---|---:|
| Worker and dependency setup | 30 seconds |
| Single HTTP operation | 5 seconds |
| Single condition wait | 20 seconds |
| Single test method | 35 seconds |
| Per-test cleanup | 5 seconds |
| Worker suite | 10 minutes |
| Soft shutdown grace | 10 seconds |
| Diagnostics grace | 5 seconds |
| Hard worker deadline | 11 minutes |

The worker has 10 minutes to run the suite, then 10 seconds for stop requests and cleanup, plus up to 5 seconds for diagnostics before hard termination. The CI job adds time for provisioning, launching workers, uploading reports, and environment teardown. With parallel workers, base the job timeout on measured wall-clock runtime of the worker group rather than summing individual test times linearly.

During execution, the runner monitors thread counts, active DB connections, memory, browser contexts, and containers. Every resource carries worker/run IDs. When a test method exceeds its soft deadline, the runner interrupts the task and logs the test ID. If the worker fails to exit within the grace period, the watchdog grabs thread dumps and terminates the worker process. The janitor reclaims containers/schemas/browser sessions owned by the dead worker.

This forms a complete safety chain: test timeouts pinpoint failures, worker deadlines protect processes, CI deadlines protect runners, and out-of-process cleanup reclaims anything left behind.

## 15. Execution Budget Review Checklist

### Timing and Cancellation

- [ ] Timeouts exist for operations, test methods, suites/workers, and CI jobs.
- [ ] Outer timeouts leave enough margin for setup, evidence, and cleanup.
- [ ] Soft timeouts, cleanup grace, and hard timeouts are distinct.
- [ ] Cancellation/interrupts are handled cooperatively and never swallowed.
- [ ] Uninterruptible tasks run isolated in terminable processes.
- [ ] Retries fit inside total deadlines without duplicating side effects.

### Resources

- [ ] Worker concurrency matches CPU, memory, and dependency pools.
- [ ] Thread pools and queues are bounded.
- [ ] HTTP responses, DB connections, transactions, and browser sessions close reliably.
- [ ] Containers, schemas, ports, files, and accounts carry owner/run IDs.
- [ ] Leases/TTLs have safe renewal and reclamation mechanics.
- [ ] Cleanup has bounded timeouts and an external janitor for killed processes.

### Watchdogs and Diagnostics

- [ ] Watchdogs track deadlines and progress states.
- [ ] Thread dumps/process metrics are captured before hard kills when possible.
- [ ] Diagnostics include test ID, worker ID, PID, and phase.
- [ ] Artifacts are size-bounded and redacted.
- [ ] Hard kills are recorded separately from test assertion failures.
- [ ] Retries after hung tests use clean workers or fresh processes.

### CI/CD

- [ ] CI job timeouts cover setup, tests, reporting, and cleanup.
- [ ] Test reports upload whenever the job can still execute.
- [ ] Resource cleanup still runs when processes/jobs are cancelled.
- [ ] Metrics track durations, memory, threads, connections, and retries.
- [ ] Suites are split by workload profile with fitting budgets.

## 16. Maintaining Execution Budgets in CI/CD

Centralize timeouts and resource caps inside test frameworks, build configurations, and pipelines. Every timeout adjustment needs data-backed justification: latency percentiles, setup/cleanup timings, CPU/memory usage, and hung-test frequency. Avoid scattering arbitrary numbers across individual test methods.

Track at minimum: test duration, timeout phase, worker lifetime, retry count, cleanup duration, active threads, DB pool usage, browser sessions, container counts, and peak memory. When a worker hits its budget, persist enough evidence for diagnosis before recycling it.

Periodically test intentional worker-hang scenarios in a test environment: a task ignoring interrupts, a connection refusing to respond, and a slow cleanup. Verify soft timeouts fire, diagnostics save, hard timeouts kill the process, and janitors reclaim resources by owner. These drills prove your safeguards actually work in practice.

Strong execution budgets ensure no single test ties up resources forever. Layered timeouts localize failures; cancellation and cleanup grace enable safe stops; process watchdogs and CI deadlines protect runners; resource ownership reclaims leftovers after hard kills. As a result, test suites stay operational and retain the evidence needed for root-cause tracking.
