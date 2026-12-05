# Verifying Concurrency Assumptions Instead of Relying on Delays or Log Order

In a multi-threaded Java program, a run that “looks right” does not prove the program is properly synchronized. Threads can run faster or slower depending on CPU load, JIT, OS, and hardware; logging can alter execution schedules; and a test repeated thousands of times may still fail to hit the interleaving that triggers a bug.

The Java Memory Model (JMM) provides formal rules to reason about visibility, ordering, and data races. Therefore, when verifying concurrent code, you must check **synchronization contracts and permitted outcomes**, instead of using `Thread.sleep`, timestamps, or log line order as evidence. Tools such as `CountDownLatch`, `CyclicBarrier`, `Future`, and specialized concurrency testing frameworks help construct intentional tests; they must also be used carefully so they do not inadvertently mask the very bug you want to test.

This practice-oriented lesson remains relevant to modern Java: building tests with explicit coordination, defining proper assertions, testing multiple interleavings, detecting when a test harness introduces extra happens-before edges, and distinguishing empirical testing from a JMM proof.

## 1. Why Are Delays Not a Synchronization Mechanism?

A common way people try to “wait for the other thread to finish writing” is:

```java
static int data;
static boolean ready;

static void writer() {
    data = 42;
    ready = true;
}

static void reader() throws InterruptedException {
    while (!ready) {
        Thread.sleep(1);
    }
    System.out.println(data);
}
```

This snippet has a data race on `ready`. `sleep(1)` only asks the thread to pause; it does not create a synchronizes-with or happens-before relationship with the writing thread. The loop may run for a long time, read stale values, or behave differently from what the author anticipated. The compiler/JIT is also allowed to optimize reads of normal variables under JMM rules, so you must not assume the loop will always observe the write.

Replacing `1` with `100` or `1000` milliseconds only changes the wait duration, not the memory relationships. Similarly, adding a sleep after starting threads does not make shared data safe.

### Proper Verification Starts from the Contract

Before writing a test, answer three questions:

1. **What must be guaranteed?** For example: after a task completes, its result must be visible; two updates to the same counter must not be lost.
2. **Which mechanism creates the guarantee?** For example: `volatile`, the same monitor, `Lock`, atomic operations, `CountDownLatch`, `Future.get()`, or a concurrent collection.
3. **Which outcomes are permitted and which outcomes are forbidden?** Assertions must describe the contract, not rely on a hoped-for execution schedule.

A test can verify the observable behavior of an API. It cannot replace verifying that the data path actually has a happens-before relationship under the JMM.

## 2. Log Order Is Not Memory Order

Suppose two threads write logs:

```java
// Thread A
shared = 10;
logger.info("A wrote shared");

// Thread B
logger.info("B reads shared={}", shared);
```

If the log displays A's line before B's line, you cannot automatically conclude that the write `shared = 10` happens-before the read of `shared`. Logs reflect when messages are submitted or written to a sink according to the logger implementation, not necessarily the complete order of memory accesses in the program.

Furthermore, logging can **alter the very execution schedule being observed**:

- Formatting messages, fetching timestamps, internal locking, and performing I/O can slow a thread down.
- A logger or appender may use locks/queues to serialize log writes. Those operations can introduce extra synchronization between threads that both go through the logger.
- When logging is enabled, a race bug may occur less frequently; when logging is disabled or the log level changes, the bug reappears.
- Timestamps have their own resolution and drift; two close events can have identical timestamps or be written out in a different order than when they occurred.

Logs are useful for diagnosis, but **they are not proof of happens-before**. Use them to find clues, then identify the synchronization relationships in code and verify with assertions or appropriate tools.

## 3. Distinguishing Three Types of Concurrency Tests

| Test type | Purpose | Tools/approach | Limitations |
| --- | --- | --- | --- |
| **Coordinated protocol tests** | Verify business steps and state are coordinated properly | `CountDownLatch`, `CyclicBarrier`, `Future`, queues | The harness itself can create HB and hide bugs if latches are misplaced |
| **Contention/stress tests** | Run many threads and many iterations to increase the chance of hitting rare interleavings | Executors, loops, repeated workloads, timeouts | Does not prove all schedules are correct; failing to reproduce a bug is not enough |
| **Memory-model/litmus tests** | Check observable outcomes of a small pattern with many ways to interleave | JCStress or specialized tools | Requires understanding states, outcomes, and how the tool coordinates; does not replace proper design |

A good test suite often combines multiple layers: unit tests for functional contracts, coordinated tests for protocols, stress tests for durability, and litmus tests for critical JMM assumptions.

## 4. Use CountDownLatch to Coordinate, Not sleep

`CountDownLatch` fits when a test needs to wait for one or more events to happen. For example, the main thread waits for both workers to finish before checking the update count:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

class LatchTest {
    public static void main(String[] args) throws InterruptedException {
        AtomicInteger completed = new AtomicInteger();
        CountDownLatch done = new CountDownLatch(2);

        Runnable task = () -> {
            try {
                completed.incrementAndGet();
            } finally {
                done.countDown();
            }
        };

        Thread first = new Thread(task, "worker-1");
        Thread second = new Thread(task, "worker-2");
        first.start();
        second.start();

        done.await();
        System.out.println(completed.get()); // 2
    }
}
```

`countDown()` decrements the counter; `await()` waits until the counter reaches 0. The memory consistency contract of `CountDownLatch` guarantees that actions before `countDown()` happen-before actions after a corresponding `await()` returns successfully.

In the example, the latch does not merely make the main thread “wait long enough”; it provides a verifiable completion condition. However, because `AtomicInteger` already guarantees atomic updates and `await` publishes actions before `countDown`, this example tests **the completion protocol**, not whether a normal variable has visibility without synchronization.

### 4.1. Use Timeouts So Tests Do Not Hang

Concurrency tests should have a time limit so a deadlock or an unfinished worker does not hang the suite indefinitely:

```java
boolean finished = done.await(5, java.util.concurrent.TimeUnit.SECONDS);
if (!finished) {
    throw new AssertionError("Workers did not finish in time");
}
```

A timeout is a **limit for the test**, not a data synchronization mechanism. If a timeout occurs, the test knows the protocol did not finish within the deadline; it does not prove whether the cause was visibility, deadlock, or a failed worker. Task state and exceptions must be collected for diagnosis.

### 4.2. Use a Start Gate to Align Start Points Closely

```java
import java.util.concurrent.CountDownLatch;

CountDownLatch start = new CountDownLatch(1);
CountDownLatch done = new CountDownLatch(2);

Runnable worker = () -> {
    try {
        start.await();
        performOperation();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    } finally {
        done.countDown();
    }
};

Thread a = new Thread(worker);
Thread b = new Thread(worker);
a.start();
b.start();

start.countDown(); // Cho cả hai worker bắt đầu tiếp tục.
done.await();
```

A start gate helps prevent the first worker from finishing before the second worker is even created. It does not guarantee the two operations execute strictly in parallel, nor does it force the scheduler to produce every possible interleaving. Use it to increase contention at a critical section, not as a tool for exact instruction-by-instruction control.

## 5. Caution: A Test Harness Can Accidentally Fix the Bug

This is especially important when testing JMM behavior. If the goal is to test a data publication mechanism, do not place a latch after the write and make the reader wait on that latch and then conclude the original mechanism is safe.

Example:

```java
int data;
boolean ready;
CountDownLatch published = new CountDownLatch(1);

// Writer
data = 42;
ready = true;
published.countDown();

// Reader
published.await();
if (ready) {
    use(data);
}
```

After `await()` returns, the reader has a happens-before relationship with actions before `countDown()`. Therefore, the test harness has already published `data` to the reader via the latch, regardless of whether `ready` is volatile or a normal variable. This test **no longer tests** whether the `ready`/`data` pair itself establishes proper publication.

This is not a bug in `CountDownLatch`; the latch behaves according to its contract. The mistake lies in how synchronization is placed in the test relative to what is being verified.

### Proper Thinking

- If testing **a latch-based protocol**, test the latch and the state after the latch completes.
- If testing **volatile publication**, the test needs to observe the volatile relationship of the production code, avoiding adding another synchronization edge covering the very data being measured.
- If testing **data race/litmus outcomes**, use a dedicated framework or design a test harness with a clear analysis of the HB edges the harness introduces.
- Document clearly in test comments which synchronization belongs to production code and which synchronization serves only test coordination.

There is no simple trick that turns an ordinary multi-threaded test into complete proof for all JMM executions. For questions about the validity of an outcome, you must reason from the JMM and use specialized testing tools to supplement empirical evidence.

## 6. Use Future to Collect Results and Propagate Exceptions

`ExecutorService` and `Future` help run tasks, wait for results, and observe failures. You do not need to write a manual `done` flag just to know a task finished:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class FutureTest {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<Integer> future = executor.submit(() -> {
                int subtotal = 20;
                return subtotal * 2;
            });

            int result = future.get();
            if (result != 40) {
                throw new AssertionError("Unexpected result: " + result);
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

The executor memory consistency contract guarantees actions before submit happen-before actions in the task; actions in the task happen-before actions after retrieving the result via `Future.get()`. `get()` also propagates task errors to the caller as `ExecutionException`.

In real tests:

- Use `get(timeout, unit)` to bound wait time.
- Check specific results or exceptions instead of merely waiting until the task is “no longer running”.
- Always shut down the executor in `finally` or use appropriate lifecycle management.
- If `get()` throws `InterruptedException`, restore the interrupt status when the current layer cannot propagate the exception: `Thread.currentThread().interrupt()`.

Example using a timeout:

```java
Integer result = future.get(3, java.util.concurrent.TimeUnit.SECONDS);
```

`TimeoutException` indicates the result was not ready within the specified time interval. It does not automatically cancel the task; if cancellation is needed, call `cancel(true)` and design the task to respond properly to interruption.

## 7. Verifying Atomicity by Final Result, Not by Logs

A common example is multiple threads incrementing a counter. With `volatile int`, `count++` is not atomic because it consists of read, add, and write. Use `AtomicInteger` to ensure each increment is an atomic operation:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

class CounterStress {
    public static void main(String[] args) throws InterruptedException {
        int workers = 8;
        int incrementsPerWorker = 100_000;
        AtomicInteger count = new AtomicInteger();
        CountDownLatch done = new CountDownLatch(workers);

        for (int i = 0; i < workers; i++) {
            new Thread(() -> {
                try {
                    for (int j = 0; j < incrementsPerWorker; j++) {
                        count.incrementAndGet();
                    }
                } finally {
                    done.countDown();
                }
            }).start();
        }

        done.await();
        int expected = workers * incrementsPerWorker;
        int actual = count.get();
        if (actual != expected) {
            throw new AssertionError(
                    "expected=" + expected + ", actual=" + actual);
        }
    }
}
```

The assertion checks a clear invariant: after all workers finish, the total number of increments must equal `workers * incrementsPerWorker`. The latch guarantees all workers have finished before reading the result; `AtomicInteger` guarantees no increment is lost.

If `AtomicInteger` is replaced with a regular `int` or `volatile int` field, the test may fail and often exposes lost updates under sufficient load. However, the test **may still pass** on some runs. A passing run does not prove a regular increment is safe; the conclusion must be based on the fact that `count++` is not an atomic operation under the JMM.

### Why Not Log Every Increment?

Logging inside a loop of hundreds of thousands of iterations:

- Slows the test down significantly and can serialize threads at the logger.
- Generates heavy I/O, making the test load no longer resemble real workloads.
- Makes results hard to read and increases the risk of test timeouts caused by logging.

Instead, collect final results or thread-local aggregate metrics, then assert after workers complete.

## 8. Use CyclicBarrier to Test Contention Phases

`CyclicBarrier` lets a group of threads wait for each other at a point, then proceed together. It is useful when a test has multiple rounds or needs to synchronize workers before the next phase.

```java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class BarrierTest {
    public static void main(String[] args) throws Exception {
        int parties = 2;
        CyclicBarrier barrier = new CyclicBarrier(parties);
        ExecutorService pool = Executors.newFixedThreadPool(parties);

        try {
            Future<?> first = pool.submit(() -> {
                prepareFirst();
                barrier.await();
                runFirstPhase();
                return null;
            });

            Future<?> second = pool.submit(() -> {
                prepareSecond();
                barrier.await();
                runSecondPhase();
                return null;
            });

            first.get();
            second.get();
        } finally {
            pool.shutdown();
        }
    }

    static void prepareFirst() { }
    static void prepareSecond() { }
    static void runFirstPhase() { }
    static void runSecondPhase() { }
}
```

A barrier is useful for ensuring both workers reach the rendezvous point before continuing. It does not guarantee `runFirstPhase()` and `runSecondPhase()` literally execute in parallel; the scheduler can still let one worker run ahead. The memory consistency contract of `CyclicBarrier` also creates synchronization between actions before `await()` of the threads and actions after the corresponding barrier.

Because a barrier creates HB, do not place it between a write/read path if the goal is to prove that data path needs no synchronization. Use barriers to test **coordinated phases**, and separate litmus tests for visibility if needed.

## 9. Verifying Publication and Visibility by the Right Mechanism

When one thread creates an object and shares the reference with another thread, the question is not only “does the reader see the object?” but also “which initialized state is the reader guaranteed to see?”.

### 9.1. Verifying via a volatile Reference

```java
final class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class ConfigPublication {
    private volatile Config current;

    void publish() {
        current = new Config(8080, "api.internal");
    }

    Config read() {
        return current;
    }
}
```

A test can call `publish()` and then use an explicit completion mechanism to wait for the worker to read the result; assertions check `port` and `host`. However, recognize that the latch/Future used to signal completion also has memory consistency effects. That test verifies **the API flow and returned data**; that the volatile reference creates the publication guarantee must still be established from the JMM and the volatile contract.

### 9.2. Do Not Use a Latch-Based Test to Conclude volatile Is Redundant

If you remove `volatile` from `current` and the test still passes because the reader only runs after `done.await()`, that is not proof that removing volatile is safe. The latch may have published the object to the reader. To change a synchronization mechanism in production code, you must prove another HB edge protects every access path, not merely rely on a test result.

### 9.3. Assert Invariants Rather Than a Specific Order

For example, if the API only requires “all submitted tasks complete before returning”, the test should assert the count of completed tasks and the final results. Do not require logs to appear in order A, B, C unless that order is part of the contract.

If ordering truly matters, there must be a deterministic ordering mechanism (sequence number, lock, single-thread executor, ordered queue, etc.) and you should test that mechanism itself.

## 10. Stress Tests and Litmus Tests: Setting the Right Expectations

### 10.1. Stress Tests

Stress tests increase worker counts, iteration counts, and input diversity to increase the chance of encountering rare interleavings. A stress test should:

- Use reproducible seeds or inputs if the test has randomness.
- Have time limits and resource limits.
- Collect assertions/results rather than relying on logging every operation.
- Record JDK, configuration, worker count, and workload when reporting failures.
- Run repeatedly in CI or dedicated environments, without treating pass counts as proof.

A good stress test helps **find bugs**; it cannot prove an outcome can never happen.

### 10.2. Litmus Tests for the Java Memory Model

A litmus test is a small program designed to observe the outcomes of a memory access pattern. Example of store buffering:

```java
// Shared, ban đầu x = 0, y = 0

// Thread 1
x = 1;
r1 = y;

// Thread 2
y = 1;
r2 = x;
```

With unsynchronized regular variables, the outcome `r1 == 0 && r2 == 0` is one of the results that must be understood under the JMM. Changing the variables to `volatile` changes the ordering constraints and the set of permitted outcomes. Not seeing a particular outcome in one run is not enough to conclude that outcome is forbidden.

For memory model patterns, a specialized tool such as **JCStress** (OpenJDK's concurrency testing project) is more suitable than a hand-written loop. JCStress lets you describe actors, state, and permitted/forbidden outcomes and run them repeatedly across JVMs/environments. This is a supplementary tool, not a Java SE API, and must be added to your build/test setup according to the instructions for the version in use.

### 10.3. Describe Outcomes Before Running

Before writing a litmus test, build a table:

| Outcome | Meaning | Assessment |
| --- | --- | --- |
| `r1 == 1 && r2 == 1` | Both threads see each other's write | Possible |
| `r1 == 0 && r2 == 1` | Thread 1 does not yet see y, Thread 2 sees x | Possible |
| `r1 == 1 && r2 == 0` | Thread 1 sees y, Thread 2 does not yet see x | Possible |
| `r1 == 0 && r2 == 0` | Each thread reads the initial value of the other's variable | Permitted with two unsynchronized regular variables; forbidden if both `x` and `y` are `volatile` |

When both `x` and `y` are `volatile`, volatile accesses must obey a global synchronization order consistent with each thread's program order. With store buffering, that order cannot simultaneously allow both reads to see `0`, so the outcome `r1 == 0 && r2 == 0` is forbidden. When using only unsynchronized regular variables, the JMM permits this outcome due to data races and valid reorderings. Permitted/forbidden outcomes must be determined from the memory model, not inferred from test run counts.

## 11. Things Concurrency Tests Cannot Prove on Their Own

| Observation in test | Insufficient to conclude | Still needed |
| --- | --- | --- |
| Test passes 10,000 times | No race or stale read | Analyze HB, atomicity, and outcomes under the JMM |
| Writer log appears before reader log | Writer happens-before reader | Identify actual synchronization between write/read operations |
| Reader thread sees new value on local machine | Every CPU/JVM must see the same | Rely on the JMM and publication mechanisms |
| Adding `sleep(100)` makes the bug disappear | Data race is fixed | Replace with proper synchronization; sleep does not create HB |
| Using a latch and removing volatile still passes the test | Volatile is unnecessary | Check whether the latch created an HB edge covering the data |
| No `ConcurrentModificationException` | Collection is thread-safe | Check the thread-safety contract of the implementation |
| A test does not time out | No deadlock in any schedule | Analyze lock ordering, timeouts, and stress tests |
| Final result is right in one run | Every interleaving preserves invariants | Check atomicity, locks, and forbidden outcomes |

## 12. Checklist for Building Reliable Concurrency Tests

1. State the **invariants** clearly: e.g., update counts are not lost, results are only read after publication, or a task is claimed only once.
2. Document **shared variables** and which threads read/write them.
3. Draw the expected HB edges: program order, volatile, monitor, lock, latch, barrier, queue, submit/get, start/join.
4. Distinguish synchronization belonging to **production code** from synchronization belonging to **the test harness**.
5. Use latches/barriers for phase coordination; do not use sleep as a completion signal.
6. Set timeouts so tests do not hang, but treat timeouts as distinct failures.
7. Assert program invariants and outcomes; do not assert a log order if that order is not part of the contract.
8. Collect exceptions from workers via `Future.get()` or a clear error propagation mechanism.
9. Run stress tests to increase the chance of catching rare bugs; use JCStress for small, ordering-sensitive JMM assumptions.
10. When tests pass, still verify JMM logic. Tests are empirical evidence for the schedules executed, not proof for all schedules.

## 13. Practice Exercises

### Exercise 1 — Why Doesn't sleep Fix Visibility?

One thread writes `result = 42`, then writes `done = true`; another thread loops `while (!done) Thread.sleep(5)` and then reads `result`. Both variables are regular variables.

**Answer:** sleep does not create synchronizes-with. `done` has a data race and there is no guarantee the reader observes the write; volatile, monitors, or an appropriate synchronization primitive must be used.

### Exercise 2 — Does a Latch Make a Test Meaningless?

The writer writes `payload = 7` and calls `ready.countDown()`. The reader calls `ready.await()` and then reads `payload`. Later, the team removes volatile from `payload` and concludes volatile is unnecessary because the test still passes.

**Answer:** the conclusion is invalid. Actions before `countDown()` happen-before actions after `await()` returns; the latch published `payload`. The test verifies the latch protocol, not that a different read path without the latch is safe.

### Exercise 3 — Choosing a Coordination Tool

A test has two workers that must finish a preparation step together before starting a measurement phase. After the measurement phase, the main thread needs to wait for both to finish and retrieve exceptions.

**Answer:** use `CyclicBarrier` for the rendezvous point; use `Future`/`Future.get()` to wait for tasks and retrieve exceptions; set timeouts on barrier and get to prevent hanging tests. No sleep is needed for timing.

### Exercise 4 — Which Assertion Is Right?

A test runs multiple workers incrementing an `AtomicInteger` exactly N times per worker. Which assertion is more appropriate: (A) worker 1's log always appears before worker 2's; (B) after all workers finish, the value equals the total number of increments?

**Answer:** (B), because it checks the counter's invariant. (A) is valid only if log order is part of a designed contract protected by an explicit ordering mechanism.

### Exercise 5 — Does a Stress Test Prove There Is No Data Race?

A test runs one billion iterations without seeing a stale read. Can we conclude the program has no data race?

**Answer:** no. A stress test only tells you no failure was observed in those runs. You must analyze HB relationships, atomicity, and JMM outcomes; use litmus tests/JCStress to supplement empirical verification when needed.

## Takeaways

- Delays, sleep, timestamps, and log order **do not create or prove** happens-before relationships.
- Use `CountDownLatch`, `CyclicBarrier`, `Future`, and concurrent APIs according to their contracts to coordinate and collect results.
- A test harness can create HB itself and accidentally mask bugs in the mechanism being tested; always analyze synchronization added by the test.
- Assert program invariants and outcomes; do not assert a log order if that order is not part of the contract.
- Stress tests help find rare bugs; litmus tests/JCStress are suitable for exploring JMM-sensitive outcomes. No test run replaces JMM reasoning.
- A passing test does not prove every interleaving is safe. Final conclusions must be based on synchronization mechanisms, HB relationships, and API contracts.
