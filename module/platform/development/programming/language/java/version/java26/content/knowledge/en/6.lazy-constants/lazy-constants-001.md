# Lazy Constants Second Preview in Java 26, Third Preview in Java 27

Lazy Constants provide a way to hold a value computed on first access that remains immutable once initialized. An application can defer creating an expensive component until it is actually needed, while the JVM can still treat the initialized value as a constant to apply optimizations similar to a `final` field.

This is a preview API, not a stable Java SE API. Java 26 provides the second preview via JEP 526. Java 27 continues with JEP 531, adding lazy sets and adjusting the API and error handling. Currently, JDK 27 has reached general availability, but Lazy Constants remain in preview status; preview must be enabled at both compile time and runtime.

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between eager initialization, conventional lazy initialization, and a lazy constant.
- Use `LazyConstant.of(...)` and `get()` to initialize a value at most once when requested.
- Understand thread safety, safe publication, error handling, and constant folding optimizations.
- Use `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy` to defer computing individual elements, values, or membership status.
- Identify API changes from Java 26 to Java 27 and avoid relying on removed preview methods.
- Evaluate suitable use cases for experimentation, memory limits, and why it should not be used in production yet.

## 1. API History and Status

| Version | JEP | Status and Key Changes |
|---|---|---|
| Java 26 | JEP 526 | Second preview; core API is `LazyConstant.of(Supplier)` and `get()`, along with `isInitialized()` and `orElse()`; includes `List.ofLazy` and `Map.ofLazy` |
| Java 27 | JEP 531 | Third preview; removed `isInitialized()` and `orElse()`, added `Set.ofLazy`; changed error handling when value computation fails |

Do not confuse JDK release status with JEP status. Java 27 reached GA on 2026-09-15, but Lazy Constants remain marked as preview in the Java SE 27 API. Preview features may continue to change or be removed in a future release.

The main examples in this lesson use the current Java 27 API. The Java 26 comparison sections only highlight differences to know when upgrading source code previously tested on JDK 26.

## 2. Why Do We Need a Lazy Constant?

A regular `final` field is assigned when an object is created or when a class is initialized:

```java
public final class ReportService {
    private final ReportParser parser = new ReportParser();

    public Report parse(String input) {
        return parser.parse(input);
    }
}
```

If `ReportParser` is expensive in time or memory to construct, yet the application never calls `parse`, that cost is still incurred. Parser creation can be deferred using self-managed lazy initialization:

```java
public final class ReportService {
    private ReportParser parser;

    public synchronized ReportParser parser() {
        if (parser == null) {
            parser = new ReportParser();
        }
        return parser;
    }

    public Report parse(String input) {
        return parser().parse(input);
    }
}
```

The code above requires synchronization to prevent multiple threads from creating the parser concurrently. Reading a non-`final` field also denies the JVM the same optimization opportunities as an immutable value. Simply removing `synchronized` can cause multiple instances to be created and allow threads to observe unintended states.

A lazy constant separates initialization timing from post-initialization immutability:

```java
import java.lang.LazyConstant;

public final class ReportService {
    private static final LazyConstant<ReportParser> PARSER =
            LazyConstant.of(ReportParser::new);

    public Report parse(String input) {
        return PARSER.get().parse(input);
    }
}
```

Assuming `ReportParser` is a stateless, shareable component, when `ReportService` is created, the supplier has not yet run. On the first call to `PARSER.get()`, `ReportParser` is created and bound to the lazy constant. Subsequent calls receive the same value.

## 3. How Does `LazyConstant<T>` Work?

`LazyConstant<T>` is a preview interface in package `java.lang` that also extends `Supplier<T>`. The current factory method is:

```java
static <T> LazyConstant<T> of(Supplier<? extends T> computingFunction)
```

How it works:

1. Call `LazyConstant.of(...)` to create the holder and provide the computing function. The function is not executed at this step.
2. When `get()` is called for the first time, the calling thread runs the computing function.
3. If computation succeeds and returns a valid value, the lazy constant is initialized.
4. Subsequent calls to `get()` return the same stored value without running the supplier again.

An example using `Pattern`, an object well-suited for sharing because `Pattern` itself is immutable:

```java
import java.lang.LazyConstant;
import java.util.regex.Pattern;

public final class EmailValidator {
    private static final LazyConstant<Pattern> EMAIL_PATTERN =
            LazyConstant.of(() -> Pattern.compile(
                    "^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$"));

    public static boolean isValid(String email) {
        return EMAIL_PATTERN.get().matcher(email).matches();
    }
}
```

`EMAIL_PATTERN` is declared `static final` so the reference to the lazy constant is stable. If the application never calls `isValid`, the regex does not need to be compiled. When called, the result is computed once and reused.

Note on immutability: a lazy constant guarantees that the binding between the holder and the value is established only once. It does not automatically make the entire object graph immutable. For example, if the supplier returns an `ArrayList`, that list can still be modified through the reference returned by `get()`. You should store immutable values or ensure the contents are not modified after initialization.

## 4. Thread Safety and Value Publication

`LazyConstant.get()` guarantees atomic, at-most-once initialization. If multiple threads call `get()` concurrently:

- Only one thread is selected to run the supplier.
- The remaining threads wait until initialization succeeds or fails.
- Upon success, all threads receive the same initialized value.
- Value computation and initialization happen-before a thread reads the value; `final` fields inside the newly created object are safely published via the happens-before relationship.

The supplier runs on the first thread performing initialization. Therefore, if the supplier performs a slow operation, other threads calling the same lazy constant may have to wait. The API does not provide a timeout or cancellation mechanism for initialization. Interrupting the thread executing the supplier does not cause `get()` to abort computation or throw `InterruptedException`.

Do not place network calls, database queries that may hang indefinitely, or operations needing per-request cancellation inside a shared supplier if other threads cannot wait indefinitely. Measure initialization time and decide whether to defer it or use a separate asynchronous or timeout-capable mechanism.

## 5. Handling Null Values, Exceptions, and Circular Dependencies

A lazy constant cannot hold `null`. If the supplier returns `null`, the API treats it as an error. If the application needs to represent an absent value, use `Optional<T>` as the content:

```java
LazyConstant<Optional<ReportParser>> OPTIONAL_PARSER =
        LazyConstant.of(() -> Optional.ofNullable(createParserOrNull()));
```

Behavior when the supplier fails differs between Java 26 and Java 27:

| Scenario | Java 26 — Second Preview | Java 27 — Third Preview |
|---|---|---|
| Supplier throws an unchecked exception | The exception is propagated to the caller; the lazy constant remains uninitialized and a later `get()` may retry computation | The lazy constant transitions to an error state; `get()` throws `NoSuchElementException` with the original exception as cause; subsequent calls continue to throw `NoSuchElementException` without invoking the supplier again |
| Supplier returns `null` | Throws `NullPointerException`; no value is stored | Transitions to an error state; `get()` throws `NoSuchElementException` with `NullPointerException` as cause |
| Supplier recursively calls `get()` on the same lazy constant being computed | Throws `IllegalStateException` and fails to initialize | Throws `NoSuchElementException` with `IllegalStateException` as cause, after which the lazy constant is in an error state |

The change in Java 27 is critical when upgrading. Do not use `LazyConstant` for computations that may fail transiently and require automatic retry, such as calling remote services or reading files that may not be ready yet. Once computation enters the error state, the supplier will not be invoked again. Perform retries in a separate layer before producing a stable value, or use an abstraction with an appropriate retry/cache policy.

If lazy constants depend on one another, design a unidirectional dependency graph. For example, `B` can call `A.get()` when creating `B`; however, if `A`'s constructor in turn accesses `B.get()`, the two initializations will recurse. Circular dependencies can lead to initialization failures. Placing lazy constants in static initializers also requires attention to class initialization order.

## 6. Lazy Collections: List, Map, and Set

Java 26 provides two preview factories for lazy collections; Java 27 adds a third:

| API | Available Since | Computing Function | When Computed? |
|---|---:|---|---|
| `List.ofLazy(int, IntFunction)` | Java 26 | Takes index and returns element | First access to each index, e.g., `get(index)` |
| `Map.ofLazy(Set, Function)` | Java 26 | Takes key and returns value | First access to each key's value, e.g., `get(key)` |
| `Set.ofLazy(Set, Predicate)` | Java 27 | Takes candidate and returns boolean | First membership check for each candidate, e.g., `contains(candidate)` |

These collections do not allow structural modification. They have a fixed set of indices, keys, or candidates determined at creation time; the computing function is invoked at most once per corresponding element, even under concurrent access from multiple threads.

These factories do not allow `null` elements or `null` keys/values. If the computing function returns `null`, the lazy element cannot be initialized successfully. The collections are unmodifiable: elements cannot be added, removed, or replaced after creation. Collection unmodifiability does not automatically make the contained objects immutable.

In JDK 27, if the computing function for an index, key, or candidate throws an unchecked exception, the corresponding lazy state transitions to an error state. The first access receives `NoSuchElementException` with the original error as cause; subsequent accesses continue to receive `NoSuchElementException` without invoking the computing function again. This rule applies to lazy lists, lazy maps, and lazy sets.

### Lazy List

`List.ofLazy(size, computingFunction)` creates a fixed-size list. Each index is computed individually upon first access:

```java
import java.util.List;
import java.util.regex.Pattern;

static final List<Pattern> ORDER_PATTERNS = List.ofLazy(
        3,
        index -> switch (index) {
            case 0 -> Pattern.compile("ORD-[0-9]{6}");
            case 1 -> Pattern.compile("INV-[0-9]{6}");
            case 2 -> Pattern.compile("RET-[0-9]{6}");
            default -> throw new IndexOutOfBoundsException(index);
        });

static boolean isOrderId(String value) {
    return ORDER_PATTERNS.get(0).matcher(value).matches();
}
```

In this example, only the pattern at index `0` is created when `isOrderId` is called. The remaining indices do not need to be initialized yet. If the entire list is traversed using a loop, stream, or `forEach`, the corresponding elements will be accessed and computed as needed.

### Lazy Map

`Map.ofLazy(keys, computingFunction)` accepts a fixed set of keys and computes the value for a key when accessed:

```java
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

static final Map<String, Pattern> VALIDATORS = Map.ofLazy(
        Set.of("EMAIL", "ORDER_ID"),
        key -> switch (key) {
            case "EMAIL" -> Pattern.compile(
                    "^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$");
            case "ORDER_ID" -> Pattern.compile("ORD-[0-9]{6}");
            default -> throw new IllegalArgumentException("Unknown key: " + key);
        });

static boolean validate(String type, String value) {
    Pattern pattern = VALIDATORS.get(type);
    return pattern != null && pattern.matcher(value).matches();
}
```

The keys must be known when creating the map. A key not in the initial set does not trigger the supplier; `get(key)` returns `null` per the `Map` contract when there is no mapping. The map does not allow adding, removing, or modifying keys/values. Entry iteration operations may trigger value computation for all keys.

### Lazy Set — Added in Java 27

`Set.ofLazy(candidates, computingFunction)` creates an unmodifiable set in which a `Predicate` determines whether a candidate belongs to the set. The `true` or `false` result is recorded at most once per candidate:

```java
import java.util.EnumSet;
import java.util.Set;

enum Feature {
    AUDIT_LOG,
    BETA_REPORT,
    FAST_EXPORT
}

static final Set<Feature> ENABLED_FEATURES = Set.ofLazy(
        EnumSet.allOf(Feature.class),
        LazyConstantsDemo::isEnabled);

static boolean isEnabled(Feature feature) {
    // Replace with reading loaded and validated configuration.
    return switch (feature) {
        case AUDIT_LOG -> true;
        case BETA_REPORT -> false;
        case FAST_EXPORT -> true;
    };
}

static boolean auditEnabled() {
    return ENABLED_FEATURES.contains(Feature.AUDIT_LOG);
}
```

The example above uses the Java 27 API; `Set.ofLazy` is not present in Java 26. The membership predicate runs only when a candidate is queried for the first time. Iterating over the entire set will check the remaining candidates as well. The input candidate set is captured at creation time; modifying the source set afterward does not alter the lazy set.

## 7. Lazy Does Not Mean All Operations Avoid Eager Computation

Lazy collections defer computing individual elements, but full-traversal operations can trigger many or all computations:

| Operation | Common Consequence |
|---|---|
| `list.get(2)` | Computes element at index `2` if not yet computed |
| Iterating over the whole list | Computes every traversed index |
| `map.get(key)` | Computes value for that key if not yet computed |
| Iterating `map.entrySet()` | Accesses values of keys, thus potentially computing all values |
| `set.contains(candidate)` | Computes membership status of the candidate if not yet computed |
| Iterating over the whole set | Computes membership status of the candidates |

Lazy collection factories create unmodifiable collections, but the objects inside can still be mutable. `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy` are also not caches with eviction, refresh, or the ability to add new keys/candidates. Use them when the data domain is known upfront and results need to be computed at most once.

## 8. How Can the JVM Optimize Lazy Constants?

Once a lazy constant is initialized, its value never changes. The JVM can apply constant folding: replacing subsequent reads with the observed value, avoiding some memory loads. This is an optimization the JVM may perform, not a guarantee that every access will be replaced with a constant.

Key conditions for the JVM to recognize a trusted path to a lazy constant are:

- A `static final` field directly referencing the lazy constant; or
- A chain of trusted fields from a `static final` field to the lazy constant, such as record fields or final instance fields in a hidden class.

Therefore, examples typically declare the holder as `private static final LazyConstant<T>`. If the holder is kept in a mutable field or the reference path is not trusted by the JVM, constant folding should not be assumed.

Startup benefits come from unaccessed values not needing to be created at application startup. In return, the cost is shifted to the first access. Measure startup time, first-access latency, memory usage, and steady-state performance under real workloads; do not assume lazy is always faster.

## 9. Limitations to Keep in Mind

- **No eviction:** after initialization, a lazy constant holds a strong reference to its content until the holder is no longer reachable. Using it for large objects may retain memory longer than expected.
- **Not serializable:** `LazyConstant` does not implement `Serializable`.
- **No null values:** use `Optional` if an absent result needs to be represented.
- **No automatic retry in Java 27:** a failing supplier puts the holder into an error state.
- **Potential unbounded waiting:** other threads wait while the supplier runs; the API provides no timeout or cancellation.
- **No deep immutability guarantee for content:** it only guarantees the holder's value is not replaced after initialization.
- **Caution with locking:** implementations are permitted to synchronize on the lazy constant itself; do not use the holder as a `synchronized` monitor.
- **Caution with circular dependencies:** avoid having a supplier directly or indirectly re-initialize itself.

Do not use lazy constants for frequently changing user data, sessions, expiring tokens, caches needing refresh, resources that must open/close per request lifecycle, or operations requiring retries. Those cases require an appropriate lifecycle and state-management abstraction.

## 10. Compiling and Running Preview on the Right JDK

Preview APIs must be enabled at both compile time and runtime. Use the same JDK version for both compiler and runtime:

**Java 26 — JEP 526, Second Preview:**

```bash
javac --release 26 --enable-preview -Xlint:preview LazyConstantsDemo.java
java --enable-preview LazyConstantsDemo
```

**Java 27 — JEP 531, Third Preview:**

```bash
javac --release 27 --enable-preview -Xlint:preview LazyConstantsDemo.java
java --enable-preview LazyConstantsDemo
```

Examples using `Set.ofLazy` only compile on JDK 27 or later. `List.ofLazy` and `Map.ofLazy` have existed since JDK 26 and remain preview in JDK 27. You cannot use JDK 27 to enable Java 26 preview features simply by passing `--release 26`; `--enable-preview` applies to the preview features of the JDK running the compiler.

If using Maven or Gradle, configure preview flags for both the compiler and the JVM running tests/application. Scope the configuration to the module or source set using this API so other parts do not need preview enabled. Check the toolchain JDK, the build tool JVM, and the test execution JVM; they may be separate configurations.

## 11. Upgrading Experimental Code from Java 26 to Java 27

When migrating experiments from JDK 26 to JDK 27, check the following points:

| Java 26 Second Preview Code | Java 27 Third Preview |
|---|---|
| `LazyConstant.of(supplier)` and `get()` | Continue using |
| `isInitialized()` | Removed; do not call in new code |
| `orElse(value)` | Removed; do not call in new code |
| `List.ofLazy(...)` | Still available, still preview |
| `Map.ofLazy(...)` | Still available, still preview |
| No `Set.ofLazy(...)` | Has `Set.ofLazy(...)`, still preview |
| Supplier throwing unchecked exception could be retried on a later `get()` | Lazy constant transitions to error state; supplier is not retried |

Source code calling `isInitialized()` or `orElse()` will not compile against the Java 27 API. New designs should use `get()` according to the goal of lazy constants: request the value when actually needed, rather than polling initialization state to alter behavior. If the application needs to inspect state, retry, or apply state-based fallbacks, manage that with a different abstraction.

## 12. When to Experiment and When to Avoid

Worth experimenting with:

- Shared components with significant creation cost that only some execution paths require.
- Rule tables, parsers, or configurations with a known set of elements where most are not accessed in a single run.
- Values that can be computed at most once, do not need refreshing, and have a lifetime close to the application lifetime.

Cases where another solution should be chosen:

- Values depending on external state that may change after creation.
- Suppliers that may fail transiently and require retries, timeouts, or cancellation.
- Objects needing resource cleanup, eviction, or per-request lifecycle management.
- Values that may be accessed very rarely yet retain large references that increase memory footprint.

Because Lazy Constants are still preview in Java 27, do not include this API in production library contracts or products requiring stable Java SE compatibility. Use it for experimentation on the appropriate JDK, follow subsequent JEPs, and only consider production adoption after the API is finalized in a supported release.

## 13. Hands-On Exercise

Create a Java 27 program simulating a reporting system with multiple input validators, where each run uses only a subset of validators.

**Requirements:**

1. Create a `LazyConstant<Pattern>` for an email validator and call `get()` only when the user requests email validation.
2. Create a `List<Pattern>` using `List.ofLazy(3, ...)` for three order ID formats; demonstrate that only the accessed index is computed.
3. Create a `Map<String, Pattern>` using `Map.ofLazy(...)` with a fixed key set.
4. Create a `Set<Feature>` using `Set.ofLazy(...)` to determine enabled feature flags; check the same candidate multiple times.
5. Have two threads concurrently call `get()` on a lazy constant whose supplier counts invocations; verify the supplier is invoked at most once.
6. Create a supplier that throws an unchecked exception and observe the difference between Java 26 second preview and Java 27 third preview.
7. Compile and run using the matching JDK with `--enable-preview`; explain why this API should not currently be deployed to production.

**Expected Outcomes:**

- A single value is computed on the first `get()` and stays identical on subsequent calls.
- Among threads racing to initialize, only one thread executes the supplier; the others wait for the result.
- Lazy list, map, and set compute elements/keys/candidates only when needed; full traversal can trigger multiple computations.
- Java 27 code does not use `isInitialized()` or `orElse()`; it can use `Set.ofLazy`.
- Supplier failure on Java 27 puts the lazy constant into an error state and is not retried automatically.
- Learners clearly distinguish preview APIs from stable APIs and understand the requirements for enabling preview on the matching JDK.

## References

- [JEP 526: Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): design of Lazy Constants in Java 26.
- [LazyConstant — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html): second preview API, including methods present in JDK 26.
- [Lazy Constants — Java SE 26 Core Libraries](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html): examples of lazy initialization, composing lazy constants, lazy list, and lazy map.
- [JEP 531: Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): preview updates in Java 27.
- [LazyConstant — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): current API, thread safety, exception handling, and constant folding conditions.
- [Lazy Constants — Java SE 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html): lazy list, lazy map, lazy set, and usage examples.
- [List — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html), [Map — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html), and [Set — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): contracts for lazy factories in the Collections Framework.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms Lazy Constants as a third preview API in JDK 27.
