# Applying to Expensive-to-Initialize Data or Services After Measurement

**Stable Values** in Java 25 laid the foundation for a useful idea: create a value when truly needed, then keep that value unchanged so the JVM can optimize it like a constant. However, the name and API changed after Java 25. Starting in JDK 26, the feature is called **Lazy Constants** and uses **java.lang.LazyConstant**; JDK 27 further refined the API and added lazily initialized collections.

Therefore, when applying this in modern applications, understand the design goals through Stable Values while writing code against JDK 27's current **LazyConstant** API. JDK 25 only has the **StableValue** API in preview. As of November 27, 2026, Lazy Constants remain in preview: JDK 26 uses JEP 526, JDK 27 uses JEP 531; JEP 547 has been targeted to JDK 28 as a fourth preview, though JDK 28 Early Access build 25's preview list still displays JEP 531. Verify the exact build before experimenting.

This lesson belongs to the **Stable Values** chapter of the **JAVA_VERSION_JAVA25** module, focusing on selecting expensive-to-initialize data or services, measuring benefits, applying lazy initialization appropriately, and avoiding shifting costs from startup to the first request unknowingly.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why a value that is both lazily initialized and immutable after creation can be optimized by the JVM.
2. Distinguish JDK 25's Stable Values from JDK 26+'s Lazy Constants.
3. Use **LazyConstant.of(Supplier)** and **get()** on JDK 27.
4. Use **List.ofLazy**, **Map.ofLazy**, and **Set.ofLazy** when the element or key set is known upfront.
5. Select suitable data such as lookup tables, rule engines, parser metadata, or immutable configuration.
6. Measure startup, first access, steady-state latency, CPU, allocation, and memory before applying.
7. Understand how Lazy Constant handles synchronization, safe publication, and errors.
8. Recognize risks from dependency cycles, blocking, memory retention, and resource lifecycles.
9. Identify when to use an eviction cache, DI provider, or refresh mechanism instead of Lazy Constant.
10. Plan migration from JDK 25 to the new API without reusing removed preview methods.

## 2. The Problem: Eager Initialization Can Slow Down the Startup Path

An application often creates many components immediately when classes are loaded or the container starts:

- Policy evaluation engines with thousands of rules.
- Country, currency, or region code tables read from resources.
- Parser/schema registries that must parse metadata.
- Search engines or internal compilers that need to build indexes.
- Lookup datasets constructed from large configuration files.
- Components used only in rarely accessed features.

If the application always initializes every component, startup will pay the cost even when some features are never used in that process.

Example of eager initialization:

```java
public final class ApplicationServices {

    private static final RuleEngine RULE_ENGINE =
            RuleEngine.loadAndCompile("/rules");

    public static RuleEngine ruleEngine() {
        return RULE_ENGINE;
    }
}
```

**RuleEngine.loadAndCompile()** runs during initialization of the **ApplicationServices** class. If this takes 700 ms and only 15% of processes actually need the rule engine, most startups perform unnecessary work.

Lazy initialization defers object creation until first access. Lazy Constant adds one more property: once created, the value cannot be modified or replaced through the holder. As a result, the JVM can treat the initialized value as a constant under suitable optimization conditions.

## 3. Stable Values and Lazy Constants: Same Goal, Renamed API

The name Stable Values describes the holder's property: its contents are set at most once. The name Lazy Constants describes the common usage more clearly: the value is computed on demand and becomes a constant once computed.

| Version | JEP | Name / API | Status |
|---|---|---|---|
| JDK 25 | JEP 502 | `StableValue` in `java.lang` | First preview |
| JDK 26 | JEP 526 | `LazyConstant` in `java.lang` | Second preview |
| JDK 27 | JEP 531 | `LazyConstant` and lazy collections | Third preview |
| JDK 28 | JEP 547 | Lazy Constants | Targeted fourth preview; verify specific EA build |

Key migration points:

- JDK 25 uses **StableValue.of()** and **orElseSet()**, or **StableValue.supplier(...)**.
- JDK 26 switched to **LazyConstant.of(Supplier)** and **get()**.
- JDK 26 had **isInitialized()** and **orElse()**, but these methods are no longer in the JDK 27 API.
- JDK 27 uses **LazyConstant** as a **Supplier<T>**, and provides **List.ofLazy**, **Map.ofLazy**, and **Set.ofLazy** for datasets with a known domain.
- JDK 28 is not yet GA at the time of writing; JEP 547 is targeted as the fourth preview. Do not treat the feature as final.

**For new code targeting JDK 26/27, use LazyConstant.** The name `StableValue` is needed only when maintaining source exclusively for JDK 25.

## 4. How Does Lazy Constant Work?

A Lazy Constant is created via the **LazyConstant.of(computingFunction)** factory. When newly created, it has no contents. On the first call to **get()**:

1. One thread is selected to execute the computing function.
2. That thread computes and sets the contents.
3. Upon successful computation, the contents become immutable through the Lazy Constant.
4. Other waiting threads observe the same value.
5. Subsequent **get()** calls return the initialized contents.

```mermaid
flowchart TD
    A["Create LazyConstant.of(supplier)"] --> B["Uninitialized"]
    B --> C["First thread calls get()"]
    C --> D["Run computing function"]
    D --> E{"Computation succeeded?"}
    E -->|"Yes"| F["Write contents once"]
    F --> G["Safe publication"]
    G --> H["Subsequent get() calls use same contents"]
    E -->|"No"| I["Transition to error state per JDK 27 API"]
    I --> J["Subsequent get() calls report error"]
```

Example initializing a logger:

```java
import java.lang.LazyConstant;
import java.util.logging.Logger;

public final class OrderComponent {

    private final LazyConstant<Logger> logger =
            LazyConstant.of(
                    () -> Logger.getLogger(OrderComponent.class.getName())
            );

    public void process() {
        logger.get().info("Processing order");
    }
}
```

The **LazyConstant** object is created when **OrderComponent** is instantiated. The logger is retrieved only when **process()** actually needs it. If **process()** is never called, the computing function does not run.

### 4.1. Value Is Initialized at Most Once

If multiple threads concurrently call **get()** when the Lazy Constant is uninitialized, only one thread runs the computing function. The remaining threads wait for the result or wait for initialization to end abnormally.

This matters when the supplier has side effects such as reading and compiling a rule file, creating lookup tables, or building metadata. There is no need to hand-write double-checked locking for the same value.

### 4.2. Contents Are Safely Published

Computing and initializing a Lazy Constant has a happens-before relationship with reading the initialized contents. **final** fields inside the newly created object are safely published to reading threads.

This does not make every object inside immutable. If a Lazy Constant holds an **ArrayList**, that list can still be modified and requires its own thread-safety protection.

### 4.3. Supplier Runs on the Thread Calling `get()`

Lazy Constant does not create its own executor or background thread. The first thread calling **get()** is the thread that runs the computing function.

If the computing function takes 500 ms, the first request calling **get()** may have to wait 500 ms. Other concurrent requests may also wait for that initialization. Therefore, measure both startup and first-use latency.

## 5. Application 1: Rule Engine or Policy Table Used Only in Some Requests

This is a suitable case if:

- The rule engine is expensive to parse and compile.
- The rule set does not change during the process lifetime.
- Not every request invokes the engine.
- Initialization can run synchronously on demand.
- The engine is safe for concurrent use by multiple threads once created.

Example on JDK 27:

```java
import java.lang.LazyConstant;

public final class PricingRules {

    private static final LazyConstant<RuleEngine> ENGINE =
            LazyConstant.of(
                    () -> RuleEngine.loadAndCompile("/rules/pricing")
            );

    private PricingRules() {}

    public static RuleEngine engine() {
        return ENGINE.get();
    }
}
```

Requests that do not need rule-based pricing might never initialize the engine. When the first request needing the engine arrives, it triggers loading and compilation.

### 5.1. Do Not Use Lazy Constant for Rules Requiring Refresh

If rules change when an administrator updates configuration, Lazy Constant has no `reset` or content-replacement API. Once initialized, its contents cannot be swapped for a new value.

For rules needing refresh, use one of these patterns:

- An atomic reference pointing to an immutable rule snapshot; the publisher swaps the snapshot when a new version arrives.
- A cache with TTL or invalidation.
- A config service with versioning and refresh callbacks.
- A DI container with appropriate bean reload/recreation support.

Lazy Constant fits a snapshot immutable for the holder's lifetime, not a mutable configuration store.

## 6. Application 2: Expensive but Unchanging Reference Data

For example, an application has a currency table, region catalog, or parser metadata. Reading and validating the file can be costly, yet the data is reused many times.

```java
import java.lang.LazyConstant;
import java.util.Map;

public final class CurrencyCatalog {

    private static final LazyConstant<Map<String, CurrencyInfo>> CATALOG =
            LazyConstant.of(CurrencyCatalog::loadCatalog);

    private CurrencyCatalog() {}

    public static CurrencyInfo find(String code) {
        return CATALOG.get().get(code);
    }

    private static Map<String, CurrencyInfo> loadCatalog() {
        // Read file, validate schema, and build an immutable snapshot.
        return CatalogLoader.loadCurrencies();
    }
}
```

Here, create an immutable map before returning it. Lazy Constant holds a stable reference to that snapshot. If you return a modifiable map, the holder does not stop other code from modifying the map's contents.

### 6.1. When Should You Initialize Eagerly?

If every request needs **CurrencyCatalog**, lazy initialization may simply move load time from startup to the first request. If the application needs this data before readiness succeeds, initialize it during the startup lifecycle and check for errors before accepting traffic.

Laziness does not automatically make the computation faster. It defers the computation and retains the result once created.

## 7. Application 3: Dependency Graphs Between Components

Expensive components can depend on each other. For example, a pricing engine needs a currency catalog and a set of tax rules.

```java
import java.lang.LazyConstant;

public final class PricingComponents {

    private static final LazyConstant<CurrencyCatalog> CURRENCIES =
            LazyConstant.of(CurrencyCatalog::load);

    private static final LazyConstant<TaxRules> TAX_RULES =
            LazyConstant.of(TaxRules::load);

    private static final LazyConstant<PricingEngine> ENGINE =
            LazyConstant.of(
                    () -> new PricingEngine(
                            CURRENCIES.get(),
                            TAX_RULES.get()
                    )
            );

    private PricingComponents() {}

    public static PricingEngine engine() {
        return ENGINE.get();
    }
}
```

When **ENGINE.get()** is called, the engine is created. If the catalog or tax rules do not exist yet, those dependent Lazy Constants are initialized first.

```mermaid
flowchart TD
    A["PricingEngine LazyConstant"] --> B["CurrencyCatalog LazyConstant"]
    A --> C["TaxRules LazyConstant"]
    B --> D["Load currency snapshot"]
    C --> E["Load tax rules"]
    D --> F["Create PricingEngine"]
    E --> F
```

### 7.1. Avoid Dependency Cycles

If `A` needs `B` in its constructor and `B` calls **A.get()**, the dependency graph has a cycle. Lazy Constant detects recursive initialization and reports an error per the API contract.

Design dependencies unidirectionally. Extract shared parts into a foundational component, then let `A` and `B` depend on that foundational component rather than forming a circular dependency.

### 7.2. Note on Class Initialization

Using Lazy Constant inside static initializers can interact with class initialization order. If multiple classes have nested static dependencies, inspect the class initialization order and avoid reverse calls between classes while initializing.

## 8. Lazy Collections in JDK 27

When you have multiple independent values with a known input domain upfront, a single Lazy Constant may not suffice. JDK 27 provides lazy collection factories:

| API | Input Domain | How It Computes |
|---|---|---|
| **List.ofLazy(size, mapper)** | Indices `[0, size)` | `IntFunction` computes each element when accessed |
| **Map.ofLazy(keys, mapper)** | Fixed key set from start | `Function` computes value when key is accessed |
| **Set.ofLazy(candidates, predicate)** | Fixed candidate set from start | `Predicate` computes membership when needed |

These collections are unmodifiable. Each element, value, or membership status is computed at most once per successful index/key/candidate per the API contract; concurrent accesses wait for the result.

### 8.1. Lazy List: Creating an Index-Based Data Pool

Suppose an application has a pool of 16 independent parsers, though not every instance is used in every process:

```java
import java.util.List;

public final class ParserPool {

    private static final int SIZE = 16;

    private static final List<Parser> PARSERS =
            List.ofLazy(SIZE, index -> Parser.create(index));

    private ParserPool() {}

    public static Parser get(int index) {
        return PARSERS.get(index);
    }
}
```

Each index gets a parser created upon first access. The list does not permit adding, removing, or replacing elements. Use this approach only when pool size is fixed and parsers can live for the entire process lifetime.

Do not use thread ID indexing as a pool distribution strategy if thread count or thread lifetimes are unbounded. Use a connection pool or object pool with explicit borrow/return policies when distributing limited resources.

### 8.2. Lazy Map: Known Keys Upfront

Example computing metadata for a fixed set of country codes:

```java
import java.util.Map;
import java.util.Set;

public final class CountryMetadata {

    private static final Set<String> CODES =
            Set.of("VN", "SG", "JP", "AU", "DE");

    private static final Map<String, Metadata> VALUES =
            Map.ofLazy(CODES, CountryMetadata::load);

    private CountryMetadata() {}

    public static Metadata find(String code) {
        return VALUES.get(code);
    }

    private static Metadata load(String code) {
        return MetadataLoader.load(code);
    }
}
```

The map knows only the keys provided at creation time. If you need to add keys dynamically, this is not a general-purpose cache. Use a cache suited to a changing key space, with eviction and size limits.

### 8.3. Lazy Set: Determining Membership on Demand

Suppose there is a known set of configuration options, but determining whether each option is enabled requires reading multiple sources:

```java
import java.util.Set;

public final class EnabledOptions {

    private static final Set<String> CANDIDATES =
            Set.of("DRY_RUN", "VERBOSE", "STRICT", "AUDIT");

    private static final Set<String> ENABLED =
            Set.ofLazy(CANDIDATES, EnabledOptions::isEnabled);

    private EnabledOptions() {}

    public static boolean contains(String option) {
        return ENABLED.contains(option);
    }

    private static boolean isEnabled(String option) {
        return ConfigResolver.resolve(option);
    }
}
```

The predicate runs only when membership of a candidate is requested. The returned set is unmodifiable and can only contain candidates declared at creation time.

## 9. Measuring Before Switching to Lazy Initialization

The task calls for applying this after measurement. Do not convert every field to lazy simply because a new API exists.

Start with a repeatable baseline.

### 9.1. Metrics to Collect

| Metric | Question to Answer |
|---|---|
| Process startup time | How much does the component under review contribute to startup? |
| Time to readiness | How long until the application is ready to receive traffic? |
| First-use latency | How long does the first request needing that component take? |
| First-use p95/p99 | Are any requests severely delayed when multiple threads initialize together? |
| Steady-state latency | After initialization, are subsequent accesses fast enough? |
| CPU time | How much CPU does initialization consume? |
| Allocation bytes | How many objects does load/compile allocate? |
| Heap live set | How much memory does the component retain after creation? |
| GC activity | Does the component create significant allocation/GC pressure? |
| Feature adoption | How many processes actually use the component during their lifetime? |

### 9.2. Comparing Eager and Lazy

Run with the same binary logic, data, JDK, CPU quota, and heap limit:

- **Eager:** initialize the component during startup.
- **Lazy:** initialize on the first call to **get()**.

Record at least three groups of results:

1. Startup and readiness.
2. The first request/job calling the component.
3. Steady-state after the component has been initialized.

If you measure only startup, you might see the application get faster while overlooking increased first-request latency. If you measure only steady-state, you might overlook startup reduction benefits.

### 9.3. Repeating and Controlling Noise

- Use the same JDK vendor/build and the same JVM flags.
- Run a fresh process for each cold-start iteration.
- Use the same dataset and request scenario.
- Warm up unrelated parts before measuring steady-state.
- Alternate eager/lazy order across runs.
- Record median and p95/p99; do not draw conclusions from a single run.
- Use the same JFR configuration or separate instrumented runs from uninstrumented runs.

## 10. Using JFR and JMH for Verification

JFR helps observe startup, class loading, allocation, GC, and processing intervals. You can add a custom JFR event for component initialization to see timestamps and durations.

Custom event example:

```java
import jdk.jfr.Event;
import jdk.jfr.Label;

@Label("Rule Engine Initialization")
public class RuleEngineInitializationEvent extends Event {
    @Label("Rule Set")
    public String ruleSet;
}
```

Measure around the initialization operation:

```java
static RuleEngine loadRuleEngine() {
    var event = new RuleEngineInitializationEvent();
    event.ruleSet = "pricing";

    event.begin();
    try {
        return RuleEngine.loadAndCompile("/rules/pricing");
    } finally {
        event.end();
        event.commit();
    }
}
```

A JFR recording can help answer:

- At what time was the engine initialized?
- Which thread performed the initialization?
- Did initialization coincide with a spike in request latency?
- Was there an allocation or GC burst at the same time?

JMH is suited for measuring small access paths and data allocations. However, benchmarking **get()** after the Lazy Constant is initialized does not represent cold initialization. Separate fresh-initialization benchmarks from already-initialized access benchmarks; use macrobenchmarks for real startup and requests.

Do not conclude performance from a benchmark calling the same static Lazy Constant in a single fork. The JIT can optimize the access path after warmup and yield results markedly different from initial creation.

## 11. Determining the Adoption Threshold

A component is a good candidate for trying Lazy Constant when all of these signs hold:

- Measured initialization cost is significant.
- The component is not used in every process or every request.
- The result once created does not need refreshing during the holder's lifetime.
- The computing function can run synchronously on the first accessing thread.
- Threads can tolerate waiting during the initialization interval.
- The resulting object can be used safely after creation.
- No built-in eviction, timeout, or cancellation is required.

Decision table:

| Characteristic | Appropriate Choice |
|---|---|
| Immutable singleton, slow initialization, used only in some processes | Lazy Constant |
| Singleton always used right after startup | Eager initialization or controlled warmup |
| Metadata over a fixed key set | **Map.ofLazy** |
| Values by index in a fixed range | **List.ofLazy** |
| Membership over a fixed candidate set | **Set.ofLazy** |
| Dynamic-key cache needing TTL/eviction | Dedicated cache |
| Service needing close/dispose or refresh | DI container / lifecycle manager |
| Remote call with timeout/retry/cancellation | Dedicated client or async abstraction |
| Secret/config that can rotate | Config/secret provider with refresh |
| Per-request/user data | Compute per request or request-scoped cache |

## 12. Limitations You Must Understand Before Using

### 12.1. No Reset or Invalidation

After initialization, contents cannot be replaced or cleared via Lazy Constant. If data changes over time, you need a versioned snapshot model or a cache with invalidation.

### 12.2. No Timeout or Cancellation

**LazyConstant.get()** does not provide timeout or cancellation. If the computing function gets stuck, the first thread remains stuck and competing threads may wait indefinitely.

Thread interruption does not cancel initialization. **get()** does not clear the interrupt status and does not throw **InterruptedException** merely because the thread is interrupted.

### 12.3. Initialization Errors in JDK 27 Transition to Error State

In the JDK 27 API, if the computing function throws an unchecked exception or returns **null**, the Lazy Constant transitions to an error state. Subsequent accesses throw **NoSuchElementException**; the computing function does not automatically re-run.

Therefore:

- Do not use Lazy Constant for operations with transient errors needing automatic retries.
- Do not return **null**; use **Optional<T>** if business logic needs to represent absence.
- If retry/backoff is required, use an abstraction with an explicit retry state.
- Log initialization failures so operations can detect them.

This is a major difference from `StableValue` in JDK 25 and `LazyConstant` in JDK 26, where the exception contract differed. Do not assume retry behavior is identical across releases.

### 12.4. Contents Are Strongly Held and Not Automatically Released

Lazy Constant holds a strong reference to the created contents. As long as the holder remains reachable, the object is retained. This can cause unexpected memory retention if the value holds a large object graph.

Do not use it for data requiring eviction or time-based release.

### 12.5. Does Not Guarantee Deep Immutability of Contents

The holder does not change contents once set, yet the held object can be mutable. If multiple threads share a service or collection, that object must still have a thread-safe design.

### 12.6. Not `Serializable`

Lazy Constant is not a serializable type. Do not put the holder into DTOs, sessions, or persistent models expecting it to serialize automatically.

### 12.7. Avoid Synchronizing Directly on the Holder

The implementation may synchronize on the Lazy Constant itself. Do not use the holder as a monitor in **synchronized (lazyConstant)** and avoid lock graphs that could cause deadlocks.

## 13. Lazy Constant Does Not Replace Dependency Injection or Resource Lifecycle

A service may need to:

- Initialize connections or pools.
- Register shutdown hooks.
- Close files/sockets.
- Refresh certificates or tokens.
- Reconnect when a dependency recovers.
- Expose health checks and readiness state.

Lazy Constant only provides a value computed at most once. It does not manage lifecycle or resource disposal.

If using Spring or another DI container, prefer the container's lazy bean/provider mechanisms when the container must manage destroy methods, scopes, proxies, lifecycle callbacks, and readiness.

You can use Lazy Constant for an immutable engine or metadata inside a container-managed service, but do not wrap a connection pool or closeable service without a clear resource-closing plan.

## 14. JVM Optimization Path: Constant Folding

Once a Lazy Constant is initialized, its contents cannot change. Under certain conditions, the JVM can eliminate holder reads and directly use the observed value. This is a form of constant folding.

This eligibility depends on the reference path to the holder. With JDK 27, optimization can apply when there is a direct reference from a **static final** field or a chain of trusted fields such as **static final** fields, record fields, or final instance fields of a hidden class.

Example:

```java
private static final LazyConstant<LookupTable> TABLE =
        LazyConstant.of(LookupTable::load);
```

This is a favorable shape for the JVM to consider optimizing. However, constant folding is an optimization prerogative of the JVM, not a promise that every **get()** will be eliminated or every application will be faster.

Do not write code assuming the compiler will always replace **get()** with a literal. Measure with JFR/JMH and realistic workloads.

## 15. Migration from Java 25 `StableValue` to `LazyConstant`

The table below summarizes the key changes to know when migrating source code.

| JDK 25 Stable Values | JDK 26 Lazy Constants | JDK 27 Lazy Constants |
|---|---|---|
| **StableValue<T>** | **LazyConstant<T>** | **LazyConstant<T>** |
| **StableValue.supplier(supplier)** | **LazyConstant.of(supplier)** | **LazyConstant.of(supplier)** |
| **supplier.get()** | **lazyConstant.get()** | **lazyConstant.get()** |
| **StableValue.of()** + **orElseSet()** | No longer the same mutable holder model | No longer the same mutable holder model |
| **StableValue.intFunction()** | **List.ofLazy()** for index-based values | **List.ofLazy()** |
| **StableValue.function()** / **map()** | **Map.ofLazy()** | **Map.ofLazy()** |
| **StableValue.list()** | **List.ofLazy()** | **List.ofLazy()** |
| No **Set.ofLazy()** yet | No **Set.ofLazy()** yet | **Set.ofLazy()** |
| Supplier throws error: failed call propagates and holder stays unset | **get()** throws error and later calls can retry per JDK 26 API | Unchecked/`null` failure puts constant in error state |
| Preview | Preview | Preview |

### 15.1. Simple Mapping

Java 25:

```java
private static final Supplier<RuleEngine> ENGINE =
        StableValue.supplier(RuleEngine::load);

static RuleEngine engine() {
    return ENGINE.get();
}
```

JDK 27:

```java
private static final LazyConstant<RuleEngine> ENGINE =
        LazyConstant.of(RuleEngine::load);

static RuleEngine engine() {
    return ENGINE.get();
}
```

Both snippets share the same goal but belong to different releases' APIs. Do not import **StableValue** in new code targeting JDK 26/27.

### 15.2. JDK 26 APIs Should Not Be Carried Over As-Is to JDK 27

JDK 26 had **isInitialized()** and **orElse()**, but JDK 27 no longer has these two methods. Design code around calling **get()** where the value is needed, rather than checking status first and then retrieving the value.

Checking beforehand with **isInitialized()** and then calling **get()** can also create a race between the two operations. If you need status visibility for diagnostics, design separate metrics rather than using a check as a synchronization condition.

## 16. Preview Configuration for JDK 27

Lazy Constants in JDK 27 remain a preview API. Use the matching JDK 27 compiler and runtime:

```bash
javac --enable-preview --release 27 \
      -d out \
      src/main/java/example/RuleEngineHolder.java
```

Run:

```bash
java --enable-preview -cp out example.RuleEngineHolder
```

Do not compile JDK 27 preview APIs using the JDK 25 compiler. When upgrading the JDK, recompile the entire source with the target toolchain and check for API changes.

If testing JDK 28 Early Access, check the preview list for that exact build. JEP 547 is targeted to JDK 28 as the fourth preview; at the time of writing, JDK 28 is not yet GA and EA builds may not yet reflect JEP 547 in their preview list.

## 17. Pre-Production Checklist

- [ ] Measured startup and identified components genuinely causing slowdowns.
- [ ] Measured the percentage of processes/requests actually using the component.
- [ ] Measured first-use latency, p95, and p99.
- [ ] Compared eager and lazy on the same workload.
- [ ] Computing function returns a non-**null** value.
- [ ] Defined behavior when the computing function fails.
- [ ] No need for built-in timeout, cancellation, or retry.
- [ ] No dependency cycles.
- [ ] Contents can be retained for the holder's entire lifetime.
- [ ] Resulting object has appropriate thread safety.
- [ ] Resource-closing plan exists if the result manages resources.
- [ ] Holder is stored via a reference path suitable for JVM optimization.
- [ ] Verified preview API on the exact JDK vendor/build.
- [ ] Rollback plan to eager initialization exists if first-use latency or error rate rises.

## 18. Acceptance Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| SV-01 | Verify JDK version and preview API | Uses the exact `StableValue`/`LazyConstant` of the release |
| SV-02 | Create `LazyConstant` without calling **get()** | Computing function has not run |
| SV-03 | Call **get()** for the first time | Value is computed and returned |
| SV-04 | Call **get()** multiple times | Same contents are returned |
| SV-05 | Multiple threads call **get()** concurrently | Computing function runs only once on success |
| SV-06 | Verify safe publication | Reading threads see fully initialized object |
| SV-07 | Computing function returns **null** | Handled per JDK contract, `null` is not stored |
| SV-08 | Computing function throws unchecked exception | JDK 27 transitions to error state |
| SV-09 | Call again after initialization error on JDK 27 | Do not assume supplier automatically retries |
| SV-10 | Computing function calls back into same `LazyConstant` | Recursive initialization detected |
| SV-11 | Two Lazy Constants depend unidirectionally | Dependencies initialize in proper order |
| SV-12 | Create a dependency cycle | Recursive/cyclic initialization error detected |
| SV-13 | Use **List.ofLazy** with valid index | Each element computed on access |
| SV-14 | Use **Map.ofLazy** with declared key | Value computed when key is accessed |
| SV-15 | Use **Set.ofLazy** with declared candidate | Membership computed on demand |
| SV-16 | Access out-of-domain key/index | Handled per collection contract |
| SV-17 | Check mutable internal data | Dedicated thread-safety protection present |
| SV-18 | Check memory retention | Large graphs are not held unintentionally |
| SV-19 | Compare eager/lazy startup | Startup/readiness metrics collected |
| SV-20 | Compare first-use latency | Cost shifted to first request is not hidden |
| SV-21 | Compare steady-state | Post-initialization read path verified |
| SV-22 | Check services needing close/refresh | Appropriate lifecycle manager used |
| SV-23 | Compare JDK 25 → 26 → 27 | Updated API names, factories, and exception semantics |
| SV-24 | Check JDK 28 Early Access | Confirmed JEP 547 in the specific build's preview list |

## 19. Comprehensive Hands-on Exercises

### Exercise A — Measuring a Slow-Initializing Rule Engine

Create **RuleEngine.loadAndCompile()** reading a fixed rule set.

1. Run an eager initialization baseline.
2. Record startup, readiness, and rule compile time.
3. Switch to **LazyConstant**.
4. Record startup and first-use latency.
5. Send the same workload through both configurations.
6. Compare p50/p95/p99, CPU, allocation, and heap live set.

**Deliverable:** benchmark table, shareable JFR recording, and a justified eager/lazy decision.

### Exercise B — Testing Initialization Contention

1. Create a Lazy Constant whose computing function takes a deterministic amount of time.
2. Have multiple threads call **get()** concurrently.
3. Count how many times the computing function runs.
4. Record wait times of the first thread and remaining threads.
5. Verify only one initialization succeeds.

**Deliverable:** concurrency test and computation count results.

### Exercise C — Testing the Error State

1. Create a computing function that throws an unchecked exception.
2. Call **get()** for the first time.
3. Call **get()** again and record the exception.
4. Compare with JDK 25 `StableValue` and JDK 26 `LazyConstant` behavior.
5. Design a separate retry approach if business logic needs retries.

**Deliverable:** failure tests and retry mechanism decision.

### Exercise D — Lazy Map for a Fixed Key Set

Create a known set of country codes or document types. Use **Map.ofLazy** to load metadata by key on demand. Test:

- Valid keys.
- Keys outside the initial set.
- Multiple threads accessing the same key concurrently.
- Mapper returning `null` or throwing an error.
- Dataset size and memory retention.

**Deliverable:** sample code and test matrix.

### Exercise E — Rollout Decision

Write a proposal recommending whether to use Lazy Constant for each component. Each proposal must record:

- Measured initialization cost.
- Component usage rate.
- How much startup decreases.
- How much first-use latency increases.
- Steady-state cost.
- Error and retry behavior.
- Lifecycle, memory retention, and rollback plan.

## 20. Self-Assessment Questions

1. What was Stable Values in JDK 25 renamed to starting in JDK 26?
2. Why can a Lazy Constant be both lazy and optimizable by the JVM as a constant?
3. How do **LazyConstant.of()** and **get()** differ in when the value is computed?
4. What happens when multiple threads call **get()** concurrently?
5. Why does Lazy Constant not automatically cancel computation when a thread is interrupted?
6. Why can a blocking computing function cause other threads to wait a long time?
7. How does JDK 27 handle unchecked exceptions inside a computing function?
8. Why should Lazy Constant not be used for data needing refresh?
9. How do **List.ofLazy**, **Map.ofLazy**, and **Set.ofLazy** differ in input domains?
10. Why is **Map.ofLazy** not a general-purpose cache for dynamic keys?
11. Why does an immutable holder not make the held object immutable?
12. Why must first-use latency be measured alongside startup time?
13. When should eager initialization be used?
14. When should a DI provider or lifecycle manager be used?
15. Why must dependency cycles be avoided?
16. What conditions give the JVM an opportunity for constant folding?
17. Which JDK 26 methods were removed in JDK 27?
18. What is the status of JEP 547 on the JDK 28 roadmap at the time of writing?

**Completion criteria:** You identify a component with significant initialization cost using metrics, apply **LazyConstant** or a lazy collection to the proper data domain, test concurrency and initialization failures, and demonstrate benefits via startup, first-use latency, steady-state, and memory measurements. You also accurately distinguish Java 25's `StableValue` API from Lazy Constants in newer JDKs.

## 21. Official References

- [OpenJDK JEP 502 — Stable Values (JDK 25)](https://openjdk.org/jeps/502)
- [Oracle Java SE 25 — StableValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StableValue.html)
- [Oracle Java SE 25 — Stable Values in Core Libraries](https://docs.oracle.com/en/java/javase/25/core/lazy-constants.html)
- [OpenJDK JEP 526 — Lazy Constants (Second Preview, JDK 26)](https://openjdk.org/jeps/526)
- [Oracle Java SE 26 — LazyConstant API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Oracle Java SE 26 — Lazy Constants in Core Libraries](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [OpenJDK JEP 531 — Lazy Constants (Third Preview, JDK 27)](https://openjdk.org/jeps/531)
- [Oracle Java SE 27 — LazyConstant API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [Oracle Java SE 27 — Lazy Constants in Core Libraries](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html)
- [Oracle Java SE 27 — List API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html)
- [Oracle Java SE 27 — Map API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html)
- [Oracle Java SE 27 — Set API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html)
- [Inside.java — JEP 547: Lazy Constants (Fourth Preview) targeted to JDK 28](https://inside.java/2026/11/20/jep547-target-jdk28/)
- [Oracle Java SE 28 Early Access — Preview API List](https://download.java.net/java/early_access/jdk28/docs/api/preview-list.html)

**Key Takeaway:** Switch a component to lazy only after measuring startup, first-use latency, and usage rate. For new code on JDK 26/27, use **LazyConstant** and lazy collections; **StableValue** is the preview API name specific to JDK 25. Lazy Constant guarantees single initialization and value retention, but does not provide retries, timeouts, cancellation, refresh, or resource lifecycles. Choose it for immutable data with a clear lifetime and prove its benefits with real application benchmarks.
