# Measuring Cache Impact on Dynamically Generated Class Lifecycle in Java

## 1. The Practical Problem and What to Observe

A framework may generate Java classes **at runtime** for proxies, data mappers, bytecode generation, or interface implementations. Generating classes is only half the story: if an application cache keeps holding `Class<?>`, proxy instances, or a `ClassLoader` via **strong references**, those classes can remain alive long after the business operation has finished. In applications that create many loaders and classes per version, plugin, or tenant, retaining the wrong references can cause JVM class metadata (such as **Metaspace** on HotSpot) to grow over time.

This exercise shows how to **measure the impact of caching strategies** on the reclaimability of dynamically generated classes. We use `java.lang.reflect.Proxy.newProxyInstance(...)`, an API supported in modern Java, to generate a proxy class belonging to a separate `ClassLoader` per test sample. We then compare three cases:

1. **Weak value:** the cache holds `WeakReference<Class<?>>`, avoiding pinning the class or loader alive.
2. **Strong value:** a static cache holds `Class<?>` directly, keeping the associated loader reachable.
3. **Weak key with strong value:** `WeakHashMap<ClassLoader, Class<?>>`; although the key is weak, the value references that same loader via `Class<?>`, so the cache can still keep the loader alive.

The goal is to observe the difference between **still strongly referenced**, **eligible for GC collection**, and **confirmed class unloading**, rather than comparing a single memory number.

**Important limitation:** GC has no guaranteed deadline. `System.gc()` only suggests collection to the JVM; failing to see classes unload in a single run does not by itself prove a memory leak. Combine reference-graph analysis, repeated observations, class-unloading logs, and tests on the exact JDK and GC in use.

## 2. Distinguishing Objects, Classes, and ClassLoaders

| Object / Concept | Role in Lifecycle | What Is Worth Measuring |
| --- | --- | --- |
| Proxy `Object` | Instance of the dynamically generated class | While an instance is reachable, its class must remain usable. |
| `Class<?>` | Runtime representation of the class definition | Linked to its defining `ClassLoader`; holding `Class<?>` can keep the loader alive. |
| `ClassLoader` | Defines/loads a group of regular classes | For regular classes, unloading is typically tied to reclaiming the defining loader. |
| Cache (`Map`, registry, singleton) | Holds references to classes, loaders, instances, `Method`, `Constructor`, `MethodHandle`, etc. | A single entry can extend the lifetime of an entire loader and all classes it defined. |
| GC root | Starting point of strong reference paths: statics, stacks, threads, JNI, etc. | If a strong reference path exists from a root to a loader, that loader cannot be collected. |
| Metaspace (HotSpot) | Off-heap area storing class metadata | Can grow when many classes/loaders stay alive; not a 1:1 metric with class count. |

Reference graph in the strong-cache example:

```text
GC root
  |
  v
DynamicClassCacheLab.STRONG_CACHE (static Map)
  |
  v
Generated proxy Class<?>
  |
  v
Dedicated ClassLoader (defining loader)
  |
  v
Classes/metadata tied to that loader
```

Merely setting a local variable `loader = null` **does not break** the reference path through the cache. Conversely, when the cache holds no strong reference and no other thread, instance, handle, or registry retains the loader, GC **can** collect the loader and unload the regular classes it defined.

### Not All Dynamically Generated Classes Are the Same Kind

- **Regular proxy classes** produced by `Proxy.newProxyInstance(...)` are defined by the loader passed to the API. These are the objects we measure here.
- **Regular classes** defined by bytecode generators via `ClassLoader.defineClass(...)` must likewise be analyzed through their loader and class references.
- **Hidden classes** created with `MethodHandles.Lookup.defineHiddenClass(...)` follow special rules: by default, a hidden class can be unloaded even while its defining loader remains reachable; with `Lookup.ClassOption.STRONG`, its lifecycle is more tightly coupled to the loader. Do not take results from a regular proxy experiment and claim they apply identically to all hidden classes. Hidden classes are a current API introduced in JDK 15, not an internal trick to avoid.

## 3. Separating Two Concepts of a "Weak Cache"

`WeakReference<T>` holds only a **weak reference** to object `T`; if no strong reference path remains, GC may clear the weak reference. `ref.get()` then returns `null`, and a `ReferenceQueue` can receive notification of the cleared reference. A weak cache must tolerate **cache misses** and recompute values.

`WeakHashMap<K,V>` holds **weak keys** but **strong values**. This is a common pitfall:

```java
Map<ClassLoader, Class<?>> cache = new WeakHashMap<>();
cache.put(loader, generatedClass);
```

This snippet is illustrative, not a complete program. Because `generatedClass.getClassLoader()` returns `loader`, the value retains a strong reference back to the key. `WeakHashMap` does not break that cycle; the official Javadoc warns that values referencing keys directly or indirectly prevent keys from being collected.

Visualizing the cycle:

```text
GC root -> WeakHashMap -> value (Class<?>) -> ClassLoader (key)
                         \_________________________|
```

Weak keys help only when **no other strong path** reaches the key. When caching metadata for plugins or runtime classes, check both **key and value**, as well as chains running through classes, loaders, methods, instances, or thread context class loaders.

## 4. Experiment Contract: Holding All Other Conditions Constant

We create **24 separate loaders**, each defining **one proxy class** implementing `Runnable` (a standard, clear interface). All are generated via `Proxy.newProxyInstance`; only the caching strategy varies.

| Item | Configuration |
| --- | --- |
| Samples per mode | `24` loaders and their corresponding proxy classes. |
| Proxy interface | `Runnable.class`, provided by standard Java. |
| Loader | A fresh `ClassLoader` with `ClassLoader.getPlatformClassLoader()` as parent per sample. |
| Cache scope | Three independent static maps in the program. |
| Reachability probe | `WeakReference<ClassLoader>` per loader; **only** weak references are kept as probes. |
| Before-clear observation | Call `System.gc()` several times and count probes where `get() == null`. |
| After-clear observation | Clear the strong/weak/trap caches and repeat to observe the change once roots are dropped. |
| Class-unloading evidence | Run with `-Xlog:class+unload=info` on HotSpot and correlate timestamps and proxy names. |

All `WeakReference<ClassLoader>` probes are kept in a `List` so the probes themselves are not GC'd before observation. They **do not** keep the loaders alive.

From a single run, you can compute:

\[
\text{Observed loader GC rate}=\frac{\text{cleared WeakReferences}}{\text{created loaders}}\times100\%.
\]

This measures **loader reachability**. To confirm **class unloading**, add JVM logs or class-unloading counters; do not relabel this metric as "unloaded classes" without direct evidence.

## 5. Complete Java 17+ Code: Three Caching Strategies

Save the entire listing below as **`DynamicClassCacheLab.java`**. The code uses only Java SE, requires no frameworks or external libraries, and avoids the deprecated `Proxy.getProxyClass(...)` API.

```java
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.WeakHashMap;

public final class DynamicClassCacheLab {
    enum Mode {
        WEAK_VALUE,
        STRONG_VALUE,
        WEAK_KEY_STRONG_VALUE
    }

    private static final Map<Integer, Class<?>> STRONG_CACHE =
            new HashMap<>();

    private static final Map<Integer, WeakReference<Class<?>>> WEAK_CACHE =
            new HashMap<>();

    private static final Map<ClassLoader, Class<?>> WEAK_KEY_TRAP =
            new WeakHashMap<>();

    private static WeakReference<ClassLoader> makeProxyAndCache(
            int id,
            Mode mode,
            ReferenceQueue<ClassLoader> queue) {

        ClassLoader loader =
                new ClassLoader(ClassLoader.getPlatformClassLoader()) {};

        Object proxy = Proxy.newProxyInstance(
                loader,
                new Class<?>[] { Runnable.class },
                (instance, method, arguments) -> null);

        Class<?> generatedClass = proxy.getClass();

        if (generatedClass.getClassLoader() != loader) {
            throw new AssertionError("Proxy used unexpected ClassLoader");
        }

        switch (mode) {
            case STRONG_VALUE ->
                    STRONG_CACHE.put(id, generatedClass);

            case WEAK_VALUE ->
                    WEAK_CACHE.put(id, new WeakReference<>(generatedClass));

            case WEAK_KEY_STRONG_VALUE ->
                    WEAK_KEY_TRAP.put(loader, generatedClass);
        }

        return new WeakReference<>(loader, queue);
    }

    private static void requestCollection() throws InterruptedException {
        for (int i = 0; i < 8; i++) {
            System.gc();
            Thread.sleep(50);
        }
    }

    private static int clearedCount(
            List<WeakReference<ClassLoader>> probes) {

        int count = 0;
        for (WeakReference<ClassLoader> reference : probes) {
            if (reference.get() == null) {
                count++;
            }
        }
        return count;
    }

    private static void run(Mode mode) throws InterruptedException {
        final int total = 24;
        ReferenceQueue<ClassLoader> queue = new ReferenceQueue<>();
        List<WeakReference<ClassLoader>> probes = new ArrayList<>();

        for (int id = 0; id < total; id++) {
            probes.add(makeProxyAndCache(id, mode, queue));
        }

        requestCollection();
        int beforeClear = clearedCount(probes);

        STRONG_CACHE.clear();
        WEAK_CACHE.clear();
        WEAK_KEY_TRAP.clear();

        requestCollection();
        int afterClear = clearedCount(probes);

        int enqueued = 0;
        while (queue.poll() != null) {
            enqueued++;
        }

        System.out.printf(
                "%s: beforeClear=%d/%d, afterClear=%d/%d, enqueued=%d%n",
                mode, beforeClear, total, afterClear, total, enqueued);
    }

    public static void main(String[] args) throws InterruptedException {
        if (args.length == 0) {
            for (Mode mode : Mode.values()) {
                run(mode);
            }
        } else if (args.length == 1) {
            run(Mode.valueOf(args[0]));
        } else {
            throw new IllegalArgumentException(
                    "Usage: java DynamicClassCacheLab [MODE]");
        }
    }
}
```

### Why Is the Code Structured This Way?

1. `makeProxyAndCache` is a **separate method**. Once it returns, the local variables `loader`, `proxy`, and `generatedClass` leave scope so the test does not accidentally pin a loader via stack locals during GC.
2. Creating a **new loader each time** avoids Java's internal cache returning the same proxy class for the same interface list and loader. We want **24 distinct class/loader groups**, not 24 instances of one class.
3. `Proxy.newProxyInstance` defines the proxy class inside the supplied `loader`. Checking `generatedClass.getClassLoader() == loader` validates the core assumption.
4. `Runnable.class` comes from standard Java, so custom loaders resolve the interface through parent delegation. The lambda invocation handler exists solely to construct the proxy; the exercise never calls `run()`, so the handler has no side effects.
5. Static maps persist across the measurement phase. Before `clear`, **strong** and **weak-key trap** modes retain roots to the classes/loaders; weak-value does not maintain that root.
6. `ReferenceQueue` is supplementary evidence. The enqueued count at a given instant does not have to match the count with `get() == null`, because enqueuing and observation are not strictly synchronous.
7. `clear()` runs **after the first measurement**. The second measurement demonstrates that once strong references are dropped, the JVM can reclaim the loaders previously pinned by the cache.
8. `System.gc()` + `Thread.sleep(50)` creates a **bounded observation opportunity in the lab**; never use explicit GC nudging as a production memory-management strategy.

The maps are accessed only from the main thread here. `HashMap` and `WeakHashMap` provide no thread safety; moving caches to multithreaded applications requires appropriate synchronization or concurrent caching.

## 6. Compiling, Running, and Interpreting Stdout

Compile with a JDK supporting `--release 17` (e.g., JDK 17, 21, 24):

```bash
javac --release 17 -encoding UTF-8 DynamicClassCacheLab.java
```

Run all three scenarios in the same JVM:

```bash
java DynamicClassCacheLab
```

Or run each mode in a **separate JVM** to avoid cross-run interference:

```bash
java DynamicClassCacheLab WEAK_VALUE
java DynamicClassCacheLab STRONG_VALUE
java DynamicClassCacheLab WEAK_KEY_STRONG_VALUE
```

A test run on **OpenJDK 24.0.2** with the corresponding experiment logic observed:

```text
WEAK_VALUE: beforeClear=24/24, afterClear=24/24, enqueued=24
STRONG_VALUE: beforeClear=0/24, afterClear=24/24, enqueued=24
WEAK_KEY_STRONG_VALUE: beforeClear=0/24, afterClear=24/24, enqueued=24
```

These are **illustrative numbers from a single run**, not guaranteed stdout. Exact counts can vary across JDKs, GCs, and OSes, or if the JVM chooses not to collect during the experiment window.

Meaning of each mode:

| Mode | Before Clearing Cache | After Clearing Cache |
| --- | --- | --- |
| `WEAK_VALUE` | Many loaders can be collected because the cache does not strongly hold classes. | Typically little change if loaders were already collected. |
| `STRONG_VALUE` | `Class<?>` values in the static map hold strong paths to defining loaders, so entries' loaders remain alive. | Once entries are removed, GC can reclaim loaders if no other roots exist. |
| `WEAK_KEY_STRONG_VALUE` | Weak keys **fail to save** the cache because strong `Class<?>` values reference back to the loader keys. | `clear()` severs the reference path; loaders become eligible for collection in subsequent cycles. |

**Proper interpretation:** `beforeClear=0/24` in the strong cache shows that all 24 loaders **remained reachable** during the test. `afterClear=24/24` shows that 24 weak references to loaders were cleared; to conclude that the JVM unloaded the corresponding proxy classes, corroborate with actual class-unloading evidence.

If repeated runs in weak mode fail to collect all 24 loaders, record `clearedCount` along with JDK/GC and run conditions; do not mark the code broken merely because `System.gc()` did not trigger a suitable cycle.

## 7. Confirming Class Unloading with JVM Logs

On **HotSpot** (including common OpenJDK HotSpot builds), unified logging option `-Xlog:class+unload=info` records class unloading events. Run each scenario individually to observe it:

```bash
java -Xlog:class+unload=info DynamicClassCacheLab WEAK_VALUE
java -Xlog:class+unload=info DynamicClassCacheLab STRONG_VALUE
java -Xlog:class+unload=info DynamicClassCacheLab WEAK_KEY_STRONG_VALUE
```

When a proxy class unloads, log lines look similar to:

```text
[0.000s][info][class,unload] unloading class jdk.proxy...$Proxy... ...
```

This is an **illustrative format**, not exact fixed stdout; timestamps, package/module names, and formatting can vary across JDKs. Never assert on fixed internal proxy class names.

How to analyze:
- In `WEAK_VALUE`, unload events can appear **before** the cache is cleared.
- In `STRONG_VALUE` and `WEAK_KEY_STRONG_VALUE`, proxy classes held by the static map are ineligible for unloading before `clear`; once the cache is cleared, the JVM can unload them.
- Seeing no unload lines during a short run is insufficient to conclude a leak: GC may not have performed class unloading within the observation window; check the collector, flags, and extend the measurement window cleanly.

You can check whether your JVM supports that logging tag with:

```bash
java -Xlog:help
```

`-Xlog:class+unload=info` is a **HotSpot JVM** option, not a Java SE specification guarantee across every virtual machine. On other JVMs, consult that VM's documentation for class-loading/unloading logging.

### Adding a Java Management API Counter

For a coarse overall counter, `ClassLoadingMXBean` reports how many classes have unloaded since JVM startup:

```java
var classLoading = java.lang.management.ManagementFactory
        .getClassLoadingMXBean();
long before = classLoading.getUnloadedClassCount();

// Run a controlled measurement phase, then read the counter again.

long after = classLoading.getUnloadedClassCount();
System.out.println("Unloaded classes delta: " + (after - before));
```

This is a **snippet to integrate into a measurement program**, not a standalone file; place the reads immediately before and after the target phase. The counter is **JVM-wide** and may include other unloaded classes besides the 24 proxies. Do not assume `delta == 24`; attribute causes using class-unload logs, `ClassLoader` identity, and an isolated test environment.

## 8. Measuring Memory in Context: Heap vs. Metaspace

On HotSpot, `Class<?>` objects, maps, and loaders interact with the Java heap, whereas class metadata resides in Metaspace/Compressed Class Space depending on configuration. Retaining many loaders keeps metadata alive, yet:

- **Used Metaspace** does not drop instantaneously every time a reference is cleared.
- **Committed Metaspace** may shrink later than used memory depending on allocator and GC behavior. Memory not yet returned to the OS does not prove classes are still live.
- **Heap usage** can drop while class metadata remains retained, or vice versa.
- **Unloaded class count** is a JVM-wide total; it does not translate linearly to MB saved without before/after measurements under steady load.

In modern testing, track **several signals together**:
1. Cleared loader probe count (`WeakReference<ClassLoader>`).
2. Class-unloading events from `-Xlog:class+unload=info`.
3. `ClassLoadingMXBean.getLoadedClassCount()` and `getUnloadedClassCount()` before/after.
4. Metaspace and heap in a profiler/JFR/metrics tool appropriate for the runtime.
5. Cache size, live key/value counts, loader creation rate, and new classes per unit time.

If using `jcmd`, verify which diagnostic commands exist on that JVM (`jcmd <pid> help`) and use them only in permitted environments. Some commands or profiling modes add significant overhead or perturb GC, so document measurement conditions.

Do not blindly enable legacy GC or Metaspace flags just to "match old articles": use unified logging and management/profiling APIs supported on the target JDK.

## 9. Designing Fair and Reproducible Experiments

To make a "cache pins classes" conclusion trustworthy, control variables that skew outcomes:

**Class and loader count.** Reusing one `ClassLoader` across 24 `Proxy.newProxyInstance` calls for the same interface may cause the API to reuse the same proxy class. That would no longer test 24 independent class/loader groups.

**GC and observation timing.** `System.gc()` is advisory; `-XX:+DisableExplicitGC` or a different collector can alter outcomes. Run multiple iterations in separate JVMs, record durations, and summarize distributions. Never write CI assertions requiring "GC must reclaim N objects within 100 ms".

**Local variable liveness.** If `Class<?>`, `Object proxy`, or `ClassLoader` remains in a stack frame active during GC, objects may stay reachable. Isolate creation in a helper method and measure after it returns, as shown. JIT liveness optimizations can also shift exact reachability boundaries.

**Thread context class loader.** Frameworks sometimes set `Thread.currentThread().setContextClassLoader(...)`. Failing to restore the previous loader before returning a thread to a pool can pin a plugin loader even after clearing the main cache. Always save and restore the prior value according to thread contracts.

**Unremoved registrations.** Listeners, schedulers, `ThreadLocal`s, MBeans, executors, logger registries, callbacks, and global registries can retain classes/loaders/instances. Testing a single map isolates one retention path and does not cover every leak path in production.

**Libraries, JVM, and tooling.** Proxy implementations, OSes, class-unloading policies, and GCs vary across JDKs/vendors. When comparing, keep artifact versions, heap/GC flags, sample counts, load, and environment constant; vary one factor at a time.

**Measuring after `clear`.** Clearing a cache merely makes objects **eligible for reclamation**; it does not trigger synchronous unloading. `WeakReference` does not close external resources (file descriptors, threads, sockets); those require explicit lifecycle management.

## 10. Choosing Strong Caches, Weak Caches, or Scoped Caches

Strong caching is **not automatically a bug**. When classes are used throughout the application's lifetime and the key set is bounded, strong caching avoids repeated class generation and reflection overhead. Risk arises when keys/loaders grow unboundedly or the cache outlives the plugin, tenant, reload cycle, or module it serves.

| Need | Sound Design | What to Verify |
| --- | --- | --- |
| Class metadata tied to fixed application lifetime | Strong cache with bounded keys and eviction/cleanup as needed | Class set is bounded; new loaders do not accumulate endlessly. |
| Per-plugin / hot-reload cache | Plugin-scoped cache; clear entirely on plugin unload; detach threads/listeners/registries | Old loaders become unreachable after teardown. |
| Recomputable values not needing long retention | Weak values or reclaimable cache handling cache misses | Correctness when values vanish; concurrency during recomputation. |
| Metadata attached directly to `Class<?>` | Consider `ClassValue<T>` where suitable for per-class metadata | No external static registry pins the class/loader and no unintended cycles exist. |
| Weak keys | Use only if values do **not** retain keys directly or indirectly | Audit reverse key references via values, methods, classes, and loaders. |
| Multithreaded caches | Concurrent cache with eviction, upper bounds, and clear lifecycle | Races during class generation and eviction; no out-of-scope retention. |

**`WeakReference` is not a universal "anti-leak fix".** If something else still holds `Class<?>` strongly, a weak reference changes nothing. Conversely, using weak values blindly can cause immediate collection right after creation, driving high cache-miss rates and class-generation churn. Balance cache lifetime against performance and correctness requirements.

### A Practical Workflow for Fixing ClassLoader Leaks

1. Identify which loader accumulates per reload or plugin activation, and when it should have been freed.
2. Capture a heap dump or reference graph and trace **GC root paths** to the old loader.
3. Inspect static maps, `Class<?>`, reflection handles, thread/context loaders, registries, and executors.
4. Establish cleanup lifecycles or fix cache keys/values per requirements. Never rely on adding `System.gc()`.
5. Compare before/after fixes using load/unload logs, loader weak probes, class counts, and memory profiles.
6. Repeat across multiple plugin reload cycles under representative load; base conclusions on trends and evidence rather than one GC cycle.

## 11. Common Misconceptions When Interpreting Results

| Misleading or Incomplete Claim | More Accurate Analysis |
| --- | --- |
| "I set `proxy = null`, so the class must unload right away." | A cache may still hold `Class<?>`, and GC does not unload synchronously. |
| "Using `WeakHashMap` guarantees keys will be GC'd." | Strong values can reference keys via classes/loaders and keep keys alive. |
| "Cleared `WeakReference` means exactly N classes unloaded." | It proves only that referents were cleared; confirm class unloading via logs/metrics. |
| "Metaspace hasn't shrunk, so there's a class leak." | Committed memory and allocator behavior do not map 1:1 to live class counts. |
| "No class-unload log after 1 second means the JVM never unloads." | GC timing, collector choice, log settings, and reachability affect visibility. |
| "Proxy classes behave identically to hidden classes." | Hidden classes have distinct unloading rules depending on `ClassOption.STRONG`; this lab tests regular proxy classes. |
| "Every strong cache is wrong." | Bounded, properly scoped caches are sound; the real issue is mismatched lifetime and missing eviction. |
| "Calling `URLClassLoader.close()` guarantees its classes unload." | `close()` releases loader-managed resources, not external strong references to the loader/classes. |

## 12. Extended Exercises

1. Explain why `STRONG_CACHE.put(id, generatedClass)` can retain `ClassLoader` even though the `loader` local variable existed only inside a short method.
2. Run `WEAK_VALUE`, `STRONG_VALUE`, and `WEAK_KEY_STRONG_VALUE` in **three separate JVMs** with `-Xlog:class+unload=info`. Compare when unloading occurs relative to `clear()`. Note any unobserved cases.
3. Try increasing `total` from `24` to `100` in a test environment with sufficient resources. Do loader weak-ref results and Metaspace behave consistently across runs?
4. Why aren't weak keys in `WeakHashMap<ClassLoader, Class<?>>` sufficient to reclaim keys? Draw the reference graph from the static map to the key.
5. If a framework caches a `MethodHandle` or `Method` instead of `Class<?>`, why must you still investigate reference paths to the declaring class/loader?
6. During repeated plugin reloads, what evidence distinguishes a real memory leak from GC delay or committed Metaspace not yet returned to the OS?
7. How do unloading expectations differ between a default hidden class and one defined with `ClassOption.STRONG`?
8. Propose a caching policy for an application with runtime plugins: how caches are created, used, invalidated, cleared, and verified so old loaders can be reclaimed.

## 13. Official Documentation and API Versions

- [Oracle Java API — `Proxy.newProxyInstance` (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/Proxy.html): creating runtime proxy classes and choosing the defining loader.
- [Oracle Java API — `ClassLoader` (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ClassLoader.html): relationship between classes and defining loaders.
- [Oracle Java API — `WeakReference` (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ref/WeakReference.html): weak reachability and reference clearing.
- [Oracle Java API — `ReferenceQueue` (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ref/ReferenceQueue.html): observing references enqueued by GC.
- [Oracle Java API — `WeakHashMap` (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/WeakHashMap.html): warning on values retaining keys.
- [Oracle Java API — `ClassLoadingMXBean` (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html): loaded/unloaded class counters.
- [Oracle Java Tool Specification — `java -Xlog` (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): class-loading/unloading logging on HotSpot.
- [Oracle Java API — `MethodHandles.Lookup.ClassOption` (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): `STRONG` and hidden class lifecycle.
- [OpenJDK JEP 371 — Hidden Classes (JDK 15)](https://openjdk.org/jeps/371): motivation and hidden class model.

**Key takeaway:** When a cache holds `Class<?>`, `Method`, instances, or loaders via strong references, it can extend the lifetime of **an entire group of dynamically generated classes**. To measure properly, trace **strong reference paths**, use weak probes for loaders, correlate with **class-unloading logs**, compare **before/after cache clearing**, and draw conclusions only within the limits of the actual JDK and GC.
