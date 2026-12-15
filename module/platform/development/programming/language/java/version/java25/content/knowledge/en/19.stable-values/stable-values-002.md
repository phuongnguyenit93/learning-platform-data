# Deferred Initialization with Stable Values and Differences from Final Fields

> **Chapter:** Stable Values  
> **Background:** The Stable Values idea appeared in Java 25 via JEP 502; the API was renamed to Lazy Constants starting in Java 26 and continued in preview in Java 27.  
> **Goal:** Understand how to create a value that is computed only when needed, initialized successfully only once, and unchanged thereafter; know how to distinguish this mechanism from `final` fields and choose the right API per JDK.

## 1. The Problem: Deferred Initialization While Preserving Stability

A Spring Boot application may have many components used only in rare execution paths: report format parsers, metadata for a protocol, specialized loggers, or lookup structures that take time to build.

If all of them are initialized immediately upon object creation or class loading, startup may pay the cost for components that might never be used. Yet if you switch to a mutable field and hand-roll lazy initialization, the code has to handle concurrency, safe publication, initialization errors, and the risk of creating multiple objects.

A simple but unsafe example:

~~~java
final class ReportService {
    private Parser parser;

    Parser parser() {
        if (parser == null) {
            parser = new Parser();
        }
        return parser;
    }
}
~~~

If multiple threads call `parser()` at the same time, multiple `Parser` instances may be created. A thread might also read state that has not yet been safely published. Adding `synchronized` partially solves the issue, but every read must go through the monitor; double-checked locking requires `volatile` and harder-to-verify code.

A better set of requirements is:

- Do not create the value if it is not used yet.
- When multiple threads request it for the first time concurrently, only one computation is selected to run.
- Once successfully initialized, the value cannot be replaced with another value.
- Subsequent reads can be optimized by the JVM like reading a constant.
- Developers do not have to manage initialization flags and locks manually.

This idea was called **Stable Values** in Java 25 and evolved further under the name **Lazy Constants** in newer JDKs.

## 2. What Are Stable Values and Lazy Constants?

A stable value / lazy constant is a holder that may not contain a value yet. On first access, it computes the value from a computing function; once initialization succeeds, the contents are fixed and cannot change.

Two properties should be separated:

1. **Lazy initialization:** compute the value on first access rather than when creating the holder.
2. **Constantness:** once populated, the holder does not allow replacing its contents. The JVM can exploit this property to optimize reads.

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: first get() call
    Initializing --> Initialized: computation succeeds
    Initializing --> Error: computation fails per JDK semantics
    Initialized --> Initialized: get returns the same contents
    Error --> Error: subsequent get calls per JDK 27
~~~

In the initialized state, the holder has no `reset` or operation to set a new value. This is a key difference from a regular cache: a cache can expire, be evicted, or be updated; a lazy constant is strictly for a value determined once during the holder's lifetime.

**The name changed across releases.** Java 25 introduced the `StableValue` API; Java 26 renamed it to `LazyConstant` and simplified its usage; Java 27 continues previewing this API. This lesson uses the term Stable Values to explain the concept in Java 25, while using Lazy Constants as the current name and API in the primary examples.

## 3. API Status by JDK Version

This is crucial when learning Java 25 while working with newer JDKs. Preview APIs can change names, methods, or semantics between releases.

| JDK | JEP | API Name | Status and Notable Points |
|---|---|---|---|
| Java 25 | JEP 502 | `java.lang.StableValue` | First preview; provides `of()`, `trySet()`, `setOrThrow()`, `orElseSet()`, and factories for supplier/function/list/map |
| Java 26 | JEP 526 | `java.lang.LazyConstant` | Second preview; changed the model to `of(Supplier)` and `get()`, extending `Supplier<T>` |
| Java 27 | JEP 531 | `java.lang.LazyConstant` | Third preview; removed `orElse()` and `isInitialized()` from Java 26; added lazy set alongside lazy list/map |

As of November 27, 2026, Lazy Constants remain a **preview API** in JDK 27. Do not treat it as a permanent API. If used, you must enable preview when compiling and running, pin the JDK release in your build, and recheck the API when upgrading.

### Why Does This Lesson Not Use `StableValue` as the Primary API?

`StableValue` is the API name and design of Java 25. Starting in Java 26, the API was replaced by `LazyConstant`. Java 25 source code using `StableValue.of()` or `orElseSet()` cannot be carried over as-is to JDK 27.

Because the goal is knowledge applicable when working today, the primary examples below use JDK 27's `LazyConstant`. The version table helps you recognize older Java 25 code when reading documentation or upgrading projects.

## 4. Differences Between a `final` Field and a Lazy Constant

A `final` field only guarantees that the reference variable is assigned once. It does not automatically make the object the field points to immutable.

~~~java
final class ReportService {
    private final Parser parser = new Parser();

    ReportService() {
        // Parser is already created while constructing ReportService.
    }

    String report(String input) {
        return parser.parse(input);
    }
}
~~~

In this example, `parser` is initialized when `ReportService` is constructed. If the service is created at startup but the report feature is never invoked, the cost of creating `Parser` has still been incurred.

With a lazy constant, the holder can be created early, while the contents are computed only on the first `get()` call:

~~~java
import java.lang.LazyConstant;

final class ReportService {
    private final LazyConstant<Parser> parser =
            LazyConstant.of(Parser::new);

    String report(String input) {
        return parser.get().parse(input);
    }
}
~~~

Comparison:

| Criterion | `final Parser parser` | `final LazyConstant<Parser> parser` |
|---|---|---|
| When `Parser` is created | When the field/instance is initialized | On the first call to `get()` |
| Replacing reference after initialization | No | Holder prevents replacing content once initialized |
| Can the value be uncomputed yet? | No, if the field must be initialized eagerly | Yes |
| Concurrent initialization | Handled by constructor/class initialization | Lazy constant ensures one computing function is chosen |
| JVM optimization as constant | Possible for `final` fields under optimization rules | Possible once initialized with a trusted reference path |
| Reset/refresh | Not through a `final` field | No |
| Preview API | No | Yes in JDK 27 |

If the object is always needed and cheap to create, `final` remains the simplest choice. A lazy constant is useful when the value is expensive to create, rarely used, and does not need to change once created.

### `final` Does Not Mean Deeply Immutable

~~~java
final List<String> names = new ArrayList<>();
names.add("Ada"); // Valid: the names reference does not change, the list contents still change.
~~~

Similarly, a `LazyConstant<List<String>>` does not allow changing the list held by the holder after initialization, but the list itself can be mutable if the computing function returns an `ArrayList`. If you want immutable data, return an immutable collection such as `List.copyOf(...)` or an appropriate immutable data type.

## 5. Current API in JDK 27: `LazyConstant`

In Java 27, `LazyConstant<T>` is a preview interface in module `java.base` that extends `Supplier<T>`. Core API:

- `LazyConstant.of(Supplier<? extends T>)` creates an uninitialized lazy constant.
- `get()` returns the contents; if not yet present, it invokes the computing function to create and store the contents.
- After successful initialization, subsequent `get()` calls return the same contents.
- There is no API to replace the contents or reset.

Example:

~~~java
import java.lang.LazyConstant;
import java.util.logging.Logger;

final class AuditService {
    private static final LazyConstant<Logger> LOGGER =
            LazyConstant.of(() ->
                    Logger.getLogger(AuditService.class.getName()));

    void record(String message) {
        LOGGER.get().info(message);
    }
}
~~~

`LOGGER` is created as a holder when the class is initialized. The `Logger` is retrieved only on the first call to `record()`. Subsequent calls use the same initialized contents.

### Compile and Run on JDK 27

Because Lazy Constants are in preview in JDK 27, use the matching release:

~~~bash
javac --release 27 --enable-preview -d out LazyConstantDemo.java
java --enable-preview -cp out LazyConstantDemo
~~~

Do not compile with `--release 25` and run with JDK 27. Preview class files are tied to the release that produced them; when upgrading the JDK, you must recompile with the preview flags of the target release.

If you need to reproduce the original `StableValue` API in JDK 25, you must use JDK 25 and `--release 25 --enable-preview`. That is a separate API branch; do not mix `StableValue` imports or methods into current `LazyConstant` examples.

## 6. Practical Example: Creating an Expensive Parser Exactly Once

Suppose an application reads a report schema from a fixed configuration file. The parser needs to read metadata and build a lookup structure; only some requests use this feature.

~~~java
import java.lang.LazyConstant;
import java.util.Map;

final class ReportSchema {
    private final Map<String, String> columns;

    ReportSchema() {
        this.columns = Map.of(
                "order_id", "Order ID",
                "created_at", "Created time",
                "total", "Total amount");
    }

    String labelOf(String column) {
        return columns.getOrDefault(column, column);
    }
}

final class ReportService {
    private static final LazyConstant<ReportSchema> SCHEMA =
            LazyConstant.of(ReportSchema::new);

    String header(String column) {
        return SCHEMA.get().labelOf(column);
    }
}
~~~

Execution flow:

1. The JVM creates the `SCHEMA` holder when the `ReportService` class is initialized.
2. No `ReportSchema` has been created at this point.
3. The first request calls `header()` and reaches `SCHEMA.get()`.
4. The computing function `ReportSchema::new` is invoked.
5. If initialization succeeds, the contents are bound into the lazy constant.
6. Subsequent requests receive the same existing schema.

This example uses `Map.of(...)` for small illustrative data. If the schema is read from a file or remote config, you must consider the error semantics in Section 9: in JDK 27, an unchecked error from the computing function can put the lazy constant into a permanent error state. Do not use a lazy constant as a network retry mechanism.

## 7. Thread Safety and Safe Publication

A lazy constant is designed for concurrent access:

- If multiple threads call `get()` concurrently while the holder is uninitialized, only one thread is chosen to run the computing function.
- The remaining threads wait for the initialization result or error state.
- Once initialization succeeds, the contents are safely published to reading threads.
- Initialization and publication have a happens-before relationship with reading the initialized contents.

~~~mermaid
sequenceDiagram
    participant T1 as Thread A
    participant T2 as Thread B
    participant L as LazyConstant

    T1->>L: get()
    T2->>L: get()
    L->>T1: select as computing thread
    L-->>T2: wait for result
    T1->>T1: create Parser
    T1->>L: complete initialization
    L-->>T1: return Parser
    L-->>T2: return the same Parser
~~~

There is no need to manually add `synchronized` around every `get()` read. Atomic initialization and safe publication are the responsibility of the API.

### What Is Not Guaranteed?

- If the computing function blocks indefinitely, other threads waiting on that holder may also block indefinitely.
- Thread interruption does not cancel initialization; `get()` does not clear the interrupt status and does not throw `InterruptedException` merely because a thread is interrupted.
- Lazy constants do not provide timeout, cancellation, or retry policies for the computing function.
- The at-most-once guarantee applies only to the holder's computation; it does not turn external side effects into transactions.

Therefore, the computing function should have predictable execution time, avoid holding external locks for too long, and avoid calling dependencies that could block indefinitely.

## 8. How Can the JVM Optimize a Lazy Constant?

Once initialized, the contents cannot change. Therefore, the JVM can optimize by eliminating repeated reads of the holder and reusing the previously observed value. This is a form of constant folding.

However, you should not assume that simply creating a `LazyConstant` guarantees the JVM will turn it into a constant. JDK 27 documentation describes the conditions for optimization: the holder needs to be accessed via a direct `static final` reference or through a chain of trusted fields, such as `static final` fields, record fields, or `final` instance fields in hidden classes.

Example with a suitable structure:

~~~java
final class ApplicationConstants {
    private static final LazyConstant<Parser> PARSER =
            LazyConstant.of(Parser::new);

    static Parser parser() {
        return PARSER.get();
    }
}
~~~

`PARSER` is held in a `static final` field. After initialization, accesses may qualify for the JVM to perform constant-folding optimizations.

**This is an optimization possibility, not a runtime guarantee.** The JIT may require warmup and profiling; results also depend on the access path, code structure, and JVM implementation. Benchmark the application if performance is the primary reason for adoption.

## 9. Exception Handling, `null`, and Recursive Errors in JDK 27

This is an important change across versions. In JDK 27, if the computing function throws an unchecked exception, the lazy constant enters an error state:

- The first `get()` call throws `NoSuchElementException` with the original unchecked exception as its `cause`.
- The holder is not successfully initialized.
- Subsequent `get()` calls continue to throw `NoSuchElementException` without the `cause`; the computing function is not invoked again.
- If the computing function returns `null`, the holder also enters the error state with `NullPointerException` as the cause.
- If the computing function calls back into the same lazy constant currently being computed, a recursive initialization error occurs and the holder transitions to the error state.

~~~java
import java.lang.LazyConstant;

final class BrokenConfiguration {
    private static final LazyConstant<String> CONFIG =
            LazyConstant.of(() -> {
                throw new IllegalStateException("configuration is invalid");
            });

    static String get() {
        return CONFIG.get();
    }
}
~~~

In JDK 27, do not use this lazy constant expecting the next call to automatically retry after a transient failure. The error state is retained.

### Differences in Semantics Across Releases

| Version | API | When Computing Function Throws an Unchecked Exception |
|---|---|---|
| Java 25 / JEP 502 | `StableValue.orElseSet(...)` | Does not write contents; subsequent calls can retry |
| Java 26 / JEP 526 | `LazyConstant.get()` | Remains uninitialized; subsequent calls can retry |
| Java 27 / JEP 531 | `LazyConstant.get()` | Transitions to error state; first call throws `NoSuchElementException` with cause, subsequent calls throw `NoSuchElementException` without cause and do not invoke supplier again |

This is why retry assumptions from Java 25/26 must not be carried over to Java 27. Read the Javadoc for the exact JDK before using exception handling in production.

### What If the Value Can Be `null`?

A lazy constant does not store `null` as valid content. If the domain allows "not found", represent the result using `Optional<T>`:

~~~java
private static final LazyConstant<Optional<Profile>> PROFILE =
        LazyConstant.of(() -> loadProfile().map(Optional::of)
                .orElseGet(Optional::empty));
~~~

Thus, the lazy constant holds a non-null `Optional` object; the empty state is represented inside the `Optional`.

## 10. Organizing Dependencies and Avoiding Initialization Cycles

You can build a dependency graph from lazy constants. For example, `ReportRenderer` needs `ReportSchema`; the schema in turn depends on a fixed registry.

~~~java
import java.lang.LazyConstant;

final class ReportComponents {
    private static final LazyConstant<ReportSchema> SCHEMA =
            LazyConstant.of(ReportSchema::new);

    private static final LazyConstant<ReportRenderer> RENDERER =
            LazyConstant.of(() -> new ReportRenderer(SCHEMA.get()));

    static ReportRenderer renderer() {
        return RENDERER.get();
    }
}
~~~

When `renderer()` is called, `RENDERER` is initialized; during that process `SCHEMA.get()` is called and the schema is initialized first. This is a one-way, comprehensible dependency.

Avoid circular dependencies:

~~~text
A.get() -> creates A -> needs B.get()
B.get() -> creates B -> needs A.get()
~~~

If the computing function loops back to the same lazy constant currently being computed, the API detects recursive initialization and reports an error. Cycles across class static initializers can also create class initialization issues. Design the graph to be unidirectional or use a dependency injection container to manage lifecycles.

### Do Not Synchronize Directly on the Holder

The implementation is allowed to synchronize on the lazy constant itself. Avoid using the holder as a monitor:

~~~java
synchronized (CONFIG) {
    // Do not use LazyConstant as a monitor.
}
~~~

Doing so can cause deadlocks if the implementation also needs that monitor during initialization. Use a separate lock if the application genuinely needs to synchronize other operations.

## 11. Lazy Collections in JDK 27

JDK 27 extends the lazy constants idea to preview collections. These collections do not allow adding or removing elements; contents or membership status are computed on demand.

| API | How Computation Is Deferred | Use Case |
|---|---|---|
| `List.ofLazy(size, mapper)` | Computes element on first call to `get(index)` | Fixed-index list where each element is expensive to create |
| `Map.ofLazy(keys, mapper)` | Computes value on first key access | Finite cache with a known set of keys |
| `Set.ofLazy(candidates, predicate)` | Computes membership on first `contains(candidate)` call | Fixed candidate set with an expensive membership condition |

Lazy list example:

~~~java
import java.util.List;

final class PowerTables {
    private static final List<Long> POWERS =
            List.ofLazy(10, index -> 1L << index);

    static long powerOfTwo(int exponent) {
        return POWERS.get(exponent);
    }
}
~~~

Valid indices are `0` through `9`. Each index is computed on first access; the list does not allow modifying contents via `add()` or `set()`.

Lazy map example:

~~~java
import java.util.Map;
import java.util.Set;

final class Pricing {
    private static final Map<String, Integer> PRICE =
            Map.ofLazy(
                    Set.of("basic", "plus", "enterprise"),
                    Pricing::loadPrice);

    private static int loadPrice(String tier) {
        return switch (tier) {
            case "basic" -> 100;
            case "plus" -> 250;
            case "enterprise" -> 800;
            default -> throw new IllegalArgumentException(tier);
        };
    }

    static int priceOf(String tier) {
        return PRICE.get(tier);
    }
}
~~~

The key set is fixed when creating the map. A key not in the set does not become a new mapping. Lazy collections are also preview APIs in JDK 27 and may change in later releases.

### Note on Iterating Collections

Operations such as iterating the entire list/map or calling methods that need to read multiple elements may trigger multiple computing functions. Do not assume that calling the factory computes everything upfront, or that accessing one element will not trigger other elements during an iteration operation.

## 12. When to Use and When Not to Use?

| Scenario | Suitable? | Reason |
|---|---|---|
| Fixed parser or schema, used only in some requests | Possibly | Creation cost is deferred and the value does not need refreshing |
| Protocol metadata fixed per application version | Possibly | Contents only need to be created once |
| Shared logger or formatter | Possibly | Created when needed, then reused |
| Configuration that can reload at runtime | Not suitable | Lazy constant does not support reset/refresh |
| Per-user result cache with TTL | Not suitable | Needs eviction, expiration, and capacity limits |
| Remote query result that may fail transiently | Usually not suitable | JDK 27 retains the error state and does not retry the supplier |
| Request context or per-user data | Not suitable | Not per-request or per-thread storage |
| Object that needs mutation after initialization | Not suitable | Holder contents cannot be replaced; mutable objects can still be mutated internally, losing constantness benefits |

A lazy constant holds a strong reference to its contents. If the holder lives long, the contents may also live long. Do not use it to hold large short-lived objects or objects holding references to a request/session.

## 13. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using `StableValue` import on JDK 27 | Type not found because the API was renamed | Use `java.lang.LazyConstant` |
| Copying Java 26 code calling `orElse()` or `isInitialized()` to JDK 27 | Compile error because both methods were removed | Use `get()` for the JDK 27 API; design flows not to rely on uninitialized state |
| Forgetting preview flags | Compiler/runtime rejects preview API | Use `--release 27 --enable-preview` when compiling and `--enable-preview` when running |
| Thinking a `final` holder makes the object deeply immutable | Lists/Maps/fields inside the object can still be modified | Use immutable data types if needed |
| Using for configuration requiring reload | Cannot replace contents after initialization | Use `AtomicReference`, a TTL cache, or a dedicated config lifecycle |
| Expecting retry when supplier fails on JDK 27 | Holder has transitioned to error state | Validate beforehand; use external retry if business logic requires it |
| Returning `null` from supplier | Lazy constant cannot hold `null` | Use `Optional` or a non-null result type |
| Supplier blocks indefinitely | Other threads wait on the same holder | Enforce timeouts on dependencies and avoid uncontrolled blocking initialization |
| Supplier calls itself | Recursive initialization error | Eliminate circular dependencies |
| Synchronizing directly on the holder | Risk of deadlock | Use a separate lock or redesign |
| Using lazy constant as an unbounded cache | Contents are strongly held for the holder's lifetime | Evaluate footprint and choose a cache with eviction |
| Expecting guaranteed constant folding | Benchmark falls short of expectations | Treat optimization as a possibility; measure on target JDK and workload |

## 14. Testing Single Initialization

A proper test should prove that the supplier runs only once when multiple threads call concurrently. JDK 27 example:

~~~java
import java.lang.LazyConstant;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyConstantDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger computations = new AtomicInteger();

        LazyConstant<String> token = LazyConstant.of(() -> {
            computations.incrementAndGet();
            return "initialized";
        });

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var first = executor.submit(token::get);
            var second = executor.submit(token::get);
            var third = executor.submit(token::get);

            System.out.println(first.get());
            System.out.println(second.get());
            System.out.println(third.get());
        }

        if (computations.get() != 1) {
            throw new AssertionError(
                    "Expected one computation, got " + computations.get());
        }
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac --release 27 --enable-preview -d out LazyConstantDemo.java
java --enable-preview -cp out LazyConstantDemo
~~~

Output:

~~~text
initialized
initialized
initialized
~~~

The assertion verifies that the computing function executed only once in this run. To test contention more thoroughly, repeat the test many times, use a barrier to call `get()` simultaneously, and add tests for slow suppliers.

### Required Test Suite

- Call `get()` multiple times and assert the same object identity.
- Multiple threads make the first call concurrently; the supplier runs only once.
- Supplier returns `null` and verify error behavior.
- Supplier throws an unchecked exception; check the first and subsequent `get()` calls match JDK 27 semantics.
- Supplier recursively calls the same holder and verify the error.
- Nested dependency graph initializes in the expected order.
- Check memory retention if the holder retains large objects.

## 15. Process for Choosing the API When Upgrading the JDK

Before upgrading the JDK, search for imports and methods of the preview APIs:

~~~text
java.lang.StableValue
StableValue.of
orElseSet
trySet
setOrThrow
java.lang.LazyConstant
LazyConstant.of
isInitialized
orElse
~~~

Then cross-check the versions:

| Source Code | Target | Action Required |
|---|---|---|
| Java 25 `StableValue` | Java 26/27 | Migrate to `LazyConstant.of(Supplier)` and `get()`; do not merely rename imports |
| Java 26 `LazyConstant` | Java 27 | Remove `orElse()` and `isInitialized()` usage; recheck exception semantics |
| Java 27 `LazyConstant` | Next JDK | Check new preview JEPs/APIs; recompile with the target release's preview flags |

Because preview APIs have no source/binary compatibility guarantee across releases, pin the JDK in the toolchain, compile tests in CI, and avoid publishing public libraries depending on preview APIs unless you accept the upgrade risk.

### Conceptual Migration Map

| Intent in Java 25 | `LazyConstant` Approach in Java 26/27 |
|---|---|
| Create an empty holder via `StableValue.of()` | Create a lazy computation via `LazyConstant.of(supplier)` |
| Get or compute via `orElseSet(supplier)` | Call `get()` |
| Set once via `trySet()` or `setOrThrow()` | Provide the computing function when creating the holder; no arbitrary set operation |
| Check `isSet()` | Design code not to depend on uninitialized state; JDK 27 has no `isInitialized()` |
| Stable supplier/function/list/map factories | Use `LazyConstant` or the corresponding lazy collection factories of the target JDK |

This is a conceptual map, not a mechanical substitution. For example, switching from `orElseSet()` to `get()` also changes error-handling behavior across releases.

## 16. Checklist and Hands-on Exercises

### Checklist

- [ ] Distinguish eager initialization of `final` fields from lazy initialization.
- [ ] Understand that Stable Values in Java 25 is a preview API, not a permanent API.
- [ ] Know that `StableValue` was changed to `LazyConstant` starting in Java 26.
- [ ] For JDK 27, use `LazyConstant.of(Supplier)` and `get()`.
- [ ] Know that Lazy Constants in JDK 27 are still in preview and require preview flags.
- [ ] Do not use `orElse()` or `isInitialized()` in code targeting JDK 27.
- [ ] Understand at-most-once initialization and safe publication.
- [ ] Verify error, `null`, and recursive initialization semantics for the exact JDK.
- [ ] Do not use for data requiring refresh, TTL, or retry.
- [ ] Check memory retention, supplier blocking, and dependency cycles.
- [ ] Measure performance before concluding constant folding yields benefits.

### Exercise A — Lazy Logger

Create a `LazyConstant<Logger>` in a service. Call `get()` only when logging for the first time. Use a counter in the supplier to confirm multiple requests do not create multiple loggers.

### Exercise B — Schema-Based Parser

An application supports three report formats, but each instance uses only one format. Create a lazy constant for the corresponding parser. Measure startup time and when the first parser is created. Explain the trade-off between startup and first-request latency.

### Exercise C — Dependency Graph

Create two lazy constants `SCHEMA` and `RENDERER`; the renderer needs the schema. Call `RENDERER.get()` first and confirm the schema is initialized only when the dependency is accessed. Then create a controlled dependency cycle in a test and observe the recursive initialization error.

### Exercise D — Upgrading from Java 25 to Java 27

A module uses `StableValue.of()` and `orElseSet()`. Plan the migration to `LazyConstant.of(Supplier)` and `get()`. Add tests demonstrating how supplier exception handling changes between Java 25 and Java 27; explain why retry code cannot stay as-is.

### Self-Assessment Questions

1. Why do `final` fields typically initialize eagerly?
2. How does a lazy constant differ from a mutable cache?
3. Why can the JVM optimize the contents once a lazy constant is initialized?
4. Why is constant folding an optimization possibility rather than a guarantee?
5. What happens when multiple threads call `get()` for the first time concurrently?
6. In JDK 27, what happens after the computing function throws an unchecked exception?
7. Why should you not use a lazy constant for configuration data that needs reloading?
8. How did Java 25's `StableValue` API change in Java 26 and 27?

## 17. Official Documentation

- [JEP 502 — Stable Values (Preview)](https://openjdk.org/jeps/502): initial design and `StableValue` API in Java 25.
- [Java SE 25 — StableValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StableValue.html): initial preview API, factories, and semantics of `StableValue`.
- [Oracle JDK 25 — Stable Values](https://docs.oracle.com/en/java/javase/25/core/lazy-constants.html): Stable Values concept, lazy initialization, and differences from `final` fields.
- [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): renaming and API revisions in Java 26.
- [Oracle JDK 26 — Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms Lazy Constants as second preview.
- [Java SE 27 — LazyConstant API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): current API in JDK 27, thread safety, failure state, and constant folding.
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): changes in Java 27, including API adjustments and lazy set.
- [Oracle JDK 27 — Lazy Constants](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html): practical guide to `LazyConstant` and lazy collections.
- [Java SE 27 — List.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): index-based lazy list.
- [Java SE 27 — Map.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): lazy map over a fixed key set.
- [Java SE 27 — Set.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): lazy set over a candidate set.

> **Remember:** Stable Values began in Java 25, but the API evolved into Lazy Constants starting in Java 26. In JDK 27, use `LazyConstant.of(supplier)` and `get()`; the feature is still in preview. The value is initialized only once and remains unchanged thereafter, making it unsuitable for caches that require refresh or retry.
