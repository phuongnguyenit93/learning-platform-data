# Library Usage Limitations and Evaluating API Changes When Upgrading JDKs

## 1. Context: Stable Values Is a Preview API, Not a Stable API

Stable Values were introduced in Java 25 via **JEP 502 — Stable Values (Preview)**. The core idea is to allow a value to be initialized lazily, set at most once, and then keep its contents unchanged so the JVM has an opportunity to optimize it just like a `final` field.

However, the name and API changed after JDK 25:

| Version | JEP and API Name | Status |
| --- | --- | --- |
| JDK 25 | JEP 502 — `java.lang.StableValue` | First preview |
| JDK 26 | JEP 526 — `java.lang.LazyConstant` | Second preview; renamed and redesigned API |
| JDK 27 | JEP 531 — `java.lang.LazyConstant` | Third preview; further refined API |

**Key takeaway right now:** `StableValue` is the JDK 25 API name. Starting in JDK 26, the API was replaced by `LazyConstant`. In JDK 27, `LazyConstant` remains in preview and has not become a permanent API. Therefore, this lesson explains Stable Values in the Java 25 context while clearly pointing out the changes that must be handled when upgrading JDKs. Do not treat `StableValue` code as source that can be carried over intact to JDK 26 or 27.

Examples are clearly separated by version:

- `StableValue` code is strictly for JDK 25, with preview enabled.
- `LazyConstant` code is for JDK 26/27, also with preview enabled for the exact JDK.
- When writing a library supporting multiple JDKs, you must specify compile and runtime versions explicitly; you cannot assume preview APIs are binary-compatible across releases.

### Learning Objectives

After this lesson, you can:

1. Explain the limitations of `StableValue` in libraries and applications.
2. Distinguish holder immutability from the immutability of the held object.
3. Choose the right case for stable value, stable supplier, stable function, stable list, or stable map.
4. Recognize risks regarding memory retention, serialization, recursion, blocking, and initialization errors.
5. Design API boundaries so preview types do not leak into public contracts.
6. Evaluate changes from `StableValue` to `LazyConstant` across JDK 26 and JDK 27.
7. Handle differences in `null`, exceptions, collection APIs, and preview flags when upgrading.
8. Plan migration and library testing across each target JDK.

## 2. What Problem Does Stable Value Solve?

### 2.1. Early Initialization with a `final` Field

A regular `final` field is assigned in a constructor or static initializer:

~~~java
public final class ReportService {
    private final ExpensiveCatalog catalog = ExpensiveCatalog.load();

    public Report render(long id) {
        return catalog.find(id);
    }
}
~~~

This approach is easy to understand and beneficial for optimization, yet `ExpensiveCatalog.load()` always runs when creating `ReportService`, even if the instance never calls `render()`.

In large applications, initializing many dependencies early can increase startup time, allocations, and unnecessary resource connections.

### 2.2. Traditional Lazy Initialization

You can use a mutable field with a `synchronized` accessor:

~~~java
public final class ReportService {
    private ExpensiveCatalog catalog;

    private synchronized ExpensiveCatalog catalog() {
        if (catalog == null) {
            catalog = ExpensiveCatalog.load();
        }
        return catalog;
    }
}
~~~

This defers initialization, but carries points to consider:

- The field is no longer `final`.
- Every call to the accessor may have to go through synchronization.
- If synchronization is removed without a safe mechanism, multiple threads can create multiple instances.
- Code accessing the field must always go through the accessor.
- Double-checked locking requires `volatile` and exact memory-visibility rules.

### 2.3. Stable Value: Deferred Initialization and Set Once

In JDK 25, `StableValue<T>` is a holder that may be unset or set. Once successfully set, its contents cannot change.

~~~java
import java.lang.StableValue;

public final class ReportService {
    private final StableValue<ExpensiveCatalog> catalog =
        StableValue.of();

    private ExpensiveCatalog catalog() {
        return catalog.orElseSet(ExpensiveCatalog::load);
    }

    public Report render(long id) {
        return catalog().find(id);
    }
}
~~~

`orElseSet` computes the value if the holder is unset, then stores the value so subsequent accesses reuse it. When multiple threads call concurrently, only one supplier executes successfully; competing threads wait for the initialization result.

The holder field can be `final` even though its internal contents are set later. The JVM can leverage that stability for optimizations, though constant folding is at the JVM's discretion and is not a performance guarantee for every program.

## 3. Scope and Limitations of the JDK 25 API

### 3.1. One Holder Stores One Content Value

`StableValue.of()` creates an unset holder. `StableValue.of(value)` creates a holder already populated with contents. Key operations:

| JDK 25 API | Role | Notes |
| --- | --- | --- |
| `StableValue.of()` | Creates an unset holder | Use when deferred initialization is needed |
| `StableValue.of(value)` | Creates a holder with contents already set | No lazy initialization step |
| `trySet(value)` | Attempts to set contents | Returns `true` for the winning set; subsequent calls do not change the holder |
| `setOrThrow(value)` | Sets contents or throws | Throws `IllegalStateException` if contents are already set |
| `orElseSet(supplier)` | Gets contents, or computes and sets them | A succeeding supplier is invoked at most once under competing threads |
| `orElseThrow()` | Gets contents or throws if absent | Use after ensuring contents are set |
| `orElse(other)` | Gets contents or a fallback value | Does not trigger computation |
| `isSet()` | Checks whether contents are set | Only checks status, does not initialize |

Do not use `trySet` as a way to guarantee creating only one object. If multiple threads create candidates before calling `trySet`, each thread can still create an object; only the winning candidate is stored. If you want the supplier to run only once upon success, use `orElseSet`.

Suboptimal example when initialization is expensive:

~~~java
StableValue<Logger> logger = StableValue.of();

Logger getLogger() {
    Logger candidate = Logger.create(); // May be created on multiple threads
    logger.trySet(candidate);
    return logger.orElseThrow();
}
~~~

Use a supplier to avoid redundant creation:

~~~java
StableValue<Logger> logger = StableValue.of();

Logger getLogger() {
    return logger.orElseSet(Logger::create);
}
~~~

### 3.2. Stable Does Not Mean Deeply Immutable

The holder guarantees contents are assigned at most once. It does not automatically make the held object immutable.

~~~java
StableValue<List<String>> names = StableValue.of();
List<String> mutableNames = new ArrayList<>();

names.setOrThrow(mutableNames);

// The reference inside StableValue does not change, but the List object remains mutable.
mutableNames.add("changed");
~~~

In the example above, the holder still points to the same `List`, yet the `List` contents change. Therefore:

- Only use stable values with objects having immutable state, or objects with their own synchronization rules.
- If the object is shared across multiple threads, that object's mutability and thread-safety design are independent of the holder.
- Do not use a stable value to disguise a mutable object that callers can mutate arbitrarily.
- If an immutable snapshot is needed, make a defensive copy or use an immutable data type before storing.

Reference stability gives the JVM an opportunity to optimize read paths. It is not a promise that the entire object graph will be constant-folded or remain unchanged.

### 3.3. Supplier, Function, and Collections Fit Only Fixed Input Domains

JDK 25 provides higher-level factory methods:

| Factory | How It Works | Data Domain Limitation |
| --- | --- | --- |
| `StableValue.supplier(supplier)` | Computes one result on first `get()`, then caches it | Single result |
| `StableValue.intFunction(size, function)` | Caches result per `int` input | Only inputs in `[0, size)` |
| `StableValue.function(inputs, function)` | Caches result per input | `inputs` set fixed at creation time |
| `StableValue.list(size, mapper)` | Computes each element on `get(index)` | Fixed list size |
| `StableValue.map(keys, mapper)` | Computes value on first key access | Key set fixed at creation time |

Example list of 256 decoder tables created on demand:

~~~java
private static final List<Decoder> DECODERS =
    StableValue.list(256, DecoderRegistry::create);

static Decoder decoderFor(int opcode) {
    return DECODERS.get(opcode);
}
~~~

Example map with a known set of tenants upfront:

~~~java
private static final Set<TenantId> TENANTS = loadKnownTenants();

private static final Map<TenantId, TenantRules> RULES =
    StableValue.map(TENANTS, TenantRules::load);
~~~

These structures are not general-purpose caches:

- The list and map are unmodifiable.
- The list has a fixed size; out-of-range indices are invalid.
- The map only accepts declared keys; keys outside the set cause errors.
- The function only accepts inputs within the allowed set.
- There is no eviction, TTL, refresh, or removal of a computed entry.
- The mapper/supplier is invoked successfully at most once per holder/index/key.

If data has continuously arriving keys or requires invalidation, eviction, or refresh, use a dedicated cache like Caffeine or a collection structure with an appropriate lifecycle. Stable collections are better suited for finite lookup tables that do not change over the application's lifetime.

### 3.4. No Stable `Set` in JDK 25

JDK 25 provides stable lists and stable maps, but has no corresponding stable set factory. If you want to represent a lazily evaluated set of values in JDK 25, you can use a map from candidate to boolean result or an internal abstraction. Do not invent a factory name that does not exist in the API.

In JDK 27, `Set.ofLazy(...)` was added in the Lazy Constants preview to compute membership per candidate. This is an API change in a later release and cannot be called from JDK 25 code.

### 3.5. Arrays Are Stable Only at the Reference Level

If a holder stores an array, the JVM can only treat the reference to the array as stable. Array elements do not automatically become stable values.

~~~java
StableValue<Decoder[]> decoders = StableValue.of();
~~~

An unchanging array reference does not prevent code from modifying `decoders.orElseThrow()[index]`. If you need elements computed on demand and stabilized individually, use a stable list or nested stable values instead of a mutable array.

### 3.6. Recursion and Dependency Cycles

A stable function or stable collection does not support a mapper calling back into itself for the same input/index/key while that value is being computed. This case throws `IllegalStateException`.

Dependency cycle example:

~~~java
static final Supplier<A> A_VALUE =
    StableValue.supplier(() -> new A(B_VALUE.get()));

static final Supplier<B> B_VALUE =
    StableValue.supplier(() -> new B(A_VALUE.get()));
~~~

When initializing `A` requires `B` and initializing `B` requires `A`, there is no valid completion order. Design the dependency graph to be acyclic; if two components need mutual references, use an explicit wiring/initialization step rather than recursive suppliers.

## 4. Operational and Design Limitations When Using `StableValue`

### 4.1. Suppliers Can Fail and Be Retried

In JDK 25, if the supplier passed to `orElseSet` throws an unchecked exception, the exception is propagated to the caller and the contents remain unset. A subsequent call can retry the computation.

This behavior differs from a cache that permanently records errors. Example:

~~~java
private static final StableValue<Schema> SCHEMA =
    StableValue.of();

static Schema schema() {
    return SCHEMA.orElseSet(() -> {
        return Schema.loadFromDisk();
    });
}
~~~

If the first load fails because a file is temporarily unavailable, the next call can retry. However, this also means the supplier can run many times if every attempt fails.

Therefore:

- Suppliers should have controlled side effects.
- Do not perform non-idempotent operations without deduplication mechanisms.
- Distinguish transient errors that can be retried from unrecoverable configuration errors.
- If retry with backoff, attempt limits, or a circuit breaker is needed, implement that policy outside `StableValue`.

Do not confuse “at most once successfully” with “the supplier is invoked at most once in every situation”.

### 4.2. Concurrent Thread Contention and Hanging Initializations

Successful set and read operations have a happens-before relationship. A thread reading successfully will safely observe the set contents.

When multiple threads call `orElseSet` concurrently:

- One supplier is chosen to compute the value.
- Other threads wait until a result is available or the supplier fails.
- Upon success, subsequent threads read the same contents.
- If the supplier fails, the holder remains unset and subsequent calls can retry.

`StableValue` provides no timeout or cancellation for the supplier. If a supplier blocks indefinitely due to network, database, or locks, other callers waiting on the same holder can also block.

Do not use `StableValue` to execute an untimed remote call. Configure timeouts on HTTP/RPC/JDBC clients; if initialization requires retries or time-based refreshes, use a component with clearer lifecycle management.

### 4.3. Contents Are Strongly Held and Have No Clear Operation

`StableValue` has no `unset`, `remove`, or `evict` API. Once the holder is set, it retains a strong reference to its contents. While the holder remains reachable, its contents remain reachable too.

Example of a library holding a large cache in a static field:

~~~java
private static final StableValue<ModelIndex> INDEX =
    StableValue.of();

static ModelIndex index() {
    return INDEX.orElseSet(ModelIndex::loadAll);
}
~~~

If `ModelIndex` contains millions of entries, that data will be retained for the entire lifetime of the holder and the classloader holding it. This can cause unexpected memory retention.

Do not use `StableValue` for:

- Caches needing capacity bounds or eviction.
- Data with TTL or requiring refresh.
- Configuration that changes at runtime.
- Short-lived session/request/user state.
- Sensitive content that must be cleared from memory by policy.
- Resources needing close/release or replacement after connection loss.

Use stable values for data whose lifetime roughly matches the holder's lifetime, typically application dependencies or immutable lookup tables.

### 4.4. Not `Serializable`

JDK 25's `StableValue`, stable suppliers, stable functions, and stable collections do not implement `Serializable`.

Do not place these objects directly into:

- Java object serialization.
- Serialization-based session replication.
- Distributed caches requiring object serialization.
- DTOs or public data models passed across process boundaries.
- Mechanisms persisting application state to files.

If contents must be transmitted, serialize the computed value using a separate DTO/representation. Do not serialize the holder expecting to restore lazy initialization state in another process.

### 4.5. Do Not Use `StableValue` as a Monitor

The `StableValue` implementation is permitted to synchronize on its own instance. Therefore, application code should not use the holder as a monitor:

~~~java
synchronized (stable) {
    // Do not lock on StableValue
}
~~~

Locking directly or indirectly on the holder can conflict with internal synchronization and cause deadlocks. Use a separate private lock object if additional external state coordination is needed.

### 4.6. Do Not Assume Constant Folding Will Occur

The JVM can eliminate reads of a set stable value if it can prove the reference to the holder is constant. A typical case is storing the holder in a `static final` field.

~~~java
private static final StableValue<RoutingTable> ROUTING =
    StableValue.of();

static RoutingTable routingTable() {
    return ROUTING.orElseSet(RoutingTable::load);
}
~~~

This structure creates conditions for JVM optimization, but does not guarantee every call will be constant-folded. Optimization depends on the JIT, profile, code paths, and JVM version.

Do not choose the API solely expecting the JIT to eliminate all overhead. Benchmark on the target JDK with representative workloads, measuring startup, allocation, throughput, and latency.

## 5. Library Boundaries: Do Not Leak Preview APIs into Public Contracts

### 5.1. Preview APIs Affect Both Compile Time and Runtime

JDK 25's `StableValue` is a preview API. Code using it must:

- Compile with JDK 25 using `--enable-preview`.
- Run on JDK 25 using `--enable-preview`.
- Not be expected to run on JDK 26/27 merely because class files built successfully.
- Accept that names, methods, and semantics may change or preview may be removed in later releases.

Example compiling and running a JDK 25 application:

~~~bash
javac --release 25 --enable-preview -d out src/com/acme/LibraryDemo.java
java --enable-preview -cp out com.acme.LibraryDemo
~~~

If a library uses a preview API in its implementation, integrating applications must still satisfy the runtime requirements of preview classes. If the library's public signature contains `StableValue`, a `Supplier` returning `StableValue`, or another preview type, library consumers must also compile their code with that exact preview API.

### 5.2. Keep Preview Types at the Implementation Boundary

Do not design a public API like this:

~~~java
public interface ConfigurationProvider {
    StableValue<Configuration> configuration();
}
~~~

Library users become directly coupled to the preview type's name and lifecycle. When JDK 26 switches to `LazyConstant`, the signature above no longer compiles.

If experimenting with a preview API in an internal library, hide it behind regular Java types:

~~~java
public interface ConfigurationProvider {
    Configuration configuration();
}
~~~

The library implementation can use its own lazy initialization mechanism internally, while callers see only the library's stable type. This encapsulation limits the scope of source code changes. However, if the implementation still references a preview API, runtime must still enable preview for that exact JDK; hiding the type does not remove that requirement.

For widely distributed libraries—especially foundational libraries or libraries used by many applications—use preview APIs only with clear justification and acceptance of the corresponding runtime matrix. If a library must run across multiple JDK releases using the same artifact, stable Java mechanisms such as initialization-on-demand holders, `final` fields, or a tested memoization implementation may be more appropriate.

### 5.3. Do Not Release One Binary Assuming `StableValue` Exists in All JDKs

`java.lang.StableValue` exists in JDK 25, but JDK 26 replaced it with `java.lang.LazyConstant`. This is not a rename with a compatibility alias: binaries or source referencing `StableValue` cannot be used as-is on JDK 26.

When a library supports multiple JDKs, pick a clear strategy:

1. **Stable baseline:** use non-preview Java APIs in the shared artifact.
2. **Per-JDK artifacts:** publish variants compiled/tested separately for each target JDK if preview APIs are truly needed.
3. **Optional implementation module:** isolate preview usage into an optional module for users who do not enable preview.
4. **Controlled upgrade:** update source, compiler flags, runtime flags, test matrix, and release notes together.

Do not rely on merely renaming imports to complete a migration. Semantics around `null`, errors, and collections also changed between versions.

### 5.4. Public Contracts Should Describe Values, Not Holders

Instead of letting callers decide when a holder is set, provide business methods:

~~~java
public final class GeoService {
    public GeoIndex index() {
        return indexProvider.get();
    }
}
~~~

Callers know they receive `GeoIndex`; callers do not need to know whether the implementation uses `StableValue`, `LazyConstant`, a holder class, or another mechanism.

This allows the library to swap implementations per JDK without breaking user APIs. If refresh, failure, timeout, or eviction control is needed, express those capabilities in a separate contract rather than forcing them into a set-once holder.

## 6. Evaluating API Changes from JDK 25 to JDK 27

### 6.1. Migration Table

| Aspect | JDK 25 — JEP 502 | JDK 26 — JEP 526 | JDK 27 — JEP 531 |
| --- | --- | --- | --- |
| Type name | `StableValue<T>` | `LazyConstant<T>` | `LazyConstant<T>` |
| Single factory | `StableValue.of()` / `of(value)` | `LazyConstant.of(supplier)` | `LazyConstant.of(supplier)` |
| Reading value | `orElseThrow()` / `orElse()` / `orElseSet()` | `get()` | `get()` |
| Checking initialized state | `isSet()` | `isInitialized()` | Method removed |
| Direct value write | `trySet()` / `setOrThrow()` | No corresponding manual write API | None |
| Supplier cache | `StableValue.supplier(...)` | Use `LazyConstant.of(...)` | Use `LazyConstant.of(...)` |
| Lazy list/map | `StableValue.list(...)` / `map(...)` | `List.ofLazy(...)` / `Map.ofLazy(...)` | `List.ofLazy(...)` / `Map.ofLazy(...)` |
| Lazy set | No corresponding factory | Not available yet | `Set.ofLazy(...)` |
| Preview | Yes | Yes | Yes |

JDK 26 did not just rename the type. It shifted the model from a holder with explicit set/status operations to a lazy constant created with its computing function and read via `get()`.

JDK 27 further removed `orElse()` and `isInitialized()` from `LazyConstant`, while adding lazy set. Do not write new code on JDK 27 relying on those two removed methods.

### 6.2. Equivalent Examples Across JDKs

**JDK 25 — `StableValue`:**

~~~java
private static final StableValue<Settings> SETTINGS =
    StableValue.of();

static Settings settings() {
    return SETTINGS.orElseSet(Settings::load);
}
~~~

**JDK 26 and JDK 27 — `LazyConstant`:**

~~~java
private static final LazyConstant<Settings> SETTINGS =
    LazyConstant.of(Settings::load);

static Settings settings() {
    return SETTINGS.get();
}
~~~

The JDK 26/27 example must be compiled and run with the preview flags of the exact release. JDK 25 has no `LazyConstant` type; JDK 26/27 no longer have `StableValue`.

### 6.3. Status APIs Removed in JDK 27

In JDK 26, `isInitialized()` could be used to check state and `orElse(fallback)` could read contents if already initialized without triggering computation.

Both methods were removed in JDK 27. Therefore, if application logic relies on observing lazy state without triggering initialization, redesign it:

- If you simply need the value, call `get()` and accept initialization.
- If status visibility is needed for business purposes, manage that state via an application-specific abstraction.
- Do not use `toString()` as a state-checking API; it is strictly for debugging and its format is implementation-dependent.
- Do not recreate `orElse` by maintaining a mutable flag unsynchronized with initialization state.

In particular, do not let a library's public contract depend on JDK 26 preview's `isInitialized()` or `orElse()`, as these methods no longer exist in JDK 27.

## 7. Key Semantic Differences When Upgrading JDKs

### 7.1. `null`: Allowed in JDK 25, Disallowed in `LazyConstant`

In JDK 25, the content of a `StableValue` can be `null`. You can use `isSet()` to distinguish an unset holder from a holder set to `null`.

Example:

~~~java
StableValue<String> value = StableValue.of();
value.setOrThrow(null);

if (value.isSet()) {
    // The holder is set, even though the content is null.
}
~~~

Starting in JDK 26, `LazyConstant` cannot hold `null`. If the computing function returns `null`, `get()` throws `NullPointerException`. JDK 27 represents this case via the error state and `NoSuchElementException` with `NullPointerException` as its cause.

If a business value may be absent, use `Optional` as the content:

~~~java
private static final LazyConstant<Optional<Settings>> SETTINGS =
    LazyConstant.of(() -> Optional.ofNullable(Settings.loadOrNull()));

static Optional<Settings> settings() {
    return SETTINGS.get();
}
~~~

This is a change you must audit when migrating data or logic from `StableValue<T>` to `LazyConstant<T>`. Do not assume a supplier can return `null` as before.

### 7.2. Supplier Failure: Retry in JDK 25/26, Error State in JDK 27

The most important difference lies in how unchecked exceptions from the supplier are handled:

| Scenario | JDK 25 — `StableValue` | JDK 26 — `LazyConstant` | JDK 27 — `LazyConstant` |
| --- | --- | --- | --- |
| Supplier throws unchecked exception | Exception propagates to caller; holder stays unset | Exception propagates to caller; constant stays uninitialized | Constant enters error state; `get()` throws `NoSuchElementException` with cause |
| Subsequent call | Can retry supplier | Can retry computing function | Does not run computing function again; `get()` keeps throwing `NoSuchElementException` |
| Supplier returns `null` | Can store `null` | `NullPointerException`; no `null` content | `NoSuchElementException` with `NullPointerException` cause; no `null` content |
| Recursion into same holder | `IllegalStateException` | `IllegalStateException` | `NoSuchElementException` with `IllegalStateException` cause |

JDK 27 changed retry semantics: an initialization failure is recorded as the lazy constant's error state. Subsequent calls do not automatically retry.

This directly impacts libraries:

- If a failure can be transient, do not assume calling `get()` a second time will retry.
- If retries are needed, perform bounded retries inside the computing function before it terminates with an exception.
- If retrying is desired after the constant enters the error state, a new instance must be created under an intentional lifecycle; `LazyConstant` has no reset API.
- Add metrics/logging inside the computing function to capture the root cause of the initial error; later `get()` calls do not re-run the supplier to reproduce the original error.

### 7.3. Collection Factories Moved from `StableValue` to Java Collections

JDK 25 has:

~~~java
List<Decoder> decoders =
    StableValue.list(256, DecoderRegistry::create);

Map<TenantId, TenantRules> rules =
    StableValue.map(knownTenants, TenantRules::load);
~~~

Starting in JDK 26, lazy list/map were moved into the Java Collections Framework:

~~~java
List<Decoder> decoders =
    List.ofLazy(256, DecoderRegistry::create);

Map<TenantId, TenantRules> rules =
    Map.ofLazy(knownTenants, TenantRules::load);
~~~

JDK 27 added lazy set:

~~~java
Set<Feature> enabledFeatures =
    Set.ofLazy(candidateFeatures, FeatureRegistry::isEnabled);
~~~

Lazy collections are unmodifiable and have a fixed element/key domain. They do not replace `ConcurrentHashMap`, caches with eviction, or dynamically updated data structures.

Recheck `null` behavior: Java Collections factories follow the null restrictions of the corresponding collection factories. Do not assume a mapper can return `null` simply because JDK 25 stable collection mappers allowed it.

### 7.4. No Direct Equivalent for All `StableValue` Write Operations

JDK 25 allowed creating an unset holder and explicitly calling `trySet` or `setOrThrow` to set it from another flow. `LazyConstant` is designed differently: the factory takes the computing function at creation time, and the first `get()` performs initialization.

If a library used `trySet` to receive a value from an external callback, migration is not just a method rename. Review data ownership:

- If the value is already available, use a `final` field or a factory creating the completed object.
- If the value should be lazily computed from a supplier, use `LazyConstant.of`.
- If the value arrives asynchronously from a callback/event, keep a concurrency abstraction matching that lifecycle; do not force it into a read-only lazy constant.
- If multiple updates are needed, use a mutable/thread-safe structure with an explicit contract.

## 8. Limitations of Current `LazyConstant` in JDK 27

### 8.1. Initialization Runs on the Thread Calling `get()`

In JDK 27, `LazyConstant.get()` invokes the computing function on the first thread accessing the constant while uninitialized. Other threads competing for the same constant must wait until initialization finishes or fails.

This has two consequences:

- The first `get()` call may bear the entire latency of creating the object.
- If the computing function blocks indefinitely, other threads calling the same constant may also block indefinitely.

Do not place an untimed database query, HTTP call, or lock-waiting operation inside the computing function. If lazy initialization of remote data is needed, configure explicit timeouts and retry policies, or use a dedicated asynchronous lifecycle-management component.

### 8.2. Interruption Does Not Cancel Initialization

JDK 27 specifies that interrupting the computing thread does not cancel `LazyConstant.get()`. `get()` does not clear the interrupt status and does not throw `InterruptedException` merely because the thread was interrupted.

Therefore, a lazy constant is not a task-management mechanism with cancellation. If initialization work requires timeouts, cancellation, or shutdown hooks, manage those behaviors at the service/lifecycle layer before publishing an immutable value.

### 8.3. Error State Persists on the Same Instance

When JDK 27's computing function throws an unchecked exception, the lazy constant transitions to the error state. The first call receives `NoSuchElementException` with the original exception as its cause; subsequent calls continue receiving `NoSuchElementException` and the computing function does not run again.

Do not store an operation with transient failures in a static lazy constant if the application needs to retry later. A lazy constant fits values that only need to be determined once; data susceptible to transient failures requiring recovery needs a different lifecycle mechanism.

### 8.4. `LazyConstant` Is Not a Cache with Eviction or Reload

`LazyConstant` retains contents after initialization and holds a strong reference to them. There is no API to clear contents, reset state, refresh, or evict.

Do not use it to replace:

- User data caches with TTL.
- Query caches with dynamic keys and capacity bounds.
- Connections requiring close/reopen.
- Configuration that can reload during operations.
- Tenant- or request-dependent resources.
- Contents that must be purged when a user logs out or permissions change.

If the held object contains resources like sockets, threads, file handles, or native memory, manage close/dispose in a separate lifecycle component. A lazy constant does not automatically release contents when business demand ends.

### 8.5. Lazy Constant Does Not Make Objects Immutable or `Serializable`

`LazyConstant` does not alter the internal state of the held object. For example, it can hold a mutable `ArrayList`; the reference is initialized once, yet the list can still be mutated.

`LazyConstant` also does not implement `Serializable`. If serialization is required, serialize only the contents after converting them into a DTO or supported representation.

For arrays, a constant reference does not make individual elements constant. Use `List.ofLazy` or nested lazy values when elements need to be computed on demand.

### 8.6. Do Not Synchronize Directly on `LazyConstant`

The implementation may synchronize on the `LazyConstant` instance itself. Avoid using it as a monitor:

~~~java
synchronized (SETTINGS) {
    // Do not use LazyConstant as an application lock.
}
~~~

Use a dedicated private lock object if there is another synchronization protocol. Also avoid dependency cycles in static initialization; class and lazy constant initialization cycles can lead to initialization errors.

### 8.7. Conditions for JVM Optimization as a Constant

The JVM can constant-fold the contents of an initialized lazy constant when the reference to the constant lies along an access path the JVM can prove stable, such as:

- A `static final` field pointing directly to the lazy constant.
- A chain of trusted fields from a `static final` field to the lazy constant, such as record fields or `final` instance fields in hidden classes.

This is a JVM optimization opportunity, not a guarantee that every accessor will be inlined or every read eliminated. Measure with JMH or application benchmarks on the exact JDK and workload before deciding based on performance gains.

## 9. Library Migration Evaluation Process

### 9.1. Inventory Usage Before Changing Code

Find every place the library uses JDK 25 APIs:

- `StableValue.of`, `trySet`, `setOrThrow`, `orElseSet`.
- `StableValue.supplier`.
- `StableValue.function` and `intFunction`.
- `StableValue.list` and `map`.
- Public methods/constructors/fields with type `StableValue`.
- Serialization, reflection, or framework bindings that might inspect the holder.

Categorize by purpose:

| Current Purpose | Migration Path |
| --- | --- |
| Single lazily created immutable value | `LazyConstant.of(supplier)` and `get()` |
| Single-result cached supplier | `LazyConstant<T>` implements `Supplier<T>` |
| Fixed-index list lookup table | `List.ofLazy(size, mapper)` |
| Fixed-key map lookup table | `Map.ofLazy(keys, mapper)` |
| Membership computation over finite candidates | `Set.ofLazy(candidates, predicate)` on JDK 27 |
| Receiving value from external callback via `trySet` | Redesign lifecycle; no equivalent setter on `LazyConstant` |
| Dynamic cache with eviction/refresh | Use dedicated cache/lifecycle component |

### 9.2. Review Semantics, Not Just Imports

Before replacing APIs, answer these questions:

1. Can the supplier return `null`? If yes, switch to `Optional` or an explicit result type.
2. Can the supplier fail transiently? JDK 27 retains error states; decide on retries before using lazy constants.
3. Does the value need refresh or eviction? If yes, do not use lazy constants.
4. Do any callers depend on `isSet`, `isInitialized`, or `orElse`?
5. Is `trySet` used to accept values from outside?
6. Do lists/maps have dynamic inputs or unknown keys upfront?
7. Does any code serialize the holder rather than serializing the contents?
8. Are there dependency cycles between lazy constants or static initializers?
9. Can the computing function block indefinitely or retain resources?
10. Does any public API expose a preview type?

### 9.3. Compile and Runtime Matrix

| Target | Compile | Runtime |
| --- | --- | --- |
| JDK 25 with `StableValue` | `javac --release 25 --enable-preview` | `java --enable-preview` on JDK 25 |
| JDK 26 with `LazyConstant` | `javac --release 26 --enable-preview` | `java --enable-preview` on JDK 26 |
| JDK 27 with `LazyConstant` | `javac --release 27 --enable-preview` | `java --enable-preview` on JDK 27 |

Do not compile with JDK 25 and reuse the same preview binary on JDK 26/27. Preview APIs are tied to specific releases. CI should have dedicated jobs for each JDK the library claims to support.

### 9.4. Mandatory Testing Before Release

- **Concurrency:** multiple threads concurrently access the same holder; verify a succeeding supplier runs only once.
- **Failure:** supplier throws an exception on first attempt; verify retry semantics match the target JDK.
- **Null:** supplier returns `null`; verify target JDK contract and optional-value representation.
- **Recursion:** supplier calls back into the same lazy value; verify errors are handled properly.
- **Dependency graph:** test dependency chains and detect circular initializations.
- **Memory:** verify large objects are not retained longer than intended.
- **Serialization:** ensure only business data is serialized, not the holder.
- **Public API:** verify signatures exclude preview types if the library needs a stable contract.
- **Performance:** measure startup, first access, post-initialization access, and contention.
- **Runtime flags:** verify the exact JDK and preview flags in deployment environments.

### 9.5. Decision on Whether to Adopt

| Condition | Recommendation |
| --- | --- |
| Immutable value, needs initialization only once | Can use lazy constant |
| Startup impacted by unused dependencies | Consider lazy initialization |
| Value can change/reload | Do not use |
| Supplier needs retry after error on JDK 27 | Design external retry or use another abstraction |
| Supplier performs untimed blocking I/O | Do not use directly |
| Needs eviction, TTL, or dynamic keys | Use a dedicated cache |
| Library must support multiple JDKs with one binary API | Avoid public preview types; consider not using preview APIs internally |
| Performance has not been measured | Do not conclude benefits yet; benchmark first |

## 10. Hands-on Exercise: Upgrading a Library from JDK 25 to JDK 27

**Scenario:** a configuration library uses `StableValue` to lazy-load settings, cache decoders by opcode, and store tenant rules for a known set of keys. The library is upgrading its runtime from JDK 25 to JDK 27.

### Part A — Auditing the Old API

1. Find all references to `StableValue`.
2. Record usages of `orElseSet`, `trySet`, and `isSet`.
3. Check whether suppliers can return `null` or throw exceptions.
4. Check whether lists/maps have fixed inputs.
5. Identify whether any public signatures expose `StableValue`.

**Pass** when you have a complete inventory of usages and each holder's current contract.

### Part B — Migrating to the JDK 27 API

1. Replace `StableValue<Settings>` with `LazyConstant<Settings>`.
2. Replace `orElseSet` with `LazyConstant.of` and `get()`.
3. Replace stable lists with `List.ofLazy`.
4. Replace stable maps with `Map.ofLazy`.
5. If lazy membership is needed, evaluate `Set.ofLazy`.
6. Remove references to `isInitialized` and `orElse` if the source previously passed through JDK 26.
7. Add preview flags matching JDK 27.

**Pass** when source compiles with JDK 27 and no references remain to `StableValue` or removed preview methods.

### Part C — Testing Failures and `null`

1. Have the settings loader throw an exception on the first attempt.
2. Verify the JDK 27 lazy constant enters the error state.
3. Call `get()` again and verify the computing function does not re-run.
4. Have the supplier return `null` and verify errors per the JDK 27 API.
5. If business logic requires retries, move retries into the computing function or change abstractions.
6. If business logic has absent values, use `Optional`.

**Pass** when tests reflect JDK 27 semantics rather than assuming JDK 25/26 retry behavior.

### Part D — Library and Performance Evaluation

1. Verify public APIs do not expose preview types unnecessarily.
2. Run multithreaded tests for decoders and tenant rules.
3. Check memory retention of lookup tables.
4. Measure startup and first-call latency.
5. Measure latency after lazy constants are initialized.
6. Compare against a baseline using a holder class or `final` fields.
7. Document exact JDK build, preview flags, and workload.

**Pass** when migration includes compile/runtime evidence, semantic tests, and benchmarks on the exact target environment.

## 11. Checklist for Library Usage

### API Design

- [ ] Preview types do not appear in public signatures if a stable contract is needed.
- [ ] Held values have a lifetime close to the holder's lifetime.
- [ ] Contents are immutable or have dedicated thread-safety mechanisms.
- [ ] Suppliers do not perform non-idempotent side effects.
- [ ] Dependency graph has no cycles.
- [ ] Holder is not used as a monitor.

### Operations

- [ ] No eviction, TTL, refresh, or clear needed.
- [ ] Supplier does not block indefinitely.
- [ ] Timeouts exist for I/O if the supplier accesses external services.
- [ ] Failure semantics are handled per the exact JDK.
- [ ] Does not rely on serializing the holder.
- [ ] Memory retention and performance have been measured.

### JDK Upgrade

- [ ] Replaced `StableValue` with the appropriate API of the target release.
- [ ] Audited `orElse` and `isInitialized` removed in JDK 27.
- [ ] Verified `null` behavior.
- [ ] Verified exception retry/error-state behavior.
- [ ] Migrated stable lists/maps to the corresponding collection factories.
- [ ] Evaluated `Set.ofLazy` if needed.
- [ ] Enabled preview for the exact release at compile time and runtime.
- [ ] Executed CI on every supported JDK.

## 12. Self-Assessment Questions

1. Which JEP introduced Stable Values in JDK 25?
2. Why is `StableValue` a preview API and how does that affect libraries?
3. What is the difference between `trySet` and `orElseSet`?
4. Why does `trySet` not guarantee that a supplier/candidate is created only once?
5. Does a stable holder make the inner object deeply immutable?
6. Why are stable lists/maps suitable only for fixed input domains?
7. Why does a stable value not replace caches with TTL or eviction?
8. What happens when a supplier throws an exception in JDK 25?
9. Why are stable values and stable collections unsuitable for DTO serialization?
10. Why should you not synchronize directly on a `StableValue`?
11. Why is constant folding only an optimization opportunity, not a guarantee?
12. Which API did JDK 26 rename `StableValue` to?
13. Which two `LazyConstant` methods were removed in JDK 27?
14. Which lazy collection factory did JDK 27 add for `Set`?
15. What is the difference in `null` behavior between JDK 25 `StableValue` and JDK 27 `LazyConstant`?
16. What is the difference in exception behavior between JDK 26 and JDK 27?
17. Why does JDK 27 not automatically retry after `LazyConstant` enters the error state?
18. How do you represent a potentially absent value in `LazyConstant`?
19. Why should public APIs avoid returning preview types?
20. What should be tested before releasing a library that uses `LazyConstant`?

## 13. References

- [OpenJDK JEP 502 — Stable Values (Preview)](https://openjdk.org/jeps/502): goals and API design of Stable Values in JDK 25.
- [Java SE 25 API — `java.lang.StableValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StableValue.html): factory methods, thread safety, stable functions/collections, serialization, and implementation limits.
- [Oracle Java 25 Core Libraries — Stable Values](https://docs.oracle.com/en/java/javase/25/core/lazy-constants.html): how to use stable values, suppliers, functions, lists, maps, and dependency graphs.
- [Oracle — Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): API renaming/revision under JEP 526.
- [OpenJDK JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): Lazy Constants design in JDK 26.
- [Java SE 26 API — `java.lang.LazyConstant`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html): JDK 26 semantics on `null`, exception retry, status, and thread safety.
- [OpenJDK JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): changes in JDK 27.
- [Java SE 27 API — `java.lang.LazyConstant`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): current API, error state, `null`, interruption, memory retention, and serialization.
- [Java SE 27 API — `List.ofLazy`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): lazy list factory.
- [Java SE 27 API — `Map.ofLazy`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): lazy map factory.
- [Java SE 27 API — `Set.ofLazy`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): lazy set factory added in JDK 27.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): JEP 531 and current preview status.
