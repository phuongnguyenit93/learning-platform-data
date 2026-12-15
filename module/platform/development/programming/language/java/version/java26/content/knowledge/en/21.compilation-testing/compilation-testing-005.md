# Testing Concurrency, Resource Limits, and Proper Lifecycle Closure

A concurrent program is reliable only when it can prove three things: tasks coordinate properly across varying execution schedules, resource usage stays within expected bounds, and all tasks and resources terminate cleanly when work completes or is cancelled.

In Java 26, you can build these tests with stable APIs such as `ExecutorService`, virtual threads, `Semaphore`, `CountDownLatch`, `Future`, and try-with-resources. Java 26 also adds `Process.close()`, allowing operating system process lifecycles to be managed with the same `AutoCloseable` model. **Structured Concurrency (JEP 525) remains in sixth preview in JDK 26**; it is a useful experimental option for parent-child task groups, but requires enabling preview and its API should not be treated as a stable contract.

This lesson belongs to module **JAVA_VERSION_JAVA26**. It focuses on writing reproducible concurrency tests, bounding active tasks and queues, handling timeouts and cancellation, properly closing executors and processes, and distinguishing stable APIs from the `StructuredTaskScope` preview. The stable API examples also apply to JDK 26 and 27.

Across Java 26 overall, HTTP/3 and security updates are changes at the networking and platform layers; primitive pattern matching remains in preview, Vector API remains in incubator, and Structured Concurrency is in preview. These statuses must be distinguished when choosing features for production. Concurrency control and lifecycle management in this lesson rely on stable APIs; `StructuredTaskScope` is introduced strictly as a preview API you can experiment with.

## 1. Three Goals to Test

| Goal | Question to Answer | Test Evidence |
|---|---|---|
| Concurrent correctness | When multiple threads read/write or call a service concurrently, are results still correct? | Invariants, operation counts, no lost/duplicated data, schedule-independent results |
| Resource limits | As load increases, do concurrent operations, threads, queues, connections, and processes stay within thresholds? | Peak active tasks, queue depth, rejections, permit wait time, memory, and file descriptors |
| Lifecycle | Upon completion, timeout, error, or shutdown, are tasks and resources cleaned up? | Executor terminated, no lingering tasks, streams/connections closed, process exited, interrupts handled |

These three goals are related but do not substitute for one another. A program can pass small correctness checks while still growing an unbounded queue under load. An executor can close properly while tasks inside it fail to release sockets or transactions. A semaphore can cap request concurrency without making shared state updates thread-safe.

Define invariants and limits before writing tests. For example:

- Each order is recorded at most once even under concurrent requests.
- At most 12 queries access an external service simultaneously.
- At most 8 tasks wait in the worker pool queue.
- When a request times out, no background task continues holding a connection.
- After a test finishes, the executor is shut down and no test-owned background tasks remain running.

## 2. Choosing Stable vs. Preview APIs in JDK 26

| API | Status | Used For |
|---|---|---|
| `ExecutorService`, `Future`, `ThreadPoolExecutor` | Stable | Task coordination, bounding workers/queues, retrieving results, and shutting down executors |
| `ExecutorService.close()` | Stable since Java 19 | Orderly shutdown via try-with-resources |
| Virtual threads and `newVirtualThreadPerTaskExecutor()` | Stable since Java 21 | Concurrent I/O tasks with low per-thread overhead |
| `Semaphore`, `CountDownLatch`, `CyclicBarrier` | Stable | Limiting concurrency and synchronizing tests |
| `Process.close()` | New stable in JDK 26 | Closing streams and waiting for child process termination |
| `StructuredTaskScope` | **Sixth preview in JDK 26, JEP 525** | Grouping related subtasks in a scope and handling errors and cancellation together |

Structured Concurrency continues in preview in JDK 27 (seventh preview, JEP 533) with further API changes. If deploying to production with stable APIs, use `ExecutorService`, `Future`, cancellation, and try-with-resources. You may use `StructuredTaskScope` in experimental branches to evaluate the structured concurrency model, but you must enable preview when compiling and running and re-verify the code when upgrading JDKs.

## 3. Testing Concurrency Without Relying on `Thread.sleep()`

Never use `Thread.sleep()` to assume threads have reached a specific point. Scheduling varies with CPU, machine load, JIT compilation, and OS; sleeping merely delays the current thread for a duration without proving how far other threads have progressed.

Use proper synchronization primitives:

| Primitive | How to Use in Tests |
|---|---|
| `CountDownLatch` | Have N workers signal readiness, then open a gate so they start nearly simultaneously |
| `CyclicBarrier` | Make a group of threads wait for each other across multiple synchronization rounds |
| `Phaser` | Coordinate multiple phases with a dynamic number of participants |
| `Semaphore` | Bound the number of threads entering a protected region |
| `Future.get(timeout, unit)` | Wait for results with a time bound and expose hung tasks |
| `AtomicInteger` / `LongAdder` | Count concurrent activity or total operations without introducing a data race |

Example launching multiple workers together:

    import java.util.ArrayList;
    import java.util.List;
    import java.util.concurrent.CountDownLatch;
    import java.util.concurrent.Executors;
    import java.util.concurrent.Future;
    import java.util.concurrent.TimeUnit;

    int workers = 20;
    CountDownLatch ready = new CountDownLatch(workers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch done = new CountDownLatch(workers);
    List<Future<?>> futures = new ArrayList<>();

    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        for (int i = 0; i < workers; i++) {
            futures.add(executor.submit(() -> {
                try {
                    ready.countDown();
                    start.await();

                    performOperation();

                } finally {
                    done.countDown();
                }
            }));
        }

        boolean allReady = ready.await(5, TimeUnit.SECONDS);
        // Always open the gate so workers do not hang if an assertion fails.
        start.countDown();

        if (!allReady) {
            throw new AssertionError("Not all workers became ready");
        }

        if (!done.await(10, TimeUnit.SECONDS)) {
            throw new AssertionError("Workers did not finish within the timeout");
        }

        // Retrieve results so exceptions inside tasks propagate to the test thread.
        for (Future<?> future : futures) {
            future.get();
        }
    }

`ready` confirms all workers reached the starting gate; `start` opens the gate for the group; `done` confirms every worker completed. Timeouts make the test fail clearly if a task stalls. In real tests, always retain and inspect `Future`s to capture task exceptions; never ignore failures just because the latch reached zero.

### Testing for Race Conditions

To test concurrent updates, spawn multiple workers, release the gate simultaneously, and verify invariants after all finish. For instance, if each worker increments a counter N times, the final total must equal the worker count multiplied by N. Using an unsynchronized plain variable can demonstrate a race, but production tests must verify the actual synchronization solution: `AtomicInteger`, `LongAdder`, locks, or an appropriate concurrent data structure.

Do not run the test only once. Repeat across varying worker counts, data sizes, and contention points. For subtle memory-visibility or interleaving bugs, use a dedicated stress-testing tool such as OpenJDK `jcstress` and run on the target CPU architecture and runtime.

## 4. Testing Concurrency Limits with `Semaphore`

Virtual threads make it cheap to keep many I/O tasks waiting without tying up a platform thread for the entire wait duration. However, virtual threads do not make databases, external APIs, file descriptors, or memory infinite.

If a downstream service accepts at most 10 concurrent requests, use `Semaphore(10)` to limit how many tasks enter the call region:

    private final Semaphore permits = new Semaphore(10);

    Result callPartner() throws InterruptedException {
        permits.acquire();

        try {
            return partnerClient.call();
        } finally {
            permits.release();
        }
    }

Place `acquire()` immediately before the resource-consuming operation and `release()` inside `finally`. Even if an exception, timeout, or early return occurs, the permit is returned.

If you do not want to wait indefinitely, use `tryAcquire(timeout, unit)`:

    if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
        throw new RejectedExecutionException(
                "Partner service is at capacity"
        );
    }

    try {
        return partnerClient.call();
    } finally {
        permits.release();
    }

Permit wait time contributes to request latency. Record permit rejections and wait durations; otherwise, an application can suffer very high p99 latency even while concurrency stays within bounds.

### Verifying the Effective Limit

The following example submits many virtual threads while permitting at most three tasks inside the guarded region. A `CountDownLatch` holds tasks inside the region so the test can observe peak concurrency:

    import java.util.ArrayList;
    import java.util.List;
    import java.util.concurrent.CountDownLatch;
    import java.util.concurrent.ExecutorService;
    import java.util.concurrent.Executors;
    import java.util.concurrent.Future;
    import java.util.concurrent.Semaphore;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.atomic.AtomicInteger;

    public class SemaphoreLimitTest {
        public static void main(String[] args) throws Exception {
            int taskCount = 30;
            int limit = 3;

            Semaphore permits = new Semaphore(limit);
            AtomicInteger active = new AtomicInteger();
            AtomicInteger maxObserved = new AtomicInteger();

            CountDownLatch entered = new CountDownLatch(limit);
            CountDownLatch release = new CountDownLatch(1);

            List<Future<?>> futures = new ArrayList<>();

            try (ExecutorService executor =
                    Executors.newVirtualThreadPerTaskExecutor()) {

                try {
                    for (int i = 0; i < taskCount; i++) {
                        futures.add(executor.submit(() -> {
                            permits.acquire();

                            try {
                                int now = active.incrementAndGet();
                                maxObserved.accumulateAndGet(
                                        now,
                                        Math::max
                                );

                                entered.countDown();
                                release.await();

                            } finally {
                                active.decrementAndGet();
                                permits.release();
                            }
                        }));
                    }

                    if (!entered.await(5, TimeUnit.SECONDS)) {
                        throw new AssertionError(
                                "Did not reach expected concurrent task count"
                        );
                    }

                } finally {
                    // Open the gate even if an assertion or test fails.
                    release.countDown();
                }

                for (Future<?> future : futures) {
                    future.get(5, TimeUnit.SECONDS);
                }
            }

            if (maxObserved.get() > limit) {
                throw new AssertionError(
                        "Concurrency exceeded limit: " + maxObserved.get()
                );
            }

            System.out.println("Max active: " + maxObserved.get());
        }
    }

In the test, each task increments `active` only after acquiring a permit and decrements it before releasing the permit. Peak concurrency is recorded with `accumulateAndGet`. The test fails if workers do not enter the check region in time or if any `Future` fails to complete.

`Semaphore` limits **concurrent operations**, not requests per second. For rate limiting, use a token bucket/leaky bucket algorithm or a dedicated rate-limiter service. If a database connection pool already caps active connections, that pool typically acts as the concurrency limit; avoid layering a redundant semaphore on top without a clear reason.

## 5. Bounding Workers and Queues with `ThreadPoolExecutor`

When you need to bound both platform workers and queued waiting tasks, configure `ThreadPoolExecutor` with a bounded-capacity queue:

    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.ThreadPoolExecutor;
    import java.util.concurrent.TimeUnit;

    try (var executor = new ThreadPoolExecutor(
            4,
            8,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
    )) {
        executor.submit(() -> processBatch());
    }

In this example:

- Up to 4 workers are kept at the core pool size.
- While core workers are busy, tasks enter a queue holding at most 100 items.
- When the queue is full, the executor can scale workers up to a maximum of 8.
- If both maximum workers and the queue are full, new tasks are rejected with `RejectedExecutionException`.

Do not confuse `Executors.newFixedThreadPool(n)` with a bounded queue. That factory uses a fixed worker count backed by an unbounded work queue; if producers outpace consumers over a sustained period, the queue can grow indefinitely and consume excessive memory.

### Choosing a Saturation Policy

| Rejection Policy | Behavior | When Appropriate |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Application must detect and handle task rejection |
| `CallerRunsPolicy` | Submitter thread runs the task itself | Provides backpressure by slowing producers, if running on caller thread is safe |
| `DiscardPolicy` | Silently drops the new task | Only when losing tasks is acceptable by business requirements |
| `DiscardOldestPolicy` | Drops the oldest queued task and retries submission | Rarely appropriate; can lose pending work |

Do not pick a policy merely to suppress exceptions. For payments, data writes, or mandatory notifications, silently dropping tasks is usually unacceptable. Explicitly decide whether the system should reject requests, retry with limits, write to a durable queue, or apply backpressure.

## 6. Virtual Threads Are Not a Resource Limit

Virtual threads have been a stable API since Java 21 and suit large numbers of predominantly I/O-bound tasks. They do not execute CPU instructions faster than platform threads, nor do they give the CPU additional cores.

Use the executor that creates a virtual thread per task:

    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<String> profile =
                executor.submit(() -> fetchProfile(userId));

        Future<String> orders =
                executor.submit(() -> fetchOrders(userId));

        return new Dashboard(profile.get(), orders.get());
    }

This executor is not a thread pool. Each task executes on its own virtual thread. Do not pool virtual threads to reuse them like platform workers; if you need to bound access to an external resource, use a `Semaphore` or the resource's own pool.

Place limits at genuinely scarce bottlenecks:

- Concurrent calls to a partner API.
- Borrowed database connections.
- Open file handles.
- Running external processes.
- Admitted tasks and buffered request data in memory.

Do not limit concurrency while ignoring total waiting tasks. If millions of requests spawn virtual threads and block on a semaphore, downstream calls are bounded yet huge numbers of tasks, contexts, and request payloads still sit in memory. Add admission control, queue bounds, or early rejection under overload.

Virtual threads suit I/O-bound workloads. For CPU-bound workloads, throughput remains capped by core count; use a pool sized for CPU cores and measure empirically. Never spawn large numbers of virtual threads to mask an overloaded CPU-bound algorithm.

### Runtime Improvement in JDK 26

JDK 26 improves a specific virtual thread scenario: when a virtual thread waits for another thread to finish class initialization, in most cases it unmounts from its carrier thread. This frees the platform thread for other virtual threads and reduces the risk of carrier starvation in a specific deadlock pattern. This is a runtime improvement, not a new API; it does not mean every pinning or blocking case disappears. Keep measuring on the target JDK and avoid holding monitors/locks across unnecessary blocking I/O.

## 7. `StructuredTaskScope` in JDK 26: Preview Experimentation

Structured concurrency groups related subtasks of a unit of work into a scope. A scope has an owner thread, tasks are forked inside the scope, and the owner joins to collect outcomes. Under the default policy, when one subtask fails, remaining subtasks are cancelled and interrupted. Closing the scope waits for subtask threads to finish.

JDK 26 example:

    import java.util.concurrent.StructuredTaskScope;

    Dashboard loadDashboard(String userId)
            throws InterruptedException {

        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(() -> fetchProfile(userId));
            var orders = scope.fork(() -> fetchOrders(userId));

            // Default: wait for all to succeed or cancel if one task fails.
            scope.join();

            return new Dashboard(profile.get(), orders.get());
        }
    }

Important rules:

- Only the owner thread may call `fork`, `join`, and `close`.
- Fork tasks before calling `join`.
- After forking, you must call `join` to await outcomes.
- `close()` cancels the scope if not already cancelled, interrupts still-running subtasks, and waits for them to finish.
- Subtasks must respond to interruption. If a subtask blocks in a non-interruptible API or ignores interrupts, `close()` may wait a long time.
- Timeouts can be configured on the scope using the preview API; timeout cancels the scope and interrupts active subtasks.

In JDK 26, `StructuredTaskScope` is **JEP 525 — Sixth Preview**. Compiling and running requires enabling preview:

    javac --release 26 --enable-preview -d out src/StructuredDemo.java
    java --enable-preview -cp out StructuredDemo

Do not treat the preview snippet above as a stable API example. JDK 27 continues with JEP 533 — Seventh Preview and changes API signatures. When upgrading JDKs, re-read the preview API specification and recompile experimental code.

## 8. Cancellation and Interruption Must Have a Clear Contract

`Future.cancel(true)` requests task cancellation and, if the task is running, interrupts the executing thread. It does not forcibly kill arbitrary code. Tasks must cooperate with interruption or use interruptible blocking APIs.

Handling pattern inside a task:

    void performWork() throws InterruptedException {
        while (hasMoreWork()) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Task cancelled");
            }

            processNextChunk();
        }
    }

With blocking APIs that already throw `InterruptedException`, never catch and swallow it. If the current layer cannot propagate the exception, restore the interrupt status:

    try {
        blockingOperation();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return;
    }

When testing cancellation:

1. Use a latch to hold the task at a known waiting point.
2. Trigger cancellation via `Future.cancel(true)` or by closing the scope.
3. Verify the task observes the interrupt and runs cleanup in `finally`.
4. Wait for the task to genuinely terminate via `Future`, latch, or executor termination.
5. Verify permits, connections, and other resources have been returned.

Do not conclude a task has stopped merely because `cancel(true)` returned `true`. Also never use `Thread.stop()` to force termination; it compromises invariants and held resources.

## 9. Properly Closing `ExecutorService`

Since Java 19, `ExecutorService` implements `AutoCloseable`. You can use try-with-resources:

    try (ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor()) {
        Future<Result> future = executor.submit(this::calculate);
        Result result = future.get(5, TimeUnit.SECONDS);
        return result;
    }

Upon exiting the block, `close()`:

- Initiates an orderly shutdown.
- Rejects new tasks.
- Waits for submitted tasks to complete and the executor to terminate.
- If the thread calling `close` is interrupted, cancels running tasks as if calling `shutdownNow()`, continues waiting for executing tasks to finish, and restores the interrupt status before returning.

Because `close` waits for tasks to finish, try-with-resources imposes no shutdown deadline on its own. If a task never finishes or ignores interruption, closing the executor can wait indefinitely. For services requiring a shutdown deadline, use a two-phase shutdown:

    static void shutdownAndAwait(ExecutorService executor)
            throws InterruptedException {

        executor.shutdown();

        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Executor still has not terminated");
            }
        }
    }

In production applications, clarify executor ownership. If an executor spans the lifetime of a service, do not create and close it per request. The component that creates the executor owns shutting it down when the service stops. For a local executor scoped to a bounded batch of tasks, try-with-resources is appropriate.

## 10. Closing OS Processes with `Process` in JDK 26

A direct API update in JDK 26 is that `java.lang.Process` implements `Closeable` and `AutoCloseable`. You can use try-with-resources to close its streams, wait for process exit, and release associated resources:

    import java.io.BufferedReader;
    import java.io.IOException;
    import java.util.List;
    import java.util.concurrent.TimeUnit;

    static List<String> captureOutput() throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
                "java",
                "-version"
        );

        builder.redirectErrorStream(true);

        try (Process process = builder.start();
             BufferedReader reader = process.inputReader()) {

            if (!process.waitFor(5, TimeUnit.SECONDS)) {
                process.destroy();

                if (!process.waitFor(2, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                    process.waitFor();
                }
            }

            // java -version produces short output; the process has exited so reading to EOF is safe.
            List<String> lines = reader.lines().toList();
            int exitCode = process.exitValue();

            if (exitCode != 0) {
                throw new IOException(
                        "Child process exited with code " + exitCode
                );
            }

            return lines;
        }
    }

For long-running processes or processes that can produce large output, consume stdout/stderr concurrently while the process runs; if pipes fill up, the child process can block before `waitFor(timeout)` returns. The pattern above uses `java -version` with short output to illustrate reading results after exit.

Points to remember:

- If you need process output, read streams before calling `close()`; unread content may be discarded upon close.
- If you need the exit code, call `waitFor()` and read `exitValue` before closing.
- `Process.close()` closes the reader/writer streams and waits for the process to exit.
- If the thread waiting in `close` is interrupted, the process is forcibly destroyed; `close` continues waiting for process termination and then restores the interrupt status.
- Closing a `Process` object directly does not automatically stop all descendant processes it spawned. If you need process-tree management, explicitly design tracking and termination for child/descendant processes.

Never drop a `Process` reference expecting garbage collection to terminate the process. OS processes can continue running asynchronously after no Java reference remains. Close explicitly and verify exit status.

## 11. Timeouts Must Be Applied Across Multiple Layers

A timeout on a `Future` or scope does not automatically bound every nested operation inside it. For example, cancelling a task making an HTTP call does not guarantee the underlying socket read stops immediately unless the HTTP client itself has proper timeouts or cancellation support.

Define deadlines per layer:

| Layer | Example Limit |
|---|---|
| Admission wait | `Semaphore.tryAcquire(timeout)` |
| Queue/executor wait | Bounded queue and rejection policy |
| Overall task | `Future.get(timeout)` or preview scope timeout |
| Network connection | HTTP client connect timeout and request/read timeout |
| Database | Query timeout, transaction timeout, and pool acquisition timeout |
| External process | `Process.waitFor(timeout, unit)` and destroy policy |
| Service shutdown | Grace period followed by cancellation/forced termination |

When `Future.get(timeout)` throws `TimeoutException`, proactively call `future.cancel(true)` if the work should stop. Then verify the task genuinely terminated and returned its resources. Establish an overall deadline and propagate remaining time budgets to lower layers rather than letting each layer wait its full timeout sequentially.

## 12. Essential Tests for a Concurrent Component

| Test Category | Scenario | What to Verify |
|---|---|---|
| Concurrent correctness | N workers update shared data or the same key | Final invariants hold; no lost or duplicated updates |
| Burst load | Submissions exceed processing rate | Queue stays within capacity; rejection/backpressure works |
| Concurrency limit | Many tasks contend for a semaphore/connection | Simultaneous operations never exceed the cap |
| Timeout | Slow task or dependency | Request completes within deadline and task is cancelled |
| Cancellation | Cancel task while waiting or running | Task observes interrupt and runs cleanup |
| Failure fan-out | One subtask fails in a task group | Error propagates to caller; sibling tasks cancel if policy requires |
| Shutdown | Stop service with running/queued tasks | New tasks rejected; existing tasks finish or cancel within grace period |
| Resource leak | Repeat tests many times | Executors terminated; connections/streams/processes not leaked |
| Saturation | Exceed workers, queue, or permits | System rejects or applies backpressure per policy without unbounded memory growth |

Every test should have an upper time limit to prevent CI hangs. When a test fails, capture unfinished tasks, queue/permit state, thread dumps, and root exceptions. Never paper over a deadlock simply by raising timeouts to huge values.

## 13. Common Causes of Flaky Tests and Leaks

- **Relying on sleep:** does not guarantee thread ordering; replace with latches/barriers and timeouts.
- **Not retrieving `Future` results:** exceptions inside submitted tasks stay hidden in the `Future` instead of reaching the test thread; call `get()`.
- **Not closing executors:** lingering threads and tasks outlive the test and interfere with subsequent tests.
- **Unbounded queues:** small load tests pass, while stress loads grow memory without bound.
- **Virtual threads without admission limits:** numerous waiting tasks still consume memory/contexts and retain request payloads.
- **Swallowing interrupts:** cancellation fails to stop tasks, causing `close` or scope `close` to hang indefinitely.
- **Mismanaging permits:** missing `release()` on exceptions or early returns stalls the system; always place `release()` in `finally`.
- **Counting concurrency unsafely:** using plain variables to track active tasks introduces races in the test itself; use `AtomicInteger`.
- **Stacking a semaphore over a connection pool:** two uncoordinated limiters reduce effective capacity and cause double queuing.
- **Inconsistent timeouts:** caller timeout shorter than inner I/O timeout leaves tasks running in the background.
- **Closing resources in the wrong order:** closing a connection before result streams/statements finish can abort reads mid-flight.
- **Treating preview APIs as stable:** JDK upgrades may require changing code, flags, and exception handling.

## 14. Load Measurement and Runtime Observation

During load testing, collect at minimum:

- Received, completed, failed, and rejected requests/tasks.
- Peak concurrent running tasks and queued task counts.
- Wait times for semaphores, queues, and connection pools.
- Throughput alongside p50/p95/p99 latency.
- Heap usage, allocation rate, GC pauses, and native memory.
- Platform threads, virtual threads, and pinned threads if exposed by tooling/runtime.
- Open connections/files/processes and returned resources.
- Active tasks remaining after shutdown begins.

Use Java Flight Recorder and thread dumps to diagnose high load or stuck shutdowns. With preview `StructuredTaskScope`, thread dumps on supporting JDKs can display scope/subtask relationships to inspect the task tree. Logs should include request IDs, task IDs, scope/service names, and cancellation states; never log sensitive data merely to debug concurrency.

Never base production sizing solely on microbenchmarks. Run stress and load tests covering error rates, bursts, slow dependencies, and shutdowns under active load.

## 15. Practical Workflow on JDK 26

1. Define invariants, concurrency caps, queue capacity, deadlines, and resource owners.
2. Write concurrency tests using `CountDownLatch`/`CyclicBarrier` instead of `sleep`.
3. Use `AtomicInteger` or thread-safe counters to record peak concurrency.
4. Test resource limits with `Semaphore` or bounded `ThreadPoolExecutor`.
5. Verify overload/rejection policies and backpressure.
6. For I/O-bound tasks, test virtual-thread-per-task while bounding downstream resources separately.
7. Use `Future` timeouts/cancellation and confirm tasks genuinely terminate.
8. Close `ExecutorService` via try-with-resources or a deadline-bounded shutdown procedure.
9. Close `Process` via try-with-resources on JDK 26; read output and exit code before closing.
10. When trying `StructuredTaskScope`, enable preview, test cancellation/interruption, and document the preview dependency.
11. Repeat tests multiple times on the target JDK/vendor, CPU quota, memory limit, and production providers/runtimes.
12. Confirm zero leaked tasks, connections, streams, or processes after tests finish.

## 16. Compiling and Running

Examples using `Semaphore`, `CountDownLatch`, `ExecutorService`, virtual threads, and `Process.close()` rely on stable JDK 26 APIs:

    javac --release 26 -encoding UTF-8 -d out src/SemaphoreLimitTest.java
    java -cp out SemaphoreLimitTest

`--enable-preview` is not needed for stable examples.

Only examples using `StructuredTaskScope` require preview:

    javac --release 26 --enable-preview -encoding UTF-8 -d out src/StructuredDemo.java
    java --enable-preview -cp out StructuredDemo

Do not enable preview project-wide just because one test experiments with `StructuredTaskScope`. Isolate experimental source sets/modules and configure compiler/runtime flags per module. When moving to JDK 27, read JEP 533 and the updated preview API before recompiling.

## Official References

- [JEP 517 — HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517): HTTP Client API updates in JDK 26.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): preview status of primitive pattern matching in JDK 26.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): incubator status of the Vector API in JDK 26.
- [Java SE 26 API — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, `shutdown`, `shutdownNow`, `awaitTermination`, and `close`.
- [Java SE 26 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): core/max workers, queues, saturation, and rejection policies.
- [Java SE 26 API — Semaphore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Semaphore.html): permits, acquire/release, fairness, and bounding resource access.
- [Java SE 26 API — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): test synchronization and happens-before relationships.
- [Oracle — Virtual Threads, Java SE 26](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): creating virtual threads, bounding concurrency with `Semaphore`, and usage guidance.
- [Java SE 26 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): JEP 525 sixth preview, owner, fork/join/close, `Joiner`, and timeout.
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): status and goals of the preview in JDK 26.
- [JDK 27 Release Notes — JEP 533](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): Structured Concurrency continues as seventh preview with API changes.
- [Java SE 26 API — Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): `Process` implements `AutoCloseable`, `close` semantics, streams, `waitFor`, and process termination.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): virtual thread unmounting when waiting on class initialization and `Process` supporting `AutoCloseable`.
- [OpenJDK jcstress](https://openjdk.org/projects/code-tools/jcstress/): stress-testing tool for concurrent behavior and memory models.

Good concurrency testing verifies results as well as how a system behaves under load and during shutdown. Use latches to control timing in tests, semaphores or bounded queues to cap resources, timeouts and cancellation to stop runaway work, and try-with-resources to close executors and processes. In JDK 26, `StructuredTaskScope` offers clearer task structuring for experimentation, though it remains in preview; stable APIs are the right foundation for long-term production contracts.
