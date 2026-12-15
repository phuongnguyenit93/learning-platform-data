# Purpose and Preview Status of Stable Values in JDK 25

## 1. Goals and Context

A Java application often has objects that only need to be created when the corresponding feature is used: loggers, parsers, configuration loaders, metadata, lookup tables, or an expensive-to-initialize component. Initializing everything eagerly when creating an object or loading a class can slow down startup, even when some values are never used.

We can defer initialization using lazy initialization. However, if we want both lazy initialization and a guarantee of single initialization in a multithreaded environment, the code typically has to use `synchronized`, double-checked locking, the holder idiom, or a custom synchronized cache. These approaches solve different problems and do not always inform the JVM that the value has become immutable after being computed.

**Stable Values (JEP 502)** introduces a preview API in **Java 25** to represent a value that may be unset when the holder is created, but whose contents cannot change once set. The JVM can treat the set value as a constant to apply optimizations similar to `final` fields, while the application still retains control over when initialization occurs.

The lesson **Purpose and Preview Status of Stable Values in JDK 25**, part of the **Stable Values** chapter in the **JAVA_VERSION_JAVA25** track, focuses on:

1. The problem Stable Values solve and how they differ from `final` fields.
2. The lifecycle of `StableValue`: unset, set once, and subsequent reads.
3. The APIs `of`, `trySet`, `setOrThrow`, `orElseSet`, `orElse`, `orElseThrow`, and `isSet`.
4. Stable supplier, stable function, stable int function, stable list, and stable map.
5. Multithreaded safety, happens-before guarantees, and error handling during initialization.
6. Constant-folding opportunities and practical limitations.
7. The preview status in JDK 25 and the renaming to Lazy Constants in newer JDKs.

**Version scope:** code examples use the exact **java.lang.StableValue API of JDK 25, JEP 502**. This is a preview API, not a stable Java SE API. Starting from JDK 26, the feature was renamed **Lazy Constants** and the API was redesigned; Java 25 code cannot be migrated as-is to those releases.

## 2. What Is a Stable Value?

A **StableValue<T>** is a holder containing a value of type `T` that may be in an unset state. When the contents are successfully set, they are set only once; subsequent reads receive the same contents.

~~~mermaid
stateDiagram-v2
    [*] --> Unset: StableValue.of()
    Unset --> Set: trySet / setOrThrow / orElseSet succeeds
    Set --> Set: subsequent reads return the same contents
    Unset --> Unset: supplier throws unchecked exception
    Set --> [*]: holder is garbage-collected
~~~

Example:

~~~java
import java.lang.StableValue;
import java.util.logging.Logger;

public final class Orders {
    private final StableValue<Logger> logger = StableValue.of();

    private Logger logger() {
        return logger.orElseSet(
                () -> Logger.getLogger(Orders.class.getName()));
    }

    public void printOrders() {
        logger().info("Printing orders");
    }
}
~~~

When creating `Orders`, the `logger` holder is created, but `Logger` is not yet initialized. On the first call to `printOrders()`, `orElseSet` computes the `Logger` and stores it in the `StableValue`. Subsequent calls receive the exact same stored `Logger`.

The key point is that **the holder becomes stable after its contents are set**. `StableValue` does not mean the held object automatically becomes deeply immutable. If the holder contains an `ArrayList`, the reference to the `ArrayList` does not change, but the elements of the list can still be mutated via the `ArrayList` API.

## 3. Why Don't `final` Fields Fully Solve the Problem?

A `final` field has the advantage of being initialized once and not being reassignable after the constructor completes. The JVM can leverage this property for optimization. However, if initializing a `final` field is expensive, the constructor must pay that cost even when the corresponding feature is never used.

Example of eager initialization:

~~~java
public final class ReportService {
    private final ReportParser parser = ReportParser.loadLargeRuleset();

    public Report parse(String input) {
        return parser.parse(input);
    }
}
~~~

If the application creates `ReportService` but never calls `parse()`, the cost of loading the ruleset has already been incurred.

A traditional lazy initialization approach:

~~~java
public final class ReportService {
    private ReportParser parser;

    public synchronized ReportParser parser() {
        if (parser == null) {
            parser = ReportParser.loadLargeRuleset();
        }
        return parser;
    }
}
~~~

This approach defers creating the `parser` and is safe when multiple threads call it concurrently, but every call to `parser()` goes through `synchronized`. The `parser` field is also not `final`, so the JVM cannot treat it as an immutable value in the same way as a `final` field.

`StableValue` brings these two properties closer together: **deferred initialization** and **immutability after initialization**. Optimization remains at the discretion of the JVM; the API does not guarantee that every access will be faster or will always be constant-folded.

## 4. Stable Values in JDK 25 Are a First Preview

Stable Values were introduced in Java 25 via **JEP 502 – Stable Values (Preview)**. This is the first preview of the feature, not a final feature and not an API maintained stably across multiple releases.

| JDK | JEP Name | Status | Key Changes to Know |
| --- | --- | --- | --- |
| **JDK 25** | **JEP 502 – Stable Values** | **First preview** | The API is `java.lang.StableValue`, with `of`, `trySet`, `setOrThrow`, `orElseSet`, `supplier`, `function`, `intFunction`, `list`, and `map`. |
| **JDK 26** | **JEP 526 – Lazy Constants (Second Preview)** | Second preview | Renamed the concept and main API to `java.lang.LazyConstant`; usage shifted to `of(Supplier)` and `get()`. |
| **JDK 27** | **JEP 531 – Lazy Constants (Third Preview)** | Third preview | Further simplified the API; added `Set.ofLazy` for lazy collections. |
| **JDK 28** | **JEP 547 – Lazy Constants (Fourth Preview)** | Fourth preview, targeted/integrated into the JDK 28 branch | Not a final API; JDK 28 is not yet GA as of November 27, 2026. |

### Current Status as of November 27, 2026

- **JDK 25:** uses the name Stable Values and the `StableValue` type. Preview must be enabled when compiling and running.
- **JDK 26:** the name changed to Lazy Constants; the primary type is `LazyConstant`. Do not use JDK 25's `StableValue` in JDK 26 source code.
- **JDK 27:** Lazy Constants remain in preview. JEP 531 is the third preview.
- **JDK 28 Early Access:** JEP 547 is the fourth preview. JDK 28 has not reached GA yet, and Lazy Constants have still not become a final API.

Therefore, Stable Values remain important knowledge for understanding the origin and design of Lazy Constants, but **`StableValue` should not be treated as the current API name on JDK 26 and above**. The examples in this lesson are locked to JDK 25.

## 5. Where Does the API Live and Which Preview Flags Are Required?

In JDK 25, `StableValue` belongs to package **java.lang** and module **java.base**. For a regular Java application, there is no need to add external libraries outside the JDK or declare `requires` for the `java.base` module.

Because this is a preview API, preview must be enabled in both phases:

~~~bash
# Verify that the compiler and runtime are JDK 25
javac --version
java --version

# Compile source code using StableValue
javac --enable-preview --release 25 StableValueDemo.java

# Run with JDK 25
java --enable-preview StableValueDemo
~~~

If using Maven or Gradle, the compiler configuration must pass `--enable-preview` and `--release 25`; the JVM running tests or the application must also pass `--enable-preview`. Enabling preview only at compile time is not sufficient.

Preview APIs are tied to a specific release. A class file compiled with a Java 25 preview API is not an artifact that can be carried over as-is to JDK 26 or JDK 27. When upgrading the JDK, you must migrate the source to the new release's API and recompile.

## 6. Basic Operations of StableValue

JDK 25 provides two ways to create a holder:

~~~java
StableValue<String> unset = StableValue.of();
StableValue<String> preset = StableValue.of("ready");
~~~

The `unset` holder has no contents yet. The `preset` holder already has its contents set upon creation.

| Method | Behavior |
| --- | --- |
| **of()** | Creates an unset `StableValue`. |
| **of(contents)** | Creates a `StableValue` that already has contents. |
| **trySet(contents)** | Attempts to set the contents; returns `true` if this call won, `false` if the holder was already set. |
| **setOrThrow(contents)** | Sets the contents; throws `IllegalStateException` if contents are already set. |
| **orElseSet(supplier)** | If unset, computes and sets the contents using `supplier`; returns the contents after setting succeeds. |
| **isSet()** | Checks whether the holder has contents set. |
| **orElse(other)** | Returns the contents if set; otherwise returns `other`. |
| **orElseThrow()** | Returns the contents, or throws `NoSuchElementException` if unset. |

Example:

~~~java
StableValue<String> state = StableValue.of();

System.out.println(state.isSet());          // false
System.out.println(state.orElse("pending")); // pending

boolean first = state.trySet("ready");
System.out.println(first);                  // true
System.out.println(state.isSet());          // true
System.out.println(state.orElseThrow());    // ready

boolean second = state.trySet("changed");
System.out.println(second);                 // false
System.out.println(state.orElseThrow());    // ready
~~~

Once contents are set, they cannot be replaced with another value. `StableValue` has no `reset` or `clear` operation to return to the unset state.

## 7. Choosing `trySet`, `setOrThrow`, or `orElseSet`

The three setting operations serve different purposes:

### `trySet`: Multiple Threads May Create Candidates

~~~java
StableValue<Configuration> configuration = StableValue.of();

Configuration candidate = loadConfiguration();
boolean won = configuration.trySet(candidate);
~~~

If multiple threads call `trySet()` concurrently, only one set succeeds. However, multiple threads may have already run `loadConfiguration()` before racing to set it. This approach is appropriate when creating the candidate is cheap or redundant creation is acceptable.

If the candidate opens files, creates connections, or holds native resources, the losing candidate must be cleaned up to avoid resource leaks.

### `setOrThrow`: Setting in a Controlled Step

~~~java
StableValue<String> endpoint = StableValue.of();
endpoint.setOrThrow("https://api.example.test");
~~~

Use `setOrThrow` when the initialization flow is controlled and setting twice is a programming bug that should be detected immediately.

### `orElseSet`: Only One Supplier Succeeds

~~~java
StableValue<Configuration> configuration = StableValue.of();

Configuration value = configuration.orElseSet(
        Configuration::loadFromDisk);
~~~

`orElseSet` is suitable when the value needs to be computed lazily and the supplier may be expensive. When multiple threads call concurrently, only one supplier can complete successfully to set the contents; the remaining threads wait and receive the same value.

If the supplier throws an unchecked exception, the exception is propagated to the caller and the holder remains unset. A subsequent call can retry the computation. This is an important difference compared to `LazyConstant` in later JDKs.

## 8. Multithreaded Safety and Happens-Before

`StableValue` is designed so that multiple threads can read concurrently or race to set contents without requiring the application to synchronize every access itself.

When a write succeeds via `trySet()`, `setOrThrow()`, or `orElseSet()`, that write **happens-before** successful read operations according to the API contract. Consequently, the object created inside the supplier is safely published: threads reading the contents after it is set observe the initialized state, and the object's `final` fields are safely published.

~~~mermaid
sequenceDiagram
    participant T1 as Thread A
    participant S as StableValue
    participant T2 as Thread B
    T1->>S: orElseSet(supplier)
    T2->>S: orElseSet(otherSupplier)
    S->>T1: Select one supplier to compute
    T1->>T1: Create object
    T1->>S: Set contents successfully
    S-->>T1: Return contents
    S-->>T2: Wake up and return the same contents
~~~

Key points to remember:

- Only one content value is successfully set.
- With `orElseSet`, a successfully completing supplier is executed at most once, even when multiple threads call concurrently.
- With `trySet`, multiple threads may create candidates, but only one candidate is stored.
- Threads reading the contents after a successful set receive the happens-before relationship.
- `StableValue` does not make the held object thread-safe if that object has mutable state.

For example, if a `StableValue` holds a mutable `HashMap` and multiple threads modify the `HashMap` concurrently, the application still must synchronize map mutations according to `HashMap`'s rules.

## 9. `StableValue.supplier()`: A Safe Lazy Supplier

If you do not need to hold a `StableValue` directly, JDK 25 provides the **StableValue.supplier(...)** factory to create a `Supplier` whose result is computed on the first call to `get()`:

~~~java
import java.util.function.Supplier;
import java.lang.StableValue;
import java.util.logging.Logger;

public final class AuditLog {
    private static final Supplier<Logger> LOGGER =
            StableValue.supplier(
                    () -> Logger.getLogger(AuditLog.class.getName()));

    public static void record(String message) {
        LOGGER.get().info(message);
    }
}
~~~

The returned `Supplier` retains the computed result. In a multithreaded environment, the computing supplier is invoked successfully at most once; other threads wait for the result to be set.

If the supplier throws an exception, the exception is propagated to the first caller and no contents are stored. A subsequent `get()` call can retry the computation. If the supplier recursively invokes the same supplier, the API throws `IllegalStateException`.

`StableValue.supplier` is well suited for a single lazy value such as a logger, parser, or component. If you need to query the set/unset state or set it from multiple places, holding `StableValue` directly is more flexible.

## 10. `StableValue.intFunction()`: Index-Based Caching

`StableValue.intFunction(size, underlying)` creates an `IntFunction` that stores a separate result for each input in the range `[0, size)`:

~~~java
import java.util.function.IntFunction;
import java.lang.StableValue;

public final class Powers {
    private static final IntFunction<Integer> POWER_OF_TWO =
            StableValue.intFunction(6, index -> 1 << index);

    public static int powerOfTwo(int exponent) {
        return POWER_OF_TWO.apply(exponent);
    }
}
~~~

In this example, the values `2^0` through `2^5` are computed on demand and retained per index. Each valid input is computed successfully at most once, even when called concurrently by multiple threads.

Inputs outside `[0, size)` cause an `IllegalArgumentException`. If the underlying function throws an exception, the exception is propagated and the value for that input is not stored; a subsequent call can retry.

This form fits lookup tables with a small, predetermined integer input domain, such as level-based configuration tables, status codes, or algorithm parameters.

## 11. `StableValue.function()`: Caching by a Predetermined Key Set

When inputs are not contiguous integers, use `StableValue.function(inputs, underlying)`:

~~~java
import java.util.Set;
import java.util.function.Function;
import java.lang.StableValue;

public final class LogTable {
    private static final Set<Integer> KEYS =
            Set.of(1, 2, 4, 8, 16, 32);

    private static final Function<Integer, Integer> LOG2 =
            StableValue.function(
                    KEYS,
                    value -> 31 - Integer.numberOfLeadingZeros(value));

    public static int log2(int value) {
        return LOG2.apply(value);
    }
}
~~~

The `Function` only accepts inputs present in `KEYS`. Inputs outside the set throw `IllegalArgumentException`. The result for each input is computed lazily and stored after the first successful computation.

This form is useful when the key set is known upfront, such as supported product codes, format types, enums mapped to metadata, or a fixed set of configuration parameters.

`StableValue.function` is not a general-purpose cache for arbitrary inputs. If the key set is unbounded or constantly changing, you need a cache with eviction or a more suitable storage mechanism.

## 12. `StableValue.list()`: An Immutable List with Lazy Elements

`StableValue.list(size, mapper)` creates an unmodifiable `List` in which each element is computed only upon first access:

~~~java
import java.util.List;
import java.lang.StableValue;

public final class RuleCatalog {
    private static final int RULE_COUNT = 100;

    private static final List<Rule> RULES =
            StableValue.list(RULE_COUNT, RuleCatalog::loadRule);

    public static Rule rule(int index) {
        return RULES.get(index);
    }

    private static Rule loadRule(int index) {
        return Rule.load(index);
    }
}
~~~

The list has a fixed size and does not support modification operations. The mapper is invoked successfully at most once per index. Threads concurrently accessing an element currently being computed will wait for that result.

The `subList` and `reversed` views of a stable list also preserve laziness. This list fits cases where the list of positions is known in advance, but the cost of creating each element can be deferred.

The mapper of `StableValue.list` can return `null` according to the Java 25 API. However, for business data, consider using `Optional` or an explicit state representation to avoid making handling difficult with `null`.

## 13. `StableValue.map()`: A Fixed-Key Map with Lazy Values

`StableValue.map(keys, mapper)` creates an unmodifiable `Map`. The key set is fixed when creating the map, while the value for each key is computed on the first call to `get()`:

~~~java
import java.util.Map;
import java.util.Set;
import java.lang.StableValue;

public final class FormatCatalog {
    private static final Set<String> FORMATS =
            Set.of("json", "xml", "csv");

    private static final Map<String, Formatter> FORMATTERS =
            StableValue.map(FORMATS, FormatCatalog::loadFormatter);

    public static Formatter formatter(String name) {
        return FORMATTERS.get(name);
    }

    private static Formatter loadFormatter(String name) {
        return Formatter.create(name);
    }
}
~~~

The map does not allow adding or removing keys. The mapper is invoked successfully at most once per key. The `values()` and `entrySet()` views also retain stability according to the API.

This form fits registries with a known key set whose values are expensive to initialize, such as formatters, strategies, adapters, or protocol-specific metadata.

## 14. Composing Multiple `StableValue`s into a Dependency Graph

One stable value can depend on another stable value. This helps break down component initialization by dependency:

~~~java
import java.lang.StableValue;

public final class Components {
    private static final StableValue<DatabaseConfig> CONFIG =
            StableValue.of();

    private static final StableValue<DatabaseClient> DATABASE =
            StableValue.of();

    public static DatabaseClient database() {
        return DATABASE.orElseSet(() ->
                new DatabaseClient(
                        CONFIG.orElseSet(DatabaseConfig::load)));
    }
}
~~~

When `database()` is called, the database configuration is created first if not yet present, and then `DatabaseClient` is created and stored. Subsequent calls reuse both values.

~~~mermaid
flowchart TD
    A["database()"] --> B["DATABASE.orElseSet"]
    B --> C["CONFIG.orElseSet"]
    C --> D["DatabaseConfig"]
    D --> E["DatabaseClient"]
    E --> F["DATABASE is now set"]
~~~

The dependency graph needs a clear direction and no cycles. If initialization loops back to the same stable value currently being computed, the API may throw `IllegalStateException`. Check for circular dependencies between components before using lazy holders for a complex dependency graph.

## 15. Stable Values and Constant Folding

An important performance benefit of Stable Values is their ability to inform the JVM that the contents will not change once set. If the holder is referenced along a stable path, such as a `static final` field, the JVM can:

- Remember the observed contents.
- Eliminate redundant reads of the holder.
- Constant-fold certain expressions that depend on the stable value.
- Further optimize calculations or conditional branches based on that result.

Example:

~~~java
private static final StableValue<Integer> LIMIT =
        StableValue.of();

static int limit() {
    return LIMIT.orElseSet(() -> loadLimit());
}
~~~

After `LIMIT` is set, the JVM **can** optimize subsequent reads. This is an optimization opportunity, not a promise that the compiler will always replace every read with a constant in every build or every workload.

`StableValue` is also not a compile-time constant in the sense of primitive/String constants declared with `static final` and a constant expression. The value is only determined at runtime; the JIT can optimize after observing the set state.

To evaluate performance, you must measure:

- Startup time before the component is used.
- First-access latency, when the supplier actually runs.
- Latency of subsequent accesses.
- Throughput under multiple threads.
- Allocation and memory footprint of the retained object.

Do not measure only the second access and conclude the entire application is faster. The initialization cost still exists; it is merely shifted to first use.

## 16. How `StableValue` Differs from Traditional Lazy Initialization Approaches

| Implementation Approach | Lazy Initialization | Thread-Safe | Value Unchanged After Set | JVM Can Optimize as Stable Constant |
| --- | --- | --- | --- | --- |
| Eager `final` field | No | Yes after constructor | Yes | Possible |
| `synchronized` getter | Yes | Yes if all accesses go through getter | By application design | No guarantee of stable-value semantics |
| Double-checked locking | Yes | Yes if `volatile` is used properly | By application design | No guarantee of stable-value semantics |
| Initialization-on-demand holder idiom | Yes, for static state | Yes via class initialization | Yes if field is `final` | Can optimize `final` field |
| JDK 25 `StableValue` | Yes | Yes by API contract | Yes for holder contents | JVM can constant-fold after set |

### When Should You Still Use the Holder Idiom?

If you need to initialize a static singleton and do not need per-instance initialization or complex branching logic, the initialization-on-demand holder idiom remains a simple, stable approach that does not require preview:

~~~java
public final class GlobalParser {
    private GlobalParser() {}

    private static class Holder {
        static final Parser INSTANCE = Parser.load();
    }

    public static Parser instance() {
        return Holder.INSTANCE;
    }
}
~~~

`StableValue` is useful when you want to explicitly represent a value that is not yet set but will be immutable once set, especially when the value resides inside an object instance or a dependency graph. Because the JDK 25 API is still in preview, stable alternatives remain valuable for libraries or systems requiring long-term compatibility.

## 17. Error Handling, Retries, and Circular Dependencies

In JDK 25, if the supplier passed to `orElseSet` throws an unchecked exception:

1. The exception is propagated to the caller performing the computation.
2. The `StableValue` remains in the unset state.
3. A subsequent call can retry running the supplier.

This differs from `LazyConstant` in JDK 26 and above: if the computing function throws an unchecked exception, the lazy constant transitions to an error state; subsequent `get()` calls throw `NoSuchElementException` and do not invoke the computing function again.

| Scenario | JDK 25 `StableValue` | JDK 26+ `LazyConstant` |
| --- | --- | --- |
| Computation succeeds | Stores the value and reuses it. | Stores the value and reuses it. |
| Two threads initialize concurrently | Only one supplier completes successfully to set it; the other waits. | Only one computing function is chosen; the other waits. |
| Supplier throws unchecked exception | Exception is propagated; holder stays unset, and subsequent calls can retry. | Transitions to error state; subsequent `get()` calls throw `NoSuchElementException`. |
| `null` result | The JDK 25 `StableValue` API can represent `null` contents; use `isSet()` to distinguish states. | `LazyConstant` does not allow `null`; `get()` fails if the computing function returns `null`. |

Because the error semantics changed, when migrating source code from JDK 25 to JDK 26+, recheck how the application handles initialization failures. If a supplier can fail transiently due to networking or unready configuration, JDK 25's retry behavior and `LazyConstant`'s error state can lead to different operational outcomes.

### Avoid Recursive Initialization

Example to avoid:

~~~java
private static final StableValue<String> VALUE = StableValue.of();

static String value() {
    return VALUE.orElseSet(() -> value());
}
~~~

The supplier calls back into the very accessor initializing the same holder. This case can throw `IllegalStateException`. Similarly, two stable values with a circular dependency on each other can also fail during initialization.

## 18. Limitations to Know Before Adopting

### Contents Cannot Be Removed

`StableValue` has no `unset` or `clear` operation. Once the holder is set, it holds a strong reference to its contents. If the holder remains reachable for a long time, the contents remain reachable as well. Using `StableValue` for an unbounded cache or request-bound objects can retain memory longer than expected.

### A Stable Holder Does Not Make Mutable Objects Immutable

If a `StableValue` holds a mutable object, the reference does not change, but the object's internal state can still change. To keep data immutable, use immutable objects or protect mutable state with dedicated synchronization rules.

### An Array Reference Does Not Mean Individual Elements Are Stable

If a `StableValue` holds an array, the JVM can only treat the reference to the array as stable; it does not infer that individual elements inside the array are also immutable. If you need elements computed and held stably per index, consider `StableValue.list` or `StableValue.intFunction`.

### Not `Serializable`

JDK 25's `StableValue`, stable functions, and stable collections do not implement `Serializable`. Do not use them directly as data that needs to be serialized or passed through Java serialization persistence mechanisms.

### Avoid `synchronized` Directly on `StableValue`

The implementation of `StableValue` is permitted to synchronize on the holder object itself. Therefore, you should not use the holder as a monitor:

~~~java
synchronized (stableValue) {
    // Do not lock directly on StableValue
}
~~~

Locking on the same monitor can lead to deadlocks if the implementation also needs that monitor during `set`/`get`.

## 19. Comprehensive Example: Lazy Component and Lookup Table

The example below combines `StableValue`, a stable supplier, and a stable list:

~~~java
import java.lang.StableValue;
import java.util.List;
import java.util.function.Supplier;
import java.util.logging.Logger;

public final class StableValueDemo {
    private static final Supplier<Logger> LOGGER =
            StableValue.supplier(
                    () -> Logger.getLogger(StableValueDemo.class.getName()));

    private static final StableValue<Settings> SETTINGS =
            StableValue.of();

    private static final List<String> LABELS =
            StableValue.list(4, index -> "label-" + index);

    private static Settings settings() {
        return SETTINGS.orElseSet(Settings::load);
    }

    public static void main(String[] args) {
        LOGGER.get().info("Application starting");

        Settings settings = settings();
        LOGGER.get().info("Mode: " + settings.mode());

        System.out.println(LABELS.get(2));
        System.out.println(LABELS.get(2));
    }

    record Settings(String mode) {
        static Settings load() {
            return new Settings("production");
        }
    }
}
~~~

Compile and run on JDK 25:

~~~bash
javac --enable-preview --release 25 StableValueDemo.java
java --enable-preview StableValueDemo
~~~

Observations:

- `LOGGER` only creates the `Logger` on the first call to `get()`.
- `SETTINGS` only loads `Settings` when `settings()` is called.
- `LABELS` only computes the element at index `2` when `get(2)` is called for the first time.
- The subsequent `get(2)` call receives the stored value.

This example is meant to illustrate the API and must be run with JDK 25. In real applications, replace `Settings.load()` with a configuration source that has explicit error handling, timeouts, and a retry policy.

## 20. Testing Safety and Performance

Do not only test that the supplier is called once on a single thread. Test both multithreaded contention and supplier failure scenarios.

### Testing Concurrent Initialization

1. Create an unset `StableValue`.
2. Launch multiple threads concurrently calling `orElseSet` with a supplier that increments an `AtomicInteger`.
3. Wait for all threads to finish.
4. Assert that every thread receives the same object reference.
5. Assert that the supplier completes successfully exactly once.

### Testing Supplier Failure

1. Have the supplier throw an exception on the first call.
2. Assert that the exception is propagated and `isSet()` remains `false`.
3. Call `orElseSet` again with a supplier that can succeed.
4. Assert that the holder is set after the successful attempt.
5. Compare this behavior with `LazyConstant` on newer JDKs.

### Testing Performance

Compare three implementations: eager `final`, `synchronized` lazy getter, and `StableValue`. Use the same workload and the same JDK build; measure startup, first access, subsequent reads, multithreaded throughput, and allocation. If you need a microbenchmark, use JMH with appropriate warmup and forks.

Stable Values are designed to open up constant-folding opportunities, but results depend on the JIT, holder placement, workload, and data stability. Do not claim it is faster based on a single run or a single latency number.

## 21. Guide to Migrating from `StableValue` to `LazyConstant`

From JDK 26, the API was renamed from `StableValue` to `LazyConstant`, and single-holder usage shifted to a `Supplier` model:

~~~java
// JDK 25 — JEP 502
private final StableValue<Logger> logger = StableValue.of();

Logger logger() {
    return logger.orElseSet(() -> createLogger());
}
~~~

~~~java
// JDK 26+ — Lazy Constants preview
private final LazyConstant<Logger> logger =
        LazyConstant.of(() -> createLogger());

Logger logger() {
    return logger.get();
}
~~~

JDK 25's stable collections such as `StableValue.list/map/function/intFunction` were also reorganized in subsequent releases into corresponding lazy factories on collection APIs, such as `List.ofLazy` and `Map.ofLazy`; JDK 27 added `Set.ofLazy`. Do not assume the old static factories still exist in `java.lang.StableValue` after upgrading the JDK.

Migration checklist:

1. Identify whether the source uses JDK 25 `StableValue` or `LazyConstant` in a newer release.
2. Update types and factories according to the target API; do not merely rename imports.
3. Review supplier exception behavior: JDK 25 allows retrying after the supplier throws an exception, whereas `LazyConstant` transitions to an error state.
4. Review `null`: `LazyConstant` does not accept `null` contents; use `Optional` if you need to represent an absent value.
5. Migrate stable list/map/function to the corresponding lazy collection/function APIs of the target release.
6. Recompile and rerun concurrency, retry, memory retention, and performance tests on the target JDK.

## 22. Hands-on Exercises

### Exercise A — Lazy Logger

Create a class with a `StableValue<Logger>`. Initialize the `Logger` inside `orElseSet` and invoke the accessor from multiple threads.

**Pass criteria:** able to explain why only one supplier completes successfully and all threads receive the same `Logger`.

### Exercise B — Comparing `trySet` and `orElseSet`

Have multiple threads create `Configuration` candidates and call `trySet`. Count how many candidates are created and how many are stored. Then repeat using `orElseSet`.

**Pass criteria:** distinguish between the number of candidate creations and the number of successful sets.

### Exercise C — Stable Int Function

Create a table of squares or powers for a fixed index domain using `StableValue.intFunction`. Test inputs inside and outside the range.

**Pass criteria:** able to explain per-input caching and `IllegalArgumentException` for out-of-range inputs.

### Exercise D — Stable Map

Create a formatter map for a fixed set of keys. Load a formatter only when `get(key)` is called; verify that subsequent calls reuse the value.

**Pass criteria:** understand that the map is unmodifiable, the key set is fixed, and the mapper runs successfully at most once per key.

### Exercise E — Supplier Fails Then Retries

Write a supplier that fails on the first call and succeeds on the second call. Check `isSet()` and the supplier invocation count in JDK 25.

**Pass criteria:** able to explain that an exception does not put `StableValue` into a permanent error state in the JDK 25 API.

### Exercise F — JDK Upgrade

Migrate a `StableValue` example to `LazyConstant` on JDK 26/27. Retry the case where the supplier throws an exception and compare the results.

**Pass criteria:** point out changes in API name, package/type, and failure semantics across releases.

## 23. Self-Check Questions

1. How does `StableValue` differ from a `final` field in terms of initialization timing?
2. Which JEP introduced Stable Values in Java 25?
3. Why are Stable Values a preview API in JDK 25?
4. How does `trySet` differ from `orElseSet` regarding how many times the supplier/computation may run?
5. What does `StableValue`'s happens-before guarantee ensure?
6. How does `StableValue.supplier` differ from a regular `Supplier`?
7. How does `StableValue.intFunction` restrict its input domain?
8. At what granularity do `StableValue.list` and `StableValue.map` store results?
9. Why does `StableValue` not automatically make a mutable object immutable?
10. Is constant folding a performance guarantee of the API?
11. Why should you not synchronize directly on a `StableValue`?
12. What happens if a supplier throws an unchecked exception in JDK 25?
13. How does `StableValue` differ from `LazyConstant` in JDK 26+?
14. Why can't Java 25 preview class files be used as-is on JDK 26?

## 24. Official References

- [JEP 502 — Stable Values (Preview)](https://openjdk.org/jeps/502): goals and design of Stable Values in Java 25.
- [StableValue — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StableValue.html): full API, stable supplier/function/collection, thread safety, and performance notes.
- [Stable Values — Java 25 Core Libraries Guide](https://docs.oracle.com/en/java/javase/25/core/lazy-constants.html): the lazy initialization problem, `StableValue` examples, and constant folding.
- [Preview Features — Java SE 25](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): how to compile and run preview APIs.
- [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): renaming and follow-up API in JDK 26.
- [LazyConstant — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): `LazyConstant` API and initialization/error semantics.
- [Lazy Constants — Java 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html): using `LazyConstant`, lazy collections, and constant folding.
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): changes in JDK 27.
- [JEP 547 — Lazy Constants (Fourth Preview)](https://openjdk.org/jeps/547): follow-up preview status targeted to JDK 28.
- [Inside Java — JEP targeted to JDK 28: 547 Lazy Constants](https://inside.java/2026/11/20/jep547-target-jdk28/): announcement of JEP 547 targeted to JDK 28.

**Currency Note:** Stable Values in JDK 25 is a first preview, provided via `java.lang.StableValue` and requiring `--enable-preview`. Starting in JDK 26, the feature name changed to Lazy Constants and the API changed; JDK 27 continues the third preview, while JDK 28 is targeted for the fourth preview. As of November 27, 2026, no GA release has finalized this API. Use documentation and API signatures matching your exact release rather than mixing JDK 25's `StableValue` with `LazyConstant` from newer JDKs.

**Deliverables:** a Java 25 program demonstrating `StableValue`, a stable supplier, at least one stable function or collection, a multithreaded test, a supplier failure/retry test, preview compile/run commands, and a JDK 25/26/27/28 comparison table. The deliverables must demonstrate that you understand the purpose, limitations, and preview status of Stable Values in Java 25.
