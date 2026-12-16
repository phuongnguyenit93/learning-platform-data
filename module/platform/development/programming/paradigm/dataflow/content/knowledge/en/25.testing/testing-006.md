# Testing Multiple Execution Schedules and Concurrency Levels

## Learning objectives

After this lesson, learners will be able to:

- Explain why the same dataflow graph can produce different results when the execution schedule changes.
- Distinguish testing sequential logic, concurrency correctness, parallel execution, and performance.
- Use `CountDownLatch`, `CyclicBarrier`, `Phaser`, `Semaphore`, and `ExecutorService` to control interleavings.
- Write tests that reproduce race conditions without relying on `Thread.sleep`.
- Verify invariants, atomicity, ordering, and linearizability of stateful operators.
- Combine deterministic tests with stress tests and schedule exploration.
- Recognize the limits of repeated test runs: observing no failure does not prove the absence of races.
- Test demand, cancellation, timeouts, and virtual time in Reactive Streams.
- Design fault/replay tests for distributed dataflows.
- Distinguish correctness testing from benchmarking throughput, latency, and CPU utilization.

In **Dataflow Programming**, the graph describes dependencies between nodes, while the scheduler decides which node runs, on which thread or worker, and when. Whenever multiple independent nodes are ready, the runtime may run them concurrently. When state is shared, side effects can complete out of input order, or tasks can be retried, observed outcomes depend on the execution schedule.

A test passing once proves only that one specific schedule produced the expected result. It does not prove the graph is safe across other schedules. Testing concurrency requires intentionally forcing critical interleavings, checking invariants across repeated runs, and using specialized tools to explore hard-to-hit schedules.

This lesson distinguishes three questions:

1. **Correctness:** do all valid schedules preserve results and invariants?
2. **Concurrency/parallelism:** can tasks overlap or genuinely run concurrently by design?
3. **Performance:** does parallelism improve throughput/latency under realistic workloads?

No single test type answers all three questions thoroughly.

## 1. Why test multiple execution schedules?

Suppose two branches both update the total number of processed orders:

```mermaid
flowchart TD
    INPUT["Order event"] --> FAN["Fan-out"]
    FAN --> A["Branch A"]
    FAN --> B["Branch B"]
    A --> STATE["Shared state"]
    B --> STATE
    STATE --> OUT["Aggregate result"]
```

If A and B update the same mutable variable without synchronization, one schedule might run A completely before B and yield the right answer. Another schedule might let both read the same stale value and overwrite each other.

### 1.1. A schedule is an interleaving of steps

An operation typically consists of smaller steps:

1. Read state.
2. Compute new value.
3. Write state.

Two threads can interleave these steps in multiple ways. For example:

```text
Thread A: read(0) ---- calculate(1) ---- write(1)
Thread B:       read(0) ---- calculate(1) ---- write(1)
```

The final result is 1 instead of 2. This is a lost update.

### 1.2. One passing schedule does not prove every schedule passes

Race conditions can depend on:

- Which thread the scheduler wakes up.
- JIT compilation and optimizations.
- Core count and CPU load.
- Garbage collection.
- I/O timing.
- Queue contention.
- Executor size and task submission order.

A test can pass thousands of times without hitting a bug if the dangerous schedule rarely occurs.

### 1.3. Dataflow dependencies do not protect shared state

If two nodes do not depend on each other, the scheduler is free to run them concurrently. A dependency graph does not automatically add locks, make mutable fields atomic, or fix completion order between branches.

## 2. Concurrency testing layers

| Test type | Goal | Tools/approaches |
| --- | --- | --- |
| Sequential unit test | Verify isolated transformations and invariants | JUnit, assertions |
| Deterministic concurrency test | Force intentional interleavings | Latches, barriers, phasers, controlled executors |
| Stress test | Increase iterations and contention to expose rare bugs | Repeated runs, many threads, varied workloads |
| Schedule exploration | Explore execution orders and verify histories | JCStress, Lincheck, or equivalent tools |
| Protocol test | Verify demand, signals, cancellation | Reactive Streams TCK, StepVerifier, TestSubscriber |
| Distributed failure test | Verify retries, duplicates, replay, and partial failures | Fault injection, test brokers/databases |
| Performance benchmark | Measure throughput, latency, scalability | JMH, load tests, profilers, metrics |

### 2.1. Deterministic tests

Tests control synchronization points to construct the exact schedule to inspect. This is ideal for reproducing a known race or proving an invariant under a specific interleaving.

### 2.2. Stress tests

Stress tests execute an operation many times with multiple threads and varied data. They increase the chance of hitting rare schedules, though they do not guarantee exploring every interleaving.

### 2.3. Schedule exploration

Specialized tools control or observe execution schedules to explore far more contentious orderings than ordinary tests. They are especially helpful for concurrent data structures, atomic algorithms, and state machines.

### 2.4. Performance benchmarks

Benchmarks measure time and throughput under defined workloads. A fast benchmark does not prove correctness; a passing correctness test does not prove the system scales well.

## 3. Using synchronization primitives to control schedules

Java provides useful primitives for concurrency tests:

| Primitive | Usage in tests |
| --- | --- |
| `CountDownLatch` | Wait for one or more tasks to reach a sync point; open a gate once conditions are met |
| `CyclicBarrier` | Force a group of threads to arrive together at a barrier before proceeding |
| `Phaser` | Coordinate multiple phases with varying participant counts |
| `Semaphore` | Limit how many tasks can enter a resource region |
| `BlockingQueue` | Exchange messages and control handoff order |
| `ExecutorService` | Create and manage workers running tasks |
| `Future.get(timeout)` | Wait for results with a time bound and establish a sync point |
| `AtomicInteger`/`AtomicReference` | Verify or perform atomic state updates |

### 3.1. `CountDownLatch`

`CountDownLatch` can act as a gate: tasks signal arrival via `countDown()`, then call `await()` until the test opens the gate.

Example:

```java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch release = new CountDownLatch(1);

Runnable task = () -> {
    ready.countDown();
    release.await();
    performStep();
};
```

The test waits for both tasks to reach `ready` before calling `release`. This constructs a controlled interleaving without guessing timings with `sleep`.

### 3.2. `CyclicBarrier`

`CyclicBarrier` is useful when multiple threads must finish the current phase before advancing to the next. The barrier can be reused across iterations.

### 3.3. `Phaser`

`Phaser` fits multi-phase tests or dynamically registering/deregistering participants. It works well for modeling multi-step pipelines, though termination and timeouts must be managed carefully.

### 3.4. `Semaphore`

`Semaphore` can test concurrency limits. With 4 permits, at most four tasks can enter a critical/resource-bounded region concurrently.

### 3.5. Timeouts on every wait

Every `await`/`get` in a test should have a timeout. If an earlier assertion fails or a task deadlocks, the test terminates with a clear error instead of hanging indefinitely.

## 4. Never use `Thread.sleep` to enforce ordering

`Thread.sleep` only pauses a thread for an approximate minimum duration. It creates no happens-before edge and does not guarantee another thread has reached any specific point.

Unreliable example:

```java
executor.submit(producer);
Thread.sleep(100);
assertEquals(1, receivedCount);
```

This test assumes the producer finishes within 100 ms. On a slow or busy machine, that assumption fails; on a fast machine, `sleep` simply slows the test down.

Replace with a completion signal:

```java
CountDownLatch received = new CountDownLatch(1);

executor.submit(() -> {
    producer.run();
    received.countDown();
});

assertTrue(received.await(2, TimeUnit.SECONDS));
assertEquals(1, receivedCount.get());
```

### 4.1. Sleep is not synchronization

`sleep` does not guarantee visibility of shared variables. Use latches, barriers, future completion, `synchronized`, `volatile`, or atomic primitives with clear semantics.

### 4.2. Timeouts are not ordering

Timeouts bound wait duration so tests do not hang. They do not create order between tasks. Use synchronization signals to control interleavings; timeouts are solely safety bounds.

## 5. Reproducing a lost update deterministically

The following example intentionally forces a dangerous schedule:

1. Both tasks read the initial counter.
2. Each task signals it has finished reading.
3. The test allows writes only after both have read.
4. Both write the same new value computed from the stale snapshot.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ControlledRaceDemo {
    private static int unsafeCounter;

    static void unsafeIncrement(
        CountDownLatch bothRead,
        CountDownLatch releaseWrites
    ) throws InterruptedException {
        int observed = unsafeCounter;
        bothRead.countDown();
        if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Test did not release writers");
        }
        unsafeCounter = observed + 1;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch releaseWrites = new CountDownLatch(1);

        try {
            Future<?> first = pool.submit(() -> {
                unsafeIncrement(bothRead, releaseWrites);
                return null;
            });
            Future<?> second = pool.submit(() -> {
                unsafeIncrement(bothRead, releaseWrites);
                return null;
            });

            if (!bothRead.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Both tasks did not reach read");
            }
            releaseWrites.countDown();
            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            System.out.println("Unsafe counter = " + unsafeCounter);

            AtomicInteger safeCounter = new AtomicInteger();
            Future<?> safeFirst = pool.submit(() -> {
                safeCounter.incrementAndGet();
            });
            Future<?> safeSecond = pool.submit(() -> {
                safeCounter.incrementAndGet();
            });
            safeFirst.get(5, TimeUnit.SECONDS);
            safeSecond.get(5, TimeUnit.SECONDS);

            System.out.println("Atomic counter = " + safeCounter.get());
        } finally {
            releaseWrites.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Run with JDK 17+:

```bash
javac ControlledRaceDemo.java
java ControlledRaceDemo
```

Illustrative output:

```text
Unsafe counter = 1
Atomic counter = 2
```

Because both tasks are guaranteed to read the old value before being allowed to write, this example reliably reproduces the lost update. `AtomicInteger.incrementAndGet()` performs atomic updates so both increments are recorded.

**Limitation:** this example proves one specific interleaving causes a bug. It does not prove every synchronization approach is right, nor that a complex data structure is linearizable. If an update spans multiple fields or business operations, `AtomicInteger` alone may not suffice; appropriate locks, transactions, or state transitions are required.

## 6. Verifying genuine concurrency

A test can verify two tasks overlap inside an execution region using latches. This checks concurrency, not execution speed.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ParallelExecutionTest {
    @Test
    void twoTasksCanOverlap() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch bothStarted = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();

        Runnable task = () -> {
            int now = active.incrementAndGet();
            maxActive.accumulateAndGet(now, Math::max);
            bothStarted.countDown();
            try {
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out at gate");
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(error);
            } finally {
                active.decrementAndGet();
            }
        };

        try {
            Future<?> a = pool.submit(task);
            Future<?> b = pool.submit(task);

            assertTrue(bothStarted.await(2, TimeUnit.SECONDS));
            release.countDown();
            a.get(2, TimeUnit.SECONDS);
            b.get(2, TimeUnit.SECONDS);

            assertEquals(2, maxActive.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(2, TimeUnit.SECONDS));
        }
    }
}
```

This test proves both tasks are simultaneously inside the active region. It does not prove they execute CPU instructions simultaneously on two physical cores. Measuring parallel speedup requires a separate benchmark; worker counts, CPU quotas, and OS scheduling affect results.

If the executor had only one thread, this test would time out at `bothStarted`. The timeout exposes a configuration violating the concurrency assumption instead of hanging forever.

## 7. Checking invariants instead of just a single output

Stateful dataflows typically have invariants that must hold across every schedule:

- Total received items equal processed items plus pending items, assuming no drops/rejections.
- No two committed results share the same idempotency key.
- State versions never decrease.
- In-flight operations never exceed the concurrency limit.
- No `onNext` after a terminal signal.
- Each input commits strictly per delivery contract.

### 7.1. Counter invariant

If N tasks each increment a counter exactly once, after all finish:

\[
counter=N
\]

Do not check only a single example `N=2`; run across varied sizes, worker counts, and iterations.

### 7.2. Bounded concurrency invariant

If a limiter allows at most K operations:

\[
0 \leq active \leq K
\]

Track the active count during the test and assert `maxActive` never exceeds K.

### 7.3. Stream invariant

If a subscriber has requested a total of D items and has not cancelled, `onNext` calls must not exceed D. Terminal signals must occur at most once, with no items emitted after termination.

### 7.4. Business invariant

Example for payments:

- One order/version has at most one authorization outcome under the idempotency contract.
- Retrying the same command creates no new payment.
- `OrderPaid` events are published only after business state/outbox commits.

Verify both final state and observable effect counts; correct final output with duplicated side effects is still a bug.

## 8. Happens-before and visibility in tests

A concurrency test must establish synchronization edges so threads observe expected data.

Useful relations in the Java Memory Model:

- Actions before `CountDownLatch.countDown()` happen-before actions after the corresponding successful `await()`.
- Actions before `CyclicBarrier.await()` happen-before the barrier action and actions after threads leave the barrier per the barrier contract.
- Actions inside a task happen-before its result is successfully retrieved via `Future.get()`.
- Actions before submitting a task to an `ExecutorService` happen-before that task begins executing.
- Unlocking a monitor happens-before a subsequent lock of the same monitor.
- Writing a `volatile` variable happens-before a corresponding `volatile` read in synchronization order.

### 8.1. Do not read shared fields casually

If a test writes a variable on a worker and reads it immediately on the main thread without synchronization, visibility is not guaranteed. Use `Future.get`, latches, atomics, `volatile`, or locks.

### 8.2. Do not add `volatile` just to make a test pass

`volatile` guarantees visibility and ordering for field reads/writes, but it does not make read-modify-write operations like `count++` atomic. Use `AtomicInteger` or synchronization when atomic updates are needed.

### 8.3. Tests can inadvertently mask races

If a test wraps the exact code under test in `synchronized` or latches, it can eliminate dangerous interleavings. Synchronization should control the observation points the test needs without unintentionally changing production operation semantics.

## 9. Stress tests and schedule exploration

Deterministic tests verify an intentional schedule. Stress tests scale up runs and contention to increase the chance of surfacing bugs.

### 9.1. Repeated stress tests

A stress test can:

- Run many workers.
- Use diverse and skewed inputs.
- Repeat across many rounds.
- Vary submission order.
- Induce contention on hot keys.
- Inject faults or cancellations at boundaries.
- Check invariants after all tasks finish.

Stress tests should log seeds and sufficient context to reproduce failures. When a failure occurs, save the input, seed, executor config, and operation history.

### 9.2. Stress tests are not proofs

Seeing zero failures after a million runs does not prove every schedule is sound. A rare interleaving might simply not have occurred. Stress tests raise empirical confidence; they do not replace reasoning about synchronization or using schedule exploration tools.

### 9.3. JCStress

JCStress is an OpenJDK harness for testing concurrency behavior and the Java Memory Model across multiple actors and outcomes. It is helpful when checking:

- Field visibility.
- Operation atomicity.
- Observable reorderings.
- Lock-free/atomic algorithms.
- Allowed vs. forbidden outcome sets.

JCStress does not replace application unit/integration tests; it targets low-level concurrency behavior.

### 9.4. Lincheck

Lincheck is a tool for testing concurrent algorithms/data structures on the JVM, commonly used to explore schedules and verify histories against a sequential specification. It fits queues, maps, counters, or stateful structures with clear operation contracts.

When adopting a tool, check version, runtime, and integration with your project's build/test stack.

### 9.5. Property-based testing

Property-based tests generate many inputs and assert properties rather than relying on one fixed example set. For dataflows, properties might include:

- Map-then-collect yields the same values as sequential transformation.
- Partition-then-merge drops no records.
- Per-key sums remain unchanged when input order changes.
- Retrying with the same idempotency key does not increase effect counts.

Combining property-based input generation with stress/schedule exploration tests broader combinations of both data and execution schedules.

## 10. Testing ordering and linearizability

Not every pipeline requires outputs in global order. Before testing ordering, identify the contract:

- Preserve global source order?
- Preserve order only within each partition?
- Preserve order only per key?
- No ordering required, as long as the final result is right?

### 10.1. Linearizability

Linearizability is the property that each concurrent operation appears to take effect atomically at a single point between its invocation and response, while preserving real-time ordering between non-overlapping operations.

For example, a concurrent map must ensure `put`/`get`/`remove` histories can be explained by a valid sequential ordering. Checking only the final state can miss invalid intermediate operation histories.

### 10.2. Operation history

Record:

- Invocation time/order.
- Response time/order.
- Inputs and outputs of each operation.
- Executing thread/actor.
- Observed state/version.

Compare the history against a sequential model or specification. In distributed systems, distinguish linearizability from eventual consistency and per-partition ordering.

### 10.3. Do not assert ordering from logs

Logs from multiple threads may be flushed or interleaved in ways that do not accurately reflect execution order. Use sequence numbers, event timestamps with clear semantics, and synchronization points when testing ordering.

## 11. Testing `CompletableFuture` and `Executor`

### 11.1. Do not join too early

Calling `join` immediately after creating each future accidentally serializes the pipeline:

```java
Result a = futureA.join();
Result b = futureB.join();
```

To test fan-out/fan-in, construct both futures first, then combine them via `thenCombine`/`allOf` or wait on them only after submission.

### 11.2. Controlled executors

A manual executor can queue tasks so the test decides when they run:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    void runNext() {
        Runnable task = tasks.poll();
        if (task == null) {
            throw new IllegalStateException("No queued task");
        }
        task.run();
    }

    void runAll() {
        while (!tasks.isEmpty()) {
            runNext();
        }
    }
}
```

`ManualExecutor` helps test continuation ordering, exception mapping, and graph dependencies without real threads. It does not test data races, memory visibility, or parallel execution because tasks run sequentially on the test thread.

### 11.3. Testing executor rejection

An executor may reject tasks on shutdown or when its queue is full. Verify the graph handles `RejectedExecutionException` and releases resources properly.

### 11.4. Testing cancellation

Check:

- Cancelling before a task begins.
- Cancelling while a task is running.
- Cancelling an aggregate future.
- Cancelling a source future.
- Whether adapters propagate cancellation to HTTP/clients.
- Whether already-sent side effects have ambiguous outcomes needing reconciliation.

Do not assume `cancel(true)` always interrupts or rolls back background operations.

## 12. Testing Reactive Streams

Reactive pipelines have protocol rules that require testing:

- `onSubscribe` is called before any other signal.
- `onNext` never exceeds demand.
- `request(0)` and negative requests trigger `onError`.
- `onError`/`onComplete` are terminal and occur only once.
- No `onNext` after a terminal signal.
- `cancel` prevents further emissions per contract.
- Backpressure propagates across the operator chain.
- Buffer/overflow policies behave correctly when downstream is slow.

### 12.1. Reactive Streams TCK

If implementing a custom Reactive Streams `Publisher`/`Subscriber`, use the Technology Compatibility Kit (TCK) to verify protocol compliance. The TCK catches spec violations, though it does not test business logic, freshness, idempotency, or performance.

### 12.2. Reactor `StepVerifier`

`StepVerifier` lets you declare expectations for items, completion, errors, and demand in a Reactor pipeline. You can request in steps to test backpressure instead of always requesting unboundedly.

### 12.3. Virtual time

For timeouts, retry delays, intervals, and windows, virtual time lets you test logical time without real-time waiting. It makes tests faster and more stable. Virtual time does not test races between real threads; separate concurrency tests are still needed.

### 12.4. RxJava `TestSubscriber`

`TestSubscriber`/`TestObserver` allows checking items, errors, completions, disposal, and certain demand scenarios depending on the abstraction. Choose `Flowable` when testing Reactive Streams backpressure; `Observable` has different semantics.

## 13. Testing distributed dataflows

In distributed execution, schedules are further affected by networks, process failures, partition movement, retries, and duplicate deliveries.

### 13.1. Testing partition independence

Run the same input with varying partition counts and confirm business outcomes remain unchanged if operations are defined as associative/commutative or use proper merge steps.

Not every operation is invariant across partitions/order. For example, floating-point sums may vary slightly by addition order; tests need tolerances or suitable numeric semantics.

### 13.2. Testing retries and duplicates

Resend the same event or rerun a task after an error. Verify:

- Final state is right.
- The sink creates no duplicates outside its contract.
- Idempotency keys are stable.
- Offsets/acks commit only at the proper time.
- Outbox/inbox or transactions preserve consistency.

### 13.3. Fault injection

Inject faults at boundaries:

1. Before sending a request.
2. After the server receives the request but before responding.
3. After database write but before ack.
4. After publishing an event but before marking it published.
5. When an executor/worker loses connectivity.
6. When one partition runs slower than the rest.

Verify recovery, replay, duplicates, and unknown outcomes.

### 13.4. Do not assume global ordering

Many stream processors guarantee ordering only within a partition/key. Tests must follow the contract. If global ordering is required, sequencing/coordination is needed along with its associated cost.

## 14. Concurrency testing vs. parallel benchmarks

Correctness tests should use timeouts generous enough to avoid hangs, yet never assert "must finish within 20 ms." Timing depends on the machine, CI load, GC, and scheduler.

Benchmarks require dedicated design:

| Metric | How to measure |
| --- | --- |
| Throughput | Operations or records per second |
| Latency | p50, p95, p99, and max |
| Speedup | Sequential time divided by parallel time |
| Scalability | Vary workers/cores and observe efficiency |
| Contention | Lock waits, queue waits, CAS retries |
| Resources | CPU, memory, allocations, GC, network, and disk |

### 14.1. JMH

JMH is a JVM benchmark harness that manages warmup, measurement iterations, and microbenchmark pitfalls. Use JMH to measure small operations or pipelines under controlled conditions.

### 14.2. Load tests

Load tests evaluate services/pipelines under near-realistic traffic including network, storage, serialization, and backpressure. They complement JMH rather than replacing it.

### 14.3. Do not use wall-clock assertions to prove parallelism

If two tasks sleep 100 ms and total time is under 150 ms, that is still not solid proof of parallelism. Schedulers, timers, and test hosts introduce noise. Use barriers to prove overlap; use repeated benchmarks to measure performance.

## 15. Flaky tests and stabilization

Concurrency tests easily turn flaky when they rely on timing or uncontrolled shared state.

| Cause | Mitigation |
| --- | --- |
| `Thread.sleep` to guess order | Latches, barriers, futures, or queues |
| Missing timeouts | Timeouts on `await`/`get` and cleanup in `finally` |
| Shared static state | Fresh isolated fixtures per test |
| Unclosed executors | Shutdown and `awaitTermination` in `finally` |
| Asserting log order across threads | Use events/sequences with explicit contracts |
| Randomness without saving seeds | Record seeds and inputs on failure |
| Parallel tests sharing ports/files | Resource isolation or unique fixtures |
| Relying on host speed | Assert invariants, not tiny durations |
| Swallowing exceptions in workers | Call `Future.get` or forward errors to the test thread |
| Failing to release latches on test failure | Open gates in `finally` |
| Too few iterations | Combine deterministic tests with stress/schedule tools |

### 15.1. Cleanup is part of test correctness

If an assertion fails before opening a latch, workers can hang. Place `release`/`countDown` and shutdown inside `finally`. Making threads daemon is no substitute for cleanup.

### 15.2. Propagating worker exceptions

Exceptions thrown inside a `Runnable` submitted to `ExecutorService` are captured in the `Future`. If a test does not call `get()`, it may pass even though the worker failed. Always inspect the `Future` or propagate errors into the test framework.

## 16. Workflow for testing multiple execution schedules

1. **Define invariants:** which results, state, ordering, demand, and side effects must hold?
2. **Map dangerous interleavings:** read-modify-write, cancel-vs-complete, retry-vs-commit.
3. **Separate pure logic from effects:** test transformations independently from boundaries.
4. **Write deterministic tests:** use latches/barriers/phasers to construct specific schedules.
5. **Verify visibility:** use `Future.get`, atomics, `volatile`, or proper synchronization.
6. **Verify concurrency limits:** measure active operations and max active.
7. **Add stress tests:** multiple workers, varied inputs, repeated runs, and seeds.
8. **Use schedule tools:** JCStress/Lincheck for suitable algorithms.
9. **Test protocols:** TCK/StepVerifier/TestSubscriber for reactive streams.
10. **Inject faults:** timeouts, cancellations, duplicates, worker failures, and partial commits.
11. **Test distributed semantics:** partitions, replay, idempotency, and ordering.
12. **Benchmark separately:** JMH/load tests, throughput, latency, and resources.
13. **Keep failures reproducible:** save seeds, operation histories, configs, and traces.

## 17. Practice exercises

### Exercise 1: lost update

Two threads both increment a shared `int` via `count++`.

1. Why is `count++` not atomic?
2. Which interleaving causes a lost update?
3. Which primitive fixes this if only a single counter is needed?

### Exercise 2: schedule control

A test uses `Thread.sleep(100)` to wait for a worker to finish.

1. Why can this test flake?
2. Which primitive is appropriate to wait for a worker to reach a point?
3. Why is a timeout still needed?

### Exercise 3: concurrency overlap

An executor has two workers. Two tasks increment `active` and wait on a latch.

1. What condition proves both tasks were simultaneously in the active region?
2. Does this prove both tasks executed CPU instructions simultaneously on two cores?
3. How should speedup be benchmarked?

### Exercise 4: invariant

N tasks each process one event and increment `processedCount` once.

1. What is the final invariant?
2. What must be awaited before asserting?
3. Why is reading a plain variable from the main thread right after `submit` insufficient?

### Exercise 5: stress testing

A concurrent queue passes 10,000 test iterations.

1. Can we conclude the queue is race-free?
2. Which tools explore schedules better?
3. What information should be saved when a test fails?

### Exercise 6: reactive demand

A subscriber requests 5 items and cancels after the third item.

1. How many items may the publisher emit before cancellation takes effect?
2. How should terminal signals and `onNext` after cancellation be checked?
3. Which tool tests the Reactive Streams protocol?

### Exercise 7: distributed retry

A worker commits a payment successfully but crashes before acking the event. The broker redelivers the event.

1. Why might the side effect repeat?
2. Which invariant must the test check?
3. What mechanism protects the sink?

### Exercise 8: benchmark

A test asserts a parallel pipeline must finish within 50 ms on CI.

1. Why is this assertion unstable?
2. What proves task overlap?
3. What measures speedup?

### Reference answers

- **Exercise 1:** `count++` involves read, add, and write, so two threads can read the same old value and overwrite each other. Use `AtomicInteger.incrementAndGet` or appropriate locking.
- **Exercise 2:** Sleep merely pauses without guaranteeing worker progress; CI load and scheduling alter timing. Use `CountDownLatch`/`Future`/`BlockingQueue`. Timeouts prevent hanging if a worker never arrives.
- **Exercise 3:** Both tasks must increment `active` and wait at the gate; the test opens the gate only after both arrive. That proves overlap, not simultaneous CPU instructions across two cores. Use JMH/load tests and resource metrics to measure speedup.
- **Exercise 4:** `processedCount` must equal N once all tasks finish. Await all `Future`s or a latch reaching 0. Reading a plain variable right after submit guarantees neither completion nor visibility.
- **Exercise 5:** No; stress tests do not cover every schedule. Use JCStress for JMM/low-level concurrency or Lincheck for concurrent data structures/histories. Save seeds, inputs, operation histories, thread configs, and failure traces.
- **Exercise 6:** Before cancellation is processed, items already in flight may be dispatched; once cancellation is processed, emissions must stop per contract. Verify signal sequences and no further `onNext` after cancellation acknowledgment/processing. Use the Reactive Streams TCK or library test utilities.
- **Exercise 7:** The worker may have committed payment without acking, prompting broker redelivery. The invariant is that one business intent creates only one observable payment effect. Use idempotency keys, unique constraints, transactions, or deduplicating sinks.
- **Exercise 8:** CI load, JIT, GC, and scheduling cause wall-clock variance. Use latches/barriers to prove overlap. Use JMH or repeated load tests with warmup/measurement iterations to measure speedup.

## Summary

Testing multiple execution schedules requires combining deterministic concurrency tests, stress/schedule exploration, protocol tests, and fault injection. Latches, barriers, phasers, and futures control interleavings without relying on sleep; invariants and operation histories uncover state/order bugs. Stress tests increase odds of exposing races but do not prove all schedules right; JCStress and Lincheck support specialized concurrency layers. For Reactive Streams, verify demand, signals, cancellation, and backpressure using the TCK or matching test utilities. For distributed dataflows, test retries, duplicates, replay, and partial commits. Finally, correctness and performance are separate goals: use synchronization to prove overlap, and JMH/load tests plus metrics to measure throughput, latency, speedup, and resources. Stable tests must include timeouts, cleanup, and worker exception propagation so bugs are never hidden.
