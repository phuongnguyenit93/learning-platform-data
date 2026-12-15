# Hands-On Practice Using the Current Java 27 Preview LazyConstant Contract

> **Content Baseline: 2026-11-27.** Java 27 reached general availability on 2026-09-15. Lazy Constants remain in **Third Preview** status under JEP 531; this is not yet a stable Java SE API. This lesson uses the exact API contract in JDK 27 and does not use methods that existed only in the JDK 26 preview.

## 1. Practice Objectives

After this lesson, you will be able to:

- Initialize a value only when first needed using `java.lang.LazyConstant<T>`.
- Verify that the supplier executes only once when multiple threads call `get()` concurrently.
- Understand error states when a supplier throws an exception, returns `null`, or makes a recursive call.
- Choose appropriately among `LazyConstant`, `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy`.
- Compile and run preview code using JDK 27.
- Evaluate startup benefits and constant folding without assuming the JVM always produces a fixed speedup.

Lazy Constants fall within the scope of Java 26 enhancements for JVM optimization, but their current status has been continued and adjusted in Java 27. Oracle classifies JEP 531 as a preview API; therefore, you must pin the JDK version when experimenting and be prepared to update code as the preview evolves.

## 2. Identifying the Exact Java 27 API

The current type is:

```java
java.lang.LazyConstant<T>
```

`LazyConstant<T>` is a sealed interface extending `Supplier<T>`. A lazy constant holds a value computed on demand and initialized at most once. The current factory is:

```java
LazyConstant<T> value = LazyConstant.of(computingFunction);
T result = value.get();
```

In JDK 27, the API methods to use in practice are:

| API | Purpose |
|---|---|
| `LazyConstant.of(Supplier<? extends T>)` | Creates a new lazy constant without computing the value yet. |
| `get()` | Computes the value on the first call and returns the same value on subsequent calls. |
| `equals(Object)`, `hashCode()` | Based on the identity of the lazy constant itself; does not trigger initialization. |
| `toString()` | String for debugging; does not trigger initialization and string content is implementation-dependent. |

**Do not use `isInitialized()` or `orElse(...)` in Java 27 code.** These two methods appeared in the second preview in JDK 26 but were removed from the API contract in the third preview of JDK 27. Do not write application logic that depends on probing initialization state. Call `get()` at the point where the value is actually needed.

| Version | Status |
|---|---|
| JDK 26 | `LazyConstant` in second preview, JEP 526; API included `isInitialized()` and `orElse(...)`. |
| JDK 27 | `LazyConstant` in third preview, JEP 531; removed those two methods and added `Set.ofLazy(...)` in the Collections Framework. |

Always read the Javadoc for the exact JDK version you are compiling against. Examples or articles using `isInitialized()` or `orElse(...)` may work on JDK 26 preview but will not compile against the JDK 27 API.

## 3. Exercise 1 — Initializing Configuration on First Access

Suppose an application has a connection configuration that is expensive to load. Not every execution path uses this configuration. If initialized eagerly when creating the component, the application pays that cost even if the component is never used.

Use a lazy constant to defer loading the configuration:

```java
import java.lang.LazyConstant;
import java.time.Duration;

public final class AppConfig {
    private AppConfig() {}

    public record ConnectionSettings(
            String endpoint,
            Duration connectTimeout
    ) {}

    private static ConnectionSettings loadSettings() {
        System.out.println("Loading connection settings...");
        return new ConnectionSettings(
                "https://api.example.test",
                Duration.ofSeconds(3)
        );
    }

    private static final LazyConstant<ConnectionSettings> SETTINGS =
            LazyConstant.of(AppConfig::loadSettings);

    public static ConnectionSettings connectionSettings() {
        return SETTINGS.get();
    }

    public static void main(String[] args) {
        System.out.println("Application started");

        // The value is loaded only when this line executes.
        ConnectionSettings settings = connectionSettings();
        System.out.println(settings.endpoint());

        // Subsequent calls retrieve the same initialized value.
        System.out.println(connectionSettings() == settings);
    }
}
```

Illustrative output:

```text
Application started
Loading connection settings...
https://api.example.test
true
```

Observe the order of output:

1. Declaring `SETTINGS` creates the holder and stores the supplier without calling `loadSettings()`.
2. `connectionSettings()` calls `SETTINGS.get()`.
3. The first call executes the supplier and stores the result.
4. Subsequent calls receive the same object; the supplier does not run again.

`static final` keeps the reference to the lazy constant stable throughout the class's lifetime. It is also a reference pattern suitable for the JVM to consider constant folding once the value is initialized.

## 4. Exercise 2 — Concurrent Access by Multiple Threads

A key requirement of `LazyConstant` is safe initialization when multiple threads race to call `get()`. In an initialization race, only one thread executes the computing function; the remaining threads wait until the value is initialized or the computation fails.

The following example uses virtual threads to create many nearly simultaneous calls. Virtual threads have been a stable feature since JDK 21; the preview part in the example is `LazyConstant`.

```java
import java.lang.LazyConstant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyConstantConcurrencyDemo {
    private record ServiceClient(String endpoint) {}

    private static final AtomicInteger COMPUTE_COUNT =
            new AtomicInteger();

    private static final LazyConstant<ServiceClient> CLIENT =
            LazyConstant.of(() -> {
                COMPUTE_COUNT.incrementAndGet();
                System.out.println("Creating service client");
                return new ServiceClient("https://service.example.test");
            });

    public static void main(String[] args) throws Exception {
        int workers = 32;
        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<ServiceClient>> results =
                    new ArrayList<>(workers);

            for (int i = 0; i < workers; i++) {
                results.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return CLIENT.get();
                }));
            }

            // Wait for all workers to be ready before releasing them together.
            ready.await();
            start.countDown();

            ServiceClient first = results.getFirst().get();

            for (Future<ServiceClient> result : results) {
                if (result.get() != first) {
                    throw new AssertionError(
                            "Different instances were returned"
                    );
                }
            }
        }

        System.out.println("Computations: " + COMPUTE_COUNT.get());
        System.out.println("All workers received the same instance");
    }
}
```

Expected output:

```text
Creating service client
Computations: 1
All workers received the same instance
```

A single `Creating service client` line shows that the supplier ran only once. All workers received the same reference. The number of participating threads does not cause the supplier to run multiple times.

**Key points to understand about thread safety:**

- The winning thread executes the supplier on the very thread calling `get()`.
- Other threads may block while the value is being computed.
- Value computation and initialization have a happens-before relationship with reading the initialized value; the object is safely published.
- `get()` provides no timeout or cancellation mechanism for the supplier.
- Interrupts do not cancel initialization; `get()` does not clear the interrupt status and does not throw `InterruptedException` solely because a thread was interrupted.
- If the supplier waits on I/O indefinitely, other threads waiting on the same lazy constant may also block indefinitely.

Therefore, the supplier should complete in finite time and avoid unbounded I/O work. If network operations are needed, configure timeouts on the network API inside the supplier and clearly define error handling.

## 5. Exercise 3 — Checking the Error State

`LazyConstant` is not an auto-retrying cache. If the computing function fails with an unchecked exception, the lazy constant transitions to an error state. The supplier is not invoked again on subsequent `get()` calls.

Example:

```java
import java.lang.LazyConstant;
import java.util.NoSuchElementException;

public class LazyConstantFailureDemo {
    public static void main(String[] args) {
        LazyConstant<String> failed = LazyConstant.of(() -> {
            System.out.println("Computing value");
            throw new IllegalStateException("Configuration is invalid");
        });

        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                failed.get();
            } catch (NoSuchElementException error) {
                Throwable cause = error.getCause();
                System.out.printf(
                        "Attempt %d: %s, cause=%s%n",
                        attempt,
                        error.getClass().getSimpleName(),
                        cause == null ? "none"
                                : cause.getClass().getSimpleName()
                );
            }
        }
    }
}
```

Output per the Java 27 contract:

```text
Computing value
Attempt 1: NoSuchElementException, cause=IllegalStateException
Attempt 2: NoSuchElementException, cause=none
```

The first call receives `NoSuchElementException` with the original unchecked exception as its cause. Subsequent calls continue to receive `NoSuchElementException`, without a cause; the message contains the class name of the initial exception. The supplier is executed only once, even when it fails.

Three special cases:

| Case | Behavior |
|---|---|
| Supplier throws `RuntimeException` or `Error` | Transitions to error state; `get()` throws `NoSuchElementException` with the original exception as cause. |
| Supplier returns `null` | Not accepted; `get()` throws `NoSuchElementException` with `NullPointerException` as cause. |
| Supplier recursively calls the same lazy constant | Cannot initialize recursively; `get()` throws `NoSuchElementException` with `IllegalStateException` as cause. |

If business logic needs to store a potentially absent result, wrap the value in `Optional` so the supplier always returns a non-null object:

```java
LazyConstant<Optional<User>> USER =
        LazyConstant.of(() -> Optional.ofNullable(loadUser()));
```

If retry after a transient failure is needed, you must design a retry mechanism or a new holder lifecycle at the application layer. A `LazyConstant` that has transitioned to the error state cannot be reset.

## 6. Exercise 4 — Composing Multiple Lazy Constants into a Dependency Graph

One component may depend on another. Represent each stable value with its own lazy constant:

```java
import java.lang.LazyConstant;

record DatabaseSettings(String jdbcUrl) {}
record DatabaseClient(DatabaseSettings settings) {}
record OrderRepository(DatabaseClient client) {}

final class ApplicationComponents {
    private ApplicationComponents() {}

    private static final LazyConstant<DatabaseSettings> SETTINGS =
            LazyConstant.of(() ->
                    new DatabaseSettings("jdbc:example://db/orders")
            );

    private static final LazyConstant<DatabaseClient> DATABASE =
            LazyConstant.of(() ->
                    new DatabaseClient(SETTINGS.get())
            );

    private static final LazyConstant<OrderRepository> ORDERS =
            LazyConstant.of(() ->
                    new OrderRepository(DATABASE.get())
            );

    static OrderRepository orderRepository() {
        return ORDERS.get();
    }
}
```

When `orderRepository()` is called, the graph is computed in dependency order: `ORDERS` requires `DATABASE`, and `DATABASE` requires `SETTINGS`. Each node is computed at most once. If a component is never used, its corresponding supplier never needs to run.

Keep the dependency graph clearly unidirectional. If A needs B while B needs A, a recursive invocation can occur and put the lazy constant into an error state. Circular dependencies in static initializers can also interact with Java's class initialization rules and lead to class initialization errors.

## 7. Exercise 5 — Lazy Collections in Java 27

JDK 27 expands the use of lazy values for scenarios requiring multiple values. `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy` are all preview APIs; `Set.ofLazy` is a new addition in JDK 27.

| Factory | When Computed | Data Domain |
|---|---|---|
| `List.ofLazy(size, IntFunction)` | When an index is accessed for the first time. | Predetermined element count and indices. |
| `Map.ofLazy(keys, Function)` | When a key's value is accessed for the first time. | Predetermined set of keys. |
| `Set.ofLazy(candidates, Predicate)` | When determining whether a candidate belongs to the set. | Predetermined set of candidates. |

### 7.1. Lazy List — Creating Elements by Index

```java
import java.util.List;

record Report(int id, String title) {}

final class Reports {
    private static final int SIZE = 100;

    static final List<Report> REPORTS =
            List.ofLazy(SIZE, index ->
                    new Report(index, "Report " + index)
            );

    static Report reportAt(int index) {
        return REPORTS.get(index);
    }
}
```

Only the element at the accessed index needs to be computed. Each index is computed at most once, even when multiple threads access that index concurrently. The list does not allow adding, removing, or replacing elements; `null` elements are also invalid.

### 7.2. Lazy Map — Computing Values for a Fixed Set of Keys

```java
import java.util.Map;
import java.util.Set;

record Route(String target) {}

final class RouteRegistry {
    private static final Set<String> ROUTE_NAMES =
            Set.of("profile", "orders", "billing");

    static final Map<String, Route> ROUTES =
            Map.ofLazy(ROUTE_NAMES, RouteRegistry::loadRoute);

    private static Route loadRoute(String name) {
        System.out.println("Loading route " + name);
        return new Route("/api/" + name);
    }
}
```

The map knows its key set in advance. When retrieving the value for a key, the computing function runs at most once for that key. The map is unmodifiable and does not accept `null` keys or values. This is not a dynamic map for adding keys at runtime.

### 7.3. Lazy Set — Computing Membership by Candidate

```java
import java.util.EnumSet;
import java.util.Set;

enum Feature {
    AUDIT, EXPORT, EXPERIMENTAL
}

final class FeatureRegistry {
    static final Set<Feature> ENABLED =
            Set.ofLazy(
                    EnumSet.allOf(Feature.class),
                    FeatureRegistry::isEnabled
            );

    private static boolean isEnabled(Feature feature) {
        System.out.println("Checking " + feature);
        return switch (feature) {
            case AUDIT, EXPORT -> true;
            case EXPERIMENTAL -> false;
        };
    }
}
```

The candidate set is fixed when creating the set. The predicate is called only when checking a candidate's membership. The membership result is computed at most once per candidate. The returned set does not allow modification.

**Choosing the right structure:**

- One shared object, created at most once: `LazyConstant<T>`.
- A sequence with predetermined indices: `List.ofLazy(...)`.
- A known key set, each key having a lazily computed value: `Map.ofLazy(...)`.
- A known candidate set, with lazily computed membership: `Set.ofLazy(...)`.

Do not use lazy collections if the element or key set needs continuous additions or removals. These factories produce unmodifiable collections.

## 8. Preview APIs and Compiling on Java 27

`LazyConstant` and lazy collections are preview APIs. They are not enabled by default. Use JDK 27 itself to compile and run:

```text
javac --enable-preview --release 27 LazyConstantDemo.java
java --enable-preview LazyConstantDemo
```

You can enable detailed preview warnings when compiling:

```text
javac --enable-preview --release 27 -Xlint:preview LazyConstantDemo.java
```

Several rules when using preview features:

1. `javac` and `java` must belong to the same feature release 27.
2. Enable `--enable-preview` at both compile time and runtime.
3. `--release 27` compiles against Java 27 APIs; do not use APIs from a newer JDK or JDK internals.
4. Class files using preview features of one release cannot run by default on another release.
5. When moving to JDK 28 or a subsequent release, re-read the Preview API List and recompile. Do not assume the JDK 27 contract remains unchanged.

Example with source-file mode:

```text
java --enable-preview LazyConstantDemo.java
```

This execution uses the JDK 27 runtime and the launcher's source-file compilation mode. For multi-file projects or build tools, configure preview consistently for the compiler and test/runtime tasks.

## 9. Understanding Performance Benefits Correctly

A lazy constant combines two properties:

- **Lazy initialization:** the value is computed only on first access.
- **Post-initialization immutability:** the value remains unchanged once initialized.

The JVM can treat an initialized lazy constant as a constant and perform constant folding similar to a `final` field. This can eliminate some memory loads in JIT-compiled machine code.

However, constant folding is not guaranteed for every usage pattern. The Javadoc describes favorable conditions as a direct reference from a `static final` field to `LazyConstant`, or a path from a `static final` field through trusted fields such as `static final`, record fields, and final instance fields in hidden classes. The JVM still decides whether to apply the optimization based on implementation and compilation state.

### 9.1. When Can It Be Useful?

- Components expensive to initialize that only certain business flows require.
- Immutable parsers, metadata, or lookup tables shared after initialization.
- Immutable configurations loaded when the corresponding feature is invoked.
- Component graphs with many rarely accessed branches.

### 9.2. When Is It Unsuitable?

- Values that must change when reloading configuration.
- Caches with TTL, eviction, or needing value removal.
- Values depending on per-request parameters.
- Suppliers performing I/O that may block long-term or require timeout/cancellation.
- Values needing retry after transient failures.
- Holders that may outlive expectations and retain a large object in memory.

`LazyConstant` holds a strong reference to its content; the content stays reachable as long as the holder stays reachable. This can be a source of unexpected memory retention. In addition, `LazyConstant` itself is not `Serializable`.

### 9.3. A Lazy Holder Does Not Make the Object Deeply Immutable

`LazyConstant` does not replace object immutability. It guarantees the content reference is bound once; the object the reference points to can still be mutable.

Example:

```java
static final LazyConstant<List<String>> TAGS =
        LazyConstant.of(ArrayList::new);
```

After initialization, code can still call `TAGS.get().add("new-tag")`. If immutable data is needed, create an immutable value, such as `List.copyOf(...)`, or use a record with appropriate immutable components.

Do not synchronize directly on a `LazyConstant`. The Javadoc explicitly states that implementations are permitted to synchronize on the lazy constant itself; application synchronization on this object can cause unpredictable interactions.

## 10. Benchmarking and Comprehensive Exercises

Perform the following exercises on JDK 27 with preview enabled:

1. **Test deferral:** add logging inside the supplier. Initialize the class without calling `get()`; confirm the supplier has not run.
2. **Test single initialization:** call `get()` 100 times. Use an `AtomicInteger` to count supplier executions; the expected result is 1.
3. **Test concurrency:** use 32 or 64 virtual threads calling `get()` simultaneously; confirm every thread receives the same object and the supplier runs only once.
4. **Test errors:** try a supplier throwing `IllegalArgumentException`, a supplier returning `null`, and a supplier making a recursive call. Inspect exceptions on the first call and subsequent calls.
5. **Test lazy collections:** access one index of a `List`, one key of a `Map`, and one candidate of a `Set`. Observe that the computing function runs only for the requested elements.
6. **Test preview restrictions:** try compiling without `--enable-preview`, then compile/run with JDK 27 using the proper flags. Record the difference.
7. **Test constant folding:** place `LazyConstant` in a `static final` field and measure the post-initialization read path using JMH. Compare with an eagerly initialized `final` field and a traditional lazy holder.

Result recording table:

| Test | Result to Record | Criteria |
|---|---|---|
| Lazy initialization | Supplier execution count before/after `get()` | Before first call: 0; after successful accesses: 1. |
| Concurrent access | Computation count and number of distinct identities | Supplier runs once; all results share the same identity. |
| Supplier throws exception | Exception type and cause on call 1 / call 2 | Error state does not auto-retry. |
| Supplier returns null | Exception and cause | No null value is initialized. |
| Lazy List/Map/Set | Computation count per index/key/candidate | Each requested element computed at most once. |
| Preview flags | Compile/run outcome | JDK 27 requires preview enabled at both compile and runtime. |
| Performance | Startup, first-access time, post-warmup access time | Draw conclusions only from repeated benchmarks with warmup and multiple forks. |

When measuring performance, use JMH or an appropriate benchmark harness. Do not use a simple `System.nanoTime()` loop to draw conclusions about constant folding: JIT warmup, dead-code elimination, escape analysis, and runtime environment can skew results. Keep results consumed in the benchmark (via `Blackhole` or proper assertions), separate startup from steady-state, and measure across multiple forks.

## 11. Pre-Project Adoption Checklist

- [ ] Both runtime and compiler are JDK 27 if using the third preview.
- [ ] Build, tests, IDE, and production command lines all configure `--enable-preview` consistently.
- [ ] No remaining calls to `LazyConstant.isInitialized()` or `LazyConstant.orElse(...)`.
- [ ] Suppliers return non-null values; `Optional` is used if the domain needs to represent absence.
- [ ] Suppliers have no circular dependencies and do not block indefinitely.
- [ ] Clear policy exists for the error state because the supplier does not automatically rerun.
- [ ] Content is not unintentionally mutable; the holder does not retain large objects longer than necessary.
- [ ] Startup and steady-state performance have been measured on real workloads before concluding performance gains.
- [ ] A plan exists to review the API upon the next JDK upgrade.

## Official References

- [JEP 531: Lazy Constants (Third Preview)](https://openjdk.org/jeps/531)
- [JDK 27 Release Notes — Lazy Constants (Third Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Lazy Constants — Java Platform, Standard Edition 27](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html)
- [LazyConstant API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [List API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html)
- [Map API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html)
- [Set API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
