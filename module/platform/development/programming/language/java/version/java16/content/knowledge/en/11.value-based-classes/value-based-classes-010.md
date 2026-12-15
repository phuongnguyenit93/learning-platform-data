# Testing Thread Contention After Switching to a Private Synchronization Lock

When replacing a wrapper or value-based instance with a dedicated lock such as **private final Object lock = new Object()**, it is necessary to verify that all threads still coordinate properly on the same monitor and that state is not updated erroneously. A test that only calls methods sequentially cannot detect race conditions or lost-update bugs when multiple threads run concurrently.

Concurrency testing should focus on final results and data invariants, create a common starting point for workers, wait for completion with **Future**, and set timeouts to detect hung tasks. Do not rely on **Thread.sleep()** or execution time to conclude whether a lock is correct or wrong. This lesson presents how to construct such tests after switching to a dedicated synchronization lock in modern Java.

## 1. What Needs to Be Verified After Replacing a Lock?

Suppose previously the code used a wrapper as a monitor:

~~~java
Integer lock = Integer.valueOf(1);

synchronized (lock) {
    count++;
}
~~~

After fixing, the lock is privately owned by the class:

~~~java
private final Object lock = new Object();

public void increment() {
    synchronized (lock) {
        count++;
    }
}
~~~

Replacing the lock expression is only correct if every operation requiring coordination uses the same new lock. When testing, verify the following points:

1. **No lost updates:** when multiple threads concurrently increment or decrement data, the final result must be exact.
2. **Invariants are always preserved:** related fields must change as an atomic operation.
3. **Written data is visible to readers:** read methods use the same synchronization protocol as write methods.
4. **Tasks complete:** no thread gets stuck due to locking or waiting indefinitely.
5. **Lock scope is correct:** independent instances do not accidentally depend on a single global lock; shared static data must have a shared lock.
6. **No remaining access paths use the old lock:** all callers, callbacks, and helpers follow the new protocol.

A good concurrency test should verify observable behavior through the object's API, without needing direct access to the private lock field.

## 2. Why Should Thread.sleep() Not Be Used to Create Contention?

The following approach does not create a reliable concurrency test:

~~~java
Thread first = new Thread(counter::increment);
Thread second = new Thread(counter::increment);

first.start();
Thread.sleep(10);
second.start();
~~~

**Thread.sleep()** asks the current thread to pause for a specified duration, but does not guarantee when the thread will resume or which thread the scheduler will pick next. It does not guarantee that the first thread has entered the critical section, nor that the second thread will run at the desired moment. Results depend on the scheduler, machine load, and CI environment.

Instead, use coordination utilities in **java.util.concurrent**:

- **CountDownLatch** to signal that workers are ready and wait together for the start signal.
- **ExecutorService** to manage the pool of workers.
- **Future.get()** to wait for results and receive exceptions thrown inside workers.
- Timeouts to detect hung or incomplete tasks.
- **AtomicInteger** when needing to count successful outcomes across multiple workers inside the test itself.

These APIs have long been available and remain suitable in modern Java.

## 3. Creating a Common Starting Point for Multiple Workers

A start gate using **CountDownLatch** lets workers wait together before beginning operations. Once all workers are ready, the test thread opens the gate once.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

int workerCount = 8;

CountDownLatch ready = new CountDownLatch(workerCount);
CountDownLatch start = new CountDownLatch(1);

// Each worker:
ready.countDown();

if (!start.await(30, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Start signal not received");
}

// Coordinator thread:
if (!ready.await(30, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Workers are not ready");
}
start.countDown();
~~~

**ready** has a count equal to the number of workers. Each worker decrements the count once it reaches the waiting point. The coordinator thread opens **start** only after all workers are ready.

This approach makes operations start closer together and increases the likelihood of creating contention on the same state. It does not force the scheduler to run all threads simultaneously at the exact same instant, but it creates more consistent test conditions than using sleep.

## 4. Testing for No Lost Updates with a Private Lock

A common bug with incorrect synchronization is a lost update: multiple threads read a value, compute, and overwrite each other's results. The increment **count++** is not an atomic operation without proper synchronization.

Class under test:

~~~java
final class Counter {
    private final Object lock = new Object();
    private long value;

    public void increment() {
        synchronized (lock) {
            value++;
        }
    }

    public long value() {
        synchronized (lock) {
            return value;
        }
    }
}
~~~

Each instance owns a dedicated monitor. Both increment and read operations use the same lock, so reads do not bypass the synchronization protocol.

Place the **Counter** class above in the same package (it can be placed in **Counter.java**) and place the harness below in **CounterConcurrencyCheck.java**. The test program uses **ExecutorService**, **CountDownLatch**, and **Future**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CounterConcurrencyCheck {
    private static final int WORKERS = 8;
    private static final int INCREMENTS_PER_WORKER = 50_000;

    public static void main(String[] args) throws Exception {
        Counter counter = new Counter();

        ExecutorService pool = Executors.newFixedThreadPool(WORKERS);
        CountDownLatch ready = new CountDownLatch(WORKERS);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < WORKERS; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();

                    if (!start.await(30, TimeUnit.SECONDS)) {
                        throw new TimeoutException("Start gate timeout");
                    }

                    for (int j = 0; j < INCREMENTS_PER_WORKER; j++) {
                        counter.increment();
                    }
                    return null;
                }));
            }

            if (!ready.await(30, TimeUnit.SECONDS)) {
                throw new TimeoutException("Workers are not ready");
            }

            start.countDown();

            for (Future<?> future : futures) {
                future.get(1, TimeUnit.MINUTES);
            }

            long expected = (long) WORKERS * INCREMENTS_PER_WORKER;
            if (counter.value() != expected) {
                throw new AssertionError(
                    "Expected " + expected + ", got " + counter.value()
                );
            }

            System.out.println("PASS: " + counter.value());
        } finally {
            start.countDown();
            pool.shutdownNow();
            pool.awaitTermination(30, TimeUnit.SECONDS);
        }
    }
}
~~~

With eight workers, each incrementing 50,000 times, the expected result is **400,000**. If any increments are lost due to a race condition, the final check will fail.

Key points in the test:

- **ready** ensures workers have reached the start gate before starting.
- **start.countDown()** opens the gate for all workers.
- **Future.get()** waits for each task and throws an error if the task fails.
- Timeouts allow the test to terminate in a controlled way if a task hangs.
- **finally** always opens the gate and shuts down the executor, even if an assertion or task throws an error.

In a test suite, this logic can be turned into a test method of the framework in use. What matters is keeping the coordination mechanism and verifying the final outcome, without depending on fixed sleep intervals.

## 5. Testing Invariants Across Multiple Fields

One lock can protect multiple fields that must change together as a unit. For example, an inventory has available stock and reserved stock:

~~~java
public final class Inventory {
    private final Object lock = new Object();
    private int available;
    private int reserved;

    public Inventory(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("initialStock must not be negative");
        }
        this.available = initialStock;
    }

    public boolean reserve(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        synchronized (lock) {
            if (available < amount) {
                return false;
            }

            available -= amount;
            reserved += amount;
            return true;
        }
    }

    public int available() {
        synchronized (lock) {
            return available;
        }
    }

    public int reserved() {
        synchronized (lock) {
            return reserved;
        }
    }
}
~~~

The invariant to maintain is:

\[
available \geq 0
\]

and:

\[
available + reserved = initialStock
\]

The two fields must be updated inside the same **synchronized (lock)** block. If each field were updated with two separate locks, another thread could observe an intermediate state or two operations could interleave and break the invariant.

You can test with multiple workers attempting to reserve stock concurrently:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

int initialStock = 20_000;
Inventory inventory = new Inventory(initialStock);
AtomicInteger successfulReservations = new AtomicInteger();

runConcurrently(8, () -> {
    for (int i = 0; i < 10_000; i++) {
        if (inventory.reserve(1)) {
            successfulReservations.incrementAndGet();
        }
    }
});

if (successfulReservations.get() != initialStock) {
    throw new AssertionError("Incorrect number of successful reservations");
}

if (inventory.available() != 0) {
    throw new AssertionError("Available quantity must be 0");
}

if (inventory.reserved() != initialStock) {
    throw new AssertionError("Incorrect reserved quantity");
}

if (inventory.available() + inventory.reserved() != initialStock) {
    throw new AssertionError("Inventory invariant violated");
}
~~~

The example uses the **runConcurrently()** helper defined in the next section. Eight workers make a total of 80,000 requests to reserve one unit, while the inventory only has 20,000 units. Exactly 20,000 requests must succeed; the remaining requests must receive **false**. After all tasks finish, the sum of available and reserved quantities must equal the initial amount.

**AtomicInteger** here only counts successful requests in the test harness. The business state of **Inventory** is still protected by a single shared monitor.

## 6. Writing a Multi-Worker Helper with Timeout

To avoid repeating executor and start gate setup code across multiple tests, you can create a helper:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@FunctionalInterface
interface ConcurrentTask {
    void run() throws Exception;
}

static void runConcurrently(int workerCount, ConcurrentTask task)
        throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(workerCount);
    CountDownLatch ready = new CountDownLatch(workerCount);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<?>> futures = new ArrayList<>();

    try {
        for (int i = 0; i < workerCount; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();

                if (!start.await(30, TimeUnit.SECONDS)) {
                    throw new TimeoutException("Start gate timeout");
                }

                task.run();
                return null;
            }));
        }

        if (!ready.await(30, TimeUnit.SECONDS)) {
            throw new TimeoutException("Workers are not ready");
        }

        start.countDown();

        for (Future<?> future : futures) {
            future.get(1, TimeUnit.MINUTES);
        }
    } finally {
        start.countDown();
        pool.shutdownNow();
        pool.awaitTermination(30, TimeUnit.SECONDS);
    }
}
~~~

This helper can be reused for tests with the same worker count and task. In a real test suite, timeouts can be parameterized or use the framework's timeout to fit CI durations.

Place **ConcurrentTask** and the **runConcurrently()** method inside a test class or test utility class. The passed task is invoked concurrently across multiple workers, so variables captured by the lambda must be immutable or have their own proper synchronization mechanism.

Do not swallow **ExecutionException** from **Future.get()**. If code inside a worker throws an error, the test must fail so developers can see the cause. Do not merely check that threads finished; check both final results and invariants after completion.

## 7. Auditing the Migration from Old Locks to Dedicated Locks

After replacing a wrapper with a **private final Object** lock, code might still retain an access path using an old monitor. For example, an update method uses the new **lock** while another method is declared **synchronized** on **this**:

~~~java
public class MixedLock {
    private final Object lock = new Object();
    private int value;

    public void increment() {
        synchronized (lock) {
            value++;
        }
    }

    public synchronized int value() {
        return value;
    }
}
~~~

The two methods lock two different objects: **increment()** locks the **lock** field, whereas **value()** locks **this**. They do not coordinate via the same monitor. The fix is to use the same **lock** in both methods.

When reviewing changes, look for:

- **synchronized** blocks still using wrappers, value-based instances, **this**, or public objects.
- **synchronized** methods added previously, because they lock **this**.
- Calls to **wait()**, **notify()**, and **notifyAll()** on old monitors.
- Getters or helpers reading fields outside synchronized regions.
- Callbacks, listeners, or external code holding a monitor for a long time.
- Fields forming an invariant that are protected by inconsistent locks.

You can enable modern javac's identity warning:

~~~bash
javac -Xlint:identity -d out src/example/Main.java
~~~

This lint category helps detect certain identity-sensitive operations on value-based classes. It does not replace reviewing lock types hidden under **Object** or synchronization protocols across multiple methods.

## 8. Distinguishing Correctness Testing from Performance Measurement

A thread contention test aims to verify outcomes and invariants. It should not conclude whether a lock is fast or slow based on a single run.

Do not write assertions like:

~~~java
// Do not use execution time as proof that a lock is correct
// assertTrue(elapsedMillis < 100);
~~~

Execution time varies by CPU, operating system, CI load, JIT compilation, and thread scheduling. A test can fail despite correct code simply because the machine ran slowly, or pass despite a race condition that did not manifest in that run.

If performance measurement is needed, use a dedicated benchmark tool such as **JMH** with warmup, multiple iterations, and clear load configuration. Keep benchmarks separate from correctness tests.

Some limitations to keep in mind:

- One passing run does not prove a program is free of race conditions.
- Increasing worker count and loop iterations increases contention pressure but does not guarantee covering every execution schedule.
- Timeouts detect tasks that fail to complete within the set limit; timeouts do not automatically diagnose the cause of a deadlock.
- If behaviors very sensitive to the Java Memory Model must be tested, consider specialized stress-testing tools and thread dump analysis when hangs occur.

Combine deterministic result tests, invariant tests, lock protocol audits, and dedicated benchmarks when performance requirements exist.

## 9. Testing Process After Switching to a Dedicated Lock

The following process can be applied in a pull request:

1. Identify the state and invariants protected by the old lock.
2. Replace with **private final Object** for instance state or **private static final Object** for shared static state.
3. Move all read, write, and wait coordination operations to the same locking protocol.
4. Write multi-worker tests with a **CountDownLatch** start gate.
5. Use **Future.get(timeout)** to wait for tasks and propagate errors from workers back to the test.
6. Verify final results, data bounds, and invariants across fields.
7. Repeat tests with appropriate worker counts and operation counts, avoiding timing-based assertions.
8. Audit old monitors, multi-lock acquisition orders, and indirect access paths.
9. Run tests on the JDKs and CI configurations supported by the project; if performance matters, create a separate benchmark.

## 10. Conclusion

After switching to a dedicated synchronization lock, verify that threads truly use the same monitor to protect the same state. **CountDownLatch** creates a common starting point, **ExecutorService** manages workers, **Future.get()** waits and propagates errors, and assertions on final results verify no lost updates and preserved invariants.

Do not use **Thread.sleep()** or runtime thresholds to prove correctness. Combine multi-worker tests, invariant checks, audits of paths still using old locks, and dedicated benchmarks when performance evaluation is needed. This testing approach confirms that lock changes preserve the application's synchronization behavior in multi-threaded environments.

## References

- [CountDownLatch — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [ExecutorService — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Future — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html)
- [TimeUnit — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [AtomicInteger — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [JLS 27 — Synchronization (Section 17.1)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.1)
- [JLS 27 — Happens-before Order (Section 17.4.5)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4.5)
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/)
