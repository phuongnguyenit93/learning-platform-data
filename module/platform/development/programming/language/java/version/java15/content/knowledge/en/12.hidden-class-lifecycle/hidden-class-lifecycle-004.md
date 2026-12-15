# Caches, References, and the Risk of Retaining Hidden Classes Longer Than Expected (Java 15+)

## 1. Why does the lifecycle of a hidden class matter?

A **hidden class** is a dynamically defined class, typically created via `MethodHandles.Lookup.defineHiddenClass(...)`. Introduced in **Java 15** and still supported in current Java, it suits frameworks generating temporary classes, interpreters, proxies, adapters, or runtime-generated code that do not need a binary name loadable like an ordinary Java class.

What makes hidden classes notable is not only that "you cannot use `Class.forName` to look up the class by its runtime name." They also have a **different lifecycle relationship with the class loader than ordinary classes**. If a system creates many hidden classes, reference-holding and caching mechanisms determine whether they can become eligible for JVM reclamation or stay alive longer than expected.

A system may:
- Create **thousands of hidden class definitions** from the same bytecode set or from different generated code versions.
- Store `Class<?>`, `MethodHandles.Lookup`, `MethodHandle`, instances, or callbacks in caches for reuse.
- Have no further business need for an old class yet still keep a **strong reference path** from a static field, singleton, thread, task queue, or cache.
- Increase **class metadata/metaspace** usage and related resources that a typical heap dump does not fully reflect.

The crux: **hidden** does not mean **self-freeing**, `WeakReference` does not guarantee a class will be reclaimed, and deleting a cache entry does not guarantee the JVM will immediately unload the class.

## 2. Two relationships with the defining class loader: default and STRONG

`defineHiddenClass` accepts options in `MethodHandles.Lookup.ClassOption`. For **lifecycle**, the key option is **`STRONG`**.

### 2.1. Default: the hidden class has a weak relationship with its defining loader

```java
// Illustrative snippet in code with a sufficiently privileged Lookup and valid byte[] bytes:
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(bytes, true);
Class<?> hiddenType = hiddenLookup.lookupClass();
```

This is an **illustrative snippet**, not a standalone program. With the default choice, a hidden class **can be unloaded even when its defining class loader remains reachable**, provided the JVM determines that the class no longer has necessary live references and decides to perform class unloading.

This differs from an ordinary Java class: an ordinary class loaded by a loader has a strong relationship with that loader; under general JLS rules, it only becomes eligible for unloading when its **defining class loader** can be reclaimed. Default hidden classes are permitted to have a shorter lifetime.

**"Can" does not mean "will happen immediately."** Unloading is an activity decided by the JVM/GC; a class may remain in memory for some time after it is no longer used.

### 2.2. `STRONG`: tying lifecycle to the defining loader

```java
// Illustrative snippet in code with a sufficiently privileged Lookup and valid byte[] bytes:
MethodHandles.Lookup hiddenLookup = MethodHandles.lookup()
        .defineHiddenClass(
                bytes,
                true,
                MethodHandles.Lookup.ClassOption.STRONG);
```

`STRONG` requires the hidden class to have a **strong relationship with the loader recorded as its defining loader**, similar to an ordinary class. According to the API documentation, this hidden class can only be unloaded when the defining loader becomes unreachable and can be reclaimed by GC. If the defining loader is long-lived (such as an application loader existing for the entire process), a hidden class using `STRONG` will generally not become eligible for independent unloading merely because an application cache was cleared.

| Property | Without `STRONG` (default) | With `ClassOption.STRONG` |
|---|---|---|
| Is it a hidden class? | Yes | Yes |
| `Class.isHidden()` | `true` | `true` |
| Can be found via `Class.forName(runtimeName)`? | No | No |
| Can it unload while the defining loader is still reachable? | **Yes, it can**, if other conditions permit and the JVM performs unloading | **No**, under the strong loader relationship contract |
| Many strong references to class/instance/handle remain? | They can prevent unloading | They can also prolong lifetime |
| When to use? | Temporarily generated implementation classes needing loader-independent reclamation | Classes needing the same lifetime as the loader or related ordinary classes |

**Important:** `STRONG` is a **class-definition-time option**, not a property that can be toggled on an existing hidden class. `Class.isHidden()` **does not tell you** whether a class was created with the `STRONG` option.

`ClassOption.NESTMATE` is a separate option, primarily about **nest membership and private access**, not a substitute for `STRONG` and not a cache-cleanup mechanism.

## 3. Reachability: which reference paths keep a class alive?

To reason about reclamation, distinguish the **referenced object** from **what creates a strong reference path to it**.

```text
GC root: static field / thread / singleton / registry / task queue
      |
      +--> Map<String, Class<?>> ---------> Class<?> hiddenType
      |
      +--> Map<String, Lookup> -----------> Lookup(hiddenType)
      |
      +--> Map<String, MethodHandle> -----> MethodHandle
      |                                      |
      |                                      +--> target or MethodType related to hidden class
      |                                      +--> receiver if bound via bindTo(instance)
      |
      +--> Map<String, Object> -----------> instance of hidden class
      |
      +--> listener/callback ------------> captured instance / bound handle
```

This is a diagram of **possible reference-retention paths**, not a specification of a single mandatory JVM data structure. If a strong reference path exists from a GC root to metadata or an object of a hidden class, the class may be retained longer than intended.

### Commonly forgotten objects

| Retained value | Why can it keep the hidden class alive? | Where references commonly arise |
|---|---|---|
| **Instance** of the hidden class | A live object needs its runtime class | Factories, listeners, callbacks, sessions, queues |
| **`Class<?>`** of the hidden class | A direct strong reference to the class object | `Map<String, Class<?>>`, reflection registries |
| **`MethodHandles.Lookup`** returned by `defineHiddenClass` | The lookup is tied to the hidden class as its lookup class | Lookup caches or retention in singletons |
| **`MethodHandle`** to a constructor/method | The handle has a target and/or `MethodType` involving the hidden class; a bound handle also holds its receiver | Delegate, callback, and adapter caches |
| **Lambda/closure** holding an instance or handle | A closure can capture references to objects/handles | Schedulers, event buses, executors, stream callbacks |
| **`ThreadLocal`** or task remaining in a queue | Long-lived threads can retain values/tasks | Thread pools, executors, request handlers |
| **Static field** of a long-lived class | A static registry becomes the starting point of a reference path | Global caches, plugin managers |

A **bound method handle** created with `someHandle.bindTo(instance)` is especially easy to overlook: at the API surface, it looks like a callable callback requiring no receiver argument, yet **the receiver is bound inside the handle**. Keeping a bound handle can also retain the instance and the hidden class.

Note that the **string name** of a hidden class itself does not keep the class alive; storing the `getName()` string is completely different from storing `Class<?>`, `Lookup`, or `MethodHandle`. However, a hidden class's runtime name is **not a stable ID** suitable as a long-term cache key either.

## 4. Functionally correct caches with the wrong lifecycle

### 4.1. A static `HashMap` can inadvertently cause long-term retention

Suppose a framework generates a hidden class per processing rule and stores its handle:

```java
// Illustrative snippet in a class with access privileges, not a standalone program.
static final java.util.Map<String, java.lang.invoke.MethodHandle> CACHE =
        new java.util.HashMap<>();

static void remember(String id, java.lang.invoke.MethodHandle handle) {
    CACHE.put(id, handle);
}
```

If `id` is always new and there is no `remove`/eviction step, the entry count grows without bound. Each handle can maintain a reference path to the hidden class, so even a **default** hidden class may not become eligible for unloading despite its weak relationship with the loader.

This is not necessarily a **heap leak of the entire object graph** in the sense that every object is unwanted; it can be **retention of class metadata, method handles, and runtime-generated objects** caused by cache design.

### 4.2. `clear()` only removes that cache's own references

```java
CACHE.remove(ruleId);  // Removes one specific mapping.
CACHE.clear();          // Removes all mappings in this cache.
```

These two calls only release **reference edges held by the cache itself**. They do not:
- Clear live local variables such as `instance`, `hiddenLookup`, or `Class<?> hiddenType`.
- Remove handles passed to registries or callbacks elsewhere.
- Make `MethodHandle` an object that can be `close()`d.
- Force GC to run or force the JVM to perform class unloading.
- Undo `STRONG` chosen when the class was defined.

Therefore, the claim "we called `clear` on the cache, so the class is guaranteed to be reclaimed" is **not guaranteed**.

### 4.3. Identical bytecode can produce multiple distinct runtime classes

Each call to `defineHiddenClass` can create **a new class definition**, even when the input `byte[]` is identical. Two `Class<?>` objects can:
- Both have `isHidden() == true`.
- Share the same defining class loader.
- Yet **not have the same class identity** (`==` evaluates to `false`).

Hence, caches keyed by business key should consider **reusing an implementation that is still valid**, rather than creating a new class on every request. When a new one must be generated due to generated-code changes, an invalidation mechanism is needed for the old version.

## 5. Java 17+ example: default/STRONG defined classes and cached handle

The following complete example distinguishes **class identity**, **handle caching**, and **weak observers**, while intentionally not waiting for GC or asserting unloading timing.

Prepare **three files** in the same directory. The first two will be compiled into classfiles; the implementation file is renamed with a `.bytes` extension so the third program loads the bytecode as a hidden class.

### 5.1. `Task.java`

```java
public interface Task {
    String execute();
}
```

### 5.2. `GeneratedTask.java`

```java
final class GeneratedTask implements Task {
    @Override
    public String execute() {
        return "ok";
    }
}
```

This file merely produces the **input classfile**. Having a package-private class in source does not by itself make it a hidden class; **`defineHiddenClass` at runtime** is what does that.

### 5.3. `HiddenCacheDemo.java`

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.ref.WeakReference;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

public class HiddenCacheDemo {
    private static final Map<String, MethodHandle> HANDLES = new HashMap<>();

    private static MethodHandles.Lookup define(byte[] bytes, boolean strong)
            throws IllegalAccessException {
        MethodHandles.Lookup caller = MethodHandles.lookup();
        return strong
                ? caller.defineHiddenClass(bytes, true, MethodHandles.Lookup.ClassOption.STRONG)
                : caller.defineHiddenClass(bytes, true);
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes = Files.readAllBytes(Path.of("GeneratedTask.bytes"));
        MethodHandles.Lookup weakLookup = define(bytes, false);
        MethodHandles.Lookup strongLookup = define(bytes, true);
        Class<?> weakType = weakLookup.lookupClass();
        Class<?> strongType = strongLookup.lookupClass();

        System.out.println("hidden=" + weakType.isHidden());
        System.out.println("different-definitions=" + (weakType != strongType));
        System.out.println("same-loader="
                + (weakType.getClassLoader() == strongType.getClassLoader()));

        MethodHandle constructor = weakLookup.findConstructor(
                weakType, MethodType.methodType(void.class));
        Task task = (Task) constructor.invoke();
        MethodHandle bound = weakLookup.findVirtual(
                weakType, "execute", MethodType.methodType(String.class))
                .bindTo(task);
        HANDLES.put("demo", bound);

        System.out.println("via-interface=" + task.execute());
        System.out.println("via-handle=" + (String) HANDLES.get("demo").invokeExact());
        WeakReference<Class<?>> watched = new WeakReference<>(weakType);
        System.out.println("weak-observer-with-strong-ref="
                + (watched.get() == weakType));
        System.out.println("cache-before=" + HANDLES.size());
        HANDLES.clear();
        System.out.println("cache-after=" + HANDLES.size());
    }
}
```

Because `HiddenCacheDemo` and the `GeneratedTask` classfile are in the **same default package** in this example, `MethodHandles.lookup()` at this call site has the privileges to call `defineHiddenClass` for that classfile. In real application code, use a **named package** and ensure the lookup class and classfile share the same runtime package with full privilege access; `publicLookup()` cannot be substituted arbitrarily.

The `define` method creates either a default hidden class or a hidden class with `ClassOption.STRONG`, rather than creating an ordinary class via `ClassLoader.defineClass`. Both are hidden classes.

### 5.4. Compile and run

Use JDK 17 or newer. On macOS/Linux:

```bash
javac --release 17 -encoding UTF-8 Task.java GeneratedTask.java HiddenCacheDemo.java
mv GeneratedTask.class GeneratedTask.bytes
java -cp . HiddenCacheDemo
```

In PowerShell:

```powershell
javac --release 17 -encoding UTF-8 Task.java GeneratedTask.java HiddenCacheDemo.java
Rename-Item GeneratedTask.class GeneratedTask.bytes
java -cp . HiddenCacheDemo
```

Renaming the extension **does not alter the bytecode**; it prevents the loader from automatically loading `GeneratedTask.class` by name as an ordinary class on the classpath during the experiment. At runtime, `Files.readAllBytes(Path.of("GeneratedTask.bytes"))` depends on the working directory; when deploying in a JAR, read bytecode using an appropriate resource API.

**Exact stdout:**

```text
hidden=true
different-definitions=true
same-loader=true
via-interface=ok
via-handle=ok
weak-observer-with-strong-ref=true
cache-before=1
cache-after=0
```

Conclusions **directly verifiable** from stdout:

- `hidden=true`: the default class was defined as a hidden class.
- `different-definitions=true`: two definitions from identical bytecode produce **two distinct `Class` identities**.
- `same-loader=true`: in the example, both classes share the same defining loader; this does **not** mean they share the same class identity.
- `via-interface=ok`: an object of the hidden class works through `Task`.
- `via-handle=ok`: a **bound `MethodHandle`** in the cache still invokes the instance's method.
- `weak-observer-with-strong-ref=true`: `WeakReference` **does not prevent** reading the class object while `weakType` is still strongly referenced in the same expression.
- `cache-before=1` and `cache-after=0`: clearing mappings works, **without proving the class has unloaded**.

**Do not misinterpret:** After `HANDLES.clear()`, `main` still has local variables such as `weakLookup`, `weakType`, `constructor`, `task`, `bound`, and `strongLookup`. Even if the JIT considers some variables no longer live near the end, clearing the cache **creates no guarantee** that all references are gone or that the class was unloaded. Moreover, the `STRONG` class remains bound to the defining loader even after the cache is cleared.

The program **does not call `System.gc()`** and does not print predictions about GC timing, because such results are not reliable as fixed stdout.

## 6. Strong references, `WeakReference`, and `ReferenceQueue`

### 6.1. `WeakReference<T>` only weakly holds the tracked object

```java
// Illustrative snippet in a method that already has Class<?> hiddenType.
java.lang.ref.WeakReference<Class<?>> probe =
        new java.lang.ref.WeakReference<>(hiddenType);

Class<?> current = probe.get();
if (current != null) {
    System.out.println(current.isHidden());
}
```

`WeakReference` does not keep `Class<?>` alive via a **strong reference of its own**. When the class is no longer strongly/softly reachable under GC rules, GC can clear the weak reference. However, if **any other strong reference path** to the class exists, `probe.get()` can still return the object.

Copy the result of `get()` into a **local strong variable `current`** before using it to avoid checking `get() != null` and then reading `get()` a second time only to encounter `null` due to GC in between. Having a weak reference cleared also does not tell you when the JVM has freed all class metadata.

If an operation needs to keep an object alive up to an exact point, `java.lang.ref.Reference.reachabilityFence(object)` is the current API to express that strong reachability boundary; it is **not a GC/cleanup command**.

### 6.2. `ReferenceQueue` is for receiving asynchronous notifications

A weak reference can be registered with a `ReferenceQueue<Class<?>>` to **observe** when the reference is cleared and enqueued by GC. However:

- There is no guarantee that GC will occur at a predetermined time.
- There is no guarantee that an unused hidden class will be unloaded immediately.
- `poll()` may return `null` because the queue does not yet have an element.
- A test based on "after 100 ms or after one `System.gc()` the queue must contain an element" is **flaky**.

`ReferenceQueue` helps perform cleanup bookkeeping once signaled; business cleanup policies, TTL, size bounds, and shutdown handling are still needed independently.

### 6.3. The `WeakHashMap` trap: weak keys, strong values

An easily mistaken cache fix is:

```java
// Dangerous illustration, not recommended as-is:
java.util.Map<Class<?>, java.lang.invoke.MethodHandle> cache =
        new java.util.WeakHashMap<>();
cache.put(hiddenType, boundHandle);
```

`WeakHashMap` holds **weak keys**, but **strong values**. If `boundHandle` has a target/reference/receiver that retains `hiddenType` itself, the graph can become:

```text
WeakHashMap -> value MethodHandle (strong) -> class or instance
      ^                                      |
      |---------- key Class<?> (weak) <------+
```

The value keeps the class/key strongly reachable through another path, so the entry **does not automatically disappear merely because the key is declared weak**. The Oracle Javadoc for `WeakHashMap` explicitly warns about values referring back to keys (directly or indirectly).

For caches holding method handles bound to hidden classes, **do not treat `WeakHashMap<Class<?>, MethodHandle>` as a default anti-retention solution**. Inspect the entire reference graph; consider bounding the cache/invalidating by lifecycle or using structures where values do not retain keys, instead of simply swapping `HashMap` for `WeakHashMap`.

**`SoftReference` is not a reliable TTL solution either:** it lets GC decide when to clear based on memory policy rather than creating an "expire after N minutes" contract.

## 7. Designing caches so they do not retain classes indefinitely

### 7.1. Cache only when the benefit outweighs class-generation cost

If a class is generated from a stable template and many requests share the same behavior, creating a new hidden class per request can waste class metadata and CPU. You can cache **by a stable business key** (e.g., template ID + version, codegen configuration) and reuse the same handle or instance if they match the contract and are thread-safe.

Conversely, a global cache with a unique key per request achieves no real reuse while increasing live class count and references. When reuse is unnecessary, avoid letting instances, handles, or `Lookup` escape the processing scope.

### 7.2. Bound capacity and define an invalidation policy

A production cache needs at least properties appropriate to the business domain:

- **Size bounds** (maximum entries/weight) or appropriate eviction; do not use an unbounded `ConcurrentHashMap` merely because it is thread-safe.
- **TTL/idle expiry** if versions stop being used over time; expiration must be implemented by an appropriate cache/library, not as a built-in feature of `HashMap`.
- **Invalidation on plugin/template update**, tenant/session destruction, or module shutdown.
- **No scope leakage**: a cache belonging to a module/tenant should end its lifecycle with that module/tenant, not be retained by a process-wide singleton.
- **Do not keep a full-privilege `Lookup` longer than necessary**; keep narrowed/scoped handles if the design allows.
- **Coordinate with in-flight operations**: eviction does not automatically "cancel" an active call using a handle/instance. Separate the policy for rejecting new work from references held by currently executing tasks.

Example of an **illustrative** helper (not a GC mechanism or a complete production cache):

```java
import java.lang.invoke.MethodHandle;
import java.util.HashMap;
import java.util.Map;

final class HandleRegistry {
    private final Map<String, MethodHandle> entries = new HashMap<>();

    void put(String key, MethodHandle handle) {
        entries.put(key, handle);
    }

    MethodHandle get(String key) {
        return entries.get(key);
    }

    void invalidate(String key) {
        entries.remove(key);
    }

    void clear() {
        entries.clear();
    }
}
```

This helper is not thread-safe, has no capacity bound, and has no TTL; **it only illustrates explicit invalidation**. In real usage, add concurrency control and access-based bounds; removing an entry only drops the reference owned by the registry, not a command to unload the class.

### 7.3. When caching data associated with `Class<?>`

`ClassValue<T>` is the current API for computing values associated with a `Class<?>` and is often worth considering over a manual global map when the problem is genuinely **class-attached metadata**. However, it does not replace analyzing the reference graph of method handles/instances or address the `STRONG` option. Choose `ClassValue` only when ownership and invalidation/computation semantics fit the API.

Similarly, a `WeakReference<MethodHandle>` can let a handle disappear before reuse; code must handle cache misses and regenerate safely. Weak caching is not automatically optimal: it can hurt performance, increase class generations, and create extra temporary metadata.

## 8. `STRONG` is no substitute for cache management

A common misunderstanding: enabling `STRONG` to "keep the class stable," then hoping clearing the cache will let the class unload. Those two steps conflict if the defining loader remains reachable.

**With default hidden classes:**
- Removing strong references from caches and other scopes **can** make the class eligible for unloading even while the loader remains alive.
- Eligibility does not force the JVM to run class unloading or set a reclamation deadline.
- Keeping a live instance or method handle is a sufficient reason for the class to remain alive.

**With `STRONG` hidden classes:**
- Unloading eligibility is **tied to the reclaimability of the defining loader** per the API contract.
- If the loader is an application loader living for the entire process, repeatedly creating many `STRONG` hidden classes risks keeping class metadata until the loader's lifecycle ends.
- The solution is not calling `System.gc()` repeatedly, but **choosing the right definition option**, avoiding duplicate class creation, managing loaders/modules, and designing caches with clear lifecycles.

If the goal is generating short-lived classes independent of the loader, by default **`STRONG` is unnecessary**. If the hidden class has a tight lifecycle relationship with an ordinary class/loader and must coexist accordingly, `STRONG` may be justified. Base the decision on concrete runtime requirements, not on the name sounding "safer."

## 9. Monitoring: do not use a single GC run as proof

### 9.1. Distinguish heap memory from class metadata

A dynamic Java service can experience:
- Heap growth due to cache keys, values, handles, instances, or captured data.
- Metaspace/class metadata growth due to many live class definitions.
- CPU time growth from repeatedly defining/verifying/linking/initializing many classes.
- Rising class loading/unloading counts that **do not identify the cause of retention** without combining reference traces and JVM specifics.

Looking solely at `Runtime.getRuntime().totalMemory()`/heap usage is insufficient to conclude that hidden classes have unloaded or that metaspace is healthy.

### 9.2. Practical observation sources

With **HotSpot JDK 17+**, you can use JVM logging:

```bash
java -Xlog:class+load=info,class+unload=info -cp . HiddenCacheDemo
```

This command is for **observing class load/unload events**, not turning them into output that must appear immediately. A short run may have no unload events, and log line counts depend on the JVM/JDK, so **they were not included in the sample stdout** of section 5.

In a long-running service, you can combine:
- Class load/unload counts and live class counts from JVM management/JMX over time rather than a single snapshot.
- Flight Recorder/JFR or JVM diagnostic tools supported in your actual environment.
- Monitoring metaspace, heap cache size/hit/miss/eviction, `defineHiddenClass` call counts, and active template/plugin versions.
- Analyzing retention paths from GC roots (static fields, thread-locals, event registrations, method handles) when abnormal growth appears.

**Limitation:** unloading counts and event granularity can vary across JVM implementations or GC configurations; do not build business logic around a specific log count.

### 9.3. Do not test GC with timeouts

Tests like:

```java
System.gc();
Thread.sleep(100);
assert weakReference.get() == null;
```

are **unreliable**: `System.gc()` is a request/hint, not a guarantee of class unloading; sleeping creates no contract. Furthermore, the compiler/JIT may optimize local variable liveness differently than a source reader expects.

For unit tests, test **deterministic behavior**:
- Cache `put/get/invalidate/clear` returns expected sizes and results.
- Two hidden class definitions from the same bytecode have distinct `Class<?>` identities.
- Interfaces/`MethodHandle`s work before clearing the cache.
- No unintended retained entries remain in application-managed registries.
- Close/shutdown properly cleans up designed registrations, callbacks, and thread-locals.

Meanwhile, actual class unloading capability and metaspace stability should be evaluated through **integration/soak tests**, observing trends with appropriate instrumentation rather than drawing absolute conclusions from a single GC call.

## 10. Failure-prone scenarios

| Symptom | Causes to inspect | Well-founded remediation |
|---|---|---|
| Metaspace grows steadily while generating classes | Repeated `defineHiddenClass`, caches retaining classes/handles; possibly `STRONG` | Audit definitions per key, chosen class options, cache entries, retention paths |
| `WeakReference<Class<?>>.get()` does not return null | Class/`Lookup`/instance/handle still alive elsewhere; or no appropriate GC yet | Find GC roots and remove application-owned references; do not force deadlines |
| `WeakHashMap` does not shrink automatically | Strong value references back to key or external strong references exist | Inspect the key-value graph; do not confuse weak keys with weak values |
| Called `cache.clear()` but class still remains | Local variables, other registries, running tasks, or `STRONG` bound to loader | Check all scopes; for `STRONG`, examine loader lifecycle |
| Plugin stopped but classloader not reclaimed | Callbacks/statics/thread-locals/tasks holding the plugin loader or classes | Clean up registrations, tasks, and handles; trace strong reference paths |
| Multiple definitions from identical `byte[]` | Not caching/reusing by business key, or constant cache misses | Design reuse, bounded caching, and version-change invalidation |
| Unload tests pass sometimes and fail sometimes | Relying on GC timing, sleep, `System.gc()` | Switch to deterministic tests; measure lifecycle with soak tests |
| `Class.isHidden()` is `true` but unclear if `STRONG` | `isHidden()` does not expose class options | Record options at factory definition time; do not guess from name/class |
| New weak-value cache constantly misses | Handles reclaimed by GC before reuse, forcing class regeneration | Measure hit rate, define counts, and memory trade-offs in practice |
| Using hidden class runtime name as cache key | Name is not a linkable binary name and is unstable across definitions | Use business ID/template/version, managing class identity separately when needed |

## 11. Lifecycle design and verification workflow

1. **Determine who owns class creation:** one request, one plugin session, one tenant, or the entire application? Do not put a class in a global cache if it only has a per-request lifetime.
2. **Determine whether `STRONG` is truly needed:** short-lived classes generated in bulk should usually preserve loader-independent unloading; classes needing tight coupling to a loader may have a reason for `STRONG`.
3. **Inventory all reference paths:** `Class<?>`, `Lookup`, `MethodHandle`, instances, callbacks, `ThreadLocal`, queues, static registries, lambda captures.
4. **Choose the right cache key:** stable business key + version; avoid using hidden class runtime names as external IDs.
5. **Set explicit bounds:** maximum entries/weight, TTL or eviction, behavior on plugin version changes and shutdown.
6. **Design invalidation:** unregister event listeners, stop queues/tasks when needed, clear thread-locals, remove from cache by the proper owner. Recognize that callers actively using an object are entitled to hold references until finished.
7. **Measure and test:** verify cache sizing/hit/miss, define counts, and live class counts; observe heap/metaspace and class unloading in long-running environments.
8. **Do not promise GC determinism:** only assert verifiable business invariants; any interpretation of unloading timing must respect the JVM specification.

## 12. Key takeaways

A **default hidden class** can be unloaded by the JVM independently of its defining loader, but only when reachability conditions permit and the JVM actually decides to unload it. `ClassOption.STRONG` changes that condition to tie lifecycle to the defining loader; it does **not** make caches clean themselves up.

In practice, the source of retention is usually **a strong reference the developer stopped thinking about**: a `MethodHandle` cache, `Lookup`, `Class<?>`, bound callback, instance, or long-lived registry. `WeakReference`, `WeakHashMap`, `clear()`, and `System.gc()` each have specific scopes of effect; none of them is a guarantee to "free the class right now."

Reliable design means **choosing class options according to lifecycle**, **managing bounded caches with explicit cancellation**, **identifying every reference owner**, and **measuring with JVM signals rather than inferring from a single GC test**.

### Applicable official documentation

- [Oracle Java SE 26 — `MethodHandles.Lookup` (hidden class, class loader relationship)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).
- [Oracle Java SE 26 — `MethodHandles.Lookup.ClassOption.STRONG`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html).
- [Oracle Java SE 26 — `WeakReference`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ref/WeakReference.html), [`ReferenceQueue`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ref/ReferenceQueue.html), [`Reference.reachabilityFence`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ref/Reference.html).
- [Oracle Java SE 26 — `WeakHashMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/WeakHashMap.html), [`ClassValue`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassValue.html).
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371) (feature introduced in Java 15; APIs actively used in current Java).
