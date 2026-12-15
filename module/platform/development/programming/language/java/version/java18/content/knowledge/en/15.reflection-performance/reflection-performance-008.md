# ClassValue and Class Loader Lifecycles When Designing Reflection Caches for Libraries

## 1. Why must a reflection cache care about class loaders?

Libraries for serialization, dependency injection, object mapping, or routing frequently repeat the same reflective work: looking up `Method`s, scanning `Field`s, reading annotations, building accessors, or preparing `MethodHandle`s. Caching results avoids repeating metadata discovery and preparation on hot paths.

However, a library often outlives the classes it inspects. In application servers, plugin systems, test runners, hot-reload frameworks, or redeployment environments, a `ClassLoader` may load many `Class<?>` instances and later be expected to become collectible once the plugin or application is undeployed.

A static cache such as `Map<Class<?>, Method>` can retain those classes indefinitely. If the library itself is loaded by a long-lived class loader, references from the cache can prevent the plugin's class loader from becoming unreachable. As a result, heap and metaspace grow across repeated load/unload cycles.

`java.lang.ClassValue<T>` is an API designed to **lazily associate a computed value with each `Class` object**. It is a strong candidate for per-class reflection metadata. Available since Java 7 and still supported on modern JDKs, its relevance in Java 18 is designing lifecycle-safe caches while understanding the JEP 416 context where core reflection runs on method handles.

Lesson goals:

- Distinguish class identity from class name, especially with multiple class loaders.
- Identify strong-reference caches that cause class-loader leaks.
- Use `ClassValue` to compute and store reflection metadata per `Class`.
- Understand `get`, `computeValue`, `remove`, exceptions, and multi-thread races.
- Manage invalidation, cache footprint, reflection access rights, and plugin lifecycles.
- Design verification covering both performance measurement and class unloading.

## 2. Class identity consists of binary name and defining class loader

Two classes with the same binary name are not necessarily the same type. In Java, type identity is tied to **binary name and defining class loader**. For instance, two separate plugins can both contain a class named `com.example.plugin.Widget`, defined by two separate class loaders.

```text
Shared library (long-lived loader)
      |
      +-- Plugin Loader A
      |        |
      |        +-- com.example.plugin.Widget -> Class<?> A
      |
      +-- Plugin Loader B
               |
               +-- com.example.plugin.Widget -> Class<?> B

Class<?> A != Class<?> B
```

Classes sharing a name but defined by different loaders can have different methods, annotations, and behaviors. A cache keyed by a `String` name can accidentally mix metadata from class A into class B.

```java
// Wrong when multiple loaders can define classes with the same name.
Map<String, Method> byName = new ConcurrentHashMap<>();

// Keying by Class<?> distinguishes both Classes, yet a static map can pin the loader.
Map<Class<?>, Method> byClass = new ConcurrentHashMap<>();
```

`ClassValue` lets you query a value directly by `Class<?>`:

```java
Metadata metadata = CLASS_METADATA.get(widget.getClass());
```

A single `ClassValue` accepts `Class` instances from multiple loaders. Values are bound to `Class` identity, so you do not need to concatenate class names with loader IDs to build keys manually.

## 3. Why does a static `Map<Class<?>, ...>` easily pin class loaders?

Consider a cache located in a shared library:

```java
import java.lang.reflect.Method;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class ReflectionCache {
    static final Map<Class<?>, Method[]> METHODS = new ConcurrentHashMap<>();

    static Method[] methodsOf(Class<?> type) {
        return METHODS.computeIfAbsent(type, Class::getDeclaredMethods);
    }
}
```

`ConcurrentHashMap` holds strong references to both keys and values. `Class<?>` references its defining loader; `Method` references its declaring class and parameter/return types. If this static map belongs to a loader that remains alive after a plugin is unloaded, old classes remain reachable.

Typical reference graph:

```text
GC root
   |
   v
Static field of shared library
   |
   v
ConcurrentHashMap
   |
   +-- key: plugin Class<?>
   |         |
   |         v
   |   defining ClassLoader
   |
   +-- value: Method[] / MethodHandle / metadata
             |
             v
        Class<?> and related types
```

Closing a `URLClassLoader` or removing a plugin from an active registry **is not enough** if these strong references persist. `URLClassLoader.close()` releases resources managed by the loader, yet does not mean the JVM will immediately unload classes.

Per JLS §12.7, the JVM can unload a class only if its defining class loader becomes unreachable and collectible; actual unloading is an optimization, not guaranteed at a deterministic instant.

## 4. `ClassValue` binds caches to each `Class`

`ClassValue<T>` declares how to compute a value of type `T` for each `Class<?>`:

```java
import java.lang.ClassValue;

public final class Example {
    private static final ClassValue<Integer> DECLARED_METHOD_COUNT =
            new ClassValue<>() {
                @Override
                protected Integer computeValue(Class<?> type) {
                    return type.getDeclaredMethods().length;
                }
            };

    public static int methodCount(Class<?> type) {
        return DECLARED_METHOD_COUNT.get(type);
    }
}
```

The first `get(type)` when no association exists triggers `computeValue(type)`. Subsequent accesses return the value associated with that class, as long as the association has not been removed via `remove`.

Current API summary per Java SE 26 Javadoc:

| Method | Purpose |
| --- | --- |
| `computeValue(Class<?>)` | Computes the value when no association exists; implemented by subclasses |
| `get(Class<?>)` | Returns the associated value or attempts to compute and install one |
| `remove(Class<?>)` | Removes the association for a `Class` and invalidates stale concurrent computations per concurrency rules |

There is no public `put`, no `keySet()`, and no API to enumerate every `Class` ever queried. It models an association attached to a class rather than a global map for manual iteration and management.

## 5. Designing a cache for a specific reflection accessor

Suppose a library wants to read a public `String name()` method across diverse object types. We can cache `Optional<Method>` keyed by runtime class.

```java
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Objects;
import java.util.Optional;

public final class NameReader {
    private NameReader() {
    }

    private static final ClassValue<Optional<Method>> NAME_METHOD =
            new ClassValue<>() {
                @Override
                protected Optional<Method> computeValue(Class<?> type) {
                    try {
                        Method method = type.getMethod("name");

                        if (Modifier.isStatic(method.getModifiers())
                                || method.getParameterCount() != 0
                                || method.getReturnType() != String.class) {
                            return Optional.empty();
                        }
                        return Optional.of(method);
                    } catch (NoSuchMethodException notFound) {
                        return Optional.empty();
                    }
                }
            };

    public static Optional<String> readName(Object target)
            throws ReflectiveOperationException {
        Objects.requireNonNull(target, "target");

        Optional<Method> method = NAME_METHOD.get(target.getClass());
        if (method.isEmpty()) {
            return Optional.empty();
        }

        Object result = method.orElseThrow().invoke(target);
        return Optional.ofNullable((String) result);
    }

    public static void invalidate(Class<?> type) {
        NAME_METHOD.remove(Objects.requireNonNull(type, "type"));
    }
}
```

Usage example:

```java
public class Customer {
    public String name() {
        return "Lan";
    }
}

System.out.println(NameReader.readName(new Customer()));
// Optional[Lan]
```

These design decisions are deliberate:

- `target.getClass()` is the true key, distinguishing classes with the same name across loaders.
- `getMethod("name")` finds public methods, including inherited public methods.
- `Optional.empty()` represents a missing method or mismatched signature, avoiding repeated lookups.
- The cache avoids a static map keyed by `Class<?>`.
- It never calls `setAccessible(true)` and never tries to cross module boundaries.
- `Method.invoke` can still throw `IllegalAccessException` or `InvocationTargetException`; callers handle them per business contract.

`getMethod` locates public methods, yet invocation still depends on accessibility of the declaring class, module, and runtime context. When a method is inaccessible, do not silently override access permissions or swallow errors just to make the cache "work."

### 5.1. Why cache negative lookups with `Optional`?

A library might process millions of instances of a class that lacks `name()`. Repeating reflection lookups and catching `NoSuchMethodException` every time adds continuous overhead.

`Optional.empty()` provides a stable representation of "no matching member under the search contract" cached per class. However, if a class is transformed by instrumentation or configuration changes require re-evaluating lookups, the application needs a clear invalidation policy.

Never equate all exceptions with "missing method." Module access failures, security exceptions, or metadata initialization errors should be surfaced clearly rather than converted into `Optional.empty()`.

## 6. Performance: caches lookup cost, does not guarantee fastest invocation

Reflection caching avoids repeated operations such as:

- `getDeclaredMethods()`, `getMethod()`, `getDeclaredFields()`.
- Scanning annotations and constructing metadata/schemas.
- Preparing `MethodHandle`, `MethodType`, or accessors.
- Building per-type dispatch tables.

Still, caching a `Method` does not guarantee every `Method.invoke` runs as fast as a direct Java call. JEP 416 in Java 18 implemented `Method`, `Constructor`, and `Field` on top of method handles, yet performance depends on call sites, JIT behavior, whether metadata looks constant, and real workloads.

Therefore, measure **two separate cost categories**:

| Cost | Measurement question |
| --- | --- |
| Lookup and metadata preparation | What work does an uncached path repeat? |
| Cache access | How much does `ClassValue.get` cost in the real workload? |
| Invocation | Do `Method.invoke`, `MethodHandle.invokeExact`, or direct calls differ after warmup? |
| Lifecycle | How many classes/loaders stay retained after repeated plugin loads? |

In some scenarios, an uncached structure is fast enough when class counts are small and lookups are rare. In dynamic high-throughput scenarios, caching pays off substantially. Optimize based on profiling and representative benchmarks rather than API names alone.

## 7. Concurrency: `computeValue` can run multiple times

A common misconception is that `computeValue` runs strictly once per `Class`. Current Javadoc explicitly states that when multiple threads race, **`computeValue` may be called multiple times**, though only one value is installed for the association at a time and returned consistently by `get` per API rules.

```text
Thread A                         Thread B
   |                                |
get(MyClass.class)             get(MyClass.class)
   |                                |
computeValue(A)                computeValue(B)
   |                                |
   +--------- race to associate ----+
                         |
                         v
               One value installed
                         |
                         v
           get calls receive association
```

Accordingly, `computeValue` should:

- Have no non-idempotent side effects.
- Never send emails, process payments, or register external JVM-external resources.
- Avoid creating worker threads, sockets, or file handles requiring separate cleanup if losing computations have no teardown.
- Prefer computing pure, immutable metadata safe to re-execute.
- Avoid relying on exact "once per class" counters.

`ClassValue` synchronizes **installing the association**, not making your `computeValue` a single-execution critical section.

### 7.1. Testing the right invariant, avoiding bad counters

```java
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ClassValueTest {
    @Test
    void reusesValueAndCanRecomputeAfterRemoval() {
        AtomicInteger attempts = new AtomicInteger();

        ClassValue<Object> cache = new ClassValue<>() {
            @Override
            protected Object computeValue(Class<?> type) {
                attempts.incrementAndGet();
                return new Object();
            }
        };

        Object first = cache.get(String.class);
        Object second = cache.get(String.class);
        assertSame(first, second);

        cache.remove(String.class);

        Object third = cache.get(String.class);
        assertNotSame(first, third);
    }
}
```

This test runs sequentially to verify cached identity and invalidation. When testing under concurrency, do not assert `attempts == 1`: multiple threads can invoke `computeValue`. Assert that returned values match a consistent association and that interleaving `remove` causes no logical errors.

## 8. Exceptions in `computeValue` are not cached

If `computeValue` throws an exception, the triggering `get` call throws it; no successful value is installed by a failed invocation. Subsequent `get` calls may retry computation.

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

ClassValue<String> cache = new ClassValue<>() {
    @Override
    protected String computeValue(Class<?> type) {
        if (attempts.incrementAndGet() == 1) {
            throw new IllegalStateException("Temporary failure");
        }
        return type.getName();
    }
};
```

When run sequentially: the first call throws `IllegalStateException`, while the next call computes and installs the class name. Under races or `remove`, follow the exact Javadoc ordering rules rather than assuming simple linear sequencing across all calls.

For stable missing-member cases, store a value like `Optional.empty()` or a result record. For transient failures, let the exception propagate or handle retries in an outer layer.

Never permanently cache an exception holding plugin context if the system needs to reconfigure and retry; that produces stale errors and pins extra objects unnecessarily.

## 9. `remove(Class)` and what invalidation means

`remove(type)` removes the association of one `Class` for that specific `ClassValue` instance.

```java
Class<?> type = Customer.class;

NameReader.readName(new Customer()); // Creates or reuses metadata
NameReader.invalidate(type);          // Clears current association
NameReader.readName(new Customer()); // May recompute metadata
```

Per Javadoc, `remove` also invalidates concurrent stale computations according to the concurrency ordering of `get` and `computeValue`. Note, however:

- `remove` does not clear every class in the cache.
- There is no built-in `clearAll()` API to iterate over all classes.
- `remove` does not close resources held by the value.
- `remove` does not force the JVM to unload the class.
- Threads already holding an earlier `Method` or metadata instance can continue using it; `remove` affects only the association inside `ClassValue`.

Cache designs should adopt a simple invalidation policy: when schemas, configs, or versions tied to a class genuinely change, call `remove(type)` or replace a component-owned cache instance. For class-invariant metadata, invalidation is normally unnecessary during regular operation.

### 9.1. Do not call `remove()` just to "flush" every class on plugin shutdown

If the library does not keep a strong registry of plugin classes, do not maintain a separate `Class<?>` list solely to call `remove()` upon unload; that list itself can keep the class loader alive.

When a plugin shuts down, release references owned by the application/plugin. `ClassValue` lets per-class metadata follow the class lifecycle, while external references still need proper cleanup.

## 10. Why does `ClassValue` help manage class loader lifecycles?

The architectural difference lies in where the association is stored. With a static map, the library maintains a strong-keyed set that must be manually cleaned. With `ClassValue`, the association is attached per `Class` by the runtime.

```text
Pattern that easily pins the loader:
  Static map -> plugin Class -> defining loader
             -> plugin Method -> plugin Class

Pattern using ClassValue:
  Static ClassValue (single shared instance)
       |
       +-- get(plugin Class) -> value associated with plugin Class

The library holds no strong Map<plugin Class, ...> enumerating classes.
```

This makes `ClassValue` well suited for caching per-class metadata in long-lived libraries. Nevertheless, it is **not an absolute guarantee against all leaks**:

- If code places `Method`, `Class<?>`, `MethodHandle`, metadata, or plugin instances into another global collection, the loader can still be retained.
- If a plugin registers listeners, shutdown hooks, threads, executors, `ThreadLocal`s, or a thread context class loader without cleanup, other reference paths remain.
- If per-class metadata holds closeable resources, the association mechanism does not automatically close them when the class becomes unreachable.
- If a library keeps callbacks pointing back to the plugin after unload, a proper reflection cache alone cannot save the lifecycle.

`ClassValue` solves the *strong-keyed per-`Class` registry* problem; applications must still audit the full reference graph.

## 11. Comparing cache structures in plugin-capable libraries

| Structure | Benefits | Lifecycle caveats |
| --- | --- | --- |
| Static `ConcurrentHashMap<Class<?>, Metadata>` | Easy to enumerate and manage manually | Strong keys/values can pin class loaders |
| `WeakHashMap<Class<?>, Metadata>` | Weak keys | Values can still retain keys indirectly; synchronization/concurrency left to caller |
| `ClassValue<Metadata>` | Lazy per-`Class`, association concurrency handled by JDK | No enumerate/clear-all; values do not auto-close resources |
| Per-plugin/loader map | Clear ownership and lifecycle | Must clear/drop map on plugin stop; avoid leaking owner globally |
| No cache | Simple and stateless | Repeated lookup cost if invoked frequently |

No single choice fits every workload. For immutable metadata derived strictly from `Class<?>`, `ClassValue` is typically the first option to evaluate. If a cache needs LRU, TTL, quotas, or enumeration, another structure may fit better, provided ownership and cleanup are explicit.

### 11.1. `WeakHashMap` does not automatically break reference cycles

A classic trap:

```java
Map<Class<?>, Method> weakMap = new WeakHashMap<>();
```

Keys are weak references, yet values are strong references. A `Method` points back to its declaring class (and parameter/return types), keeping the key reachable via the map value. Therefore, switching keys from strong to weak does not necessarily break the cycle pinning the loader.

`WeakHashMap` is also not thread-safe; never use it directly as a concurrent cache across threads without proper synchronization or concurrent alternatives.

## 12. Per-`Class` metadata size still needs control

`ClassValue` avoids global strong-keyed maps, yet does not solve unbounded value size.

For example, a value storing:

```java
import java.lang.reflect.Method;
import java.util.List;

ClassValue<List<Method>> ALL_DECLARED = new ClassValue<>() {
    @Override
    protected List<Method> computeValue(Class<?> type) {
        return List.of(type.getDeclaredMethods());
    }
};
```

illustrates a **broad cache**; it retains every declared method on every accessed class. In a library invoking only one or two accessors, caching only the needed method (like `NameReader`) is much leaner.

If a library builds many dynamic signature keys or caches unnecessary metadata for every class, heap still grows with live classes. That usage may be legitimate yet substantial; as long as class loaders stay loaded, cached metadata lives with those classes.

Sound guidelines:

- Cache only members that are actually used.
- Prefer immutable metadata when computed once.
- Key on the **full signature** when overloads exist; method name alone is insufficient.
- Do not cache plugin object instances when only `Method`/schema metadata is needed.
- If a value contains a mutable map, use an appropriate concurrent structure or synchronization.
- Avoid unnecessary heavy work inside `computeValue`.
- Remember invalidation if metadata depends on external configuration outside the class.

## 13. Caching `MethodHandle` with `ClassValue`

If a library deliberately uses `MethodHandle`, it can still cache per class. Example for public `String name()`:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Objects;
import java.util.Optional;

public final class FastNameReader {
    private FastNameReader() {
    }

    private static final ClassValue<Optional<MethodHandle>> NAME_HANDLES =
            new ClassValue<>() {
                @Override
                protected Optional<MethodHandle> computeValue(Class<?> type) {
                    try {
                        MethodHandle raw = MethodHandles.publicLookup()
                                .findVirtual(type, "name",
                                        MethodType.methodType(String.class));

                        MethodHandle adapted = raw.asType(
                                MethodType.methodType(String.class, Object.class));
                        return Optional.of(adapted);
                    } catch (NoSuchMethodException missing) {
                        return Optional.empty();
                    } catch (IllegalAccessException denied) {
                        throw new IllegalStateException(
                                "Public method is not accessible: " + type,
                                denied);
                    }
                }
            };

    public static Optional<String> readName(Object target) throws Throwable {
        Objects.requireNonNull(target, "target");

        Optional<MethodHandle> found = NAME_HANDLES.get(target.getClass());
        if (found.isEmpty()) {
            return Optional.empty();
        }

        String name = (String) found.orElseThrow().invokeExact((Object) target);
        return Optional.ofNullable(name);
    }
}
```

`publicLookup()` obeys public accessibility and module rules. `findVirtual` finds an instance method matching the requested `MethodType`. The snippet adapts the concrete receiver type to `(Object)String` via `asType`, then calls `invokeExact` with that unified signature.

For methods with other signatures or complex generic adapters, adjust `MethodType` accordingly. A call-site signature mismatch throws `WrongMethodTypeException`.

Crucially, a method handle produced from a privileged lookup acts as a capability. If caching handles to non-public members, never expose those handles to untrusted code. Internal caches should confine metadata and handles to the library's own access scope.

### 13.1. Distinguishing APIs and optimization strategies

`MethodHandle` can benefit from optimized invocation paths when the JIT sees a stable handle and type. A handle retrieved dynamically from `ClassValue.get` is not automatically treated as a constant at every call site by the JIT.

Therefore, never claim `MethodHandle` is always faster than `Method.invoke`, or `ClassValue` is always faster than `ConcurrentHashMap` across all workloads. Benchmark after warmup using realistic class chains, hit/miss ratios, and actual dispatch shapes.

## 14. Reflection and module access boundaries

Caching must never alter access contracts. On modern JDKs, JPMS strong encapsulation carries clear implications for reflection libraries:

- `getMethod` is commonly used to find public methods; invoking still requires the declaring type and module to be accessible.
- `getDeclaredMethod` can find private methods without granting permission to invoke them.
- `setAccessible(true)` will fail if the class's module has not opened the package appropriately.
- `trySetAccessible()` reports whether suppression can be enabled under API rules.
- `MethodHandles.privateLookupIn` likewise requires the specified module and lookup permissions.

If you need private member access for serialization or dependency injection, declare `opens` explicitly in the application module:

```java
module com.example.domain {
    opens com.example.domain.model to com.example.framework;
}
```

This example assumes the framework is a properly identified named module. Do not treat `--add-opens` as a default requirement for a library simply because a cache failed to access private members; access grants should be deliberate integration decisions.

A cache should distinguish "member does not exist" from "member exists but access is denied." Caching an inaccessible handle does not resolve module restrictions.

## 15. Plugin lifecycle and resource cleanup responsibilities

A typical plugin lifecycle looks like:

```text
LOAD
  |
  +-- create new loader
  +-- load classes
  +-- reflect metadata -> ClassValue
  +-- serve requests
  |
STOP / UNDEPLOY
  |
  +-- stop plugin tasks, schedulers, threads, and executors
  +-- unregister callbacks/listeners/providers
  +-- remove references from global registries
  +-- clear ThreadLocals, TCCL, and resources
  +-- close URLClassLoader if owned by framework
  |
  v
Loader can become unreachable
  |
  v
GC can collect loader and its classes
```

TCCL stands for **thread context class loader**. A long-lived worker thread whose TCCL still points to a plugin loader can pin the entire plugin. In shared executors, restore TCCL after running tasks or ensure threads never retain stopped loaders.

Do not rely on `System.gc()` as a primary cleanup step. GC timing is the JVM's decision; lifecycle correctness comes from clearing references and closing resources.

If `ClassValue` metadata holds native handles, file handles, or callbacks, place them in a lifecycle-managed component closed on plugin shutdown. `ClassValue.remove` is not a general-purpose resource manager.

## 16. Testing identity across two class loaders

An essential test loads **the same binary name** through two genuinely distinct loaders and verifies `ClassValue` never mixes metadata.

Suppose `pluginJar` points to a JAR containing `com.example.plugin.Widget`, and that class is not already loaded by the parent loader. Each new `URLClassLoader` uses the platform class loader as its parent:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class ClassLoaderIdentityTest {
    @Test
    void isolatesClassValuesAcrossDefiningLoaders() throws Exception {
        Path pluginJar = Path.of("build/fixtures/plugin.jar");
        URL[] urls = {pluginJar.toUri().toURL()};

        ClassValue<Object> cache = new ClassValue<>() {
            @Override
            protected Object computeValue(Class<?> type) {
                return new Object();
            }
        };

        try (URLClassLoader loaderA = new URLClassLoader(
                     urls, ClassLoader.getPlatformClassLoader());
             URLClassLoader loaderB = new URLClassLoader(
                     urls, ClassLoader.getPlatformClassLoader())) {

            Class<?> typeA = Class.forName(
                    "com.example.plugin.Widget", false, loaderA);
            Class<?> typeB = Class.forName(
                    "com.example.plugin.Widget", false, loaderB);

            assertEquals(typeA.getName(), typeB.getName());
            assertNotSame(typeA, typeB);
            assertSame(cache.get(typeA), cache.get(typeA));
            assertNotSame(cache.get(typeA), cache.get(typeB));
        }
    }
}
```

This test **verifies loader isolation**, not that GC unloaded the classes. For automated tests, build the fixture JAR during test setup; avoid relying on ad-hoc JARs on a developer's machine.

Watch out for parent-first delegation: if a parent loader already defines the plugin class, both `loadClass` calls return the same parent `Class`. Configure class-loader hierarchy clearly and verify each class is defined by its intended loader.

## 17. Testing `get`/`computeValue` contention

For multi-threaded libraries, write a race test verifying the cache returns consistent associations without asserting an exact invocation count for `computeValue`.

Test outline:

1. Create a `ClassValue<Object>` whose `computeValue` increments an `AtomicInteger`.
2. Release multiple threads simultaneously after a barrier to call `get(Sample.class)`.
3. Collect returned objects; verify they are the exact same associated instance when no `remove` occurs.
4. Verify `computeValue` ran at least once; do not assert strictly once.
5. Run a separate test interleaving `remove` with `get`, asserting only guarantees documented in the Javadoc.

Avoid external side effects inside `computeValue` merely to count calls. Tests should allocate pure fresh objects.

`ClassValue` also allows `computeValue` to trigger class loading indirectly; avoid infinite recursion where cache A reentrantly triggers cache A on the same class during computation. While Javadoc describes reentrant `get`/`remove` interactions, application code must still avoid non-terminating cycles.

## 18. Testing class unloading without depending on deterministic GC timing

Class unloading is not a synchronous API like `close()`. Tests that "call `System.gc()` once and assert the loader was collected immediately" tend to be flaky.

A stronger verification strategy:

- **Deterministic unit tests:** confirm the cache isolates `Class` instances per loader, returns expected metadata, and invalidates accurately.
- **Lifecycle integration tests:** create a plugin loader, populate the cache, stop the plugin, and drop all application-owned strong references.
- **Longer diagnostic tests:** use `WeakReference<ClassLoader>` and `ReferenceQueue<ClassLoader>` to observe collectibility without treating GC timing as a Java SE guarantee.
- **Production/soak monitoring:** track class-loader counts, unloaded classes, and metaspace across many redeploy cycles.

Example helper keeping only a weak reference after closing the loader:

```java
import java.lang.ref.WeakReference;
import java.net.URL;
import java.net.URLClassLoader;

static WeakReference<ClassLoader> loadOnce(
        URL pluginUrl, ClassValue<?> cache) throws Exception {
    try (URLClassLoader loader = new URLClassLoader(
            new URL[] {pluginUrl}, ClassLoader.getPlatformClassLoader())) {
        Class<?> type = Class.forName(
                "com.example.plugin.Widget", false, loader);

        cache.get(type); // Actually populates the cache association under test.
        return new WeakReference<>(loader);
    }
}
```

The caller passes a `ClassValue<?>` whose `computeValue` computes real reflection metadata; the helper calls `get(type)` to initialize the cache before finishing the load cycle. Once the helper returns, avoid storing `type`, `Method`, plugin instances, or the loader in variables or static fields.

Observing `weakReference.get() == null` is a positive signal; `weakReference.get() != null` at a single instant does not by itself prove a leak. Inspect heap dumps and reference paths to identify what is retaining the object.

## 19. Tools for observing class loaders and metaspace

Use `jcmd` to inspect a running JVM:

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.classloaders
jcmd <pid> GC.class_histogram
```

`VM.classloader_stats` prints statistics on class loaders and loaded class counts. `VM.classloaders` displays the loader hierarchy. Class histograms inspect live instances; depending on the JVM and flags, collection can take time or pause threads, so run in appropriate environments.

Java Flight Recorder (JFR) captures class loading/unloading events when the corresponding events are enabled. Combine JFR, JDK Mission Control, and heap dumps to inspect trends rather than judging from one snapshot.

Signs worth investigating:

- Plugin loader count grows after every redeploy.
- Metaspace grows steadily over time without dropping after plugins stop.
- Heap dumps reveal strong paths from a library's static cache to plugin `Class`/`Method`/`MethodHandle` objects.
- Threads retain a TCCL pointing to stopped loaders.
- Libraries retain callbacks, annotation proxies, or plugin instances in global registries.

`ClassValue` eliminates one loader-retention path, yet cannot fix unrelated retention paths.

## 20. Benchmarking reflection caches properly

For performance, avoid drawing conclusions about caching from `System.nanoTime()` in a short loop. Use JMH or an appropriate harness, separating phases:

- Cold-cache lookup and initial metadata computation.
- Cache hit after warmup.
- Repeated `Method.invoke` with a prepared handle.
- Repeated `MethodHandle.invokeExact` with a stable signature.
- Multi-class/multi-loader workloads, including class churn.
- Memory footprint and reclamation rate across load/unload cycles.

Record JDK vendor/version, JVM arguments, thread count, forks, warmup, GC, and cache hit/miss ratios. Never let a benchmark accidentally measure class generation, disk I/O, or logging instead of cache overhead.

JEP 416 allows core reflection's implementation to benefit from method handles, without promising every case speeds up by the same factor. Keep or refine caches based on measurements on your target JDK and workload.

## 21. Reflection cache design checklist for libraries

- [ ] Cache keys distinguish `Class` identity, not just `getName()`.
- [ ] Shared caches avoid static `Map<Class<?>, ...>` without a cleanup plan.
- [ ] Evaluated `ClassValue` for metadata determined by `Class`.
- [ ] `computeValue` is pure/idempotent and safe if run multiple times under races.
- [ ] Negative lookups cached only for genuinely stable cases.
- [ ] Access exceptions distinguished from "member not found."
- [ ] Avoided enabling `setAccessible(true)` unless required and permitted.
- [ ] Checked public/exported modules or explicit `opens` when private access is needed.
- [ ] Provided `remove(type)` policy when metadata depends on mutable external state.
- [ ] Values hold no file handles, threads, or callbacks without clear lifecycles.
- [ ] Avoided global registries retaining plugin `Method`/`MethodHandle`/`Class`.
- [ ] On plugin stop, cleaned up listeners, threads, executors, TCCL, and resources.
- [ ] Tested two separate loaders defining the same binary name.
- [ ] Tested concurrent `get` without assuming `computeValue` runs strictly once.
- [ ] Avoided asserting immediate class unloading right after `System.gc()`.
- [ ] Measured performance and memory on realistic workloads.

## 22. Common misconceptions

- **"Two classes with the same name always share metadata."** False. The defining loader is part of type identity; each `Class` must be handled separately.
- **"A static `ConcurrentHashMap<Class, Method>` is safe because it is thread-safe."** Thread-safe does not mean lifecycle-safe; strong keys can pin loaders.
- **"`WeakHashMap<Class, Method>` always prevents leaks."** Not guaranteed. Values can refer back to the `Class` and keep keys reachable.
- **"`ClassValue` guarantees `computeValue` runs strictly once."** False. Under races, `computeValue` can run multiple times.
- **"`ClassValue.remove()` unloads the class."** False. It clears the `ClassValue` association without forcing the JVM to unload or collect the loader.
- **"`ClassValue` automatically closes resources in values."** False. Resource lifecycles must be managed separately.
- **"Using `ClassValue` makes loader leaks impossible."** False. Leaks can still originate from threads, TCCL, callbacks, or other maps.
- **"`ClassValue` has a clear-all method to wipe all classes."** False. The API provides no public enumeration or clear-all operation.
- **"`MethodHandle` is always faster than reflection."** Not guaranteed. JIT, call sites, and workloads decide; JEP 416 also changed core reflection's implementation.
- **"Switching from a map to `ClassValue` is enough to cache private members."** False. Caching does not alter access rights or module boundaries.
- **"Calling `URLClassLoader.close()` unloads immediately."** False. Closing does not guarantee immediate GC of the loader or classes.
- **"Seeing the loader survive one `System.gc()` proves a leak."** False. GC and class unloading follow no application-mandated deadline.

## 23. Official references

- [ClassValue — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassValue.html): contract for `get`, `computeValue`, `remove`, races, and reentrant access.
- [ClassLoader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): class loaders, delegation, and relationship to `Class`.
- [Java Language Specification §12.7 — Unloading of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.7): class unloading conditions tied to defining loaders.
- [MethodHandles.Lookup — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access checks and creating method handles.
- [Method — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html): lookup, invoke, and reflective exception handling.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): core reflection implementation change in Java 18.
- [The jcmd Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `VM.classloader_stats`, `VM.classloaders`, and diagnostic commands.
- [JDK 18 Release Notes — JEP 416](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html): reflection implementation changes in Java 18 and compatibility scope.
