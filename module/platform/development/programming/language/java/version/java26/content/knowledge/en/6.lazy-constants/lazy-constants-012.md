# Testing Concurrent Access, Failures, and Value Computation Counts

LazyConstant is a holder that accepts only a single value and retains that value unchanged after successful initialization. In JDK 26, the value is computed only upon the first call to get(). If multiple threads call get() concurrently, only one thread is selected to run the computing function; the remaining threads wait for the result. This prevents duplicate initialization and guarantees the object is safely published to other threads.

This lesson guides you through testing three critical properties: concurrent access by multiple threads, computing function failure, and the actual number of times the function is invoked. The content focuses on the JDK 26 preview API under JEP 526 – Lazy Constants (Second Preview). Because JDK 27 changed certain failure rules and APIs, the lesson also highlights upgrade differences so test results are not misinterpreted.

## 1. Verifying Version and Enabling Preview

LazyConstant belongs to package java.lang and was added as a preview API in JDK 26. Use JDK 26 itself to compile and run the examples:

~~~powershell
javac --enable-preview --release 26 -d out src\LazyConstantCheck.java
java --enable-preview -cp out LazyConstantCheck
~~~

In JDK 26, the key components to note are:

| API | Purpose |
|---|---|
| LazyConstant.of(Supplier) | Creates an unpopulated holder and stores the computing function |
| get() | Computes the value if uninitialized, then returns the stored value |
| isInitialized() | Checks whether the holder has been initialized without triggering computation |
| orElse(other) | Returns the initialized value or the fallback value; does not trigger computation |

LazyConstant is a preview API. Code using this API must enable preview in both the compiler and runtime. You cannot compile with JDK 27 using --release 26 to use JDK 26 preview features; compiler and runtime must match the release of the preview being tested.

As of 2026-11-27, JDK 27 has reached GA and Lazy Constants continue in a third preview under JEP 531. JDK 27 changed behavior when the computing function fails and removed the isInitialized() and orElse() methods. The main tests below use the JDK 26 API; the final section describes how to adapt them when upgrading.

## 2. Invariants to Verify in JDK 26

A newly created lazy constant has no content yet. Calling get() for the first time executes the computing function. If the function returns a non-null value, the holder is initialized and all subsequent successful get() calls receive the same content.

Key invariants:

1. **Lazy initialization:** calling LazyConstant.of() does not execute the computing function.
2. **At-most-once initialization on success:** among competing threads, only one thread runs the computing function for a successful initialization.
3. **Single value:** after initialization, the content cannot be replaced by another result.
4. **Safe publication:** running the computing function and initializing the content happens-before another thread reads the initialized content.
5. **No null storage:** if the computing function returns null, get() throws NullPointerException; the holder cannot hold a null value.
6. **Failures from the computing function are not cached in JDK 26:** if the computing function throws an exception or Error, the throwable is propagated to the caller and the holder stays uninitialized. A subsequent get() call may run the function again.
7. **Recursive self-invocation:** if the computing function directly or indirectly calls get() on that same lazy constant, get() throws IllegalStateException and the holder stays uninitialized.

Distinguish computation count from successful initialization count. When the function succeeds, it runs only once. When the function fails, later get() calls may retry; thus, the total number of function invocations can exceed one.

## 3. Testing Lazy Initialization and Basic Computation Count

Use AtomicInteger to count how many times the computing function is invoked. Do not use a plain int variable if multiple threads might update the counter concurrently.

~~~java
import java.lang.LazyConstant;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyConstantBasicCheck {

    public static void main(String[] args) {
        AtomicInteger computations = new AtomicInteger();

        LazyConstant<String> endpoint = LazyConstant.of(() -> {
            computations.incrementAndGet();
            return "https://api.example.test";
        });

        check(computations.get() == 0,
                "of() must not compute the value immediately");
        check(!endpoint.isInitialized(),
                "New holder must start in uninitialized state");
        check(endpoint.orElse("fallback").equals("fallback"),
                "orElse() must return fallback when uninitialized");
        check(computations.get() == 0,
                "isInitialized() and orElse() must not trigger computation");

        String first = endpoint.get();

        check(first.equals("https://api.example.test"),
                "First value is incorrect");
        check(endpoint.isInitialized(),
                "Holder must be initialized after successful get()");

        String second = endpoint.get();

        check(first == second,
                "Subsequent get() calls must return the same object");
        check(computations.get() == 1,
                "Successful function must run only once");

        System.out.println("PASS: lazy initialization");
        System.out.println("Computations: " + computations.get());
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Key observations:

- After LazyConstant.of(), the counter remains 0.
- isInitialized() returns false while the holder has no value.
- orElse("fallback") returns the fallback without invoking the computing function.
- The first get() increments the counter to 1.
- Subsequent get() calls return the exact stored object without recomputing.

Reference equality == is used in the example because the goal is to verify the exact same object is retained, not merely two objects with equal content. For immutable data types with an appropriate equals(), you can also check equality, though that does not replace an identity check when proving only one instance was created.

## 4. Testing Concurrent get() Calls Across Multiple Threads

Concurrency testing needs to create a scenario where multiple threads reach the get() call while the first computing function is still running. If tasks simply finish too quickly, tasks might sequentially read an already initialized value; that test does not generate clear contention pressure.

Use CountDownLatch for coordination:

- ready: all workers are ready.
- start: lets workers start together.
- supplierEntered: signals that the computing function has started.
- atGet: workers have reached right before the get() call.
- releaseSupplier: holds the computing function from returning until the other workers have reached get().

Complete test example:

~~~java
import java.lang.LazyConstant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyConstantConcurrencyCheck {

    record Config(String endpoint) {}

    public static void main(String[] args) throws Exception {
        int workerCount = 8;

        AtomicInteger computations = new AtomicInteger();
        CountDownLatch ready = new CountDownLatch(workerCount);
        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch atGet = new CountDownLatch(workerCount);
        CountDownLatch supplierEntered = new CountDownLatch(1);
        CountDownLatch releaseSupplier = new CountDownLatch(1);

        Config expected = new Config("https://api.example.test");

        LazyConstant<Config> config = LazyConstant.of(() -> {
            computations.incrementAndGet();
            supplierEntered.countDown();
            awaitUninterruptibly(releaseSupplier);
            return expected;
        });

        ExecutorService executor =
                Executors.newFixedThreadPool(workerCount);

        try (executor) {
            try {
                List<Future<Config>> results = new ArrayList<>();

                for (int i = 0; i < workerCount; i++) {
                    Future<Config> result = executor.submit(() -> {
                        ready.countDown();

                        if (!start.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Did not receive start signal");
                        }

                        atGet.countDown();
                        return config.get();
                    });

                    results.add(result);
                }

                if (!ready.await(5, TimeUnit.SECONDS)) {
                    throw new AssertionError("Workers not ready");
                }

                start.countDown();

                if (!supplierEntered.await(5, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                            "Computing function was not invoked");
                }

                if (!atGet.await(5, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                            "Not all workers reached get()");
                }

                // Release the function after all workers have reached get().
                releaseSupplier.countDown();

                for (Future<Config> result : results) {
                    Config actual = result.get(10, TimeUnit.SECONDS);

                    check(actual == expected,
                            "Worker received a different instance");
                }
            } finally {
                // Release latches before close() waits for workers to finish.
                start.countDown();
                releaseSupplier.countDown();
            }
        }

        check(computations.get() == 1,
                "Only one thread may run the computing function");
        check(config.isInitialized(),
                "Holder must be initialized after function succeeds");
        check(config.get() == expected,
                "Subsequent get() must return the same content");

        System.out.println("PASS: concurrent initialization");
        System.out.println("Workers: " + workerCount);
        System.out.println("Computations: " + computations.get());
    }

    private static void awaitUninterruptibly(CountDownLatch latch) {
        boolean interrupted = false;

        while (true) {
            try {
                latch.await();
                break;
            } catch (InterruptedException exception) {
                interrupted = true;
            }
        }

        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Expected output:

~~~text
PASS: concurrent initialization
Workers: 8
Computations: 1
~~~

All Futures must return the same expected object. The computations counter must equal 1, even though eight threads called get() nearly simultaneously.

CountDownLatch here creates a controlled contention window. atGet reports that workers have arrived right before get(); it is not an API for observing internal locks inside LazyConstant. Do not write tests depending on the count of BLOCKED threads, thread names, monitors, or internal JDK structures because those details are not part of the API contract.

### Safe Publication and Data Inside the Object

LazyConstant guarantees the content is safely initialized and initialization happens-before threads read the content. Final fields of the newly created object are also safely published.

However, the holder only guarantees the reference/content is set once; it does not make the held object deeply immutable. For example, if the holder contains an ArrayList, threads can still mutate that ArrayList and require appropriate synchronization.

Do not use a concurrent test reading a mutating non-final field to conclude LazyConstant has a data publication bug. Separate the two concerns: initial object publication and synchronization of mutations occurring afterward.

## 5. Testing Exceptions and Retry Behavior in JDK 26

In JDK 26, when the computing function throws an unchecked exception or Error, get() propagates that throwable to the caller. The lazy constant does not transition to the initialized state and does not store the exception as content. A later get() call may re-execute the computation.

Example of a function failing on the first attempt and succeeding on the second:

~~~java
import java.lang.LazyConstant;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyConstantRetryCheck {

    public static void main(String[] args) {
        AtomicInteger attempts = new AtomicInteger();

        LazyConstant<String> service = LazyConstant.of(() -> {
            int attempt = attempts.incrementAndGet();

            if (attempt == 1) {
                throw new IllegalStateException("Temporary failure");
            }

            return "service-ready";
        });

        boolean firstCallFailed = false;

        try {
            service.get();
        } catch (IllegalStateException expected) {
            firstCallFailed = true;
            check("Temporary failure".equals(expected.getMessage()),
                    "Original throwable must be propagated to caller");
        }

        check(firstCallFailed,
                "First call must raise IllegalStateException");
        check(!service.isInitialized(),
                "Failure must not transition holder to initialized");
        check(attempts.get() == 1,
                "First call has only one function execution");

        String value = service.get();

        check(value.equals("service-ready"),
                "Retry must return the successful value");
        check(service.isInitialized(),
                "Holder must be initialized after successful attempt");
        check(attempts.get() == 2,
                "Function must be called again after failure");

        check(service.get() == value,
                "Subsequent read must reuse value");
        check(attempts.get() == 2,
                "Must not recompute after initialization");

        System.out.println("PASS: exception and retry");
        System.out.println("Computations: " + attempts.get());
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Expected output:

~~~text
PASS: exception and retry
Computations: 2
~~~

The test demonstrates:

- On the first call, the function runs and throws IllegalStateException.
- The throwable is propagated to the caller.
- The holder remains uninitialized.
- The next get() calls the function a second time.
- When the second attempt succeeds, the holder retains the result and does not recompute.

Do not interpret "at most once" as meaning "the computing function is guaranteed to be called strictly once across the entire lifetime." The guarantee is at-most-once successful content initialization and only one thread running the function at a time for a given race. When computations fail, JDK 26 allows subsequent get() calls to retry.

## 6. Testing Error, Null, and Recursive Calls

### Computing Function Throws an Error

A Supplier can throw an Error because Error is an unchecked throwable. In JDK 26, the Error is propagated to the caller and the holder stays uninitialized. If the caller invokes get() again, the function may execute again.

~~~java
AtomicInteger attempts = new AtomicInteger();

LazyConstant<String> value = LazyConstant.of(() -> {
    attempts.incrementAndGet();
    throw new AssertionError("Initialization failed");
});

boolean firstFailed = false;

try {
    value.get();
} catch (AssertionError expected) {
    firstFailed = true;
}

check(firstFailed, "Error must be propagated to caller");
check(!value.isInitialized(), "Holder stays uninitialized");

boolean secondFailed = false;

try {
    value.get();
} catch (AssertionError expected) {
    secondFailed = true;
}

check(secondFailed, "Subsequent call may run function again");
check(attempts.get() == 2, "Function ran twice");
~~~

This tests API semantics, not a recommendation to retry every Error in applications. Errors such as OutOfMemoryError or LinkageError usually require application/JVM-level handling; blindly calling get() again can worsen the situation.

### Computing Function Returns null

LazyConstant does not allow null content. JDK 26 throws NullPointerException if the computing function returns null, and the holder remains uninitialized.

~~~java
AtomicInteger attempts = new AtomicInteger();

LazyConstant<String> value = LazyConstant.of(() -> {
    attempts.incrementAndGet();
    return null;
});

boolean nullRejected = false;

try {
    value.get();
} catch (NullPointerException expected) {
    nullRejected = true;
}

check(nullRejected, "null must be rejected");
check(!value.isInitialized(), "null does not initialize holder");
check(attempts.get() == 1,
        "This test calls the supplier only once");
~~~

If a valid business outcome can be "no data", store an Optional instead of returning null:

~~~java
LazyConstant<Optional<Customer>> customer =
        LazyConstant.of(() -> findCustomer()
                .map(Optional::of)
                .orElseGet(Optional::empty));
~~~

Do not deduce retry rules after null from retry rules when the computing function explicitly throws an exception. Treat null as an invalid result and test it separately on the exact target JDK. If a valid business outcome can be "no data", store an Optional instead of returning null. In that case, the holder contains a non-null Optional; Optional.empty() represents the case where data is not found.

### Computing Function Calls Itself Recursively

A lazy constant must not initialize by calling get() on itself inside its own computing function. Example:

~~~java
import java.lang.LazyConstant;
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<LazyConstant<String>> reference =
        new AtomicReference<>();

LazyConstant<String> recursive = LazyConstant.of(
        () -> reference.get().get());

reference.set(recursive);

boolean recursionRejected = false;

try {
    recursive.get();
} catch (IllegalStateException expected) {
    recursionRejected = true;
}

check(recursionRejected,
        "Recursive initialization must be detected");
check(!recursive.isInitialized(),
        "Holder must not initialize when recursion fails");
~~~

The same rule applies to indirect dependency cycles: A initializes B, and B in turn requests A. Design a unidirectional dependency graph or extract shared initialization to avoid cycles.

## 7. Interpreting Results and Determining Value Computation Counts

A test suite should record three metrics separately:

| Metric | Meaning | How to Measure |
|---|---|---|
| Number of get() calls | Number of content read requests from callers | Counter on the caller side |
| Number of computing function runs | Number of times the supplier actually executed | AtomicInteger incremented at the start of the supplier |
| Number of successful initializations | Number of times the holder transitioned from uninitialized to populated | Check successful return and JDK 26 API state |

Do not substitute the number of get() calls for the number of supplier runs. Ten threads can call get() while only one thread runs the supplier if computation succeeds.

Typical result interpretation table in JDK 26:

| Scenario | get() Called | Supplier Executed | Final Outcome |
|---|---:|---:|---|
| Create holder, never call get() | 0 | 0 | Uninitialized |
| One successful get() | 1 | 1 | Initialized |
| Many more get() calls after success | Many | Still 1 | Returns same content |
| Multiple competing threads, supplier succeeds | Many | 1 | All threads receive same content |
| Supplier fails once, next call succeeds | At least 2 | 2 | Initialized after retry |
| Supplier returns null | 1 | 1 | Throws NullPointerException; no null content stored |
| Supplier always fails | Each get() may trigger a retry | Increases with attempt count | Remains uninitialized |

The numbers in the table represent supplier call counts in illustrative scenarios, not maximum thread or request limits imposed by the API.

### Do Not Use Counters in Production to Control Logic

AtomicInteger in this lesson is strictly for testing. Do not make business logic depend on an initialization counter or isInitialized() state to decide whether content can be used. Call get() when you need the content; the API itself handles synchronization and guarantees the value.

isInitialized() and orElse() in JDK 26 are useful for state observation and testing, yet they do not replace get() when the application actually needs the content. In particular, checking isInitialized() before calling get() does not form a single atomic operation; state can change between the two calls because another thread initialized the holder.

## 8. Limitations and Additional Scenarios to Test

**Supplier runs on the thread calling get().** LazyConstant does not automatically offload computation to another executor. If the supplier performs slow I/O or waits for resources, the thread calling get() is held during that time.

**Competing threads must wait.** While one thread is computing, other threads calling get() may block until computation completes or fails. If the supplier hangs indefinitely, other callers may also wait indefinitely. LazyConstant provides no timeout or cancellation mechanism for computation.

**Interruption does not cancel initialization.** Interrupting a waiting thread does not automatically cancel the computing function. get() does not throw InterruptedException merely because a thread was interrupted and does not clear the interrupt status. If the supplier itself calls interruptible APIs, the supplier must handle interruption with its own logic.

**Content is strongly retained.** Once initialized, the holder maintains a strong reference to its content and has no reset operation. If the content holds many resources or large objects, LazyConstant can keep them reachable for the holder's entire lifetime. Do not use it for caches needing eviction or data needing arbitrary release.

**Not synonymous with a deeply immutable object.** LazyConstant only fixes the assigned reference/content. If the inner object is mutable, the application must still protect mutations after initialization.

**Dependency cycles and class initialization.** A lazy constant in a static initializer can interact with class initialization order. Initialization cycles across classes can cause initialization errors per the JLS. Test both direct initialization paths and indirect dependencies.

**Do not use reflection to inspect internal state.** Use only the public API and counters inside the computing function. Do not rely on implementation class names, monitors, private fields, or internal JDK stack traces.

## 9. Differences When Upgrading to JDK 27

JDK 27 reached general availability on 2026-09-15 and moved Lazy Constants to a third preview under JEP 531. The API and failure handling changed compared to JDK 26. This is a mandatory check when migrating environments.

| Item | JDK 26 – JEP 526, Second Preview | JDK 27 – JEP 531, Third Preview |
|---|---|---|
| Status | Preview API | Preview API |
| Unchecked exception or Error | Original throwable propagated to caller; holder stays uninitialized; later get() may retry | Holder transitions to error state; first call throws NoSuchElementException with original throwable as cause; later calls keep throwing NoSuchElementException without rerunning supplier |
| Supplier returns null | Throws NullPointerException; no null content stored | Transitions to error state; throws NoSuchElementException with NullPointerException as cause |
| Supplier calls recursively | Throws IllegalStateException; holder stays uninitialized | Transitions to error state; throws NoSuchElementException with IllegalStateException as cause |
| isInitialized() | Present | Removed from API |
| orElse(other) | Present, does not trigger initialization | Removed from API |
| get() after failure | May recompute | Does not recompute after entering error state |

In JDK 27, an unchecked exception or Error no longer provides a retry opportunity by calling get() again. On the first failure, the caller receives NoSuchElementException whose cause is the original error. Subsequent get() calls continue receiving NoSuchElementException without a cause, and the supplier does not run again.

Therefore, do not bring JDK 26 retry tests directly into JDK 27 expecting the same results. When upgrading:

1. Switch both compiler and runtime to JDK 27, with JDK 27 preview enabled.
2. Replace tests expecting IllegalStateException/NullPointerException directly with checks for NoSuchElementException and its cause per JDK 27.
3. Verify the supplier runs only once even when the first attempt fails.
4. Remove calls to isInitialized() and orElse() because these two methods no longer exist in the JDK 27 API.
5. Place business retries outside LazyConstant if the system needs recovery after transient errors. Do not try to reuse a holder that has transitioned to the error state.

Example failure test scaffold on JDK 27:

~~~java
import java.lang.LazyConstant;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

LazyConstant<String> value = LazyConstant.of(() -> {
    attempts.incrementAndGet();
    throw new IllegalStateException("temporary");
});

NoSuchElementException firstFailure = null;

try {
    value.get();
} catch (NoSuchElementException exception) {
    firstFailure = exception;
}

check(firstFailure != null, "First call must throw NoSuchElementException");
check(firstFailure.getCause() instanceof IllegalStateException,
        "Cause must be the original failure");

try {
    value.get();
    throw new AssertionError("Subsequent call must continue failing");
} catch (NoSuchElementException expected) {
    check(expected.getCause() == null,
            "Subsequent call has no cause");
}

check(attempts.get() == 1,
        "Supplier must not rerun in error state");
~~~

This snippet is strictly for JDK 27 preview. Do not include it in a Java 26 source set if that source set must compile against JDK 26.

## 10. Comprehensive Hands-On Exercise

Run on JDK 26 with preview enabled and record how many times the supplier executes:

1. Create a holder containing a connection configuration. Verify creating the holder and calling orElse() do not run the supplier.
2. Call get() for the first time. Verify the supplier runs once and the holder is initialized.
3. Call get() 100 more times. Verify the counter remains 1 and all calls return the same object.
4. Run a concurrency test with 8, 16, and 32 threads. Use latches to hold the supplier running so callers reach get() together.
5. Verify all Futures receive the same object and the supplier executes only once during successful initialization.
6. Create a supplier throwing IllegalStateException on the first run and succeeding on the second. Verify the first exception reaches the caller, state stays uninitialized, and the next call retries.
7. Repeat with Error. Record the Error propagated to the caller and the supplier execution count.
8. Create a supplier returning null. Verify NullPointerException, that the holder contains no null, and distinguish this case from a supplier throwing an exception itself.
9. Create a dependency cycle to test IllegalStateException due to recursive initialization.
10. Try interrupting a thread waiting on the computing function. Verify interruption does not abort computation; inspect the thread's interrupt status without losing the signal.
11. Re-run corresponding tests on JDK 27. Document which tests must change due to the error state and the two removed API methods.

**Completion criteria:** build a coordinated concurrency test; prove a successful supplier runs once even when many threads call get() concurrently; distinguish get() call count from supplier execution count; verify exceptions, Errors, null, and recursion per JDK 26 semantics; explain happens-before, safe publication, and limitations when a supplier hangs; identify JDK 27 changes prior to upgrading.

## 11. Official References

- [JEP 526: Lazy Constants (Second Preview)](https://openjdk.org/jeps/526) — goals and preview scope in JDK 26.
- [Java 26 LazyConstant API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html) — get(), isInitialized(), orElse(), thread safety, and exception handling in JDK 26.
- [Java 26 Core Libraries: Lazy Constants](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html) — usage, dependency graphs, and initialization cycles.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — status of JEP 526 in JDK 26.
- [JEP 531: Lazy Constants (Third Preview)](https://openjdk.org/jeps/531) — preview changes in JDK 27.
- [Java 27 LazyConstant API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html) — error state, NoSuchElementException, and current API in JDK 27.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirms Lazy Constants as Third Preview in JDK 27.

Use the JDK 26 Javadoc to verify results of JDK 26 tests and the JDK 27 Javadoc to verify results after upgrading. Lazy Constants remain preview in both releases; do not treat the API or failure behavior of a preview as a compatibility guarantee for the next release.
