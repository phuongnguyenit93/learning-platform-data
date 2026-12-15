# Avoiding Deadlocks When Delegating Across Multiple ClassLoaders

## 1. Objectives

In Java, one `ClassLoader` can **delegate** to another loader to locate and load a class. When multiple threads concurrently request different classes across multiple loaders, nested calls can hold one loader's lock and wait on another loader's lock, creating a **deadlock (cross-locking)**.

This lesson focuses on how to identify, prevent, and diagnose deadlocks when class loading involves **multiple loaders**:

- Understand the relationship between `ClassLoader.loadClass`, delegation, and locks during class loading.
- See why thread T1 holding L1's lock and waiting on L2, while T2 holds L2 and waits on L1, can hang the program forever.
- Prefer **acyclic** delegation topologies, and use the **parallel-capable class loader** mechanism when non-hierarchical delegation models are genuinely needed.
- Properly use Java 17+'s `registerAsParallelCapable()`, `getClassLoadingLock(String)`, and rules for overriding `findClass`/`loadClass`.
- Verify with a runnable Java 17+ program loading classes concurrently across a multi-loader chain, with timeouts and deterministic output.
- Distinguish deadlocks that per-class-name locking helps avoid from dependency cycles that can still deadlock even when loaders are registered as parallel-capable.

`registerAsParallelCapable` and `getClassLoadingLock` were introduced in Java 7 and **remain official APIs in Java 17+**. The knowledge here applies to custom class loaders currently in use, without relying on obsolete compatibility flags or mechanisms.

## 2. What Is Delegation Between Loaders?

Upon a `loader.loadClass("com.example.Widget")` request, default `ClassLoader.loadClass(String, boolean)`:

1. Checks whether the class was previously loaded by this loader (`findLoadedClass`).
2. Attempts to delegate to the **parent loader**; if there is no parent, tries the bootstrap loader.
3. If not yet found, calls the current loader's `findClass(name)`.
4. If class linking is requested, performs `resolveClass` when appropriate.

These steps represent the default **parent-first model**. When all loaders delegate upward along a fixed parent tree, the dependency graph is typically acyclic.

~~~text
              Bootstrap
                 ↑
              Platform
                 ↑
             Application
              ↑      ↑
         Plugin-A    Plugin-B
~~~

The “↑” arrow denotes “ask the parent loader first.” Plugin-A and Plugin-B both go upward to the parent and do not need to call back into each other to find classes.

In plugin systems, dynamic modules, or isolated library loaders, **horizontal delegation** can exist: L1 asks L2 for one group of classes, and L2 asks L3 for another group. That case requires careful design. One loader knowing another loader does not cause deadlock by itself; the risk lies in **a call path holding a lock and requesting another lock**.

### Class Name and Defining Loader

A binary name such as `com.example.Widget` is not enough to identify a type at runtime. The **defining class loader** also determines class identity. A `loadClass` call can return a `Class<?>` actually defined by a **delegated loader**. Thus do not confuse “the loader called to locate the class” with “the loader that called `defineClass` for that class.”

## 3. How Does Deadlock Arise?

Suppose two **non-parallel-capable** custom loaders each use one shared lock for all classes they load. Two threads run concurrently:

~~~text
Thread T1                                 Thread T2
----------------------------------        ---------------------------------
L1.loadClass("pkg.A")                     L2.loadClass("pkg.C")
  holds L1 monitor lock                     holds L2 monitor lock
  needs L2 to load pkg.B                    needs L1 to load pkg.D
  waits for L2 lock ───────────┐          ┌── waits for L1 lock
                               │          │
                               └── CYCLE ─┘
~~~

Wait sequence:

1. T1 is loading `pkg.A` with L1, holding lock L1.
2. T2 is loading `pkg.C` with L2, holding lock L2.
3. During class definition/linking or delegation rules, T1 needs L2 to load `pkg.B` and must acquire lock L2, which T2 holds.
4. Simultaneously T2 needs L1 to load `pkg.D` and must acquire lock L1, which T1 holds.
5. Neither thread releases its lock until the nested `loadClass` call completes. T1 waits on T2, T2 waits on T1 → **deadlock**.

Key point: `A`, `B`, `C`, `D` **can be completely differently named classes**. If the sole lock is the entire loader object, unrelated class load requests also get blocked, increasing the likelihood of wait cycles between loaders.

**Deadlock is not `ClassNotFoundException`:** a “class not found” error causes the call to fail; deadlock makes threads wait on each other and yield no result. `ClassCircularityError` refers to cycles in JVM class/interface relationships and is not synonymous with every delegation deadlock.

## 4. Per-Class-Name Locking: Parallel-Capable Class Loaders

The `ClassLoader` API has two key locking modes:

- **Loader not registered as parallel-capable:** `getClassLoadingLock(name)` defaults to returning **the loader object itself (`this`)**. Requests loading different class names through that loader can be serialized on the same monitor.
- **Loader registered as parallel-capable:** `getClassLoadingLock(name)` defaults to returning a dedicated lock object tied to the **class's binary name within that loader**. Requests loading different names can proceed concurrently.

~~~text
Not parallel-capable:
  L1 + "pkg.A"  ---> [LOCK: L1]
  L1 + "pkg.D"  ---> [LOCK: L1]    // same lock
  L2 + "pkg.B"  ---> [LOCK: L2]
  L2 + "pkg.C"  ---> [LOCK: L2]

Parallel-capable:
  L1 + "pkg.A"  ---> [LOCK: (L1,A)]
  L1 + "pkg.D"  ---> [LOCK: (L1,D)]
  L2 + "pkg.B"  ---> [LOCK: (L2,B)]
  L2 + "pkg.C"  ---> [LOCK: (L2,C)]
~~~

With the T1/T2 example from section 3, T1 holds `(L1,A)` and requests `(L2,B)`; T2 holds `(L2,C)` and requests `(L1,D)`. These distinct locks allow both chains to proceed instead of waiting on **the entirety** of L1 or L2.

This is a **lock-contention reduction mechanism**, not a guarantee that every delegation topology is safe:

- If T1 holds `(L1,A)` and waits on `(L2,B)`, while T2 holds `(L2,B)` and waits on **the exact `(L1,A)`**, a wait cycle can still exist.
- A `synchronized` method on the entire loader, a `synchronized(this)`, a shared cache lock, or another subsystem's lock can nullify per-name locking.
- Class initialization and nested callbacks can have their own locks and dependency cycles not solved merely by parallel-capable registration.

Therefore, the strongest prevention remains **designing an acyclic delegation graph and consistent lock management**.

## 5. Registering Parallel-Capable Properly

`ClassLoader.registerAsParallelCapable()` is a `protected static` method. A custom subclass must call it from the **static initialization block** of the subclass itself, before any instance of that class is created:

~~~java
public final class SafePluginLoader extends ClassLoader {
    static {
        if (!registerAsParallelCapable()) {
            throw new ExceptionInInitializerError(
                    "Unable to register parallel-capable");
        }
    }

    public SafePluginLoader(ClassLoader parent) {
        super(parent);
    }

    // When custom bytecode reading is needed, prefer overriding findClass(String).
}
~~~

This is an **illustrative class snippet**, lacking `main` and class-definition logic. Key milestones:

1. JDK's `ClassLoader` is already registered as parallel-capable, yet **every subclass must register itself** if it wants the same capability; do not infer a subclass is automatically registered.
2. All superclasses in the chain (except `Object`) must be registered. If you extend a custom loader that is **not** parallel-capable, the new subclass cannot fix the issue by merely calling registration itself.
3. Registration must occur **before any instance** of the subclass exists. Successful registration is class-level state and cannot be undone.
4. Check the result of `registerAsParallelCapable()`. When it returns `false`, do not silently assume the loader supports parallel loading.
5. Registration is a commitment that **the custom loader implementation is genuinely thread-safe when loading different class names concurrently**. It does not automatically fix improperly locked code.

You can check an instance using the public API:

~~~java
System.out.println(loader.isRegisteredAsParallelCapable());
~~~

This is a fragment using an existing `loader` variable. On an instance of a successfully registered class, the result is `true`; on an unregistered loader subclass, it can be `false`.

### `getClassLoadingLock(String)`

~~~java
// Inside a ClassLoader subclass:
Object lock = getClassLoadingLock(name);
~~~

This method is `protected`, allowing subclasses to use `loadClass`'s per-name locking. On a parallel-capable loader, multiple requests for **the same name** acquire the same lock, while different names can have separate locks. Exposing the lock via a public method in the example below is solely for lesson observation, not normal API design.

## 6. Six Principles to Avoid Deadlocks

### 6.1. Keep the Delegation Graph Acyclic

Prefer:

~~~text
                     ApplicationLoader
                            ↑
                        SharedLoader
                         ↑      ↑
                     PluginA   PluginB
~~~

Or if horizontal delegation must be used, build a **directed acyclic graph (DAG)**:

~~~text
PluginA  ──>  SharedServices  ──>  ApplicationLoader
PluginB  ──>  SharedServices
PluginC  ──>  PluginB
~~~

Do not design call paths like:

~~~text
Loader A ──> Loader B
   ^            |
   └────────────┘
~~~

In real systems, relationships can depend on **class and package names**; thus inspect the **graph of possible calls**, not only the `parent` fields diagram.

### 6.2. Prefer Overriding `findClass`

If you only want to define classes from a custom bytecode source after the parent fails to find them, **override `findClass(String)`** to leverage cache checks, parent-first delegation, and synchronization of the default `ClassLoader.loadClass`.

~~~java
@Override
protected Class<?> findClass(String name) throws ClassNotFoundException {
    // Locate allowed bytecode for the exact binary name.
    // When found, defineClass(name, bytes, 0, bytes.length).
    // If not found, throw new ClassNotFoundException(name).
    throw new ClassNotFoundException(name);
}
~~~

This is merely an **illustrative skeleton**; real bytecode logic must be supplied when implementing. Do not copy this method verbatim into a loader expecting it to load new classes. Only override `loadClass` when a delegation policy other than parent-first is an intentional requirement.

### 6.3. If Overriding `loadClass`, Preserve Locking and Cache Rules

A loader with custom delegation must handle:

- Checking `findLoadedClass(name)` before searching/defining.
- Using `synchronized (getClassLoadingLock(name))` **when implementing a per-name locked loading algorithm**; do not substitute `synchronized(this)` for all class loading.
- Only one thread defines **each pair (defining loader, class name)**; two threads racing `defineClass` on the same name can throw `LinkageError`.
- Honoring `resolve` and `resolveClass` when overriding the variant with the `boolean resolve` argument.
- Maintaining access boundaries and valid class/package policies; do not arbitrarily break the ability to load platform classes.

Simply adding the parallel-capable flag is insufficient if your override remains `synchronized` on the entire object or uses an unintended shared lock. If multiple locks are unavoidable, establish a **consistent lock acquisition order** and avoid holding them while calling an external loader whenever possible.

### 6.4. Do Not Call Back into Another Loader While Holding a Shared Lock

Risky design example:

~~~java
// Pseudocode: do not use an implementation like this.
synchronized (loaderWideLock) {
    return peerLoader.loadClass(name);  // call into another loader
}
~~~

If `peerLoader` simultaneously holds its own lock and calls back into the current loader, a wait cycle forms. Gather metadata and decide where to delegate using safe structures, avoiding overly broad locks; with default `loadClass`, still remember the loader may be holding **the per-class-name lock** throughout `findClass`.

### 6.5. Limit Mutable State and Callbacks During Loading

Resources such as class-name caches, lookup maps, plugin configs, or shared registries must be thread-safe when multiple threads load different class names. Use concurrent collections or appropriately narrow synchronization; do not put the entire loading workflow inside one huge `synchronized`.

Avoid performing long I/O or calling arbitrary plugin callbacks while still holding class loading locks. If loading another class is unavoidable, inspect whether it creates a backward delegation edge waiting on a lock.

### 6.6. Test Deadlocks and Class Initialization Separately

Parallel-capable registration handles **one kind** of lock contention during class loading. If class X's static initializer waits on class Y while Y waits on X, that is a separate source of hangs. Inspect all of:

- Loading locks of `ClassLoader`s.
- Application/framework-added locks.
- Dependency cycles in static initialization and callback flows.
- Thread context class loader (`Thread.currentThread().getContextClassLoader()`) when libraries use the caller's loader to load classes.

Do not treat a single successful run as proof that all thread interleavings are deadlock-free.

## 7. Java 17+ Example: Safe Concurrent Loading Across a Multi-Loader Chain

The program below illustrates:

- Loader `first` delegates when a class is not found to `second`; `second` further delegates to the application class loader.
- Both `first` and `second` are instances of a subclass registered as parallel-capable.
- Locks for the same name are stable; locks for two different names and two different loaders are distinct objects.
- Two tasks load two classes concurrently; `Future.get` has a timeout so it does not wait forever if an error occurs.

**Illustration limitation:** the custom loaders do not define bytecode themselves; they **delegate** to the application loader, which actually defines `Alpha`/`Beta`. This view focuses on **delegation paths and locks**, rather than reading `.class` files or writing a custom bytecode loader.

Create **`SafeLoaderDemo.java`**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class SafeLoaderDemo {
    public static final class Alpha {}
    public static final class Beta {}

    public static final class PeerLoader extends ClassLoader {
        static {
            // ClassLoader is already parallel-capable,
            // yet subclasses must register separately.
            if (!registerAsParallelCapable()) {
                throw new ExceptionInInitializerError(
                        "parallel registration failed");
            }
        }

        private final ClassLoader delegate;
        private final AtomicInteger delegates = new AtomicInteger();

        public PeerLoader(ClassLoader delegate) {
            // Do not use application parent; bootstrap remains available.
            // Application classes will be forwarded via findClass -> delegate.
            super(null);
            this.delegate = delegate;
        }

        @Override
        protected Class<?> findClass(String name)
                throws ClassNotFoundException {
            delegates.incrementAndGet();
            return delegate.loadClass(name);
        }

        // Only to illustrate the protected lock in this lesson.
        public Object lock(String name) {
            return getClassLoadingLock(name);
        }

        public int delegates() {
            return delegates.get();
        }
    }

    public static void main(String[] args) throws Exception {
        PeerLoader second =
                new PeerLoader(SafeLoaderDemo.class.getClassLoader());
        PeerLoader first = new PeerLoader(second);

        String alphaName = Alpha.class.getName();
        String betaName = Beta.class.getName();

        System.out.println("parallel: " +
                first.isRegisteredAsParallelCapable());
        System.out.println("stable lock: " +
                (first.lock(alphaName) == first.lock(alphaName)));
        System.out.println("per-name lock: " +
                (first.lock(alphaName) != first.lock(betaName)));
        System.out.println("per-loader lock: " +
                (first.lock(alphaName) != second.lock(alphaName)));

        ExecutorService workers = Executors.newFixedThreadPool(2);
        CountDownLatch gate = new CountDownLatch(1);

        try {
            Future<Class<?>> a = workers.submit(() -> {
                gate.await();
                return first.loadClass(alphaName);
            });
            Future<Class<?>> b = workers.submit(() -> {
                gate.await();
                return first.loadClass(betaName);
            });

            // Start both tasks nearly together.
            gate.countDown();

            Class<?> aClass = a.get(5, TimeUnit.SECONDS);
            Class<?> bClass = b.get(5, TimeUnit.SECONDS);

            System.out.println("classes resolved: " +
                    (aClass == Alpha.class && bClass == Beta.class));
            System.out.println("peer delegation: " +
                    (first.delegates() == 2 && second.delegates() == 2));
        } finally {
            workers.shutdownNow();
        }
    }
}
~~~

Run with **JDK 17+**, needing no external libraries:

~~~bash
javac --release 17 SafeLoaderDemo.java
java SafeLoaderDemo
~~~

`stdout` on a successful run:

~~~text
parallel: true
stable lock: true
per-name lock: true
per-loader lock: true
classes resolved: true
peer delegation: true
~~~

Explanation of why the output is verifiable:

1. `PeerLoader` registers itself in its static initializer; superclass `ClassLoader` is already parallel-capable. Thus `isRegisteredAsParallelCapable()` returns `true`.
2. `getClassLoadingLock(alphaName)` returns the same object when queried twice on **the same loader/name**; the lock for `betaName` and the lock from `second` are distinct objects.
3. `super(null)` does not set the application loader as parent. For the two non-bootstrap classes `Alpha`/`Beta`, loading enters `findClass`: `first → second → application loader`.
4. `Alpha.class` and `Beta.class` are actually defined by the application loader; both `first.loadClass(...)` calls return those exact two `Class<?>` objects.
5. Different class names make `first` and `second` use separate locks. `AtomicInteger` proves `findClass` was called once per name at each loader: `first.delegates()==2` and `second.delegates()==2`.
6. `CountDownLatch` helps generate concurrent requests. `Future.get(5, TimeUnit.SECONDS)` avoids letting main wait forever if a test hangs. Results print in **main's order**, independent of scheduler execution order for the two tasks.

**Timeout limitation:** `Future.get` throws `TimeoutException` on expiry; it does not automatically break deadlocks inside threads. `shutdownNow()` attempts to interrupt threads, yet code waiting on monitors may not be freed by interrupts. When testing intentional deadlock scenarios, run in a **separate process/JVM** with an external time limit.

Do not use this program alone as proof that “all delegation structures are safe”: it demonstrates **one** directed acyclic chain and tests the API's per-class-name locking.

## 8. Cases Where Parallel-Capable Is Still Not Enough

### Cycle on the Exact `(loader, class name)` Locks

~~~text
T1 holds (L1, A)
    wants (L2, B)

T2 holds (L2, B)
    wants (L1, A)
~~~

Both threads still wait on each other over **the exact same two locks** even though the loaders are parallel-capable. The dependency cycle must be broken, not merely the locking mechanism swapped. With conditional delegation models, check every possible dependency path for the specific class name.

### Overriding `loadClass` While Holding a Loader-Wide Lock

~~~java
// Illustrative anti-pattern: do not use in real implementations.
@Override
public synchronized Class<?> loadClass(String name)
        throws ClassNotFoundException {
    return super.loadClass(name);
}
~~~

This override holds the `this` monitor throughout the call. Thus, even if the subclass registered as parallel-capable and `super.loadClass` uses per-name locking, the outer call **still serializes across the entire loader**. Worse, when two loaders delegate back into each other concurrently, this global locking mechanism recreates deadlock risk.

### Class Initialization Cycles

For example, class `A` has `static` initialization waiting on an action by `B`, while `B` waits on `A`. This is an issue of **class initialization and inter-thread coordination**, unsolvable by adding `registerAsParallelCapable()`. Avoid acquiring complex application locks or waiting on callbacks inside static initializers.

### Un-Thread-Safe Caches

When a loader supports loading different names concurrently, mutable shared maps/caches can be accessed concurrently. If overriding `loadClass` or `findClass` and calling `defineClass` yourself, ensure the same name is never defined twice in the same defining loader and no race leaks a class of another version.

## 9. Diagnosing When the Application Hangs During Class Loading

### 9.1. Inspecting Thread Dumps

If the JVM's PID is known, the JDK provides a tool:

~~~bash
jcmd <PID> Thread.print -l
~~~

Look for threads inside `ClassLoader.loadClass`, `findClass`, `defineClass`, or custom delegation code. Cross-reference:

- Thread state (`BLOCKED`, `WAITING`...) and held monitors/locks.
- Class requested for loading, loader called, and next delegated loader.
- Whether two or more threads form a closed wait cycle.
- Whether `synchronized(this)`, a `loaderWideLock`, or a plugin registry lock sits in between.

Do not conclude every `BLOCKED` thread inside a loader is a deadlock; concurrently loading the same class normally makes one thread wait for the other to finish and then proceed. A deadlock requires an **unbreakable wait cycle**.

### 9.2. Class-Loading Logging in Modern JDKs

Unified logging can be enabled (e.g., Java 17):

~~~bash
java -Xlog:class+load=info SafeLoaderDemo
~~~

JVM logs will supplement class loading events alongside program stdout. Depending on the JDK, log level, and classpath, log output varies; hence do not treat log output as fixed output. Logs show the class loading timeline, yet do not replace thread dumps for identifying which monitors are held.

### 9.3. Controlled Instrumentation of Custom Loaders

When owning the `ClassLoader` code, you can log **class name, loader identity, and chosen delegate** (e.g., `System.identityHashCode(loader)`), thread name, and start/end timestamps. Do not log secret data or print excessive events on hot paths. Counting and monitoring load times, test timeouts, and pending task counts help reproduce elusive bugs.

If the system uses a plugin framework/OSGi/app server, consult the framework's documentation for delegation mechanisms, loader namespaces, and reloads. Do not assume every framework uses parent-first.

## 10. Common Errors Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| T1 waits on L2 lock, T2 waits on L1 | Cross-delegation under loader-wide monitors | Remove dependency cycles, avoid global locks; consider parallel-capable |
| Still hangs despite parallel-capable registration | Cycle on exact `(loader,name)` locks, external locks, or class initialization | Build wait-for graph, fix delegation rules and lock ordering |
| `registerAsParallelCapable()` returns `false` | Superclass not parallel-capable or class already has instances | Audit inheritance chain and registration timing |
| `isRegisteredAsParallelCapable()` is `false` | Subclass did not register itself successfully | Call registration in static initializer and verify |
| Concurrent loading reports `LinkageError` | Duplicate `defineClass` on name/class at same loader or linkage constraint violation | Check cache, per-name lock, do not define twice |
| Calling `findClass` from app code instead of `loadClass` | Bypasses default loader algorithm/mechanism | Call `loadClass`; only override `findClass` to implement custom source |
| `loadClass` method marked `synchronized` | Locks entire object despite parallel-capable loader | Redesign override using `getClassLoadingLock(name)` or use default |
| Thread dump shows many `BLOCKED` threads | May be normal lock contention, not necessarily deadlock | Identify actual wait cycle, take multiple dumps |
| Occurs only under concurrency | Race on cache or rare delegation cycle | Create concurrent tests with timeouts, log class name/loader |
| Switching to parallel-capable causes data corruption | Shared mutable state in loader previously assumed single-threaded | Harden thread safety before registering |
| Call cycle during class static initializer execution | Initialization dependencies, callbacks, or custom monitors | Reduce static dependencies, avoid cross-waiting in initializers |

## 11. Safe Loader Design Checklist

1. Prefer the parent-first model and **acyclic delegation graphs**.
2. If a custom loader is needed, prefer overriding `findClass(String)`; only override `loadClass` if a custom delegation policy is required.
3. If multiple threads can load different names, verify thread safety of the entire custom loader and shared mutable state.
4. When appropriate, register `registerAsParallelCapable()` **in the static initializer of each subclass**, ensuring superclasses are also registered.
5. Avoid `synchronized(this)` or `public synchronized loadClass` held across delegate calls; use per-class-name locks and consistent lock ordering.
6. Before every `defineClass`, ensure only one path creates a definition for the same **(loader, binary name)**.
7. Inspect all loader-to-loader edges, including indirect delegation through frameworks, callbacks, and thread context class loaders.
8. Do not treat per-class-name locking as a guarantee against all deadlocks; wait cycles on exact lock pairs still happen.
9. Use thread dumps and class loading logs to investigate; distinguish normal waiting from wait-for cycles.
10. Run concurrency tests with timeouts on the target JDK; if testing intentional deadlock scenarios, use an isolated test process so the main runner does not hang.

**Remember:** safe class loading = **clear directed delegation, cycle avoidance, narrow locks, and thread-safe loader code**. Parallel-capable lets differently named classes load concurrently; it **cannot fix** arbitrary delegation cycles or application-added locks.

## Current References

- [Java SE 17 — ClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): `loadClass` algorithm, `getClassLoadingLock`, `registerAsParallelCapable`, `isRegisteredAsParallelCapable`.
- [Java SE 17 — Class](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): identity/characteristics of loaded `Class<?>` objects.
- [Oracle — Multithreaded Custom Class Loaders in Java](https://docs.oracle.com/javase/8/docs/technotes/guides/lang/cl-mt.html): analysis of deadlock formation and parallel-capable mechanisms; core content remains applicable to current `ClassLoader`.
- [Java SE 17 — jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `Thread.print` for diagnosing threads and locks.
- [Java SE 17 — java command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): unified logging `-Xlog`.
