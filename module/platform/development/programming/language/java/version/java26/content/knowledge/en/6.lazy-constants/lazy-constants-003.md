# The Problem of Eager Initialization, Lazy Initialization, and Immutable References

Initializing an object immediately when creating an instance or loading a class is simple and safe, but sometimes an application pays the cost for components that may never be used. Switching to lazy initialization defers that cost, but using a mutable field requires manually handling synchronization, safe object publication, and the risk of multiple threads initializing concurrently.

Java 26 introduces `LazyConstant<T>` as a preview feature in JEP 526. This mechanism combines two properties: the content is created only on first access, and thereafter it is set at most once and cannot be changed. As a result, the JVM can treat the initialized content as a constant in suitable cases, unlocking optimizations similar to a `final` field.

## 1. Eager Initialization and Its Cost

A `final` field must be assigned exactly once in a constructor, initializer, or static initializer. Example:

```java
public final class ReportService {
    private final ExpensiveCatalog catalog = ExpensiveCatalog.load();

    public Report createReport() {
        return Report.from(catalog);
    }
}
```

Every `ReportService` loads the catalog even if that instance never calls `createReport()`. If the catalog spends time reading files, parsing configuration, or building large data structures, this cost increases object creation time and can slow down startup.

For static fields, `static final` fields are also initialized during class initialization:

```java
public final class ApplicationServices {
    private static final SearchIndex INDEX = SearchIndex.load();

    public static SearchIndex index() {
        return INDEX;
    }
}
```

The first time the class is initialized, `INDEX` is created even if the application never uses the search feature. On the other hand, Java class initialization provides built-in synchronization and safe publication rules: other threads cannot observe the class in a partially initialized state.

Eager initialization is appropriate when an object is certain to be used, initialization cost is small, or you want to detect configuration errors at startup. Not every field needs to be deferred.

## 2. Lazy Initialization with a Mutable Field

A straightforward approach is to leave the field initially `null` and initialize it when the getter is called:

```java
public final class ReportService {
    private ExpensiveCatalog catalog;

    public synchronized ExpensiveCatalog catalog() {
        if (catalog == null) {
            catalog = ExpensiveCatalog.load();
        }
        return catalog;
    }
}
```

This defers loading the catalog until first needed. However, the field is no longer `final`, so the compiler and JVM cannot rely on field immutability to apply constant optimizations. All accesses must go through the synchronized getter; reading the field directly elsewhere could observe `null` or lack proper visibility guarantees.

Removing `synchronized` without another safe publication mechanism allows multiple threads to call `load()` concurrently or observe invalid state. Variants using `volatile`, locks, and double-checked locking can work, but they increase complexity and still require managing a mutable field.

The problem to solve is keeping the benefits of lazy initialization while having a value that is set only once and safe to share across threads.

## 3. Lazy Constants in JDK 26

`java.lang.LazyConstant<T>` is a holder containing content computed by a `Supplier`. Creating the holder does not invoke the supplier. On the first call to `get()`, the supplier runs and its result becomes the content of the lazy constant. After successful initialization, every subsequent `get()` call returns the same content.

```java
import java.lang.LazyConstant;
import java.util.logging.Logger;

public final class OrderService {
    private static final LazyConstant<Logger> LOGGER =
            LazyConstant.of(() -> Logger.getLogger(OrderService.class.getName()));

    public void submit() {
        LOGGER.get().info("Submitting order");
        // Process order...
    }
}
```

When `OrderService` is initialized, the `LazyConstant` object is created, but `Logger` has not yet been requested from the supplier. `Logger` is retrieved only when `submit()` calls `LOGGER.get()`. If `submit` is never used, the supplier never runs.

An important distinction: the `LOGGER` field is `static final`, while the content inside `LazyConstant` is lazily initialized. Once populated, it cannot be replaced with another logger. This is **lazy initialization combined with post-initialization immutability**.

### 3.1. Main API

| API | Effect | Triggers Initialization? |
|---|---|---|
| `LazyConstant.of(supplier)` | Creates a holder with a content-computing function | No |
| `get()` | Gets content, computing and storing it if absent | Yes |
| `isInitialized()` | Checks initialization status | No |
| `orElse(other)` | Gets content if present, otherwise returns `other` | No |
| `toString()` | Represents state for debugging | No |

`isInitialized()` and `orElse()` are useful when you need to observe state without accidentally triggering expensive work. `orElse()` returns a fallback value if the content is not yet initialized; it does not wait for another thread currently computing the content. This is a point-in-time state observation, not a locking mechanism or a replacement for `get()`.

### 3.2. Chaining Lazy Constant Dependencies

One lazy constant can depend on another lazy constant. When an outer component is requested, its dependencies are initialized in access order:

```java
import java.lang.LazyConstant;

public final class ApplicationComponents {
    private ApplicationComponents() {}

    static final LazyConstant<DatabaseConfig> DATABASE_CONFIG =
            LazyConstant.of(DatabaseConfig::load);

    static final LazyConstant<Repository> REPOSITORY =
            LazyConstant.of(() -> new Repository(DATABASE_CONFIG.get()));

    static Repository repository() {
        return REPOSITORY.get();
    }

    record DatabaseConfig(String url) {
        static DatabaseConfig load() {
            return new DatabaseConfig("jdbc:example:catalog");
        }
    }

    record Repository(DatabaseConfig config) {}
}
```

Calling `repository()` creates `Repository`; during that process, `DATABASE_CONFIG.get()` creates the configuration if not yet present. Subsequent accesses reuse both initialized contents. This structure lets you model a dependency graph without initializing every component as soon as the utility class is loaded.

Do not create dependency cycles. If a supplier directly or indirectly calls the same lazy constant currently being computed, `get()` throws `IllegalStateException` and the holder remains uninitialized. Dependency chains among static initializers must also be carefully designed to avoid class initialization cycles per the JLS.

## 4. Thread Safety Under Concurrent Access

`LazyConstant` guarantees that content is initialized atomically and at most once successfully. If multiple threads call `get()` concurrently while the holder has no content:

1. One thread is selected to run the supplier.
2. The remaining threads wait for the initialization result.
3. When the supplier returns successfully, the content is safely published.
4. Waiting threads and subsequent accesses receive the same content; the supplier does not run again.

Running the supplier and initializing the content *happens-before* reads of the initialized content. Thus, `final` fields of the newly created object are safely published to other threads as well.

The supplier executes on the first thread calling `get()`, not automatically on a background thread. Therefore, if the supplier loads configuration over the network or opens a slow connection, the first request pays that wait time. Other threads accessing the same holder may block during that time. A lazy constant provides no timeout or cancellation mechanism for initialization; if the supplier blocks indefinitely, waiting threads may also block indefinitely.

Interrupts also do not cancel initialization. If a computing or waiting thread is interrupted, `get()` does not clear the interrupt status and does not throw `InterruptedException` merely due to that interrupt.

### 4.1. Errors in the Supplier

In JDK 26, if the supplier throws an exception, the throwable is propagated to the caller and the lazy constant remains uninitialized. A later `get()` call may run the supplier again. Since `Supplier` does not declare checked exceptions, translate checked errors into an appropriate unchecked exception (such as `UncheckedIOException`) inside the supplier. The supplier should clean up resources and be safe to retry; avoid irreversible side effects before operations that might fail.

A lazy constant does not accept `null` as content. If the supplier returns `null`, `get()` throws `NullPointerException` and the holder remains uninitialized. If you need to represent a potentially absent value, use `LazyConstant<Optional<T>>`:

```java
private static final LazyConstant<Optional<FeatureConfig>> FEATURE_CONFIG =
        LazyConstant.of(() -> Optional.ofNullable(loadFeatureConfig()));
```

If the supplier calls the same lazy constant recursively, `get()` throws `IllegalStateException` due to recursive initialization. Resolve dependency cycles in component design rather than catching the exception to continue.

### 4.2. Not Synonymous with an Immutable Object

A lazy constant guarantees **the content reference is set at most once**; it does not automatically make the held object immutable. For instance, a `LazyConstant<ArrayList<String>>` can still hold an `ArrayList` that other code mutates:

```java
private static final LazyConstant<List<String>> NAMES =
        LazyConstant.of(() -> new ArrayList<>(List.of("An", "Binh")));

static void changeNames() {
    NAMES.get().add("Chi"); // Holder is unchanged, but the inner object changed state.
}
```

If immutable data is required, use immutable types or create an unmodifiable copy before returning, such as `List.copyOf(...)`, `Map.copyOf(...)`, or records with immutable components. If the content must change per business logic, use a separate state model with proper synchronization rather than treating a lazy constant as a state store.

## 5. Lazy Lists and Lazy Maps

JEP 526 also introduces preview factories to create unmodifiable collections in which individual elements are computed on demand:

- `List.ofLazy(size, indexFunction)` creates a fixed-size list; the element at an index is computed on first access to that index and retained for later accesses.
- `Map.ofLazy(keys, valueFunction)` creates a map with a predetermined set of keys; a key's value is computed on first access to that key and retained.

Example of a lazy list for a pool of workers:

```java
import java.util.List;

private static final int POOL_SIZE = 8;

private static final List<Worker> WORKERS =
        List.ofLazy(POOL_SIZE, index -> new Worker(index));

static Worker worker(int index) {
    return WORKERS.get(index);
}
```

When creating the list, no workers are created yet. The first `get(3)` invokes the factory with index `3`; subsequent reads at that index reuse the same worker. Other indices are initialized independently as needed. The list does not allow replacing or adding elements, though each `Worker` can still be mutable if class `Worker` is designed that way.

Example of a lazy map for formatters by locale:

```java
import java.util.Locale;
import java.util.Map;
import java.util.Set;

private static final Set<Locale> SUPPORTED_LOCALES =
        Set.of(Locale.US, Locale.UK, Locale.FRANCE);

private static final Map<Locale, Formatter> FORMATTERS =
        Map.ofLazy(SUPPORTED_LOCALES, Formatter::new);

static Formatter formatter(Locale locale) {
    return FORMATTERS.get(locale);
}
```

The map contains only the keys declared in `SUPPORTED_LOCALES`; each key's value is created on demand. This is suitable when there is a finite set of keys and not every value is used. Clearly define how unsupported keys are handled in the calling layer.

`List.ofLazy` and `Map.ofLazy` are also preview features in JDK 26. Do not confuse them with regular `List.of(...)` and `Map.of(...)`, which create unmodifiable collections from already computed values.

## 6. How the JVM Can Optimize Content as a Constant

A `final` field allows the JVM to deduce that the field reference is not reassigned after initialization. A lazy constant extends this idea: the content initially does not exist, but once initialized it cannot change. Hence, the JVM can apply *constant folding* or eliminate some content loads in compiled machine code.

This optimization is conditional. Per the Java 26 API, the JVM can optimize when there is a direct reference from a `static final` field to the lazy constant, or a trusted chain of references from a `static final` field through eligible fields (such as record fields or final instance fields in hidden classes) to the lazy constant. You should not assume every `LazyConstant` field in any location will be constant-folded.

This is a JVM optimization opportunity, not a guarantee that every `get()` call will cost the same as reading a `final` field. Actual results depend on usage patterns, initialization state, and JVM optimization decisions. Measure with real workloads before concluding that lazy constants improve performance.

## 7. When to Use Each Approach?

| Scenario | Suitable Approach | Reason |
|---|---|---|
| Value always needed immediately upon object creation | `final` initialized in constructor | Simple, immutable from the start, no lazy check overhead |
| Static singleton needed only on first call | Initialization-on-demand holder idiom | Stable Java API, class initialization guarantees synchronization |
| Value needed lazily, fixed afterward, accessed by many threads | `LazyConstant<T>` | At-most-once initialization, safe publication, constant-like optimization potential |
| Large collection of elements where only a subset is accessed | `List.ofLazy` or `Map.ofLazy` | Computes individual elements or values on demand |
| Value must change or needs expiration/eviction | Appropriate cache or state manager | Lazy constants have no replace or remove operations |

The holder idiom example for a static singleton is a stable option requiring no preview flags:

```java
public final class GlobalCatalog {
    private GlobalCatalog() {}

    private static class Holder {
        static final Catalog INSTANCE = Catalog.load();
    }

    public static Catalog instance() {
        return Holder.INSTANCE;
    }
}
```

Class `Holder` is initialized only when `instance()` first references `Holder.INSTANCE`. The JVM guarantees class initialization is synchronized, and `INSTANCE` is `static final`. This is a clean pattern for a static singleton; `LazyConstant` is more useful when you need to explicitly model deferred values in an object graph, multiple independent values, or lazy lists/maps.

## 8. Limitations and Operational Considerations

- **Preview:** `LazyConstant`, `List.ofLazy`, and `Map.ofLazy` are preview APIs in JDK 26 under JEP 526. APIs may change or be removed in a later JDK release.
- **Not asynchronous:** the supplier runs synchronously on the first thread calling `get()`. Offload background work if the architecture requires it, but manage results and errors separately.
- **No timeout or cancel:** a hanging supplier can cause other threads to wait indefinitely.
- **Does not store `null`:** use `Optional` if an absent value needs to be represented.
- **Retry on error:** in JDK 26, if the supplier throws an exception, the holder remains uninitialized; the next `get()` call may rerun the supplier.
- **Holds a strong reference:** once initialized, the lazy constant retains its content until the holder is no longer reachable. Do not use it in place of an evicting cache or for resources needing early release.
- **No deep immutability guarantee:** mutable content can still be modified from elsewhere.
- **Avoid dependency cycles:** recursive access to the same holder throws `IllegalStateException`; class initialization cycles can also cause errors under class initialization rules.
- **Caution with locking:** implementations are permitted to synchronize on the lazy constant itself; avoid locking directly or indirectly on the holder object.

## 9. Enabling Preview on JDK 26

JEP 526 is **Lazy Constants (Second Preview)** in JDK 26. The name and API design changed from JDK 25's first preview named *Stable Values*. When writing code for JDK 26, use the `LazyConstant`, `List.ofLazy`, and `Map.ofLazy` APIs from the Java SE 26 documentation; do not copy examples based on the old JDK 25 preview API.

Compile and run with the matching JDK 26, enabling preview in both steps:

```bash
javac --release 26 --enable-preview LazyConfigDemo.java
java --enable-preview LazyConfigDemo
```

If running through a test task or build tool, add `--enable-preview` to both the compiler and the JVM running tests/apps. Enabling the flag only at compile time is not enough. Bytecode using JDK 26 preview features is not guaranteed to be compatible with JDK 25 or JDK 27; when upgrading the JDK, check the JEP and API Specification of the target version and recompile.

If preview features cannot be accepted in production, continue using `final` with eager initialization, the initialization-on-demand holder for static singletons, or a thoroughly tested synchronized lazy implementation. Choose `LazyConstant` only when the project accepts the preview constraints of that exact JDK.

## References

- [JEP 526: Lazy Constants (Second Preview)](https://openjdk.org/jeps/526)
- [Java SE 26 API: LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Java SE 26 API: List](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [Java SE 26 API: Map](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html)
- [Java SE 26 Core Libraries Guide: Lazy Constants](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [JEP 502: Stable Values (First Preview in JDK 25)](https://openjdk.org/jeps/502)
