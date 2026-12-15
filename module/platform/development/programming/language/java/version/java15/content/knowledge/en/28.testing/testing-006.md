# Class Lifecycle, Caches, and Resource-Retaining References in Java Testing

This lesson belongs to the **Testing** topic. The goal is to recognize why data, classes, class loaders, threads, or resources can still persist after a test finishes; locate the exact **live reference path**; and design verifiable cleanup. The techniques apply to modern Java (for example, Java 17+; the foundational JVM concepts are also relevant when maintaining Java 15 projects). The focus is on current APIs, especially JUnit Jupiter, `AutoCloseable`, `ThreadLocal`, `ClassValue`, reference types, and JVM diagnostic tools.

## 1. Distinguishing the Lifecycles of Classes, Objects, Tests, and Resources

A Java object, a loaded class, a test instance, and an OS resource **do not share the same termination point**:

| Managed item | When created | When can it be released? | Common misconception |
| --- | --- | --- | --- |
| Heap object | `new`/factory/deserialization | When no reference path keeps it reachable from GC roots | A local variable going out of scope does not prove the object was collected |
| `Class<?>` and class definition | JVM loads the class via its *defining class loader* | A class may be unloaded when its defining loader becomes eligible for collection and the JVM decides to unload | A test finishing does not automatically unload classes |
| `static` state | During class initialization and as code updates it | Normally lives as long as the class/loader; can be reset explicitly | Creating a new test instance does not reset `static` fields |
| JUnit test instance | By default, created per test method | After the test and once the framework drops references to it | `@TestInstance(PER_CLASS)` shares the instance longer |
| Cache | Upon put/compute/load | According to size, TTL, explicit invalidation, or owner lifetime | An unbounded cache can become a leak |
| `ThreadLocal` value | When `set` is called on a thread | When `remove` is called or when the thread exits (if no other retaining path exists) | Pool worker threads outlive many tests/tasks |
| Stream, socket, file, executor, listener | When opened/registered/started | When the corresponding `close`/`shutdown`/`unregister` completes and the resource is actually released | GC does not replace API-contract cleanup |

A **resource leak** does not necessarily manifest only as an `OutOfMemoryError`: a connection, descriptor, thread pool, listener, or large object may stay retained longer than intended even while the application keeps running. Conversely, a cache **intentionally retaining bounded data** is not necessarily a leak. To conclude accurately, you must know the ownership policy, expected lifetime, and reference path.

## 2. Class Lifecycle: Load → Link → Initialize → Use → Potentially Unload

### 2.1. The First Three Steps of a Class

According to the Java Language Specification, the JVM performs:

1. **Loading:** locates bytecode by binary name and loader, creating the runtime representation. The same name `com.example.Foo` loaded by **two different defining class loaders** can be two distinct types.
2. **Linking:** verifies bytecode; prepares `static` fields with default values; resolves symbolic references as appropriate.
3. **Initialization:** runs static field initializers and `static { ... }` blocks per JVM rules (typically on *active use*: creating an instance, calling a static method, reading/writing a non-compile-time-constant static field). Initialization of a class runs at most once **per class definition within a class loader** when successful.

`Class.forName(name, false, loader)` can load a class **without requesting initialization**. `ClassLoader#loadClass` is also not a guarantee that initializers will run. Distinguish **class loaded** from **class initialized** when debugging tests, plugins, or `ExceptionInInitializerError` failures.

Standalone example, file `LifecycleDemo.java`:

~~~java
class ConfigHolder {
    static final int VALUE = initialize();

    private static int initialize() {
        System.out.println("initialized");
        return 7;
    }
}

public class LifecycleDemo {
    public static void main(String[] args) throws Exception {
        Class<?> type = Class.forName(
                "ConfigHolder",
                false,
                LifecycleDemo.class.getClassLoader()
        );
        System.out.println(type.getSimpleName());
        System.out.println(ConfigHolder.VALUE);
        System.out.println(ConfigHolder.VALUE);
    }
}
~~~

Run:

~~~bash
javac --release 17 LifecycleDemo.java
java LifecycleDemo
~~~

Exact stdout:

~~~text
ConfigHolder
initialized
7
7
~~~

`VALUE` is **not a compile-time constant** because it is returned by a method; the first read triggers initialization. Subsequent reads do not re-run the initializer. If `static final int VALUE = 7;` were a *constant variable*, the compiler could inline the value and **reading it would not necessarily initialize the class**.

### 2.2. Class Unloading and the Role of Class Loaders

A class definition may be unloaded when its defining class loader **becomes eligible for garbage collection**; the JVM makes no guarantee on when collection or class unloading occurs. A still-reachable class loader typically keeps all classes it defined and their associated metadata alive. On HotSpot, class metadata generally resides in **metaspace**; Java objects (including cache keys/values) live on the heap.

Example of an **external retention path for a class loader**:

~~~text
GC root
  └── singleton/registry loaded by a long-lived class loader
        └── Map<Class<?>, Metadata>
              └── key: Class<?> from plugin loaded by PluginLoader
                    └── defining PluginLoader
                          └── plugin metadata/classes
~~~

Other sources that can prolong a loader's lifetime include: unregistered listeners, unstopped plugin-created threads, `Thread.contextClassLoader` of a long-lived thread, references to `Method`/`Constructor`/`Class<?>`, timers/callbacks, MBeans, or caches keyed by classes.

**Note on reference cycles:** `PluginLoader → plugin class → static cache → plugin object` can form a self-contained *cycle*. If no **external GC root** reaches that cycle, the GC can still collect it. Do not diagnose a leak merely because objects reference one another; trace the retention path from GC roots.

### 2.3. Closing a Class Loader Does Not Mean Unloading Classes

`URLClassLoader` implements `Closeable`; `close()` releases resources owned by the loader (such as JAR/file handles) per its contract. It does **not** force the JVM to unload classes, clear references to plugin instances, or stop plugin threads.

Illustrative snippet **requiring an actual plugin JAR**, not a standalone program:

~~~java
try (var loader = new java.net.URLClassLoader(
        new java.net.URL[] { pluginJar.toUri().toURL() },
        ClassLoader.getPlatformClassLoader())) {
    Class<?> pluginType = Class.forName("demo.Plugin", true, loader);
    // Instantiate and use the plugin here.
    // Before leaving scope: unregister listeners, close resources,
    // stop threads/executors, and drop registry references.
}
// Loader is closed; class unloading, if it happens, remains up to the JVM.
~~~

In applications performing repeated redeploys, hot reloads, or dynamic tests, define an **explicit owner** for the loader and all objects tied to it. Test multiple open/close cycles, not just one.

## 3. Reachability: Why Do Objects Stay Alive?

### 3.1. GC Roots and Strong References

**GC roots** can include active stack frames/locals, live threads, static state of live classes, and JVM-held references. While an object remains **strongly reachable** from a root, the GC cannot reclaim it, even if business code no longer uses it.

~~~text
Root (worker thread)
  └── ThreadLocalMap
        └── value: RequestContext
              └── largePayload (20 MiB)
~~~

In this diagram, the issue is a **long-lived worker thread** whose value was never removed; the payload remains alive across requests or tests. Setting `largePayload = null` on some other local variable cannot fix this.

### 3.2. Reference Types

| Mechanism | Keeps referent alive? | When to use | Testing trap |
| --- | --- | --- | --- |
| **Strong reference**: field, list, map, local | Yes, if a path to a root exists | Ownership and bounded caches | Uncleared maps or static fields |
| **`WeakReference<T>`** | Does not prevent GC from reclaiming referent when only weakly reachable | Ephemeral metadata, canonicalization, observing collectability | `get()` can unexpectedly return `null`; unsuitable for mandatory data |
| **`SoftReference<T>`** | GC reclaims under memory pressure at unpredictable times | Very specialized GC-policy-dependent caching | Never base cache SLAs or capacity guarantees on soft references |
| **`PhantomReference<T>` + `ReferenceQueue`** | `get()` never returns the referent | Tracking post-GC finalization/cleanup readiness; advanced cleanup structures | Not a replacement for `close()` on resources needing timely release |
| **`Cleaner`** | Registers post-reachability cleanup actions | Safety net for resources with native state | Non-deterministic timing; do not assert close timing on it |

Example using `WeakReference`:

~~~java
import java.lang.ref.WeakReference;

public class WeakReferenceDemo {
    public static void main(String[] args) {
        Object payload = new Object();
        WeakReference<Object> weak = new WeakReference<>(payload);
        System.out.println(weak.get() == payload);
        payload = null;

        // From here it may be collected if no strong references remain.
        // Do not assert weak.get() == null or predict GC timing.
    }
}
~~~

Running `javac --release 17 WeakReferenceDemo.java` then `java WeakReferenceDemo` prints `true`. `payload = null` removes only **one** reference; actual collection depends on any remaining references and JVM GC scheduling. Never write tests like `System.gc(); assertNull(weak.get());`: `System.gc()` is only a hint and guarantees neither reclamation nor timing.

**`ReferenceQueue`** notifies when a reference has been processed by GC; the registered reference object itself must remain strongly reachable to receive notifications. For resources such as sockets or streams, designing an `AutoCloseable` API with explicit cleanup is far more reliable.

## 4. Caches: Distinguishing Valid Optimization from Over-Retention

### 4.1. Cache Patterns Prone to Resource Retention

- **Unbounded static maps:** `static final Map<Key, Value> CACHE` can grow endlessly for the lifetime of the class loader.
- **Class/reflection caches:** `Class<?>` keys with `Method`, `Constructor`, `MethodHandle`, or metadata values referencing plugin classes; a global cache can pin child class loaders.
- **Per-request/tenant/test caches:** keys derived from varying inputs without expiry, eviction, or proper partitioning.
- **Caches holding closeable resources:** caches retaining `Connection`, streams, clients, executors, or sessions; evicting an object does not necessarily release the underlying resource.
- **Caches holding shared mutable objects:** tests become flaky depending on execution order, or later requests observe state from earlier requests; this is an **isolation** bug even when memory usage does not grow.

Explicitly specify **owner**, key cardinality, max size, TTL/expiry policy, invalidation, concurrency, and shutdown cleanup. Use modern caching libraries such as **Caffeine** when eviction, metrics, and concurrency are needed; choose `maximumSize`, `expireAfterWrite`/`expireAfterAccess`, and cleanup policies suited to the workload. TTL alone does not cap memory if too many distinct keys arrive within the TTL window.

### 4.2. `WeakHashMap` Does Not Automatically Prevent All Class-Loader Leaks

`WeakHashMap<K,V>` holds **weak keys**, yet normally holds **strong values**. If a value directly or indirectly references its key, the chain `map → value → key` keeps the key alive even though the entry's key reference is weak:

~~~java
// Risky example: Class<?> may come from a short-lived loader.
Map<Class<?>, Handler> registry = new java.util.WeakHashMap<>();
// Handler has a Class<?> declaringType field pointing back to the key.
// registry --> Handler --> Class<?> --> defining loader.
~~~

This is a **structural illustration**; `Handler` is undefined so it does not run standalone. Alternatives include owner-scoped caches, explicit invalidation, or `ClassValue` when the value is genuinely associated with a class.

### 4.3. `ClassValue<T>` for Per-Class Data

`ClassValue<T>` is part of the JDK and associates lazily computed values with a `Class<?>` without building a global `ConcurrentHashMap<Class<?>, T>`. `computeValue` may execute multiple times under contention; code must not rely on single execution. `remove(type)` clears the association so the next `get(type)` recomputes it.

Standalone example, file `ClassValueDemo.java`:

~~~java
public class ClassValueDemo {
    private static final ClassValue<String> NAMES = new ClassValue<>() {
        @Override
        protected String computeValue(Class<?> type) {
            return type.getName();
        }
    };

    public static void main(String[] args) {
        System.out.println(NAMES.get(String.class));
        NAMES.remove(String.class);
        System.out.println(NAMES.get(String.class));
    }
}
~~~

Run:

~~~bash
javac --release 17 ClassValueDemo.java
java ClassValueDemo
~~~

Stdout:

~~~text
java.lang.String
java.lang.String
~~~

`ClassValue` suits **per-class** metadata caching; it is not a replacement for unbounded request-ID caches, and it does not close resources inside values. If a value holds a lifecycle-bound resource, design separate ownership and close handling.

### 4.4. Ensuring Thread-Safe Caches

`HashMap` is unsafe under concurrent modification. `ConcurrentHashMap.computeIfAbsent` often works well for creating shared metadata, provided the mapping function is short and avoids side effects or recursive updates to the same map. When cache loading is expensive, test failure behavior, cache stampedes, invalidation, and eviction conditions. In tests, avoid relying on **execution order** or **wall-clock time-based expiry**; inject a system clock/fake time instead of long `Thread.sleep` calls and timing-sensitive assertions.

## 5. ThreadLocal and Thread Pools: Issues That Commonly Surface in Tests

`ThreadLocal<T>` stores values **per thread**, not per request and not per test. Executors can reuse worker threads after a test finishes. Without `remove()` in a `finally` block, leftover values can leak state or retain large objects and class loaders.

Standalone example, file `ThreadLocalDemo.java`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ThreadLocalDemo {
    private static final ThreadLocal<String> USER = new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            String first = pool.submit(() -> {
                USER.set("alice");
                try {
                    return USER.get();
                } finally {
                    USER.remove(); // Mandatory even if logic throws an exception.
                }
            }).get();

            boolean clean = pool.submit(() -> USER.get() == null).get();
            System.out.println(first);
            System.out.println(clean);
        } finally {
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 ThreadLocalDemo.java
java ThreadLocalDemo
~~~

Stdout:

~~~text
alice
true
~~~

If you remove `USER.remove()`, the second task running on the same thread usually sees `"alice"` and `clean` becomes `false`. `ThreadLocal` also does not automatically propagate context across threads; if cross-thread context propagation is needed, use an intentional framework mechanism rather than assuming thread pools preserve request scope.

**Rule:** whoever calls `set` is responsible for calling `remove`, preferring `try/finally` inside the executed task. In web applications, verify that filters, interceptors, and async tasks clean up across success, error, timeout, and cancellation paths.

## 6. JUnit Jupiter: New Test Instances Can Still See Stale Caches

### 6.1. Lifecycle in JUnit 6

**JUnit Jupiter** (used by both JUnit 6 and JUnit 5) defaults to `@TestInstance(PER_METHOD)`: creating a fresh instance of the test class for each test method. `@BeforeEach`/`@AfterEach` wrap each method; `@BeforeAll`/`@AfterAll` apply to the class. With `@TestInstance(PER_CLASS)`, test methods share one test instance, suitable for certain fixtures provided **mutable state is reset** for independence.

Crucially, even with `PER_METHOD`, the JVM normally initializes application classes only once per class loader. Consequently, `static` fields, singletons, framework caches, system properties, thread pools, and registries can outlive each test. Cleaning the test object in `@AfterEach` is insufficient if resources were registered into another singleton.

### 6.2. Integration Example with Test Isolation

Suppose a Gradle Java project has the following files. The example uses **JUnit Jupiter 6.1.3** (Java 17+), run on Gradle with JUnit Platform support.

`build.gradle`:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation platform('org.junit:junit-bom:6.1.3')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

test {
    useJUnitPlatform()
}
~~~

`src/main/java/demo/CacheStore.java`:

~~~java
package demo;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class CacheStore {
    private static final Map<String, byte[]> DATA = new ConcurrentHashMap<>();

    private CacheStore() {}

    public static void put(String key, byte[] data) {
        DATA.put(key, data);
    }

    public static int size() {
        return DATA.size();
    }

    public static void clear() {
        DATA.clear();
    }
}
~~~

`src/test/java/demo/CacheStoreTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CacheStoreTest {
    @BeforeEach
    void resetBefore() {
        CacheStore.clear();
    }

    @AfterEach
    void resetAfter() {
        CacheStore.clear();
    }

    @Test
    void newTestStartsWithEmptyCache() {
        assertEquals(0, CacheStore.size());
    }

    @Test
    void storedDataIsVisibleWithinOneTest() {
        CacheStore.put("sample", new byte[1024]);
        assertEquals(1, CacheStore.size());
    }
}
~~~

Run `./gradlew clean test` (Windows: `gradlew.bat clean test`). With this setup, **both tests must PASS regardless of sequential execution order**. Do not predict exact Gradle stdout/console output, as it depends on the version and environment.

Explanation:
- `clear()` isolates each test from data left by the previous test. `@AfterEach` attempts cleanup even if the test body throws an exception.
- `@BeforeEach` ensures a clean precondition, yet does not replace post-test cleanup for resources such as connections, listeners, or threads.
- This is a **global mutable cache**: if tests run **in parallel** or other test classes access the same cache, clearing can still race. In that case, prefer an **instance cache injected into the system under test** so each test owns its own instance; otherwise use synchronization/`@ResourceLock` or restrict parallel execution with clear justification.
- When a test framework caches application contexts (e.g., the Spring test context cache), a new test instance **does not mean the context is recreated**. Reset context-scoped state or use the isolation mechanism appropriate to the framework.

### 6.3. Better Example: A Cache with an Explicit Owner

~~~java
package demo;

import java.util.HashMap;
import java.util.Map;

public final class LocalCache implements AutoCloseable {
    private final Map<String, String> values = new HashMap<>();
    private boolean closed;

    public void put(String key, String value) {
        if (closed) throw new IllegalStateException("cache closed");
        values.put(key, value);
    }

    public String get(String key) {
        if (closed) throw new IllegalStateException("cache closed");
        return values.get(key);
    }

    @Override
    public void close() {
        values.clear();
        closed = true;
    }
}
~~~

In tests or production, use:

~~~java
try (var cache = new LocalCache()) {
    cache.put("a", "ok");
    // assertEquals("ok", cache.get("a")) in JUnit.
}
~~~

The first block is a standalone Java class; the `try` snippet illustrates usage inside a method, not a separate runnable program. An instance-based cache lets each test create a dedicated owner and close it when leaving scope. Note this is an educational, non-thread-safe cache; multithreaded usage requires appropriate data structures and concurrency policies.

### 6.4. Fixtures with Real Resources

Use `try-with-resources` when a resource is scoped to a single method; when a resource spans the test class, open it in `@BeforeAll` and close it in `@AfterAll` (or via a JUnit extension with matching cleanup). For `ExecutorService` on Java 17, call `shutdown()` and wait with a bounded timeout; **`ExecutorService` only implements `AutoCloseable` in newer JDKs**, so do not copy `try (ExecutorService ...)` into a Java 17 project. Always stop tasks and threads before dropping remaining references.

Items to clean up depend on the fixture: temp files/dirs, filesystem watchers, sockets/servers, database transactions/connections, custom application contexts, mock environments, listeners/event subscriptions, scheduled tasks, and modified system properties. If a test modifies system properties or the default locale/time zone, save the previous state and restore it in `finally`/cleanup while being careful with parallel tests.

## 7. Testing Classloader Leaks and GC: Testing What Is Controllable

### 7.1. Plugin/Test Classloader Scenario

Suppose a test repeatedly loads a plugin in an isolated class loader. A sound lifecycle loop is:

1. Create the loader and start the plugin.
2. Register needed callbacks/listeners; use resources as intended.
3. Stop schedulers/executors, unregister callbacks, return pooled connections, and close resources.
4. Remove registry entries, context-class-loader references, and local references according to ownership.
5. Call `close()` on the loader if it holds closeable resources.
6. Observe loader/class counts and heap/metaspace across multiple iterations after warmup and natural GC opportunities.

**Do not require** the plugin class loader to vanish *immediately before the very next assertion*. The Java specification does not mandate GC or class unloading within a deadline. Use weak references/reference queues as **supporting signals** in conditional stress tests, but do not turn `System.gc()` + `assertNull(weak.get())` into a mandatory unit test.

### 7.2. Testing Retention Logic via a Registry

The snippet below **illustrates** a clear retention source:

~~~java
final class PluginRegistry {
    private static final java.util.List<Class<?>> REGISTERED =
            new java.util.concurrent.CopyOnWriteArrayList<>();

    static void register(Class<?> type) {
        REGISTERED.add(type);
    }

    static void unregister(Class<?> type) {
        REGISTERED.remove(type);
    }

    static int size() {
        return REGISTERED.size();
    }
}
~~~

If `PluginRegistry` is loaded by a long-lived class loader, `register(pluginType)` creates a strong reference from the static list to the plugin's `Class<?>`. Tests should assert **proper unregistration and that `size()` returns to baseline** after closing the plugin (assuming the fixture controls the registry); that verifies the cleanup contract **deterministically**. To prove the loader can actually be unloaded, still check other GC roots and use JVM tooling.

**Do not use** `WeakReference` to mask a missing unregister call: if an event bus stores listeners, unsubscribe on the proper lifecycle boundary; merely changing reference strength can cause unpredictable missed events.

## 8. From Symptoms to Evidence: Analyzing Heap, Metaspace, and GC Roots

### 8.1. Distinguishing Types of Memory Growth

| Symptom | Suspect | Next check |
| --- | --- | --- |
| Heap grows with tests/requests and does not return to baseline after GC cycles | Unbounded cache, static registry, queue, listener, session | Time-series histograms, heap dump, dominator tree, paths to GC roots |
| Class count/metaspace grows across reloads | Class loader retained by global cache, thread context loader, callback | Loader stats, metaspace, class-loading logs, heap paths to loader |
| Thread count rises without dropping | Unshut-down executor/scheduler/timer | Thread dump, find owner and shutdown path |
| File descriptors/sockets increase | Unclosed stream/client/WatchService/loader | OS metrics, resource owners, try-with-resources |
| Test fails only in full suite, passes alone | Shared static state, order dependency, thread-local, test context | Randomize order, isolate test, toggle parallel execution, verify before/after cleanup |
| OOM only under heavy load, erratic cache hit rate | Missing cache size/TTL cap, unpredictable soft references | Enforce max size, measure hit/miss/eviction/retained size |

### 8.2. Diagnostic Commands in Modern HotSpot/JDK

Run against an observable test JVM, replacing `<pid>` with the actual PID; `jcmd` must run with compatible permissions for the process:

~~~bash
jcmd
jcmd <pid> help
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> Thread.print
jcmd <pid> GC.heap_dump /safe/path/heap.hprof
~~~

`VM.classloader_stats` shows loader and class counts/groups; `VM.metaspace` shows metadata memory; histograms group heap objects; thread dumps reveal long-lived threads. Heap dumps can pause the application, produce large files, and contain sensitive data—collect them only in controlled environments and paths. Exact diagnostic command names depend on the JVM/JDK; check `jcmd <pid> help` first.

When launching Java specifically to observe HotSpot class loading/unloading, enable:

~~~bash
java -Xlog:class+load=info,class+unload=info -cp app.jar com.example.Main
~~~

This is a **syntax template**; substitute your real classpath and main class. Seeing no `class+unload` logs over a short window **does not prove** a leak, since class unloading depends on GC and loader collectability.

Java Flight Recorder (JFR) can capture allocations, class loading, and GC events depending on profile/settings; inspect trends with JDK Mission Control. Open heap dumps with Eclipse Memory Analyzer (MAT) or an equivalent profiler: inspect **retained heap**, **dominator tree**, and **path to GC roots** of retained objects/loaders. A single-point histogram alone cannot tell you who is holding an object.

### 8.3. Designing Reliable Regression Tests

Avoid claiming a leak from a single memory reading after one run. Instead:

- **Baseline** after warmup; run N cycles of creating, using, and closing resources; track deterministic owner counts (registered listeners, cache entries, active tasks, borrowed connections).
- **Direct assertions:** after `close`, registry/owner state returns to baseline, the executor rejects new tasks, files/sockets report closed per API, and `ThreadLocal` values are removed.
- **Dedicated stress tests:** track heap/metaspace/classloader trends over iterations while GC has opportunities to run; distinguish *temporary growth*, bounded caches, and real leaks.
- **Before/after comparisons:** analyze retained objects and GC roots of loaders, not just `Runtime.freeMemory()` which depends on heap sizing and GC policies.
- **Run across environments:** minimum supported JDK, target upgrade JDK, full test suite, and the parallel configuration used by real CI.

## 9. Common Mistakes and Fixes

| Mistake | Why it happens | Fix |
| --- | --- | --- |
| Thinking `@BeforeEach` recreates static caches | A new test instance is created, yet the class stays in the same loader | Inject cache instances; clear/invalidate with explicit owners |
| Thinking `@TestInstance(PER_METHOD)` isolates all state | Singletons, contexts, system properties, and threads remain shared | Isolate state per resource scope |
| Assuming `URLClassLoader.close()` unloads classes | Closing loader resources does not force GC | Drop external roots, unregister, stop threads, then monitor the loader |
| Using `WeakHashMap` whose values reference keys back | Weak keys remain reachable via strong values | Break the graph; use `ClassValue` or owner-scoped caches |
| Forgetting `ThreadLocal.remove()` in pools | Workers live long and keep values | `try/finally` inside the task; reset full context |
| Configuring cache TTL without max size | Many new keys within the TTL still grow the heap | Configure size/weight budgets and monitor eviction |
| Predicting GC timing in tests | The JVM never promises when GC/unloading runs | Assert cleanup contracts; analyze trends/dumps when needed |
| Waiting for GC to close sockets/files | GC cleanup has no deadline | Explicit `AutoCloseable`/`close`/`shutdown` |
| Using a static global registry for ephemeral plugins | A registry in a long-lived loader pins plugin classes | Registration tokens + unregister on close |
| Using finalization as primary cleanup | Non-deterministic cleanup, unsuitable API in modern Java | Try-with-resources, owner lifecycle; `Cleaner` only as a safety net |

## 10. Practice Exercises

1. Run `LifecycleDemo`, change `Class.forName(..., false, ...)` to `Class.forName("ConfigHolder")`, and record the difference in output order. Explain why *initialization* runs before printing the class name with the default overload.
2. Run `ThreadLocalDemo`, remove `USER.remove()` from `finally`, and compare outputs. Restore `remove()` and also test an exception path inside the task.
3. Run the two tests in `CacheStoreTest` in different orders; remove `@BeforeEach`/`@AfterEach` to see how `static` state becomes order-dependent. Then fix it using an instance cache instead of a static field.
4. With a real test plugin, create and close loaders across multiple cycles; log registry entry counts, threads, and classloader stats. If they grow without recovering, open a heap dump, trace GC roots, and fix only the actual retaining path.
5. Evaluate a cache keyed by `Class<?>`: if values hold a back-reference to the type, explain why `WeakHashMap` is insufficient. Try `ClassValue` when the semantics are strictly per-class metadata.

## 11. Standard Reference Documentation

- [Java Language Specification, Chapter 12: loading, linking, initialization, unloading](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html)
- [Java API `java.lang.ref`: weak/soft/phantom reachability](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/package-summary.html)
- [Java API `ClassValue<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassValue.html)
- [Java `ThreadLocal` and the need for `remove()`](https://docs.oracle.com/en/java/javase/25/core/thread-local-variables.html)
- [JUnit Jupiter 6 — Test Instance Lifecycle](https://docs.junit.org/6.1.2/writing-tests/test-instance-lifecycle.html)
- [JUnit 6 — Build Support](https://docs.junit.org/6.1.2/running-tests/build-support.html)
- [Java `jcmd` diagnostics and classloader/metaspace stats](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
