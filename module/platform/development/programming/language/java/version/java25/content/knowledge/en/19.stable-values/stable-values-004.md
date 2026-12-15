# Organizing Single or Collection-Based Stable Values Within the Preview API Scope

> **Chapter:** Stable Values
>
> **Scope:** This lesson places JDK 25's **StableValue** API in its proper version context, then compares it with the current JDK 27 API. JEP 502 introduced Stable Values in Java 25; JDK 26 renamed and redesigned it into **LazyConstant** under JEP 526; JDK 27 continues the preview under JEP 531 and adds **Set.ofLazy**. Therefore, `StableValue` syntax is only for code that must run specifically on JDK 25. New examples in the current section use `LazyConstant`, `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy`.

## 1. What Problem Do Stable Values Solve?

Some objects only need to be created when the application actually uses them, yet once created, do not need to change:

- A shared logger or parser for a component.
- A schema, metadata, or lookup table built from configuration.
- Clients for a known set of regions or tenants.
- Handlers for each slot in a fixed-size pool.
- Expensive computation results for a finite set of inputs.

If declared **final**, you get immutability and good optimization potential, but you must initialize them immediately in the constructor or static initializer. If you use a mutable field with a null-check, you can defer initialization, but you must manually manage races, safe publication, and the possibility of unintended overwrites.

The idea behind a stable value / lazy constant is to separate two moments:

1. Create the holder when constructing the component.
2. Compute the value on the first access, then keep that value unchanged.

Once successfully initialized, the holder does not allow replacing its contents. The JVM can treat the stabilized contents as a constant and apply optimizations similar to `final` fields, under suitable conditions.

**A stable value is not a general-purpose cache.** It fits contents computed at most once and retained for the lifetime of the holder. Data requiring refresh, eviction, controlled retry, or per-request changes still needs an appropriate cache or state-management mechanism.

## 2. API Status Across Java Versions

This is the most important point when studying a topic named Stable Values:

| JDK | JEP and API Name | Primary API | Usage |
| --- | --- | --- | --- |
| **25** | JEP 502 — Stable Values (Preview) | `StableValue`, `StableValue.supplier`, `StableValue.list`, `StableValue.map`, `StableValue.function`, `StableValue.intFunction` | Use only when compiling and running specifically on JDK 25 with preview enabled. |
| **26** | JEP 526 — Lazy Constants (Second Preview) | `LazyConstant`, `List.ofLazy`, `Map.ofLazy` | API was renamed and redesigned; not directly source-compatible with `StableValue`. |
| **27** | JEP 531 — Lazy Constants (Third Preview) | `LazyConstant`, `List.ofLazy`, `Map.ofLazy`, `Set.ofLazy` | This is the current API in JDK 27; still in preview. |

Starting in JDK 26, `StableValue` is no longer the current API name. Examples of `StableValue.of()`, `orElseSet()`, `trySet()`, or `StableValue.list()` in Java 25 documentation only make sense when maintaining code running on JDK 25. For new code targeting JDK 27, use `LazyConstant` and the collection lazy factories.

### Enabling Preview for the Exact JDK

Example compiling Java 25 code with `StableValue`:

~~~bash
javac --release 25 --enable-preview -d out src/main/java/example/StableValue25Demo.java
java --enable-preview -cp out example.StableValue25Demo
~~~

Example compiling JDK 27 code with `LazyConstant`:

~~~bash
javac --release 27 --enable-preview -d out src/main/java/example/LazyConstant27Demo.java
java --enable-preview -cp out example.LazyConstant27Demo
~~~

Compiler and runtime must be the same preview JDK version. Preview APIs may change or be removed in a subsequent release; do not compile preview code with JDK 25 and expect to run that bytecode as-is on JDK 27. Recompile using the target JDK.

## 3. Execution Model of a Lazy Constant

A lazy constant has three conceptual states:

~~~text
Uninitialized
     |
     | first call to get()
     v
Computing
     |
     +---- computation succeeds ----> Initialized, keeps value unchanged
     |
     +---- error / null ------------> Error state (JDK 26/27)
~~~

In JDK 27, `LazyConstant.of(Supplier)` creates an uninitialized holder. The first call to `get()` runs the computing function. If it succeeds, the result is stored and subsequent calls return the same contents.

When multiple threads call `get()` concurrently:

- Only one thread is chosen to run the computing function.
- The remaining threads wait for initialization to finish.
- Upon success, all threads observe the same initialized value.
- Initialization happens-before another thread reads the contents according to the happens-before relationship, so the object is safely published.

The computing function runs on the winning `get()` thread. That could be a request thread, a worker thread, or a class initialization thread; consider the function's cost and blocking behavior.

## 4. Single Value in JDK 27: `LazyConstant`

Example of an expensive schema that only needs to be created when a component processes the first request:

~~~java
import java.lang.LazyConstant;

final class SchemaRegistry {

    private static final LazyConstant<Schema> SCHEMA =
            LazyConstant.of(SchemaRegistry::loadSchema);

    private static Schema loadSchema() {
        // Read and parse the schema once.
        return SchemaLoader.load("/schemas/orders.json");
    }

    static Schema schema() {
        return SCHEMA.get();
    }
}
~~~

Declaring `SCHEMA` does not run `loadSchema()`. Loading and parsing occur only on the first call to `schema()`. Subsequent accesses use the initialized value.

To give the JVM a chance to apply constant folding, there should be a reference path from a `static final` field to the `LazyConstant`, directly or through trusted fields recognized by the JDK (`static final` fields, record fields, or `final` instance fields in hidden classes). Simply placing the holder in any `final` field is not enough. This optimization is a JVM capability, not a guarantee that every call will be inlined or constant-folded.

### 4.1. A Lazy Constant Does Not Make Objects Deeply Immutable

The holder only guarantees that the content reference is not replaced after initialization. The object held inside may still be mutable:

~~~java
private static final LazyConstant<List<String>> ALLOWED =
        LazyConstant.of(ArrayList::new);
~~~

The example above still returns a mutable `ArrayList`. If multiple threads access it concurrently, modifying the list still requires synchronization design. If you want immutable data, return an unmodifiable collection or an immutable value object:

~~~java
private static final LazyConstant<List<String>> ALLOWED =
        LazyConstant.of(() -> List.of("READ", "WRITE", "AUDIT"));
~~~

Do not confuse holder stability with the immutability of the held object.

## 5. `StableValue` in JDK 25: Syntax for Java 25 Projects

In JDK 25, `StableValue<T>` is a holder whose content can be set at most once. The common usage is to create an empty holder and lazily initialize it with `orElseSet()`:

~~~java
import java.lang.StableValue;

final class LoggerProvider {

    private final StableValue<Logger> logger = StableValue.of();

    Logger logger() {
        return logger.orElseSet(
                () -> Logger.getLogger(LoggerProvider.class.getName()));
    }
}
~~~

`orElseSet()` ensures the supplier executes successfully at most once even when multiple threads access concurrently. If the supplier throws an unchecked exception, the exception is propagated to the caller and the holder remains unset; a subsequent call can retry the computation.

### 5.1. `StableValue` Operations in JDK 25

| JDK 25 API | Meaning |
| --- | --- |
| `StableValue.of()` | Creates an unset holder. |
| `StableValue.of(value)` | Creates a holder that already has contents. |
| `isSet()` | Checks whether the holder has contents set. |
| `trySet(value)` | Attempts to set contents; returns `true` if the current thread succeeded in setting it. |
| `setOrThrow(value)` | Sets contents or throws `IllegalStateException` if already set. |
| `orElseSet(supplier)` | Returns contents; if unset, computes and sets using `supplier`. |
| `orElseThrow()` | Gets contents or throws `NoSuchElementException` if unset. |
| `orElse(other)` | Gets contents if set; otherwise returns the fallback value. |

Do not call `isSet()`, manually construct an object, and then call `trySet()` if the goal is to create only a single instance. Two threads could simultaneously create two objects before one thread wins the set operation. Use `orElseSet()` if object creation cost or side effects must occur at most once.

### 5.2. Stable Supplier

JDK 25 can wrap a holder inside a `Supplier`:

~~~java
private final Supplier<Logger> logger =
        StableValue.supplier(
                () -> Logger.getLogger(LoggerProvider.class.getName()));

Logger logger() {
    return logger.get();
}
~~~

A stable supplier stores the result of the underlying supplier on the first successful `get()` call. This is convenient when you want access via `get()` without writing an accessor that uses `orElseSet()`.

The examples in this section are strictly for source code running on JDK 25. When migrating to JDK 26 or 27, switch to `LazyConstant.of(...)` and `get()` as in Section 4; do not keep the `StableValue` name in new code.

## 6. Organizing Multiple Values by Collection

An application may have many components used only in certain business flows. Initializing all of them at startup increases startup time and can create many objects that are never used.

A lazy collection keeps the structure and key/position set upfront, but computes each element only when that element is accessed. Each element or key is computed at most once upon success.

### 6.1. Lazy List in JDK 27

`List.ofLazy(size, computingFunction)` creates an unmodifiable list of fixed size. The element at `index` is computed on the first call to `get(index)`:

~~~java
import java.util.List;

final class CodecRegistry {

    private static final int SLOT_COUNT = 4;

    private static final List<Codec> CODECS =
            List.ofLazy(SLOT_COUNT, CodecFactory::createForSlot);

    static Codec codec(int slot) {
        return CODECS.get(slot);
    }
}
~~~

This example creates codecs only for slots that are actually accessed. Subsequent accesses to the same index reuse the initialized result. `List.ofLazy` does not allow adding, removing, or replacing elements; its size is fixed when creating the list.

### 6.2. Lazy Map in JDK 27

`Map.ofLazy(keys, computingFunction)` creates an unmodifiable map with a fixed key set. The value for each key is computed only when `get(key)` is called or a view requiring the value is accessed:

~~~java
import java.util.Map;
import java.util.Set;

enum Region {
    APAC, EUROPE, AMERICAS
}

final class RegionalClients {

    private static final Set<Region> REGIONS =
            Set.of(Region.APAC, Region.EUROPE, Region.AMERICAS);

    private static final Map<Region, ApiClient> CLIENTS =
            Map.ofLazy(REGIONS, ApiClientFactory::forRegion);

    static ApiClient client(Region region) {
        return CLIENTS.get(region);
    }
}
~~~

This map fits cases where the key set is known upfront, while value creation can be deferred. Keys outside the declared set are not supported entries; validate keys before accessing if inputs come from outside.

### 6.3. Lazy Set in JDK 27

JDK 27 adds `Set.ofLazy(elementCandidates, predicate)`. This set accepts a known set of candidates, then computes the membership status of each candidate when a `contains(element)` query occurs:

~~~java
import java.util.EnumSet;
import java.util.Set;

enum Feature {
    EXPORT, AUDIT, BETA_SEARCH
}

final class FeatureSwitches {

    private static final Set<Feature> ENABLED =
            Set.ofLazy(
                    EnumSet.allOf(Feature.class),
                    FeatureSwitches::isEnabled);

    private static boolean isEnabled(Feature feature) {
        return FeatureConfiguration.read(feature);
    }

    static boolean enabled(Feature feature) {
        return ENABLED.contains(feature);
    }
}
~~~

The set does not compute a new object for each element. It computes a boolean result answering whether a candidate belongs to the set. The set structure is unmodifiable; the candidate set is fixed at creation time.

If the predicate throws an unchecked exception for a candidate, that candidate's membership status transitions to an error state. Subsequent `contains()` calls throw `NoSuchElementException` and do not re-run the predicate for that candidate.

### 6.4. Mapping to the Java 25 API

In JDK 25, these collections/functions are created via `StableValue`:

~~~java
// JDK 25 only
private static final List<Codec> CODECS =
        StableValue.list(4, CodecFactory::createForSlot);

private static final Map<Region, ApiClient> CLIENTS =
        StableValue.map(REGIONS, ApiClientFactory::forRegion);

private static final IntFunction<Codec> CODEC_BY_SLOT =
        StableValue.intFunction(4, CodecFactory::createForSlot);

private static final Function<Region, ApiClient> CLIENT_BY_REGION =
        StableValue.function(REGIONS, ApiClientFactory::forRegion);
~~~

JDK 25 has stable list and stable map, along with stable `IntFunction` and `Function`. JDK 27 moved the list/map factories onto `List`/`Map` and added lazy set. There is no `StableValue.set(...)` in JDK 25; nor should JDK 27's `Set.ofLazy` be confused with a factory of the same name in the Java 25 API.

## 7. Migration Table from `StableValue` to the Current API

| Purpose | JDK 25 (JEP 502) | JDK 27 (JEP 531) |
| --- | --- | --- |
| Single lazily initialized value | `StableValue.of()` + `orElseSet(supplier)` | `LazyConstant.of(supplier)` + `get()` |
| Immediately available value | `StableValue.of(value)` | `LazyConstant.of(() -> value)` |
| Single-result cached supplier | `StableValue.supplier(supplier)` | `LazyConstant.of(supplier)` |
| Index-based lazy list | `StableValue.list(size, mapper)` | `List.ofLazy(size, mapper)` |
| Key-set-based lazy map | `StableValue.map(keys, mapper)` | `Map.ofLazy(keys, mapper)` |
| Input-set-cached function | `StableValue.function(keys, function)` | `Map.ofLazy(keys, function)` if modeled as key lookup |
| Range-cached `IntFunction` | `StableValue.intFunction(size, function)` | `List.ofLazy(size, function)` if inputs are indices from `0` to `size - 1` |
| Lazily computed set membership | No corresponding factory in `StableValue` | `Set.ofLazy(candidates, predicate)` |

### Error-Handling Differences Across API Generations

This is the behavioral difference you must check when migrating:

| Case | JDK 25 `StableValue` | JDK 27 `LazyConstant` / Lazy Collections |
| --- | --- | --- |
| Supplier throws unchecked exception | Exception is thrown to caller; holder stays unset and can be retried on a later call. | Constant/slot/key/candidate transitions to error state; later calls throw `NoSuchElementException`, without re-running computing function. |
| Supplier returns `null` | JDK 25 `StableValue` and stable collections allow `null` contents/elements per the respective APIs. | `LazyConstant`, lazy list, and lazy map do not accept `null`; failure transitions to error state. |
| Multiple threads initializing concurrently | At-most-once for a successful computation; competing threads wait for result. | One thread computes; remaining threads wait for the result or error state. |

If you need a nullable result in JDK 27, return `Optional<T>` from the computing function instead of returning `null`. If you need retry after transient errors, `LazyConstant` is not the right choice: use a cache or state machine with an explicit retry policy.

## 8. Thread Safety and Safe Publication

Stable values / lazy constants solve two distinct problems:

1. **At-most-once initialization:** multiple threads do not create multiple accepted contents for the same holder, slot, or key.
2. **Safe publication:** initialization happens-before the contents are read by another thread under the happens-before relationship.

In JDK 27, `LazyConstant.get()` guarantees atomic and at-most-once initialization. The winning thread invokes the computing function; remaining threads wait until initialization succeeds or transitions to the error state.

However:

- There is no built-in timeout or cancellation for the computing function.
- If the function blocks indefinitely, other threads waiting on `get()` may also block indefinitely.
- Interruption of the computing thread does not cancel initialization; `get()` does not throw `InterruptedException` solely because the thread is interrupted.
- The holder does not protect mutations performed on the returned object after initialization.

Keep computing functions short and bounded. Do not place an untimed network call or a database query that can hang indefinitely into an application-wide shared lazy constant.

## 9. Organizing Dependency Graphs and Avoiding Initialization Cycles

One lazy constant can depend on another lazy constant:

~~~java
private static final LazyConstant<DatabaseConfig> DATABASE =
        LazyConstant.of(DatabaseConfig::load);

private static final LazyConstant<OrderRepository> ORDERS =
        LazyConstant.of(() -> new OrderRepository(DATABASE.get()));
~~~

When `ORDERS.get()` is called, `DATABASE.get()` runs first if the database config has not yet been initialized. This is a directed dependency graph.

Do not create cycles:

~~~text
ServiceA -> ServiceB -> ServiceA
~~~

If a computing function calls back into the same lazy constant currently being computed, the API detects recursive initialization and places the constant into an error state. Indirect cycles across multiple holders can also cause initialization failures or class initialization errors. Design the dependency graph to be unidirectional and extract interfaces/configuration to break cycles.

## 10. Collection and Memory Limitations

Lazy collections are not mutable collections that can populate arbitrary keys dynamically:

- `List.ofLazy` has a fixed size; only valid indices are computed.
- `Map.ofLazy` has a fixed key set; the map does not dynamically add new keys.
- `Set.ofLazy` only computes membership for the candidates passed at creation time.
- Lazy collections are unmodifiable; do not use `add`, `put`, or `remove` to mutate them.
- JDK 27 lazy collections do not allow `null` elements/values.
- `Object` methods such as `equals`, `hashCode`, or `toString` may cause multiple elements/values to be initialized; avoid calling them carelessly in hot logging paths.

A lazy constant retains its contents via a strong reference. While the holder remains reachable, the initialized contents remain reachable too. Lazy lists/maps retain the computing function while uncomputed elements remain. A static lazy holder containing a large object can keep that object alive for the entire lifetime of the classloader.

Do not use lazy collections as unbounded caches or caches needing eviction. For data with an unbounded key space, use a cache with size bounds, TTL, and a reload policy.

## 11. Performance: Conditional Optimization, Not a Guarantee

Once contents are initialized and cannot change, the JVM can eliminate holder reads under certain conditions and substitute the observed contents (constant folding).

In JDK 27, this optimization potential is tied to a trusted reference path from a `static final` field to the `LazyConstant`, or through a chain of trusted fields recognized by the JVM. Thus, a common declaration pattern is:

~~~java
private static final LazyConstant<Schema> SCHEMA =
        LazyConstant.of(Schema::load);
~~~

You should not claim that every `get()` becomes a constant or is always faster than a `final` field. Optimization depends on the JVM implementation, reference location, profile, and actual code.

Measure effectiveness in two phases:

1. **Startup / first access:** determine whether the initialization cost was deferred as intended.
2. **Post-initialization read path:** measure throughput and latency after warmup, and check whether the JIT performs appropriate optimizations.

If comparisons are needed, use JMH with a realistic workload, sufficiently long warmup, multiple forks, and the same JDK version/build. Do not use a simple `System.nanoTime()` measurement to draw conclusions about constant folding.

## 12. When Should You Use Them?

| Scenario | Appropriate Choice |
| --- | --- |
| Component used only in certain flows, high creation cost | `LazyConstant` for the shared instance. |
| Fixed set of positions, each position creating its own object when needed | `List.ofLazy`. |
| Known key set, expensive-to-create values | `Map.ofLazy`. |
| Finite candidate set, membership must be read from configuration | `Set.ofLazy`. |
| Values changing over time or needing refresh | Cache/state holder with an update mechanism. |
| Results needing retry after transient errors | Separate retry/cache mechanism, do not use `LazyConstant`'s terminal error state. |
| Unbounded input keys or requiring eviction | Bounded cache such as Caffeine or an application cache mechanism. |

## 13. Common Errors

| Symptom | Cause | Solution |
| --- | --- | --- |
| Compiler reports `StableValue` does not exist on JDK 27 | The JDK 25 API was replaced by `LazyConstant` starting in JDK 26 | Use `LazyConstant.of(...)` and `get()`. |
| Compiler reports `LazyConstant` is a preview API | Preview not enabled, or compiler/runtime versions mismatch | Use JDK 27 with `--enable-preview` when compiling and running. |
| `get()` throws `NoSuchElementException` | Computing function returned `null`, threw an unchecked exception, or recursive initialization occurred | Inspect the cause on the first failure and fix the function; JDK 27 does not retry after entering error state. |
| Other threads wait very long at `get()` | Computing function is blocking | Set timeouts on internal I/O and avoid initializing with operations that can hang. |
| Internal object still gets mutated | Holder is stable, but the object contents are mutable | Use immutable objects or separate synchronization for mutable state. |
| Lazy list/map creates too many objects | Most indices/keys are accessed, or the collection scope is too broad | Narrow the index/key set or use a bounded cache. |
| Static initialization fails | Dependency graph has a cycle | Decouple dependencies and design a unidirectional initialization graph. |
| Memory grows despite using lazy values | Holder retains strong references to created contents | Inspect classloader, static holder lifetimes, and held object sizes. |
| Using `Set.ofLazy` on JDK 25 | This factory appeared only in JDK 27 | For Java 25, model membership using another API; do not assume a stable set factory exists. |

## 14. Hands-on Exercises

### Exercise A — Single Lazy Constant

Create a `LazyConstant<Schema>` in JDK 27. Log inside the computing function and call `get()` from multiple threads.

**Pass criteria:** the computing function executes only once when succeeding; threads observe the same initialized instance.

### Exercise B — Lazy List

Create `List.ofLazy(5, mapper)` to create five parsers. Access only indices `0` and `3`.

**Pass criteria:** only two parsers are created; calling the same index again does not create a new parser; the list disallows modifications.

### Exercise C — Lazy Map

Create a client map over a fixed `Region` set using `Map.ofLazy`. Call one key multiple times and another key once.

**Pass criteria:** each key is computed at most once; keys outside the declared set are not treated as valid entries.

### Exercise D — Lazy Set Membership

Create `Set.ofLazy` from an enum candidate set. The predicate reads each feature's enabled/disabled configuration.

**Pass criteria:** each candidate is evaluated at most once and membership cannot change after being computed successfully.

### Exercise E — Comparing Errors Between JDK 25 and JDK 27

Write two small programs: one using `StableValue.orElseSet()` on JDK 25, the other using `LazyConstant.get()` on JDK 27. Make the computing function throw an unchecked exception on the first attempt.

**Pass criteria:** describe the difference between JDK 25 allowing retries after supplier failure and JDK 27 transitioning to an error state without re-running the computing function.

## 15. Pre-Adoption Checklist

- [ ] Identify target JDK: `StableValue` is only for Java 25 code; current code uses `LazyConstant` from JDK 26/27.
- [ ] Enable preview when compiling and running on the matching JDK version.
- [ ] Choose a single value, list, map, or set membership according to a finite input domain.
- [ ] Ensure the computing function has no repeatable side effects and has bounded execution time.
- [ ] Do not return `null` from `LazyConstant` or JDK 27 lazy collections; use `Optional` to represent absence.
- [ ] Understand that JDK 27 initialization errors become a terminal error state and are not retried.
- [ ] Do not use lazy constants for data requiring refresh, eviction, or mutation.
- [ ] Use immutable objects or manage synchronization separately if contents are mutable.
- [ ] Avoid dependency cycles and recursive initialization.
- [ ] Check strong references, memory retention, and classloader lifecycles.
- [ ] Do not assume constant folding definitely occurs; measure with JMH after warmup.
- [ ] Read the target JDK's Javadoc when upgrading because the API is still preview and continues evolving.

## 16. References

1. [JEP 502 — Stable Values (Preview)](https://openjdk.org/jeps/502): `StableValue` design previewed in JDK 25.
2. [Java SE 25 — StableValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StableValue.html): factories, set operations, stable supplier, stable function, list, and map.
3. [Oracle Java 25 — Stable Values](https://docs.oracle.com/en/java/javase/25/core/lazy-constants.html): guide to using the Stable Values API in JDK 25.
4. [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): renaming and API update design from Stable Values in JDK 26.
5. [Java SE 26 — LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html): `LazyConstant` API in its second preview.
6. [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): next preview version in JDK 27.
7. [Java SE 27 — LazyConstant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): `of`, `get`, thread safety, failure state, and constant folding.
8. [Java SE 27 — List.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): index-based lazy list.
9. [Java SE 27 — Map.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): lazy map over a fixed key set.
10. [Java SE 27 — Set.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): lazy membership set over a candidate set.
11. [Oracle — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): how to enable preview when compiling and running.
12. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms JEP 531 Lazy Constants as Third Preview in JDK 27.

**Remember:** The idea of stabilizing a lazily initialized value continues evolving, but its name and API contract changed after Java 25. Use `StableValue` when maintaining specifically a JDK 25 target; with JDK 27, use `LazyConstant` and the factories `List.ofLazy`, `Map.ofLazy`, and `Set.ofLazy`. Apply it only to data that can remain unchanged after first computation, and always check failure states, memory retention, and initialization costs.
