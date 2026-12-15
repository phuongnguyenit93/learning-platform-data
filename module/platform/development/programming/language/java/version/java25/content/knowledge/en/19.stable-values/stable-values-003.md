# Ensuring Single Initialization and Safe Publication with Lazy Constants

> **Chapter:** Stable Values  
> **Module:** `JAVA_VERSION_JAVA25` — exploring modern applicable Java features, including safe initialization, concurrency, JVM optimizations, and preview APIs that continued evolving after Java 25.  
> **Goal:** Understand the idea of “creating a value when needed, then keeping it unchanged for its lifetime”; grasp how `LazyConstant` ensures only one thread initializes and safely publishes to other threads; distinguish holder immutability from the immutability of the held object; understand preview API limitations and stable alternatives for production.

> **Version Update:** “Stable Values” was only the name of the first preview in JDK 25. Starting in JDK 26, the feature was renamed **Lazy Constants** and the old `StableValue` API is no longer the current API. This lesson uses the `LazyConstant` name and API of newer JDKs; do not reuse the old preview methods.

## 1. The Problem: Creating a Value Once Without Initializing Too Early

Applications often have objects that are reused many times and carry a significant creation cost:

- Configuration parsed from files or the environment.
- Expression parsers, schemas, or metadata.
- Formatters, serializers, or mappers.
- Clients connecting to external services.
- An object graph constructed from multiple components.
- Loggers or auxiliary components needed only when a feature is invoked.

If all objects are created right at application startup, startup time and initial memory footprint can increase even if some features are never used. If deferred using a mutable field and hand-written `null` checks, concurrent access must be handled to avoid duplicate creation or reading an object that has not been safely published.

A naive example:

```java
final class PricingService {
    private PricingRules rules;

    PricingRules rules() {
        if (rules == null) {
            rules = loadRules();
        }
        return rules;
    }
}
```

If two threads call `rules()` at the same time, both may observe `rules == null` and both call `loadRules()`. One thread might return an object whose initialization state has not been safely published to another thread. A mutable field also makes it harder for the compiler to treat the value as a constant after initialization.

The real problem consists of three requirements:

1. **Lazy:** create the object only when someone needs it.
2. **At most once:** even under concurrent access by multiple threads, only one computation is accepted.
3. **Safe publication and stable reference:** once complete, all threads read the same initialized value; the holder does not replace its contents with another value.

Lazy Constants are designed for this model.

## 2. From Stable Values to Lazy Constants: Names and APIs Have Changed

JEP 502 introduced **Stable Values** as a preview in JDK 25. After the first preview round, the API was redesigned and renamed **Lazy Constants** starting in JDK 26.

| JDK | JEP | Name / Status | Key Takeaways |
|---|---|---|---|
| JDK 25 | JEP 502 | Stable Values, first preview | Initial experimental API; do not use as current API |
| JDK 26 | JEP 526 | Lazy Constants, second preview | Renamed type to `LazyConstant`; uses `of(Supplier)` and `get()` |
| JDK 27 | JEP 531 | Lazy Constants, third preview | Removed `isInitialized()` and `orElse()`; added `Set.ofLazy(...)` in related Collections API |
| JDK 28 EA | JEP 547 | Lazy Constants, fourth preview | Still in preview; not yet a final API |

At the time of writing, JDK 27 is the latest GA release. JDK 28 is in Early Access and JEP 547 brings Lazy Constants into a fourth preview round. Thus, `LazyConstant` is an actively evolving API direction, but still requires enabling preview when compiling and running.

**Do not copy Stable Values code from JDK 25** into newer JDK projects. Old preview types and methods such as `StableValue`, `orElseSet`, `orElse`, or previous status-checking methods do not represent the current Lazy Constants API.

## 3. What Is `LazyConstant`?

`java.lang.LazyConstant<T>` is a holder containing a lazily computed value. Creating the holder does not run the computing function. On the first call to `get()`, the function is executed and its result becomes the contents of the lazy constant. Subsequent `get()` calls receive the same contents.

The current API has two main elements:

- `LazyConstant.of(Supplier<? extends T>)`: creates the holder and provides the function to compute its contents.
- `get()`: retrieves the contents; if not yet initialized, performs initialization before returning.

Example:

```java
import java.lang.LazyConstant;

final class PricingService {
    private final LazyConstant<PricingRules> rules =
            LazyConstant.of(PricingService::loadRules);

    PricingRules rules() {
        return rules.get();
    }

    private static PricingRules loadRules() {
        return PricingRules.loadFromConfiguration();
    }
}
```

When creating `PricingService`, the `rules` holder is created, but `loadRules()` does not run yet. When `rules()` is called for the first time, `get()` initializes the contents. Subsequent calls receive the same established value.

`LazyConstant` implements `Supplier<T>`, but has stronger semantics than a regular `Supplier`: its contents are initialized at most once, cannot be replaced with different contents, and are safely published to reading threads.

### 3.1. Holder Created First, Content Created Later

```text
new PricingService()
       |
       v
LazyConstant<PricingRules> created
       |
       | loadRules() not run yet
       |
       v
First thread calls rules.get()
       |
       v
Run computing function exactly once
       |
       v
Publish initialized content
       |
       +------ Thread A: receives PricingRules
       |
       +------ Thread B: receives the same PricingRules
       |
       +------ Thread C: receives the same PricingRules
```

The holder and the contents are two distinct objects. Holder creation can happen when constructing the service; the contents appear only when requested.

## 4. Concurrent Initialization: Multiple Threads Race, Only One Computes

One of the key guarantees of Lazy Constants is **atomic initialization at most once**.

Suppose multiple requests call `rules.get()` simultaneously for the first time:

1. The threads observe an unpopulated lazy constant.
2. The JVM selects one of the threads calling `get()` to execute the computing function directly on that thread; `LazyConstant` does not spawn worker threads on its own.
3. The remaining threads wait for the initialization result.
4. When the function completes successfully, the content is published.
5. Waiting threads and later callers receive the same content.
6. The computing function is never called again for that holder.

Example:

```java
import java.lang.LazyConstant;
import java.util.concurrent.atomic.AtomicInteger;

final class SharedSchema {
    private static final AtomicInteger COMPUTATIONS =
            new AtomicInteger();

    private static final LazyConstant<Schema> SCHEMA =
            LazyConstant.of(() -> {
                COMPUTATIONS.incrementAndGet();
                return Schema.load();
            });

    static Schema get() {
        return SCHEMA.get();
    }

    static int computationCount() {
        return COMPUTATIONS.get();
    }
}
```

Even if 100 threads concurrently call `SharedSchema.get()`, the computing function executes only once if initialization succeeds. `computationCount()` is an illustrative/test tool; do not add counters to production code solely to check lazy initialization.

### 4.1. At Most Once Is Not Exactly Once for All Side Effects

The at-most-once guarantee applies to the computing function of **a single holder within that holder's lifetime**. It does not turn arbitrary external operations into an exactly-once transaction.

If the function calls a payment API, sends an email, or writes to a remote system, remember that:

- The function may fail after the external system has already performed the side effect.
- The lazy constant transitions to an error state; it does not automatically retry the function.
- Creating a new holder starts a new initialization cycle.
- Exactly-once behavior for external systems requires idempotency keys, transactions, or dedicated handling mechanisms.

Therefore, the computing function is best suited for creating a shared in-process value, not business workflows with side effects requiring retries.

## 5. Safe Publication: Happens-Before and Visibility

Thread safety is not just about preventing two threads from creating an object simultaneously. Reading threads must also observe the complete state set by the initializing thread before publication.

`LazyConstant` specifies that invoking the computing function and completing initialization happens-before reading the initialized content. Therefore, fields set in the object are safely published, including `final` fields of the newly created object.

Example:

```java
final class RoutingTable {
    private final Map<String, String> routes;
    private final int version;

    RoutingTable(Map<String, String> routes, int version) {
        this.routes = Map.copyOf(routes);
        this.version = version;
    }

    String destination(String key) {
        return routes.get(key);
    }

    int version() {
        return version;
    }
}

private static final LazyConstant<RoutingTable> ROUTES =
        LazyConstant.of(() -> new RoutingTable(loadRoutes(), 7));
```

When another thread calls `ROUTES.get()` and receives the object, it sees the state set before initialization completed. There is no need to manually add `volatile` to a content field inside a holder solely to publish the initialization result.

### 5.1. Happens-Before Does Not Make Mutable Objects Thread-Safe

`LazyConstant` guarantees initial publication. It does not automatically synchronize mutations performed **after** the object has been returned.

For instance, if the content is an `ArrayList` and multiple threads concurrently add/remove elements, the application still needs a concurrent collection, locks, or an immutable snapshot. The holder prevents replacing the content with another object; it does not lock operations on the content itself.

Prefer:

- Immutable objects, records with immutable components.
- `Map.copyOf`, `List.copyOf`, or appropriate immutable collections.
- Concurrent structures when contents must be updated.
- Separating immutable configuration from mutable runtime state.

Do not interpret “`LazyConstant` is thread-safe” as “every object held inside `LazyConstant` is thread-safe”.

## 6. Contents Cannot Be `null`

`LazyConstant` does not allow the computing function to return `null`. If the function returns `null`, initialization transitions to the error state and `get()` throws `NoSuchElementException` with `NullPointerException` as its cause.

If the value may be absent, represent that state using `Optional<T>`:

```java
private static final LazyConstant<Optional<FeatureConfig>> FEATURE_CONFIG =
        LazyConstant.of(() -> findFeatureConfig());

static Optional<FeatureConfig> featureConfig() {
    return FEATURE_CONFIG.get();
}
```

Here, the function must return a non-null `Optional`, which may be `Optional.empty()`. The holder contains a valid `Optional`, not `null`.

This cleanly distinguishes:

- Initialized value with content present.
- Initialized value representing “no result” via `Optional.empty()`.
- Holder in the error state because the function failed.

## 7. When the Computing Function Fails: Error State Without Automatic Retry

If the computing function throws an unchecked exception (`RuntimeException` or `Error`), `LazyConstant` transitions to an error state. It does not retry calling the function on subsequent `get()` calls.

Under the current API:

- The access that encountered the initialization failure receives `NoSuchElementException` with the original unchecked exception as its cause.
- Subsequent `get()` calls continue throwing `NoSuchElementException` without invoking the function again; the original cause is not retained as a retry.
- If the function returns `null`, the error state has a `NullPointerException` cause.
- If the function recursively calls the same lazy constant currently being initialized, the error is reported via `NoSuchElementException` with `IllegalStateException` as its cause.

Example:

```java
private static final LazyConstant<RemoteConfig> CONFIG =
        LazyConstant.of(() -> {
            throw new IllegalStateException("Configuration source unavailable");
        });
```

Once the holder enters the error state, calling `CONFIG.get()` does not re-run the function. These semantics differ from a retrying cache or a custom `Supplier`.

### 7.1. When Are These Semantics Appropriate?

Suitable when:

- The value is computed from a stable source during the process lifetime.
- An initialization error should be treated as a configuration or deployment error.
- The application can fail fast when a required value cannot be created.
- No internal timeout or retry is needed.

Not suitable when:

- A remote dependency may fail transiently and needs retries.
- The value needs periodic refreshing.
- The result depends on user, tenant, or request.
- Computation must be canceled when the thread is interrupted.
- The value must be replaced after credentials or configurations rotate.

In those cases, use an abstraction with appropriate retry, refresh, expiry, or cancellation semantics; do not force `LazyConstant` into serving as a mutable cache.

## 8. Interruption, Blocking, and Memory Lifetime

`LazyConstant` guarantees that only one thread executes the computing function. Other threads calling `get()` may have to wait until initialization succeeds or transitions to the error state.

There are three important operational consequences:

1. **Interruption does not cancel initialization.** If the computing thread is interrupted, `LazyConstant.get()` does not clear the interrupt status and does not throw `InterruptedException` solely due to the interruption.
2. **No built-in timeout or cancellation.** If the computing function blocks indefinitely, other threads waiting on the same lazy constant may also block indefinitely.
3. **Content is strongly held.** After initialization, the holder retains a strong reference to the content; there is no API to reset or clear the content.

Therefore, the computing function should be brief, enforce time bounds on I/O, and avoid depending on a service that could hang indefinitely.

### 8.1. Do Not Use `LazyConstant` as a Connection Pool or Reopenable Cache

A single database connection or socket held in a `LazyConstant` can outlive its intended lifetime and has no reset operation. If you need resource management, rotation, shutdown, or refresh, use an appropriate lifecycle abstraction such as a connection pool, container-managed client bean, or resource registry with close semantics.

`LazyConstant` is suitable for holding parsed configuration, immutable schemas, or a shared object that does not need refreshing. It does not replace a lifecycle manager.

### 8.2. Avoid Synchronizing Directly on the Holder

The implementation is permitted to use the `LazyConstant` itself as an internal monitor. Do not write:

```java
synchronized (CONFIG) {
    // ...
}
```

Also avoid code that indirectly locks on the same object via a callback or utility. Using the holder as an application lock can create lock contention or deadlocks with the implementation's internal synchronization.

## 9. Contents Can Depend on Another `LazyConstant`

One lazy constant can be created from another lazy constant. When `get()` is called on the dependent constant, the required constants are initialized in dependency order.

```java
import java.lang.LazyConstant;

final class ApplicationComponents {
    private static final LazyConstant<DatabaseConfig> DATABASE =
            LazyConstant.of(DatabaseConfig::load);

    private static final LazyConstant<Repository> REPOSITORY =
            LazyConstant.of(() -> new Repository(DATABASE.get()));

    private static final LazyConstant<OrderService> ORDER_SERVICE =
            LazyConstant.of(() -> new OrderService(REPOSITORY.get()));

    static OrderService orderService() {
        return ORDER_SERVICE.get();
    }
}
```

When `orderService()` is called for the first time:

1. `ORDER_SERVICE.get()` begins initializing `OrderService`.
2. Its computing function calls `REPOSITORY.get()`.
3. `REPOSITORY` calls `DATABASE.get()`.
4. The database config is created first, then the repository, then the service.
5. Subsequent accesses receive the same instances.

This is a lazily evaluated dependency graph. Keep the graph unidirectional, easy to understand, and free of cycles.

### 9.1. Initialization Cycles Can Fail

If `A` needs `B` in its constructor and `B` calls `A.get()` while `A` is initializing, a recursive cycle occurs. `LazyConstant` detects recursive invocation and reports an error instead of recursing infinitely.

```java
final class Components {
    static final LazyConstant<A> A_REF =
            LazyConstant.of(() -> new A(B_REF.get()));

    static final LazyConstant<B> B_REF =
            LazyConstant.of(() -> new B(A_REF.get()));
}
```

The example above illustrates a dependency cycle. A better design is to extract the shared part into a third component, or defer dependency wiring to an explicitly ordered configuration step.

Static initialization can also interact with class initialization order. When combining lazy constants with static initializers, check for cycles between classes, not just cycles between holders.

## 10. How Does the JVM Optimize Lazy Constants?

A distinct benefit over a synchronized mutable field is that the JVM can treat initialized contents as a stable value. Once the holder has content, the implementation can eliminate some holder reads during optimization and use the observed value directly; this technique is commonly called **constant folding**.

However, optimization eligibility depends on how the holder is referenced. The JDK describes optimization as possible when:

- There is a direct reference from a `static final` field to the `LazyConstant`; or
- There is a reference chain from a `static final` field through trusted fields such as `static final` fields, record fields, or `final` instance fields in hidden classes, to the `LazyConstant`.

Example:

```java
private static final LazyConstant<RoutingTable> ROUTES =
        LazyConstant.of(RoutingTable::load);

static RoutingTable routes() {
    return ROUTES.get();
}
```

This declaration matches the direct reference from a `static final` field. If you hold the holder in a mutable field or pass it around through objects whose structure the JVM does not treat as trusted, do not assume the compiler can constant-fold every read.

### 10.1. Do Not Turn Optimization Into a Performance Contract

The API guarantees initialization and publication semantics. Whether the JVM constant-folds or not is an implementation optimization depending on the JDK, compiler, call site, and reference structure.

Do not write correctness code that depends on `get()` being eliminated or reduced to a single read. Benchmark on the target JDK and workload before claiming performance gains.

### 10.2. `LazyConstant` Retains Content as Long as the Holder Remains Reachable

The holder holds content via a strong reference. If the content is a large object graph, class loader, or buffer, it can keep that entire graph alive. There is no `clear()` to reclaim content after initialization.

If the value needs expiry or eviction, use a cache with a lifetime policy. `LazyConstant` is not a cache replacement for Caffeine, cache frameworks, or TTL data.

## 11. `LazyConstant` and Other Safe Initialization Alternatives

Because Lazy Constants are a preview API, production applications need to consider existing final mechanisms in Java.

| Mechanism | Lazy | Thread-Safe | Can Replace/Refresh | Status |
|---|---|---|---|---|
| `static final` field | No, initializes when class is initialized | Yes per class initialization rules | No | Final, stable |
| Initialization-on-demand holder | Yes, when nested holder is first used | Yes per class initialization rules | No | Final, stable |
| `enum` singleton | When enum class is initialized | Yes | No | Final, stable |
| `synchronized` getter | Yes | Yes if all accesses obey the lock | Possible if design allows | Final, requires lock management |
| `volatile` + double-checked locking | Yes | Yes if written properly and field is `volatile` | Possible if design allows | Final, error-prone if missing `volatile` |
| `LazyConstant` | Yes | At most once and safe publication | No | Preview through JDK 28 EA |

### 11.1. Initialization-on-Demand Holder Idiom

This is a final, simple option for singletons needing lazy initialization:

```java
public final class RoutingTableProvider {
    private RoutingTableProvider() {}

    private static class Holder {
        static final RoutingTable INSTANCE = RoutingTable.load();
    }

    public static RoutingTable get() {
        return Holder.INSTANCE;
    }
}
```

The nested class `Holder` is initialized only when `get()` first accesses `Holder.INSTANCE`. The JVM's class initialization rules guarantee synchronized initialization and safe publication to other threads.

This pattern fits when:

- A static singleton is needed.
- Class initialization-driven creation is acceptable.
- A general-purpose lazy holder API for multiple instances is not needed.
- You do not want to enable preview features.

If initialization fails in a class initializer, the JVM marks class initialization as failed; this is not a retry mechanism. Consider similar failure semantics when choosing the holder idiom.

### 11.2. `final` Fields and Constructors

If an object is needed for every instance and can be created right when the constructor runs, use a `final` field:

```java
final class OrderService {
    private final PricingRules rules;

    OrderService(PricingRules rules) {
        this.rules = Objects.requireNonNull(rules);
    }
}
```

Constructor injection makes dependencies explicit, avoids partially initialized object states, and leverages `final`-field semantics. This is often the best choice for services depending on already-available configuration.

### 11.3. Double-Checked Locking Only When Truly Needed

If you need lazy initialization for a refreshable instance field, you can use `volatile` and double-checked locking. This pattern must be written correctly; omitting `volatile` breaks publication guarantees:

```java
final class InstanceConfig {
    private volatile Config config;

    Config get() {
        Config current = config;
        if (current == null) {
            synchronized (this) {
                current = config;
                if (current == null) {
                    current = Config.load();
                    config = current;
                }
            }
        }
        return current;
    }
}
```

This pattern still involves mutable state and requires additional policies for refresh, failure, or resource closing. For static singletons, the initialization-on-demand holder is usually less complex.

## 12. When Should and Shouldn't You Use Lazy Constants?

**Consider using** when an object:

- Has a significant creation cost but is not needed by every request.
- Can keep the same content throughout the process lifetime.
- Is read by many threads after creation.
- Does not require refresh, eviction, timeout, or cancellation.
- Can be created from a computing function without dangerous side effects.

Suitable examples: parsed schemas, immutable metadata, validated configuration, immutable routing tables, shared parsers.

**Do not use** when:

- Data changes per request, user, or tenant.
- Periodic refresh or secret rotation is needed.
- Retry is needed when a remote service fails transiently.
- Computation requires timeout/cancellation.
- The content is a resource that must be closed or recreated.
- You want to store a mutable collection and have multiple threads mutate it concurrently.
- Preview APIs are not acceptable in production.

For business data caches, use a cache with TTL, eviction, and refresh semantics. For dependency injection, use a lifecycle container like Spring. For per-request context, use explicit parameters or `ScopedValue` depending on scope.

## 13. Using the Current `LazyConstant` API on JDK 27/28

`LazyConstant` has been a preview API since JDK 26. On JDK 27 GA, JEP 531 is the third preview. On JDK 28 Early Access, JEP 547 is the fourth preview. The code below uses the current API shape: `LazyConstant.of(...)` and `get()`.

```java
import java.lang.LazyConstant;
import java.util.Map;

public final class FeatureRegistry {
    private static final LazyConstant<Map<String, Boolean>> FLAGS =
            LazyConstant.of(FeatureRegistry::loadFlags);

    private FeatureRegistry() {}

    public static Map<String, Boolean> flags() {
        return FLAGS.get();
    }

    private static Map<String, Boolean> loadFlags() {
        return Map.of(
                "new-checkout", true,
                "bulk-export", false
        );
    }
}
```

Compile and run with JDK 27:

```bash
javac --release 27 --enable-preview -d out src/FeatureRegistry.java
java --enable-preview -cp out example.Main
```

With JDK 28 Early Access, use the JDK 28 compiler/runtime directly and enable preview:

```bash
javac --enable-preview -d out src/FeatureRegistry.java
java --enable-preview -cp out example.Main
```

Do not use `--release 25` for `LazyConstant`: this type does not exist in JDK 25. Preview flags must match the JDK version compiling and running the code. Preview APIs may continue changing or be withdrawn; read the API docs for the exact build before upgrading.

### 13.1. Module Declaration

`LazyConstant` belongs to module `java.base`, which is required by default by all Java modules. Named-module applications do not need to add an explicit `requires` for `java.base`.

### 13.2. Do Not Use the Old API from JDK 25

When reading documentation or sample code about Stable Values, verify the exact JDK and JEP. The name `StableValue` and its initial preview methods are no longer current usage. New code must use `java.lang.LazyConstant` and the target JDK's API.

## 14. Testing Concurrency and Safe Publication

A good test should verify the API's behavior rather than just checking that `get()` returns an object.

Scenarios to test:

| Scenario | Expectation |
|---|---|
| Multiple threads call `get()` for the first time | Computing function runs only once |
| Threads calling after initialization | Receive the same content |
| Content has `final` fields set in constructor | Threads reading after publication see the initialized state |
| Function returns `null` | Transitions to error state, does not store `null` |
| Function throws an unchecked exception | Transitions to error state, does not retry on subsequent `get()` |
| Function recursively calls itself | Reports recursive initialization error |
| Computing thread is interrupted | Initialization is not automatically canceled |
| Function blocks indefinitely | Waiting threads may block indefinitely |
| Content is mutable | Post-publication mutations require separate synchronization |

Example test counting function invocations:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.lang.LazyConstant;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

class LazyConstantConcurrencyTest {
    @Test
    void initializesOnlyOnceForConcurrentCallers() throws Exception {
        AtomicInteger calls = new AtomicInteger();

        LazyConstant<Object> value = LazyConstant.of(() -> {
            calls.incrementAndGet();
            return new Object();
        });

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var tasks = java.util.stream.IntStream.range(0, 32)
                    .<Callable<Object>>mapToObj(i -> value::get)
                    .toList();

            var futures = executor.invokeAll(tasks);
            Object first = futures.getFirst().get();

            for (var future : futures) {
                assertSame(first, future.get());
            }
        }

        assertEquals(1, calls.get());
    }
}
```

The illustrative test above uses a JDK with `LazyConstant` preview and JUnit Jupiter. `ExecutorService` supporting `AutoCloseable` in modern JDKs is used in the example; if your project uses a different JDK, adjust executor closing according to the available API. To ensure genuine contention on first access, you can add a `CountDownLatch` to synchronize the start of tasks.

### 14.1. Test Publication, Not Just Identity

Another test should create content with multiple fields set in the constructor and have multiple threads read those fields after `get()`. The goal is to verify that no thread observes a partially initialized state.

However, the memory model cannot be proven solely by a passing stress test. The primary guarantee comes from the API's happens-before contract; tests only help detect bugs in how the application uses the content after publication.

## 15. Hands-on Exercises and Completion Criteria

### Exercise 1 — Identify API Names by JDK

Explain why code using `StableValue` from JDK 25 is not the API to use for JDK 27. State the current API name, the JEPs for JDK 26/27/28, and the required preview flags.

### Exercise 2 — Multiple Threads Initializing Concurrently

A service has 64 requests concurrently calling `CONFIG.get()` for the first time. Describe which thread runs the computing function, what the remaining threads do, and why 64 config instances are not accepted.

### Exercise 3 — Safe Publication and Mutable Content

A `LazyConstant` holds an `ArrayList`. Why does safe initialization of the holder not make subsequent `add()` calls thread-safe? Propose how to switch to an immutable snapshot or a concurrent collection.

### Exercise 4 — Failure Semantics

The computing function calls a config server and throws `IllegalStateException`. What happens on the first `get()`, the second `get()`, and why is `LazyConstant` unsuitable for automatic retry?

### Exercise 5 — `null` and `Optional`

A configuration may not exist. Write a computing function returning `Optional<Config>` to represent absence without returning `null`.

### Exercise 6 — Dependency Graph

An `OrderService` depends on `Repository`, and `Repository` depends on `DatabaseConfig`. Design three `LazyConstant`s and describe the initialization order when calling `OrderService.get()` for the first time. Find an example of a cycle and show how to decouple the dependency.

### Exercise 7 — Choosing a Production Mechanism

An application needs a lazily created static singleton and cannot use preview APIs. Compare `LazyConstant` with the initialization-on-demand holder idiom and explain the appropriate choice.

### Pass Criteria

You complete this lesson when you can:

1. Explain the history of Stable Values (JDK 25) and the current API name Lazy Constants since JDK 26.
2. Correctly use `java.lang.LazyConstant`, `of(Supplier)`, and `get()` on the corresponding preview JDK.
3. Describe the at-most-once guarantee when multiple threads call concurrently.
4. Explain happens-before and safe publication of initialized content.
5. Distinguish a holder that does not change content from a held object that may be mutable.
6. Properly handle `null`, unchecked exceptions, recursive initialization, and error states.
7. Recognize risks of blocking, interruption, strong references, and lack of timeout/cancellation.
8. Know when `LazyConstant` is suitable and when another cache or lifecycle manager is needed.
9. Use an initialization-on-demand holder or `final` fields when a stable non-preview solution is required.
10. Avoid mixing the old `StableValue` API with the current `LazyConstant`.

### References

1. [JEP 502 — Stable Values](https://openjdk.org/jeps/502): first preview of the Stable Values idea in JDK 25.
2. [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): renaming and API adjustments in JDK 26.
3. [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): API status in JDK 27.
4. [JEP 547 — Lazy Constants (Fourth Preview)](https://openjdk.org/jeps/547): preview round targeted to JDK 28.
5. [Java SE 27 API — `LazyConstant`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): API, thread safety, error state, null handling, and constant folding.
6. [Oracle JDK 27 — Lazy Constants Guide](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html): application examples, dependency graphs, lazy lists, and lazy maps.
7. [Oracle JDK 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): confirms JEP 502 was revised and re-previewed under JEP 526.
8. [Inside Java — JEP 547 targeted to JDK 28](https://inside.java/2026/11/20/jep547-target-jdk28/): fourth preview status in JDK 28.
9. [JLS §12.4 — Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.4): class initialization semantics used by the initialization-on-demand holder idiom.
10. [JLS §17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4.5): the Java memory model and the happens-before relationship.

11. [JDK 28 Early Access API — `LazyConstant`](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/lang/LazyConstant.html): check the preview status and API of JDK 28 EA builds.

> **Current Note:** Stable Values was the name of the first preview in Java 25; that API was replaced by Lazy Constants starting in Java 26. At the time of writing, JDK 27 is the latest GA release and `LazyConstant` remains in its third preview; JDK 28 Early Access has the fourth preview under JEP 547. This lesson does not reuse the old `StableValue` API. For production environments that do not accept preview features, prefer `final` fields, class initialization, or the initialization-on-demand holder idiom.
