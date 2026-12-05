# Shared Class Metadata vs. Application Instance State

## 1. Why Distinguish Class Data from Object State?

In a Java application, many objects can be created from the same class. Some information describes the structure and behavior of the class and is managed by the JVM; some data belongs to each individual instance; and some objects are referenced concurrently by multiple instances or multiple threads.

If these concepts are lumped together as one kind of "shared memory", designs easily run into bugs:

- Placing per-request or per-user data in a static field causes requests to overwrite each other's state.
- Assuming an instance field is always private even when multiple threads hold a reference to the same object.
- Assuming `static final` means the object is immutable and thread-safe.
- Confusing class metadata with static application state.
- Confusing Class Data Sharing (CDS) across JVM processes with processes sharing a mutable static field.
- Holding a class loader in a global cache, preventing classes and plugins from being unloaded.

This lesson belongs to the **JVM and Performance** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on distinguishing class metadata, static state, instance state, and objects shared via references; understanding class loader identity, class initialization, the Java Memory Model, memory footprint, and the implications for performance measurement. The principles from Java 5 still apply in modern Java; details that depend on HotSpot/JDK or newer APIs are explicitly noted rather than treating implementation details as Java SE guarantees.

## 2. Four Concepts to Separate

| Concept | Ownership scope | Example |
|---|---|---|
| Class metadata | A class definition in the JVM | Class name, method/field metadata, runtime constant pool |
| Static class state | A runtime Class created by a defining class loader | Static counter, class-level configuration, static cache |
| Instance state | A specific object | id, status, balance of an Order |
| Shared object state | An object pointed to by multiple references | Cache, registry, connection pool, singleton |

Class metadata describes the structure and behavior of a class. A static field is class-level data, not the entirety of metadata. An instance field is data belonging to an object. An object can be referenced from multiple places, so its internal state can become shared state even if the field holding the reference resides in another instance.

For example, two OrderService instances may have two separate sets of fields, but if both hold a reference to a static Map, the map's contents are shared data.

## 3. Conceptual Memory Model

The JVM Specification describes runtime data areas with different purposes and scopes:

~~~text
JVM process
|
+-- Vùng dữ liệu theo class / method area (khái niệm)
|     +-- Cấu trúc runtime của class/interface
|     +-- Runtime constant pool
|     +-- Dữ liệu method và constructor
|
+-- Heap (được chia sẻ giữa các thread trong JVM)
|     +-- Object A: instance fields
|     +-- Object B: instance fields
|     +-- Static references / Class mirror theo implementation
|     +-- Shared cache, collection, service objects
|
+-- Thread 1 stack                 Thread 2 stack
|     +-- Stack frames                   +-- Stack frames
|     +-- Local references               +-- Local references
|             |                                  |
|             +-----------+----------------------+
|                         v
|                  Shared object
~~~

This is a conceptual model, not a mandatory memory address layout. The JVM Specification defines data areas and semantics; it does not require every JVM to store each kind of field at a specific address or layout.

In modern HotSpot, class metadata is typically stored in Metaspace; objects and arrays are allocated on the heap; the `java.lang.Class` mirror is an object on the heap. Static field layout and other internal details can vary by implementation/version. Do not write code assuming static fields always live in Metaspace or that all objects have the same header size.

## 4. What Does Class Metadata Contain?

Class metadata is the information the JVM needs to link, verify, and execute a class. It can include:

- Name and modifiers of the class/interface.
- Superclass and interfaces relationships.
- Field descriptors: names, descriptors, modifiers.
- Method/constructor descriptions and related bytecode.
- Runtime constant pool and symbolic references.
- Annotation metadata from the class file.
- Information supporting verification, linking, and dispatch.

Class metadata belongs to a specific class definition at runtime. Two classes with the same binary name defined by two different class loaders are not necessarily the same class.

Metadata is not the place to store each instance's business data. For example, the `Order.status` value of each order belongs to object state; the information "class Order has a field named status of type String" belongs to class metadata.

## 5. Static Fields Are Class State, Not Instance State

A static field is accessed through the class and shared among instances of the same runtime class:

~~~java
public final class RequestCounter {

    private static long totalRequests;

    private long requestsHandledByThisInstance;

    public void recordRequest() {
        totalRequests++;
        requestsHandledByThisInstance++;
    }

    public static long getTotalRequests() {
        return totalRequests;
    }

    public long getLocalCount() {
        return requestsHandledByThisInstance;
    }
}
~~~

If you create two instances a and b:

- The `requestsHandledByThisInstance` fields of a and b are two independent fields.
- `totalRequests` is a static field of the runtime class RequestCounter; both instances access that same variable.

Static fields are suitable for data that truly has class scope, such as constants, registries with a clear lifecycle, or shared immutable configuration. Do not use static merely to avoid passing dependencies or to "save objects" when the data actually belongs to each request/user/session.

## 6. Within What Scope Is a Static Field Shared?

A static field is not a global variable across all JVMs. It is tied to a class definition created by a defining class loader inside one JVM.

Suppose two independent class loaders both define `com.example.PluginConfig`:

~~~text
JVM
|
+-- Loader A
|     +-- Class com.example.PluginConfig
|            +-- static cache A
|
+-- Loader B
      +-- Class com.example.PluginConfig
             +-- static cache B
~~~

Two classes with the same name but different defining loaders have separate static state and separate class identities. An instance of the class defined by Loader A cannot be treated as an instance of the same-named class defined by Loader B.

This matters in plugin systems, application servers, hot deployment, scripting engines, and environments with multiple modules/class loaders. Do not assume "one class name corresponds to exactly one static field across the entire process".

## 7. Instance Fields Belong to Each Object

An instance field is the state tied to a specific instance:

~~~java
public final class ShoppingCart {

    private final String ownerId;
    private int itemCount;

    public ShoppingCart(String ownerId) {
        this.ownerId = ownerId;
    }

    public void addItem() {
        itemCount++;
    }

    public String getOwnerId() {
        return ownerId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Each call to `new ShoppingCart(...)` creates an object with its own instance state. `ownerId` and `itemCount` of cart A do not share field storage with cart B.

However, "instance field" does not mean "only one thread can access it". If an object is shared via reference, multiple threads can read or write that instance field concurrently. Object ownership scope and thread access rights are two separate concerns.

## 8. A Private Reference Does Not Guarantee a Private Target Object

A reference field can reside in each instance yet point to the same object:

~~~java
public final class Service {

    private final SharedCache cache;

    public Service(SharedCache cache) {
        this.cache = cache;
    }
}
~~~

Two Service objects can have two separate `cache` fields in terms of field slots, yet both point to the same SharedCache.

~~~text
Service A ----+
              |
              v
          SharedCache
              ^
              |
Service B ----+
~~~

Therefore, when analyzing thread safety and memory footprint, examine the entire object graph: which fields hold references, which references point to shared objects, and whether those objects are mutable.

Do not conclude an object is independent merely because it was created with `new` in one place. After passing the reference via a constructor, setter, collection, or message queue, the object can be used by multiple components concurrently.

## 9. Static Final Does Not Automatically Make an Object Immutable

`static final` only prevents reassigning the reference variable after initialization. It does not automatically make the referenced object immutable:

~~~java
public final class SharedSettings {

    public static final Map<String, String> VALUES =
        new HashMap<String, String>();

    private SharedSettings() {
    }
}
~~~

Other code can still call `VALUES.put(...)`. The reference is final, but the map's contents are mutable and shared.

To share data safely, prefer immutable objects:

- Private and final fields.
- Provide no setters that mutate state.
- Do not expose internal mutable collections or arrays.
- Perform defensive copies when receiving/returning mutable data.
- Ensure the constructor does not let `this` escape before completion.

`Collections.unmodifiableMap()` creates a view that prevents callers from modifying through that view, but if other code still holds a reference to the backing map, the backing map can still change. This is not deep immutability.

In Java 10+, `Map.copyOf()` creates an unmodifiable copy using the modern API; this is a newer API and should not be used in code that must run on Java 5. Regardless of which approach you use, remember that copies are usually shallow: mutable objects inside the map can still be modified.

## 10. Compile-Time Constants and Constant Inlining

A `static final` primitive or `String` variable initialized with a constant expression can be a constant variable per the Java Language Specification. The compiler may embed its value directly into client class bytecode at compile time.

Example:

~~~java
public final class ProtocolDefaults {
    public static final int DEFAULT_PORT = 8443;
    public static final String SCHEME = "https";

    private ProtocolDefaults() {
    }
}
~~~

If a library changes `DEFAULT_PORT` and releases a new version, previously compiled clients may still contain the old value until they are recompiled. This is the difference between a constant variable and a regular static field.

Do not use public compile-time constants for configuration values that need to change independently of client compilation. For runtime configuration, use a configuration object/service with a clear lifecycle.

A `static final SomeObject` is not a constant variable in this sense merely because the reference is final; nor does that object automatically become immutable.

## 11. Class Initialization and When Static State Is Created

The JVM initializes a class before it is first used under Java's active-use conditions. Static field initializers and static initializer blocks run during class initialization.

Example:

~~~java
public final class ApplicationRegistry {

    private static final Map<String, String> SERVICES;

    static {
        Map<String, String> services =
            new HashMap<String, String>();

        services.put("catalog", "CatalogService");
        services.put("billing", "BillingService");

        SERVICES = Collections.unmodifiableMap(services);
    }

    private ApplicationRegistry() {
    }

    public static String find(String name) {
        return SERVICES.get(name);
    }
}
~~~

Class initialization is synchronized by the JVM. Other threads will not observe the class in a successfully initialized state before initialization completes. If static initialization fails, the class can enter an erroneous state and subsequent uses may continue to fail.

Do not perform long network I/O, external service calls, or unbounded waits inside a static initializer. Doing so can block the first thread using the class and create dependency cycles between classes.

## 12. Class Initialization and Safe Publication

Class initialization rules provide an important synchronization point: static values set during class initialization are safely published to threads using the class after initialization completes.

The initialization-on-demand holder idiom uses this mechanism to create a lazy singleton:

~~~java
public final class MetricsRegistry {

    private MetricsRegistry() {
    }

    private static class Holder {
        private static final MetricsRegistry INSTANCE =
            new MetricsRegistry();
    }

    public static MetricsRegistry getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

The Holder class is only initialized when `getInstance()` is called for the first time. This works since Java 5 and requires no double-checked locking.

Safe publication does not make all operations on the singleton object thread-safe. If MetricsRegistry contains a mutable map or counter, update operations still need appropriate concurrency control.

Do not use the word "singleton" to imply "immutable", "race-free", or "one instance across the entire JVM". A different class loader can create a different class definition and a different singleton.

## 13. Instance State Can Be Published Safely or Unsafely

An object created in a constructor and then passed to another thread must be published properly. If a reference escapes before the constructor finishes, another thread can observe an incomplete state.

Example of what not to do:

~~~java
public final class Listener {

    private int limit;

    public Listener(EventBus bus) {
        bus.register(this);
        limit = 100;
    }
}
~~~

If `register(this)` allows another thread to invoke the object immediately, the listener has escaped before `limit` is assigned.

A safer approach is to complete initialization first and register afterward:

~~~java
public final class Listener {

    private final int limit;

    public Listener() {
        limit = 100;
    }

    public void register(EventBus bus) {
        bus.register(this);
    }
}
~~~

Final fields have special semantics in the Java Memory Model if the object is properly constructed and `this` does not escape during construction. However, a final field does not protect a referenced mutable object if that object is shared and modified concurrently.

## 14. Shared State and the Java Memory Model

Static fields and shared objects can be accessed by multiple threads. If there are concurrent reads/writes without an appropriate happens-before relationship, the program can have a data race.

Example:

~~~java
public final class UnsafeCounter {

    private static int count;

    public static void increment() {
        count++;
    }

    public static int get() {
        return count;
    }
}
~~~

`count++` is not a single atomic operation; it consists of read, add, and write. Multiple threads can overwrite each other's results. Without proper synchronization or volatile, threads also lack visibility guarantees as intended by the program.

Common solutions:

- Use `synchronized` to protect invariants and compound operations.
- Use `AtomicInteger`/`AtomicLong` for simple atomic updates.
- Use locks from `java.util.concurrent.locks` when specific lock control is needed.
- Use immutable state and safe publication.
- Use concurrent collections for the operations those collections guarantee.

Choose the mechanism based on the invariant to protect. Simply adding `volatile` does not make `count++` atomic.

## 15. Static Synchronized and Instance Synchronized Lock Differently

A `synchronized` instance method locks the monitor of `this`. A `static synchronized` method locks the monitor of the corresponding `Class` object.

~~~java
public final class Account {

    private long balance;

    public synchronized void deposit(long amount) {
        balance += amount;
    }

    public static synchronized void refreshSharedPolicy() {
        // Khóa Account.class
    }
}
~~~

Two threads calling `deposit()` on the same Account contend on that instance's monitor. Two threads calling `deposit()` on two different instances do not automatically lock each other out.

`refreshSharedPolicy()` uses the monitor of `Account.class`; it does not automatically lock Account instances. Therefore, `static synchronized` and instance `synchronized` do not share a common lock.

If static policy and instance state need to change consistently together, design an explicit lock/invariant rather than assuming the two kinds of synchronized coordinate automatically.

## 16. Shared Object Does Not Mean Static Object

An object can be shared without any static field. Common sharing paths:

- An object passed into the constructors of multiple services.
- An object placed in a dependency injection singleton scope.
- An object put into a concurrent collection.
- An object sent through an executor task or callback.
- An object held in a thread-safe registry.
- An object captured in a lambda/anonymous inner class and then used concurrently by multiple threads.

Conversely, a static field can point to an immutable object that requires no locks for reads. The issue is not the `static` keyword alone, but whether the object is mutable, how many threads access it, and what publication/coordination rules exist.

Analyzing shared state via the reference graph and ownership is usually more accurate than merely searching for the `static` keyword in source code.

## 17. ThreadLocal Is Per-Thread State, Not Per-Request State

`ThreadLocal` creates a separate value per thread. It can be useful for thread-bound context, but does not automatically match the request lifecycle in applications using thread pools.

If a thread processes request A and is then reused for request B, a `ThreadLocal` value may remain if the code does not clear it. That can leak identity, tenant, or transaction context across requests.

Rules:

- Only use when semantics are genuinely per-thread.
- Set values within a controlled scope.
- Call `remove()` in `finally` when the work finishes.
- Do not use `ThreadLocal` to pass context across asynchronous boundaries to another thread.
- With modern frameworks, consider framework-supported context propagation.

`ThreadLocal` is not shared static state across all threads, but the internal map of `ThreadLocal` is attached to each thread and values can still keep objects alive longer than expected.

## 18. Class Data Sharing (CDS) Is Not Shared Static State

HotSpot has a Class Data Sharing (CDS) feature to store certain class data in an archive and allow other JVM processes to reuse the archived data according to runtime mechanisms. AppCDS extends archive capability to application classes in eligible JDKs.

CDS aims to reduce startup time and/or the footprint of certain class data. It does not turn an application's mutable static field into a variable updated concurrently by multiple JVM processes.

Important distinctions:

| Concept | What is shared? |
|---|---|
| Static field | Value tied to a runtime class within one JVM and defining class loader |
| Shared object in heap | Object accessed by multiple threads/references within a JVM |
| CDS archive | Archived class data shared by the runtime via CDS mechanisms |
| IPC/shared memory | Data across processes via OS mechanisms or separate services |

Some JDKs support archived heap objects in CDS; details and limits depend on the release. Do not infer that every static field or mutable application object is shared across processes.

CDS/AppCDS is a deployment/runtime optimization, not a mechanism for synchronizing business data between service instances.

## 19. Class Metadata, Heap, and Metaspace

In modern HotSpot, Metaspace uses native memory to manage class metadata. The heap holds application objects and arrays. However, the name "method area" in the JVM Specification is a logical area, not a requirement that an implementation have a physical area with that name.

Notes:

- Do not measure Metaspace using heap usage.
- Do not assume increasing `-Xmx` solves every native memory exhaustion error.
- A class loader can keep class metadata alive longer than desired.
- Static fields holding references to heap objects can keep object graphs alive.
- Class unloading depends on the class loader becoming eligible for unloading and runtime behavior.

PermGen was an older HotSpot mechanism prior to Java 8 and should not be used as a model for modern JDKs. With modern JVMs, observe Metaspace and native memory according to the tools/runtime in use.

## 20. Static Caches Can Keep Object Graphs and Class Loaders Alive

A static map can hold references to thousands of objects. If a value or key points to a class, callback, or object belonging to a plugin class loader, that cache can keep the entire loader alive and prevent class unloading.

Risky example:

~~~java
public final class GlobalRegistry {

    private static final Map<ClassLoader, Object> CACHE =
        new HashMap<ClassLoader, Object>();

    public static void register(
            ClassLoader loader,
            Object pluginState) {
        CACHE.put(loader, pluginState);
    }
}
~~~

Without an unregister mechanism, the static map can hold the loader and plugin state indefinitely. When the plugin is undeployed, its classes remain ineligible for unloading because strong references remain.

Solutions must follow lifecycle:

- Unregister when the plugin/service stops.
- Remove entries and references to the object graph.
- Avoid unbounded global caches without eviction or limits.
- Use weak references when semantics genuinely fit, while understanding reference queues and cleanup.
- Monitor class loader count and Metaspace during repeated redeployments.

`WeakHashMap` is not an automatic fix for every cache; if the value points back to the key or retains the loader through the object graph, the key can still stay alive. Clear ownership design remains more important than picking a weak collection by intuition.

## 21. Analyzing Memory Footprint Within the Right Scope

When investigating memory growth, separate the categories:

| Memory source | Question to answer | Tools/perspective |
|---|---|---|
| Instance objects | Are there too many instances or is the object graph too large? | Heap dump, histogram |
| Static reachable objects | Which objects are held by static caches/registries? | Heap dump, GC roots |
| Class metadata | Are many classes or class loaders not being unloaded? | Metaspace metrics, class loading metrics |
| Thread stacks | Are there too many threads or large stacks? | Thread count, native memory |
| Direct/native memory | Are direct buffers or native allocations growing? | Buffer pool metrics, Native Memory Tracking when enabled |
| Code cache | How much space does JIT compiled code take? | JVM runtime metrics |
| Shared archive | Is CDS being used and what is its benefit? | JDK startup/runtime diagnostics |

Heap dumps help trace object graphs and GC roots; histograms show which object types occupy large counts. Class loading/unloading and Metaspace metrics help investigate metadata. Do not conclude "static caused a leak" solely from heap growth; find the strong reference path keeping objects alive.

## 22. Measuring Performance: Avoid Mis-Benchmarking Class State vs. Instance State

Comparing a static field against an instance field with a simple loop easily leads to wrong conclusions because the JIT can inline, constant-fold, eliminate allocations, or optimize away the measurement itself.

When benchmarking:

- Use representative workloads and inputs that the compiler cannot eliminate.
- Measure multiple iterations, warm up the JVM, and examine the result distribution.
- Separate allocation cost from field access cost.
- Check contention if multiple threads update shared state concurrently.
- Measure allocation rate, GC, throughput, and p95/p99 latency.
- Use JMH for microbenchmarks instead of writing your own timing loops.
- Use a profiler/JFR to identify actual hot paths.

Do not claim a static field is always faster than an instance field or vice versa. Optimization depends on object layout, access patterns, cache locality, escape analysis, JIT, and contention.

## 23. Designing Data by Ownership Scope

A practical guideline:

| Data kind | Appropriate place |
|---|---|
| Immutable class constant | `static final` |
| Shared, immutable configuration | Safely published immutable static/configuration object |
| State of an entity/request | Instance or dedicated request context object |
| Shared cache | Component with clear ownership, concurrency policy, and eviction |
| Data across JVM processes | Database, message broker, distributed cache, or IPC |
| Data tied to a thread | `ThreadLocal` with explicit cleanup, only when semantics fit |

Place data close to its true owner. Per-request state should not be put in static fields; shared data should not be unnecessarily duplicated in every instance; cross-process data should not be assumed shareable via static fields.

If scope is unclear, answer three questions: who owns the data, who can read/write it, and when must the data expire?

## 24. Comprehensive Example: Separating Immutable Class Configuration and Instance State

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public final class OrderPolicy {

    private static final Map<String, Integer> LIMITS;

    static {
        Map<String, Integer> values =
            new HashMap<String, Integer>();

        values.put("standard", Integer.valueOf(20));
        values.put("priority", Integer.valueOf(100));

        LIMITS = Collections.unmodifiableMap(values);
    }

    private final String orderId;
    private final String tier;
    private int acceptedItems;

    public OrderPolicy(String orderId, String tier) {
        if (orderId == null || tier == null) {
            throw new IllegalArgumentException("Missing order data");
        }

        this.orderId = orderId;
        this.tier = tier;
    }

    public synchronized boolean acceptItem() {
        Integer configuredLimit = LIMITS.get(tier);

        if (configuredLimit == null
                || acceptedItems >= configuredLimit.intValue()) {
            return false;
        }

        acceptedItems++;
        return true;
    }

    public String getOrderId() {
        return orderId;
    }

    public synchronized int getAcceptedItems() {
        return acceptedItems;
    }
}
~~~

In the example:

- `LIMITS` is class-level configuration data, initialized once for the runtime class and published only as an unmodifiable view.
- `orderId`, `tier`, and `acceptedItems` are per-instance state.
- `acceptedItems` is mutable, so related read/write operations are synchronized on the same instance.
- Two OrderPolicy objects have separate counters while sharing the policy map.
- An unmodifiable map does not mean every object inside the map is immutable; this example is safer because the values are immutable `Integer`s.

If configuration needs runtime reloading, do not mutate the shared map arbitrarily. You can swap an immutable snapshot via a volatile reference or a synchronized configuration management mechanism, then clarify whether in-flight requests use the old or new snapshot.

## 25. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Putting request state into a static field | Requests/users overwrite each other's state | Use instance or request context |
| Thinking static is global across JVMs | Wrong sharing model | Static belongs only to a runtime class in one JVM |
| Thinking instance fields are always thread-confined | Races when objects are shared | Define owner and concurrency policy |
| Thinking `static final` makes an object immutable | Mutable object still gets modified | Use immutable objects/defensive copies |
| Thinking class metadata is static application data | Confuses data areas and semantics | Separate metadata from static fields |
| Confusing CDS with shared static state | Wrong expectations of cross-process sharing | Use IPC/distributed storage for cross-process data |
| Thinking class name determines class identity | Conflicts across class loaders | Consider the defining loader as well |
| Static cache without lifecycle | Keeps object graphs and class loaders alive | Evict/unregister per lifecycle |
| Using `ThreadLocal` without `remove` | Context leaks across thread pool reuse | Clean up in `finally` |
| Using `volatile` instead of atomic compound updates | Lost updates still occur | Atomic types, locks, or `synchronized` |
| Thinking a singleton is automatically thread-safe | Mutable state still races | Protect invariants inside the singleton |
| Inferring Metaspace from heap usage | Misses native/class metadata growth | Monitor each memory domain individually |
| Benchmarking static vs. instance with a timing loop | Conclusions skewed by JIT optimizations | Use JMH and a profiler |

## 26. Self-Check Exercises

### Exercise 1 — Class metadata

How does class metadata differ from instance state?

**Answer:** Metadata describes the structure/behavior of a class definition; instance state holds the field values of a specific object.

### Exercise 2 — Static scope

Do two classes with the same binary name created by two different defining class loaders share static fields?

**Answer:** No. They are two different runtime class identities and have separate static state.

### Exercise 3 — Reference sharing

Two instances have separate reference fields that point to the same cache. Is the cache shared state?

**Answer:** Yes. The target object is accessed by multiple references, so the cache's mutable state is shared state.

### Exercise 4 — static final

Does `static final Map` automatically guarantee the map is immutable?

**Answer:** No. `final` prevents reassigning the reference, not modifying the map's contents.

### Exercise 5 — Class initialization

Why can the holder idiom create a lazy singleton safely?

**Answer:** The JVM synchronizes class initialization; the holder class is initialized only when first referenced, so the instance is safely published after initialization.

### Exercise 6 — Thread safety

Does `volatile int count` make `count++` atomic?

**Answer:** No. Incrementing is a read-add-write operation; use `AtomicInteger`, a lock, or `synchronized` if atomic updates are needed.

### Exercise 7 — CDS

Does CDS cause static mutable fields to be shared between two JVM processes?

**Answer:** No. CDS archives class data via runtime mechanisms; static mutable application state does not become a variable shared across processes.

### Exercise 8 — Memory leak

Why can a static map holding a `ClassLoader` prevent a plugin from unloading?

**Answer:** Strong references from the static map keep the loader and object graph reachable, making the loader ineligible for garbage collection/class unloading.

## 27. Key Takeaways for Modern Java

**Class metadata, static class state, instance state, and shared object state are four distinct concepts.** Metadata describes a class; static fields belong to a runtime class created by a defining loader; instance fields belong to each individual object; mutable objects can become shared state when multiple places hold references to them.

Static does not mean global across processes, instance does not mean thread-confined, and a final reference does not mean the object is immutable. Class initialization provides safe publication for properly initialized static state, but does not automatically make a mutable singleton thread-safe. Shared mutable state requires synchronization, atomic operations, immutable snapshots, or clear ownership.

CDS optimizes the reuse of class data, not a replacement for databases, IPC, or distributed caches. When investigating memory, separate heap objects, static reachable graphs, class metadata/Metaspace, thread stacks, direct/native memory, and code cache. Measure with profilers/JFR/heap dumps on real workloads instead of guessing from the `static` keyword.

## 28. References

- [Java Virtual Machine Specification — Runtime Data Areas](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-2.html#jvms-2.5)
- [Java Language Specification — Class Initialization](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.4)
- [Java Language Specification — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html)
- [Java Virtual Machine Specification — Loading, Linking and Initializing](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html)
- [HotSpot Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html)
