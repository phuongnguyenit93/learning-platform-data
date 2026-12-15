# Contention Testing and Avoiding Conclusions from a Single Run

Concurrency testing is harder than sequential testing because results depend on how threads are scheduled, memory access ordering, and which *happens-before* relationships are established. A race condition bug may surface only when two operations overlap at an exact moment; a test that passes once does not prove a program is bug-free.

Reliable testing requires combining three approaches: controlling interleavings to reproduce a specific scenario, stress testing to increase the chance of hitting diverse execution schedules, and analyzing outcomes permitted by the Java Memory Model. Each approach provides a different kind of evidence; none completely replaces reasoning about correctness.

## 1. Distinguishing Race Conditions and Data Races

A **race condition** is a logic flaw where the outcome depends on the order or timing of concurrent operations. For example, two threads both check available capacity and both reserve slots, causing total reservations to exceed the limit.

A **data race** occurs when two operations access the same variable, at least one is a write, and those operations are not ordered by a happens-before relationship. A data race can cause a thread to observe stale values or produce unexpected state.

The two concepts are related but not synonymous. A race condition can occur even when each variable is accessed in a thread-safe manner, if a multi-step sequence is non-atomic. Conversely, a data race is a serious concern under the Java Memory Model.

For example, `count++` consists of reading, adding, and writing. Even if `count` is declared `volatile`, the full expression is not an atomic operation. Two threads can read the same value and write the same result, losing an increment. Use `AtomicInteger.incrementAndGet()`, `VarHandle` CAS, or a lock appropriate for the invariant.

## 2. Why Is One Run Not Enough?

The thread scheduler can pick different execution orders across runs. Outcomes are also influenced by CPU core count, system load, JIT compilation, garbage collection, the runtime, CPU architecture, and other synchronization operations in the program.

A test can run thousands of times without hitting a buggy interleaving. That only shows the bug did not appear in the observed schedules. It does not prove that schedule cannot happen.

Conversely, adding `System.out.println()`, a debugger, or `Thread.sleep()` can alter timing and make a bug disappear or appear more frequently. Changing timing does not create a reliable synchronization contract.

Therefore, do not conclude code is thread-safe simply because:

- Running it once produced the expected result.
- Running it many times on an x86 machine showed no errors.
- Adding `sleep()` between two operations made the bug stop appearing.
- It was tested only with one thread or a small dataset.
- A stress test did not observe an invalid outcome.

## 3. Using Synchronization Primitives to Control Interleavings

Instead of hoping the scheduler produces the exact order to test, actively coordinate threads with synchronization tools:

- `CountDownLatch`: one or more threads wait until a number of operations are ready or an event occurs.
- `CyclicBarrier`: multiple threads wait together at a point and proceed once all participants arrive.
- `Phaser`: coordinates multiple phases when the number of participants can change.
- `Semaphore`: limits how many threads can enter a region or use a resource concurrently.
- `Exchanger`: exchanges data between two threads at a synchronization point.
- `Future.get()` or `Thread.join()`: waits for a task to finish and creates an observation boundary for results.

For example, to reproduce a lost update, make both threads read the initial value first, and only then open a gate for both to write. `CountDownLatch` enforces that order without `sleep()`.

```text
Thread A: read 0 ---- wait ---- write 1
Thread B: read 0 ---- wait ---- write 1
                         ^
              main opens write gate

Plain counter result: 1 instead of 2
```

This is a controlled test for a specific interleaving. It does not depend on whether the scheduler happens to run two reads simultaneously.

## 4. Stress Testing: Increasing Iterations and Contention

Stress tests run multiple threads performing operations concurrently over a period or large number of iterations. The goal is to increase the number of interleavings explored and expose rare bugs.

Example with an atomic counter:

```java
AtomicInteger counter = new AtomicInteger();

Runnable task = () -> {
    for (int i = 0; i < 100_000; i++) {
        counter.incrementAndGet();
    }
};
```

When two tasks complete, the expected result is `200_000`. If an ordinary `int` with `count++` is used without synchronization, the result may be lower. However, stress tests should not rely on a plain counter definitely failing on every run; a single run might happen not to expose a lost update.

To make stress tests meaningful:

1. Use many workers rather than just two threads if real workloads have multiple contenders.
2. Make iteration counts large enough while keeping test duration bounded.
3. Start workers close together with a barrier or latch to maximize overlap.
4. Check final invariants, not just an intermediate value.
5. Repeat the test across multiple processes or CI runs to explore more schedules.
6. Test across the JDKs, operating systems, and CPU architectures the application supports.
7. Collect errors from every worker via `Future.get()` or equivalent; do not let exceptions in workers go unnoticed.

Stress tests increase empirical confidence but do not prove all interleavings are correct. For memory-ordering bugs, also examine outcomes permitted by the Java Memory Model.

## 5. Testing According to the Java Memory Model

The Java Memory Model (JMM) specifies when a write is guaranteed to be visible to another thread and which orderings are permitted. When designing tests, identify happens-before relationships rather than reasoning solely from source line order.

Some key relationships:

- Operations within a single thread are ordered by program order.
- A write to a `volatile` variable synchronizes-with subsequent reads of that same volatile variable.
- Unlocking a monitor happens-before the next lock of that same monitor.
- Calling `Thread.start()` happens-before actions in the started thread.
- Actions of a completing thread happen-before another thread detects termination via `join()`.
- Actions before `CountDownLatch.countDown()` happen-before actions after another thread successfully returns from `await()` on that latch.
- Actions inside an asynchronous task happen-before actions after the caller retrieves the result via a successful `Future.get()` under `Future`'s memory consistency effects.

With `VarHandle`, `setRelease()` and `getAcquire()` can create a data publication relationship: the writing thread writes `payload` before the release, then sets the flag; if the reading thread reads the flag with acquire and sees the matching release value, reads after the acquire can observe the published `payload`.

### Do Not Assert Against an Outcome That Is Permitted

Suppose two threads write two independent variables without synchronization. If a test requires one thread to always see both new values solely because the writing thread ran earlier in wall-clock time, the test is assuming a happens-before relationship that does not exist.

Before writing assertions, determine:

1. Which outcomes are forbidden by the JMM?
2. Which outcomes remain permitted due to lack of synchronization?
3. Which happens-before relationships does the test establish?
4. Does the assertion rely on an unguaranteed execution order?

When multiple outcomes are valid, the test must accept the set of valid outcomes rather than forcing a single result. Not observing a rare outcome in a single run does not mean the JMM forbids that outcome.

## 6. Testing Visibility Separately from Atomicity

Visibility and atomicity are distinct requirements:

- **Visibility:** whether the reading thread sees data published by another thread.
- **Atomicity:** whether an operation executes as an indivisible unit that cannot be interleaved.
- **Ordering:** whether preceding and subsequent operations are observed in the order required by the memory model contract.

`volatile` supports visibility and ordering for volatile reads/writes, but does not turn a `read → modify → write` sequence into an atomic operation. `AtomicInteger.incrementAndGet()` provides an atomic increment. `VarHandle` lets you pick access modes like acquire/release or compare-and-set to fit the algorithm.

Tests must verify the right property. A test seeing a new payload does not by itself prove compound updates are atomic; a test seeing the right final counter does not by itself prove all related data fields were published in proper order.

## 7. Complete Java Example: Controlled Race, Counter Stress, and Release/Acquire

The program below has three parts:

1. Uses two latches to force two threads to read `0` before being allowed to write, deterministically reproducing a lost update.
2. Uses two threads to increment an `AtomicInteger` 200,000 times in total and checks the result after both tasks finish.
3. Uses `VarHandle.setRelease()` and `getAcquire()` to publish a payload before the reading thread receives the flag.

Create the file `ConcurrencyEvidenceDemo.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrencyEvidenceDemo {
    private static int plainValue;
    private static int payload;
    private static int readyFlag;
    private static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findStaticVarHandle(
                    ConcurrencyEvidenceDemo.class, "readyFlag", int.class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    private static void demonstrateControlledLostUpdate(ExecutorService executor)
            throws Exception {
        plainValue = 0;
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrite = new CountDownLatch(1);

        Future<?> first = executor.submit(() -> {
            int observed = plainValue;
            bothRead.countDown();
            if (!allowWrite.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Write gate timed out");
            }
            plainValue = observed + 1;
            return null;
        });
        Future<?> second = executor.submit(() -> {
            int observed = plainValue;
            bothRead.countDown();
            if (!allowWrite.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Write gate timed out");
            }
            plainValue = observed + 1;
            return null;
        });

        if (!bothRead.await(5, TimeUnit.SECONDS)) {
            allowWrite.countDown();
            throw new IllegalStateException("Workers did not reach the read gate");
        }
        allowWrite.countDown();
        first.get(5, TimeUnit.SECONDS);
        second.get(5, TimeUnit.SECONDS);
        System.out.println("Controlled plain increment result: " + plainValue);
    }

    private static void demonstrateAtomicContention(ExecutorService executor)
            throws Exception {
        AtomicInteger counter = new AtomicInteger();
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Future<?> first = executor.submit(() -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start gate timed out");
            }
            for (int i = 0; i < 100_000; i++) {
                counter.incrementAndGet();
            }
            return null;
        });
        Future<?> second = executor.submit(() -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start gate timed out");
            }
            for (int i = 0; i < 100_000; i++) {
                counter.incrementAndGet();
            }
            return null;
        });

        if (!ready.await(5, TimeUnit.SECONDS)) {
            start.countDown();
            throw new IllegalStateException("Workers did not become ready");
        }
        start.countDown();
        first.get(10, TimeUnit.SECONDS);
        second.get(10, TimeUnit.SECONDS);
        System.out.println("Atomic increment result: " + counter.get());
    }

    private static int awaitPublishedPayload(CountDownLatch readerStarted)
            throws InterruptedException {
        readerStarted.countDown();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while ((int) READY.getAcquire() == 0) {
            if (System.nanoTime() - deadline >= 0) {
                throw new IllegalStateException("Publication timed out");
            }
            Thread.onSpinWait();
        }
        return payload;
    }

    private static void demonstrateReleaseAcquire(ExecutorService executor)
            throws Exception {
        payload = 0;
        readyFlag = 0;
        CountDownLatch readerStarted = new CountDownLatch(1);
        Future<Integer> reader = executor.submit(
                () -> awaitPublishedPayload(readerStarted));

        if (!readerStarted.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Reader did not start");
        }
        Future<?> writer = executor.submit(() -> {
            payload = 42;
            READY.setRelease(1);
            return null;
        });

        writer.get(5, TimeUnit.SECONDS);
        System.out.println("Release/acquire payload: " + reader.get(5, TimeUnit.SECONDS));
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            demonstrateControlledLostUpdate(executor);
            demonstrateAtomicContention(executor);
            demonstrateReleaseAcquire(executor);
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Compile and run with JDK 9 or later:

```bash
javac --release 9 -Xlint:all ConcurrencyEvidenceDemo.java
java ConcurrencyEvidenceDemo
```

Stdout output:

```text
Controlled plain increment result: 1
Atomic increment result: 200000
Release/acquire payload: 42
```

In the first part, both workers must read `plainValue` before the main thread opens `allowWrite`. Thus both compute `0 + 1` and write `1`; one increment is lost. This interleaving is controlled by latches, not an accidental scheduler outcome.

In the second part, both workers start after signaling readiness together. `AtomicInteger` ensures each increment is atomic, so the final sum is `200000`. `Future.get()` waits for both tasks to complete and lets the main thread inspect the result.

In the third part, the writer writes `payload` before `setRelease(1)`. The reader loops on `getAcquire()` until it observes `1`, and only then reads `payload`. When acquire reads the value published by release, the payload written before release is visible under the memory semantics of that operation pair.

The program uses timeouts on latches and Futures so the test fails clearly if workers make no progress. The executor is shut down in `finally`. Timeouts in tests are safeguards against hangs; they are not a way to synchronize data.

## 8. Test Patterns That Lead to False Conclusions

### Using `Thread.sleep()` to Force Ordering

`sleep()` only pauses the current thread. It creates no happens-before relationship between data operations and does not guarantee another thread has reached a specific point. Use latches, barriers, or an explicit synchronization protocol to control order.

### Relying on `println()` to Test Visibility

Printing logs changes timing and may introduce synchronization inside the stream implementation. Do not use log line order as sole evidence of visibility or atomicity. Collect results into appropriate variables or queues and inspect them after tasks finish.

### Ignoring Exceptions in Workers

If creating a `Thread` manually without forwarding exceptions to the test thread, a test may still report passing even though a worker failed. Use `ExecutorService.submit()` and call `Future.get()`, or use a test framework that collects failures from all workers.

### Unbounded Waits

A deadlock in a test can hang CI indefinitely. Use timeouts for latches, barriers, Futures, and executor awaits; on failure, release waiting gates, cancel tasks if appropriate, and shut down the executor.

### Asserting a Random Interleaving

Do not write tests requiring the scheduler to produce one specific schedule merely because the code lines look that way. If a specific schedule is needed, control it with synchronization primitives. If the goal is exploring many schedules, use stress tests and accept that a test may not reproduce every schedule.

### Confusing Correctness Tests with Benchmarks

Test execution time is not a reliable performance measurement. JIT, warm-up, GC, the scheduler, and machine load heavily affect timing. Verify correctness with assertions and invariants; measure performance with a benchmark harness like JMH using a proper benchmark design.

## 9. Specialized Testing Tools

For lock-free algorithms or questions about Java Memory Model outcomes, you can use OpenJDK **jcstress**. It is a harness dedicated to low-level concurrency testing: declare actors, run many iterations across JVM/hardware, and classify observed outcomes into valid or suspect states.

`jcstress` adds empirical evidence for litmus tests; it does not replace understanding the JMM and does not prove an outcome is impossible merely because it was not observed. Use a version compatible with the project's JDK and build setup.

For performance problems, use JMH instead of timing loops in unit tests. A benchmark requires warm-up, forking, dead-code elimination control, and representative workloads. Do not use benchmark results to conclude algorithm correctness.

## 10. Testing Across Multiple Environments

Concurrency outcomes can differ across machines and runtimes. For libraries or applications supporting multiple environments, test across:

- The JDK versions the project commits to supporting.
- Operating systems and CPU architectures present in deployment environments, such as x86-64 and AArch64.
- Varying processor counts and varying background loads.
- Executor configurations, worker counts, and data sizes close to production.
- Repeated CI runs to increase the chance of catching rare bugs.

Not every project needs this entire matrix. Choose environments based on support scope and the risk level of the concurrent code.

## 11. Recommended Testing Workflow

1. Explicitly state the invariant: what must always hold after every interleaving?
2. Identify shared variables, read/write operations, and relevant synchronization edges.
3. Analyze outcomes permitted by the JMM; do not assume ordering based solely on real time.
4. Write controlled tests using latches/barriers for critical interleavings.
5. Write stress tests with multiple workers and sufficient iterations; check invariants after all tasks finish.
6. For memory-ordering or lock-free code, supplement with `jcstress` litmus tests where appropriate.
7. Collect exceptions from every worker, set timeouts, and always clean up executors/resources.
8. Run across target JDKs/CPUs and repeat in CI.
9. Use JMH separately when performance measurement is needed; do not mix benchmarks with correctness assertions.
10. Document evidence boundaries: which interleavings the tests covered and which outcomes remain unverified.

## 12. Checklist Before Trusting a Concurrency Test

- [ ] Invariants to protect are clearly described.
- [ ] Tests do not use `sleep()` as a synchronization mechanism.
- [ ] Critical interleavings are controlled with latches, barriers, or equivalent tools.
- [ ] Stress tests use multiple workers, are time-bounded, and verify results after completion.
- [ ] Exceptions from all tasks are propagated back to the test thread.
- [ ] Latches, Futures, and executors all have appropriate timeouts/cleanup.
- [ ] Assertions require only what synchronization and the JMM guarantee.
- [ ] Visibility, atomicity, and ordering are tested separately when needed.
- [ ] Safety is not assumed simply because an invalid outcome has not appeared yet.
- [ ] Benchmarks are separated from correctness tests.

Good concurrency testing requires combining controlled interleavings, stress testing, and reasoning under the Java Memory Model. A single passing run is just one observation; confidence comes from clear invariants, proper synchronization, testing many schedules, and knowing exactly which outcomes are permitted.