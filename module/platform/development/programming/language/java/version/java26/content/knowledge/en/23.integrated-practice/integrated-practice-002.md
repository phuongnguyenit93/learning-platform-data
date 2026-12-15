# Initializing Expensive Components with Java 27 Preview LazyConstant

## 1. Lab Overview and Expected Outcomes

An application may contain many components used by only a subset of requests: a rule analyzer, data validation catalog, schema compiler, expression engine, or large lookup table. Creating all of them at application startup forces startup to pay the cost even for components that are never used.

If you hand-write lazy initialization using mutable fields, `synchronized`, or double-checked locking, the code must manage race conditions, safe publication, and the read path after initial setup.

This lab builds an expensive RuleCatalog using java.lang.LazyConstant on JDK 27. The catalog is created when the first request needs rule validation; subsequent requests reuse the same instance.

After this lesson, learners can:

1. Distinguish eager initialization, initialization-on-demand holder, and LazyConstant.
2. Create a lazy constant using LazyConstant.of(Supplier) and retrieve the value with get().
3. Verify at-most-once initialization when multiple threads call it concurrently.
4. Understand how JDK 27 safely publishes the result to threads.
5. Handle null, exceptions, dependency cycles, and resource-holding components.
6. Compile and run preview features with the exact JDK 27 release.
7. Decide when LazyConstant is appropriate and when another retry/lifecycle mechanism is needed.

## 2. API Status: JDK 27 Is the Third Preview

LazyConstant is a preview API introduced in JDK 25 under a different initial design and evolved through JDK 26 and JDK 27.

| JDK | JEP | Status | Key takeaway |
|---|---|---|---|
| JDK 25 | JEP 502 | First Preview | Initial design of lazy constants |
| JDK 26 | JEP 526 | Second Preview | LazyConstant API previewed again |
| JDK 27 | JEP 531 | Third Preview | API and failure semantics changed; use the exact JDK 27 API |

JDK 27 was released on 15/09/2026. LazyConstant remains a preview API, not a stable Java SE API. Preview must be enabled when compiling and running. Preview features may change or be removed in a future release.

### 2.1. API Used in This Lab on JDK 27

Core API in JDK 27:

Place this code inside the `LazyRuleCatalogDemo` class; the `loadCatalog()` method is declared in the practice class in the later section.

~~~java
LazyConstant<RuleCatalog> catalog =
        LazyConstant.of(LazyRuleCatalogDemo::loadCatalog);

RuleCatalog value = catalog.get();
~~~

LazyConstant<T> is a sealed interface extending Supplier<T>. The factory of(Supplier<? extends T>) creates an uninitialized holder without contents. On the first call to get(), the computing function executes and the result becomes the immutable contents of the lazy constant. Subsequent calls to get() return the same contents.

### 2.2. Do Not Reuse Methods Removed in JDK 27

The JDK 26 second preview previously had isInitialized() and orElse(T). These two methods are no longer in the JDK 27 third preview API.

| Method | JDK 26 preview | JDK 27 preview |
|---|---|---|
| LazyConstant.of(Supplier) | Present | Present |
| get() | Present | Present |
| isInitialized() | Present | Removed |
| orElse(T) | Present | Removed |

This lab uses only of() and get(). Do not copy code from the JDK 26 preview containing isInitialized() or orElse() and expect it to compile on JDK 27.

## 3. Understanding Initialization Models

### 3.1. Eager Initialization

This is a field placed inside the same class that contains the `loadCatalog()` method:

~~~java
static final RuleCatalog CATALOG = loadCatalog();
~~~

When the class is initialized, loadCatalog() runs immediately. This approach is simple and fits components guaranteed to be used on every run, but startup pays the full cost.

### 3.2. Initialization-on-Demand Holder

~~~java
private static class CatalogHolder {
    private static class Holder {
        static final RuleCatalog INSTANCE = loadCatalog();
    }

    static RuleCatalog get() {
        return Holder.INSTANCE;
    }
}
~~~

The Holder class is initialized only when get() is called for the first time. Java class initialization guarantees synchronization and safe publication for static fields. This is a stable choice requiring no preview flags, suitable for simple static singletons.

### 3.3. LazyConstant

This is also a field inside the `LazyRuleCatalogDemo` class:

~~~java
static final LazyConstant<RuleCatalog> CATALOG =
        LazyConstant.of(LazyRuleCatalogDemo::loadCatalog);

static RuleCatalog catalog() {
    return CATALOG.get();
}
~~~

The LazyConstant holder is created when the class initializes, while the RuleCatalog contents are computed only when the first get() runs. Once contents are present, the JVM can treat the lazy constant like a constant to apply optimizations similar to final fields.

LazyConstant is useful when you want to hold a stable reference, initialize on demand, and give the JVM an opportunity to optimize the post-initialization read path. It does not replace caches with eviction, resource pools, or reloadable services.

### 3.4. Comparing Options

| Approach | Initialization | Thread safety | Constant-ness after init | Best suited for |
|---|---|---|---|---|
| Eager static final | When class is initialized | By class initialization | Yes | Components always needed |
| Holder idiom | On first accessor call | By class initialization | final field | Static singletons, stable API |
| synchronized getter | On first getter call | Protected by monitor | Field is usually non-final | Custom logic |
| Double-checked locking | On first getter call | Requires volatile and proper memory ordering | Mutable field | Only with specific justification |
| LazyConstant | On first get() call | At-most-once, safe publication | JVM can constant-fold | Stable values, expensive creation, needed once |

If you only need a static singleton and do not want a preview dependency, the holder idiom remains a solid choice. Choose LazyConstant only when the benefits of a deferred constant align with the component's lifecycle and constraints.

## 4. Problem: An On-Demand RuleCatalog

Suppose a data validation service has a catalog of many rules. Each rule holds a compiled Pattern. Reading definitions, parsing configuration, and compiling patterns consume CPU and allocations.

Requirements:

- The application can start without creating the catalog yet.
- The first request requiring validation creates the catalog.
- Subsequent requests use the same catalog.
- Multiple concurrent first requests still create only one catalog.
- Once created, the catalog cannot be modified.
- It must be possible to measure how many times the computing function runs.

We use a static final LazyConstant<RuleCatalog> and Map.copyOf() to publish an unmodifiable map through the returned reference.

## 5. Complete Implementation

Create LazyRuleCatalogDemo.java:

~~~java
import java.lang.LazyConstant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Pattern;

public class LazyRuleCatalogDemo {

    private static final AtomicInteger LOAD_COUNT = new AtomicInteger();

    // Only creates the holder; does not run loadCatalog() yet.
    private static final LazyConstant<RuleCatalog> RULES =
            LazyConstant.of(LazyRuleCatalogDemo::loadCatalog);

    private record RuleSpec(String name, String expression) {}

    private record Rule(String name, Pattern pattern) {}

    private record RuleCatalog(Map<String, Rule> rules) {

        RuleCatalog {
            rules = Map.copyOf(rules);
        }

        boolean matches(String ruleName, String input) {
            Rule rule = rules.get(ruleName);

            if (rule == null) {
                throw new IllegalArgumentException(
                        "Unknown rule: " + ruleName
                );
            }

            return rule.pattern().matcher(input).matches();
        }

        int size() {
            return rules.size();
        }
    }

    private static RuleCatalog loadCatalog() {
        LOAD_COUNT.incrementAndGet();

        List<RuleSpec> specs = List.of(
                new RuleSpec("invoice", "^INV-[0-9]{8}$"),
                new RuleSpec("customer", "^CUS-[A-Z0-9]{6}$"),
                new RuleSpec("postal", "^[0-9]{5}(-[0-9]{4})?$")
        );

        Map<String, Rule> rules = new HashMap<>();

        for (RuleSpec spec : specs) {
            Pattern compiled = Pattern.compile(spec.expression());
            rules.put(spec.name(), new Rule(spec.name(), compiled));
        }

        return new RuleCatalog(rules);
    }

    static boolean validateInvoice(String value) {
        return RULES.get().matches("invoice", value);
    }

    static int catalogLoadCount() {
        return LOAD_COUNT.get();
    }

    private static void verifyConcurrentInitialization() throws Exception {
        AtomicInteger concurrentLoadCount = new AtomicInteger();

        LazyConstant<RuleCatalog> concurrentRules =
                LazyConstant.of(() -> {
                    concurrentLoadCount.incrementAndGet();
                    return loadCatalog();
                });

        int threadCount = 16;
        ExecutorService executor =
                Executors.newFixedThreadPool(threadCount);

        CountDownLatch ready = new CountDownLatch(threadCount);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<RuleCatalog>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < threadCount; i++) {
                Future<RuleCatalog> future = executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return concurrentRules.get();
                });

                futures.add(future);
            }

            // Wait for workers to be ready before calling get() together.
            ready.await();
            start.countDown();

            RuleCatalog first = futures.get(0).get();

            for (Future<RuleCatalog> future : futures) {
                RuleCatalog value = future.get();

                if (value != first) {
                    throw new AssertionError(
                            "Threads received different instances"
                    );
                }
            }

            if (concurrentLoadCount.get() != 1) {
                throw new AssertionError(
                        "Expected one computation, got "
                                + concurrentLoadCount.get()
                );
            }

            System.out.println(
                    "Concurrent computation count: "
                            + concurrentLoadCount.get()
            );
        } finally {
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(
                "Before first access: " + catalogLoadCount()
        );

        boolean valid = validateInvoice("INV-20260001");

        System.out.println("Invoice valid: " + valid);
        System.out.println(
                "After first access: " + catalogLoadCount()
        );

        validateInvoice("INV-20260002");

        System.out.println(
                "After second access: " + catalogLoadCount()
        );

        System.out.println(
                "Rule count: " + RULES.get().size()
        );

        verifyConcurrentInitialization();
    }
}
~~~

### 5.1. Expected Output

The output looks like:

~~~text
Before first access: 0
Invoice valid: true
After first access: 1
After second access: 1
Rule count: 3
Concurrent computation count: 1
~~~

The rule count and validation result are determined by the example data. The key point is that loadCatalog() runs only on the first get() and each lazy constant runs its computing function at most once.

### 5.2. What Happens When Multiple Threads Call get() Together?

The JDK picks one thread as the computing thread. That thread runs the computing function on the very thread that called get(). Remaining competing threads wait until the computation completes or transitions to the error state.

Upon success:

- Every thread receives the same contents.
- No second thread re-runs the computing function.
- The result is safely published.
- Final fields inside newly created objects are also safely published according to the memory model.

There is no need to write synchronized, volatile, or double-checked locking around get().

## 6. Compiling and Running on JDK 27

Configure JDK 27 as the compiler and runtime. Check the versions:

~~~bash
javac -version
java -version
~~~

Compile:

~~~bash
javac --release 27 --enable-preview -Xlint:preview -d out LazyRuleCatalogDemo.java
~~~

Run:

~~~bash
java --enable-preview -cp out LazyRuleCatalogDemo
~~~

Preview must be enabled at both compile time and run time.

Do not compile with JDK 27 and then run preview classes on JDK 26. Preview class files are tied to the release that created them. When moving to another JDK feature release, recompile using that release's compiler and preview API.

If run on a JDK that does not support preview or without --enable-preview, the application cannot use the required preview API.

## 7. Verifying JDK 27 Failure Semantics

This is an important difference compared to the JDK 26 preview.

### 7.1. JDK 27 Transitions to an Error State When Computation Fails

In JDK 27, if the computing function:

- Throws an unchecked exception or Error.
- Returns null.
- Recursively invokes the same lazy constant while it is being computed.

then the lazy constant transitions to the error state.

For unchecked exceptions:

- The failing get() throws NoSuchElementException with the original exception as its cause.
- Subsequent calls to get() also throw NoSuchElementException, but no longer include the original cause.
- The computing function is not run again.

For a null result, JDK 27 throws NoSuchElementException with NullPointerException as its cause. A lazy constant cannot hold null.

### 7.2. Failure Example Running the Computing Function Only Once

~~~java
import java.lang.LazyConstant;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyFailureDemo {

    public static void main(String[] args) {
        AtomicInteger attempts = new AtomicInteger();

        LazyConstant<String> config = LazyConstant.of(() -> {
            attempts.incrementAndGet();
            throw new IllegalStateException("Invalid configuration");
        });

        for (int i = 1; i <= 2; i++) {
            try {
                config.get();
            } catch (NoSuchElementException ex) {
                System.out.println(
                        "Call " + i
                                + ", cause = "
                                + (ex.getCause() == null
                                    ? "none"
                                    : ex.getCause().getClass().getSimpleName())
                );
            }
        }

        System.out.println("Supplier attempts: " + attempts.get());
    }
}
~~~

Expected output:

~~~text
Call 1, cause = IllegalStateException
Call 2, cause = none
Supplier attempts: 1
~~~

### 7.3. Differences from the JDK 26 Preview

The JDK 26 second preview had different semantics: if the computing function threw an exception, the throwable was relayed to the caller and the lazy constant remained uninitialized; a subsequent get() call could attempt computation again.

The JDK 27 third preview changed to an error state with no retry. Do not carry over retry assumptions from JDK 26 into JDK 27.

| Scenario | JDK 26 preview | JDK 27 preview |
|---|---|---|
| Supplier throws unchecked exception | Throwable relayed to caller; still uninitialized | Transitions to error state; get() throws NoSuchElementException |
| Subsequent call | Could retry computation | Does not re-run supplier; continues throwing NoSuchElementException |
| Supplier returns null | Throws NullPointerException | Throws NoSuchElementException with NullPointerException as cause |
| Supplier invokes recursively | Throws IllegalStateException, stays uninitialized | Transitions to error state; NoSuchElementException with IllegalStateException as cause |

Therefore, use JDK 27 LazyConstant only for computations with stable results where failure is considered a permanent configuration/data error. Do not use it as a retry mechanism for networks, databases, or credential services that can fail transiently.

### 7.4. If a Nullable Value Is Needed

Wrap the contents with Optional:

~~~java
LazyConstant<Optional<RuleCatalog>> optionalCatalog =
        LazyConstant.of(() -> Optional.ofNullable(loadOptionalCatalog()));
~~~

This way the supplier always returns a non-null Optional object. The business value can be Optional.empty().

## 8. Designing an Appropriate Computing Function

### 8.1. Prefer Deterministic Computations That Can Complete

Suitable cases:

- Compiling a set of regexes or a parser from immutable configuration.
- Parsing an internal schema packaged with the application.
- Building an immutable lookup table.
- Creating a rule engine descriptor object.
- Computing expensive metadata whose result does not change over the application lifecycle.

Unsuitable cases:

- Opening database or HTTP connections that require reconnection.
- Fetching tokens that can expire.
- Reading configuration that can change at runtime.
- Creating pools that require shutdown/reinitialization.
- Loading tenant/request-specific data.
- Tasks requiring timeouts, cancellation, or retries.

### 8.2. Computing Function Runs on the Caller Thread

The first thread to call get() runs the supplier. As a result, the first request may bear the entire initialization cost.

If the supplier takes 500 ms, the first request can see a corresponding latency increase. Concurrent requests calling the same lazy constant will wait for computation to finish.

If you want to proactively warm up before opening traffic, call get() during the startup phase. You still use LazyConstant, while shifting the cost to a controlled startup phase.

### 8.3. No Built-in Timeout or Cancellation

Thread interruption does not cancel lazy constant initialization. get() does not clear interrupt status and does not throw InterruptedException on its own.

If a supplier blocks indefinitely, other threads calling the same lazy constant may also block indefinitely. LazyConstant has no timeout or cancellation API.

Accordingly, do not place an outbound HTTP request or wait on a service without a deadline inside a computing function. If an operation needs timeouts, retries, or cancellation, use an appropriate service lifecycle/async abstraction and publish a stable value once finished.

### 8.4. Checked Exceptions Must Be Converted to Unchecked

Supplier.get() does not declare checked exceptions. If a computation reads a file and may throw IOException, you must convert the exception:

~~~java
static RuleCatalog loadCatalogFromFile(Path path) {
    try {
        return RuleCatalogParser.parse(path);
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
}
~~~

On JDK 27, UncheckedIOException also puts the lazy constant into the error state. If a file may be temporarily unreadable and later recover, LazyConstant is unsuitable because there is no retry after failure.

The implementation is permitted to synchronize on the LazyConstant object itself. Do not use a lazy constant as an application monitor or lock; synchronizing directly or indirectly on it can interact unpredictably with internal mechanisms.

## 9. Dependency Graphs and Circular Dependencies

Lazy constants can depend on one another:

~~~java
static final LazyConstant<RuleCatalog> RULES =
        LazyConstant.of(LazyRuleCatalogDemo::loadCatalog);

static final LazyConstant<RuleEngine> ENGINE =
        LazyConstant.of(() -> new RuleEngine(RULES.get()));
~~~

When ENGINE.get() is called, RULES.get() is called first to create the dependency. If the catalog does not exist yet, the catalog is created first, and then the engine is created.

However, the dependency graph must be clearly directed. Avoid cycles:

~~~text
A.get()
  -> create A
  -> B.get()
  -> create B
  -> A.get()
  -> re-enters A before A finishes
~~~

Recursive invocation can put the lazy constant into the error state. For mutually dependent static initializers, class initialization cycles can also lead to initialization errors per the JLS.

How to handle this:

- Sketch the dependency graph before creating lazy constants.
- Ensure dependencies flow in one direction.
- Separate shared interfaces/configuration from dependent implementations.
- Do not call back into a lazy constant currently being initialized from a dependency's constructor or static initializer.
- Test cold starts from every entry point, not only warmed-up paths.

## 10. LazyConstant and Constant Folding

Once initialized, a lazy constant cannot change its contents. Therefore, the JVM can optimize by eliminating subsequent reads of the contents and using the observed value; this is constant folding.

For a lazy constant to be eligible for this optimization, JDK 27 describes a reference path from a static final field directly to the lazy constant, or a chain through trusted fields such as:

- static final fields.
- Record fields.
- Final instance fields in hidden classes.

For example:

~~~java
static final LazyConstant<RuleCatalog> RULES =
        LazyConstant.of(LazyRuleCatalogDemo::loadCatalog);
~~~

The JVM can optimize the read path of RULES.get() after the contents are initialized and the code becomes hot. This is an optimization capability, not a guarantee that every call will be constant-folded immediately.

Do not replace static final with a mutable field if the goal is for the JVM to recognize the lazy constant as a stable value.

## 11. Contents Are Not Automatically Immutable

LazyConstant does not change after initialization, but the object inside can still be mutable.

Example to avoid:

~~~java
static final LazyConstant<List<String>> NAMES =
        LazyConstant.of(ArrayList::new);
~~~

Although the reference in the lazy constant does not change, the ArrayList can still be modified after retrieval. This breaks the assumption of constant contents.

Instead, create an immutable snapshot:

~~~java
static final LazyConstant<List<String>> NAMES =
        LazyConstant.of(() -> List.copyOf(loadNames()));
~~~

Similarly for maps:

~~~java
static final LazyConstant<Map<String, Rule>> RULES =
        LazyConstant.of(() -> Map.copyOf(loadRules()));
~~~

If values need to be updated over time, use a dedicated state/version management structure. Do not mutate the object inside a lazy constant and expect the JVM to observe a new constant.

## 12. Memory Management and Lifecycle

After initialization, a lazy constant holds a strong reference to its contents. If the lazy constant is static final, its contents can live as long as the classloader or longer than expected.

Do not use a global lazy constant to hold:

- Per-user data.
- Caches with unbounded keys.
- Per-request query results.
- Large buffers that can be freed after completion.
- Resources with a lifecycle requiring close/reload.

LazyConstant is not Serializable. It also has no mechanism to reset or remove contents after initialization.

For file handles, sockets, database connections, or executors, you need a lifecycle owner that knows when to close resources. Do not use a lazy constant as a resource pool.

## 13. Integration Testing

### 13.1. Test Exactly-Once Initialization

- Create a lazy constant with an AtomicInteger counting how many times the supplier runs.
- Call get() sequentially multiple times.
- Verify the counter equals 1.
- Verify the returned values are the same instance if the object is designed as a singleton.

### 13.2. Test Concurrent Contention

- Create a fresh uninitialized lazy constant.
- Use CountDownLatch so multiple threads call get() nearly simultaneously.
- Collect all results.
- Verify the supplier ran once.
- Verify every thread received the same instance.
- Verify the published object has the expected values in its final fields.

Do not reuse a lazy constant already initialized by a sequential test; create a fresh lazy constant for the race test.

### 13.3. Test Error State

- Supplier throws IllegalStateException.
- First get() receives NoSuchElementException with a cause.
- Subsequent get() receives NoSuchElementException without a cause.
- Counter remains 1.
- When supplier returns null, the cause is NullPointerException.
- When supplier calls recursively, verify recursive failure is reported and no retry occurs.

### 13.4. Test Dependency Cycles

Create two components A and B that depend on each other in an isolated test. Verify the cycle is detected, the test does not hang indefinitely, and the error is clearly reported. Do not leave classes with static initialization cycles in production just to test this scenario.

### 13.5. Test Startup and Cold Path

Measure:

- Time to create the LazyConstant holder.
- Time of the first get() call.
- Time of get() calls after initialization.
- Startup time when the component is not yet accessed.
- Latency of the first request needing the component.
- Throughput/latency when multiple threads contend on the first call.

Ensure benchmarks separate cold access from warm access. Do not mix compilation/JIT warmup time into object initialization cost.

## 14. Performance Measurement and Comparing Alternatives

A minimal benchmark should have three variants:

| Variant | Measurement goal |
|---|---|
| Eager static final | Startup cost when creating the object immediately |
| Holder idiom | First-access cost and warm-access cost |
| LazyConstant | First get() cost, warm get(), and contention |

Measure on the same JDK 27 build, CPU, heap, workload, and data. Use multiple runs/forks; report medians and percentiles, not just a single number.

Metrics to collect:

- Startup/readiness time.
- First access latency.
- Warm access throughput.
- p50/p95/p99 latency when multiple threads contend.
- CPU time of the supplier.
- Allocation rate and retained heap.
- Number of times the supplier is called.
- Time spent waiting by competing threads.

If the application always accesses the component during startup on every run, lazy initialization may only shift the cost from startup to the first request without reducing total CPU. If many runs never need the component, benefits can come from avoiding object creation altogether.

Do not assume LazyConstant is faster than the holder idiom for every workload. Measure both first access and warm access, since the two options have different cost profiles.

## 15. When Should You Not Use LazyConstant?

| Need | Why it is unsuitable | Recommended approach |
|---|---|---|
| Tokens or credentials that can expire | Constant contents cannot be replaced | Refresh-capable credential provider |
| Database connections needing reconnect | First failure becomes error state, no retry | Connection pool / lifecycle manager |
| HTTP requests with timeout | get() has no timeout/cancel | Async client and deadline |
| Per-key cache with eviction | One lazy constant holds only one value | Dedicated cache |
| Configuration changing at runtime | Contents cannot change | Versioned immutable snapshot |
| Potentially null values | Lazy constant cannot hold null | Wrap with Optional |
| Components needing shutdown | No close/reset lifecycle | Resource manager |
| Retrying when a file is temporarily unavailable | JDK 27 does not retry after error state | Startup orchestration / retry service |

## 16. Practice Exercises

### Exercise 1 — Measuring Lazy Initialization

Add a counter to the supplier and record timestamps:

- When the class is loaded.
- When the LazyConstant holder is created.
- When the first get() starts/finishes.
- When the second get() starts/finishes.

Explain which part is class initialization, which part is the computing function, and which part is warm access.

### Exercise 2 — Increasing Concurrency

Replace 16 workers with 64 or 128 workers. Keep the LazyConstant uninitialized before opening the latch. Verify:

- The supplier still runs once.
- Every worker receives the same object.
- Waiting workers do not recompute.
- How the latency of the first worker compares with waiting workers.

### Exercise 3 — Non-Retrying Failure

Create a supplier that reads a configuration file that does not exist yet. The first get() fails. Then create the file and call get() again.

Observe that the JDK 27 lazy constant entered the error state and the supplier does not run again. Write a conclusion explaining why this is not a suitable mechanism for recoverable data sources.

### Exercise 4 — Converting to Startup Warmup

Create a warmUp() method that calls RULES.get() during the startup phase. Compare:

- Without warmup: faster startup, but the first request pays higher latency.
- With warmup: slower startup, but the first request does not have to build the catalog.

Choose the approach matching your service's startup SLO and request latency SLO.

### Exercise 5 — Comparing with the Holder Idiom

Write another implementation using the holder idiom for the same RuleCatalog. Run the same functional tests and benchmarks. State the pros/cons of the preview API versus stable Java class initialization.

## 17. Acceptance Checklist

- [ ] Using JDK 27 compiler and runtime.
- [ ] Compiling/running with --enable-preview.
- [ ] Source uses only LazyConstant.of() and get() per the JDK 27 API.
- [ ] Not using isInitialized() or orElse() removed after the JDK 26 preview.
- [ ] Computing function does not run before the first get().
- [ ] Multiple concurrent threads trigger only one computation.
- [ ] Result is safely published.
- [ ] Returned contents are non-null.
- [ ] Contents are immutable or published via an immutable snapshot.
- [ ] No dependency cycles exist.
- [ ] Failures are handled according to JDK 27 error-state semantics.
- [ ] Not relying on retry after supplier failure.
- [ ] No blocking operations without timeouts inside the supplier.
- [ ] Not using lazy constants for resources requiring close/reload.
- [ ] Cold access, warm access, and startup have been measured.
- [ ] Preview risks have been evaluated before production use.

## 18. Conclusion

LazyConstant lets you hold an on-demand computed value, initialize it at most once, and keep it immutable once computed. The JDK can treat initialized contents as a constant to apply optimizations similar to final fields.

On JDK 27, remember:

- LazyConstant is in its third preview under JEP 531.
- The API used in this lab is LazyConstant.of(Supplier) and get().
- isInitialized() and orElse() from the JDK 26 preview were removed.
- One thread runs the computing function; competing threads wait for the result.
- The result is safely published.
- If the supplier throws an unchecked exception or returns null, the lazy constant enters the error state; there is no retry.
- The supplier runs on the caller thread; there is no built-in timeout or cancellation.
- Contents are held via a strong reference and cannot be reset.
- Use immutable objects and avoid dependency cycles.
- Adopt preview features only when the JDK release is locked, compatibility is tested, and a fallback plan exists.

For an expensive, immutable catalog/parser that can be safely created once, LazyConstant avoids startup costs for unused components and gives the JVM opportunities to optimize post-initialization reads. For data requiring retries, reloads, timeouts, or resource management, use an abstraction with an appropriate lifecycle.

## Official References

- [JDK 27 Release Notes — Lazy Constants (Third Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531)
- [LazyConstant — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [Lazy Constants — Java SE 27 Core Libraries Developer Guide](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html)
- [LazyConstant — Java SE 26 API (Second Preview, for migration comparison)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [JEP 526 — Lazy Constants (Second Preview, JDK 26)](https://openjdk.org/jeps/526)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-and-vm-features.html)
- [JLS `12 — Initialization of Classes and Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html)
- [JLS `17.4.5 — Happens-before Order](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html)
