# Java 7 — Secure Class Loading: Parallel Loading and registerAsParallelCapable

## 1. Lesson Objectives

When writing a custom `ClassLoader`, you may have to handle **multiple threads requesting class loads simultaneously**. An improperly designed loader can unnecessarily serialize loading of different class names, deadlock in complex delegation graphs, or introduce races while reading bytecode/defining classes. Java provides the **parallel-capable class loader** mechanism, registered via `ClassLoader.registerAsParallelCapable()`, to narrow locking granularity from **the entire loader** down to **per-class-name locking** in the default `loadClass`.

After this lesson, you will be able to:

- Understand parent delegation and the `loadClass → findLoadedClass → parent → findClass → defineClass` cycle.
- Distinguish **parallel capable** from “all statements in the custom loader are thread-safe.”
- Know **when and where** to call `registerAsParallelCapable()`.
- Understand the two registration conditions: **no instance of the caller class has been created yet** and **all superclasses (except Object) are already registered**.
- Observe state with `isRegisteredAsParallelCapable()` and lock via `getClassLoadingLock(name)`.
- Distinguish **two different class names being allowed to run concurrently** from **one class name needing to avoid duplicate definition**.
- Write safe subclasses by **preferring to override `findClass`**, keeping the default `loadClass`.
- Control shared state, `ClassNotFoundException`/`LinkageError` errors, locks, delegation cycles, class identity, testing, and monitoring.
- Separate class loading guarantees from security concerns such as loading untrusted bytecode.

These APIs appeared in Java 7 and **still apply in Java 17+**. The `isRegisteredAsParallelCapable()` method was added in Java 9, so all examples use Java 17+ to inspect state easily.

**Key takeaway:** Parallel-capable registration **only declares and enables the appropriate locking mechanism of the default ClassLoader**. It **does not automatically make a mutable `HashMap`, bytecode cache, plugin system, or code inside `findClass` thread-safe**. Custom loader authors must ensure thread safety across the entire class loading path themselves.

## 2. Why Does Class Loading Need Synchronization?

Suppose two threads simultaneously call:

```java
Class<?> first = loader.loadClass("plugin.billing.Invoice");
Class<?> second = loader.loadClass("plugin.billing.Invoice");
```

This is a snippet with `ClassLoader loader` already declared. Within **the same loader**, a binary name must be coordinated so multiple requests do not race to run `defineClass` for that exact name.

An improperly unsynchronized scenario:

```text
Thread A                       Thread B
loadClass("plugin.Invoice")    loadClass("plugin.Invoice")
    |                              |
findLoadedClass -> null       findLoadedClass -> null
    |                              |
read bytecode                  read bytecode
    |                              |
defineClass("plugin.Invoice") defineClass("plugin.Invoice")
    |                              |
definition succeeds           duplicate definition -> LinkageError
```

Simply having two concurrent requests **for the same class name** introduces the risk of duplicate definition. On the other hand, if Thread A requests `plugin.Invoice` while Thread B requests `plugin.Report`, forcing both to wait on **a single loader-wide lock** can reduce concurrency unnecessarily.

**Goal of per-name locking:** same name → same lock, protected; different names → two distinct locks, can proceed concurrently. This **does not guarantee** two tasks will always run simultaneously because the scheduler, I/O, parent loader, and other state can still cause contention.

## 3. ClassLoader and the Parent Delegation Workflow

Conceptually, the default `ClassLoader.loadClass(String,boolean)` performs:

1. Obtain the **class loading lock** via `getClassLoadingLock(name)` and hold the lock during loading.
2. Call `findLoadedClass(name)` to check whether the class is already recorded as loaded for this loader.
3. If not, attempt to delegate to the **parent loader**.
4. If the parent cannot find it, call the subclass's `findClass(name)`.
5. If `resolve==true`, call `resolveClass(result)` to link the class.
6. Return `Class<?>` or throw `ClassNotFoundException` if not found.

```text
loadClass("plugin.Service")
        |
        v
synchronized(getClassLoadingLock("plugin.Service"))
        |
        v
findLoadedClass("plugin.Service")
        |
        +-- found --------------------------> return Class
        |
        +-- not found
                |
                v
           parent.loadClass(...)
                |
                +-- found ------------------> return Class
                |
                +-- ClassNotFoundException
                        |
                        v
                   findClass(name)
                        |
                        +-- load bytes; defineClass(...)
                        +-- or ClassNotFoundException
```

With a null parent, the JVM defaults to attempting to load from the bootstrap loader during delegation. **Do not default to parent=null in production loaders**: it can lose access to platform classes or break module structure; the bytecode demo below uses null **intentionally** so the application parent does not pick up the generated classes first.

### 3.1. Reasons to Override findClass First

The official Java SE 17 Javadoc **recommends subclasses override `findClass(String)` instead of `loadClass(String,boolean)`** when still following the standard delegation model. Because:

- Default `loadClass` already synchronizes on the right lock.
- Default checks `findLoadedClass` before attempting definition.
- Default delegates to the parent in the right order.
- Default calls `resolveClass` if resolution is requested.
- You only need to supply logic to find/read class bytes and `defineClass`.

If you override `loadClass` for child-first loading or change locking, you must preserve these guarantees yourself and test all race paths; that is advanced scope and should not be done merely to “enable parallel loading.”

### 3.2. findLoadedClass Is Not Equal to an Application-Created Map

`findLoadedClass(name)` is a ClassLoader/JVM API checking whether a class is recorded for the loader. It cannot be fully replaced by an unsynchronized `HashMap<String,Class<?>>` while assuming all JVM constraints on class identity and defining loaders are upheld.

### 3.3. defineClass and ClassNotFoundException

`findClass(String)` can read bytecode from an application-controlled source and call:

```java
return defineClass(binaryName, bytes, 0, bytes.length);
```

This is a snippet **inside a ClassLoader subclass** with valid `binaryName` and `bytes`. Use the overload with an explicit binary name. If the class cannot be found, throw `ClassNotFoundException(binaryName)`. If the bytecode is malformed, the name mismatches, package/signing constraints are violated, or a duplicate definition occurs, `ClassFormatError`, `NoClassDefFoundError`, `SecurityException`, or other `LinkageError` variants may occur depending on the cause.

Do not catch `LinkageError` and return null as if the class simply did not exist. Definition/linkage errors are not the same as “not found” and can indicate a serious custom loader bug.

## 4. What Is Parallel-Capable?

Per Java SE 17, a custom class loader that supports **loading multiple different classes concurrently** is called *parallel capable*. This type **registers the loader class itself** with the JVM via:

```java
static {
    if (!registerAsParallelCapable()) {
        throw new ExceptionInInitializerError(
                "ClassLoader registration failed");
    }
}
```

The snippet above is a **static initializer placed inside the `ClassLoader` subclass**, not arbitrary code called in application main.

`registerAsParallelCapable()` is a `protected static` method. Registration applies to **the caller class**, the ClassLoader subclass, not an instance in hand. There is no instance flag `loader.parallel=true` that an app can toggle at will.

### 4.1. Why Is a Static Initializer the Appropriate Place?

Registration must occur **before any instance of the caller loader class exists**. A static initializer runs during class initialization, before any instance is created via ordinary constructors. It makes the “no instance created yet” condition explicit, and if it returns false it can **fail fast** instead of operating in an unintended state.

Attempting to register **after instances have already been created** is too late per the API contract. Do not write an `enableParallelLoading()` method to call while the server is running expecting state to flip.

### 4.2. Conditions for Success per Javadoc

`registerAsParallelCapable()` returns `true` **if and only if**:

1. **No instance of the caller class has been created yet**.
2. **All superclasses of the caller (except `Object`) are already registered as parallel-capable**.

The method returns `false` if the conditions are not met. Once a loader class is registered as parallel-capable, **there is no API to unregister it**.

### 4.3. The Base ClassLoader Is Registered; Subclasses Are Not Automatically So

Java 17 Javadoc states `java.lang.ClassLoader` **is registered as parallel-capable by default**. However, each subclass wanting support must **register itself**; do not infer that:

```java
class MyLoader extends ClassLoader {}
```

is automatically parallel-capable merely because `ClassLoader` is its parent. `isRegisteredAsParallelCapable()` on an instance of `MyLoader` above will be false unless that class registers.

### 4.4. An Unregistered Superclass Blocks Subclasses

Suppose:

```java
class SerialBaseLoader extends ClassLoader {
    // Not registered.
}

class AttemptParallelChild extends SerialBaseLoader {
    static final boolean REGISTERED = registerAsParallelCapable();
}
```

This is a snippet; `AttemptParallelChild.REGISTERED` is false because `SerialBaseLoader` is not registered. **A subclass cannot bypass a broken inheritance chain** just by calling register.

When there are multiple layers, every intermediate class must be designed thread-safe and registered, not only the leaf class.

### 4.5. Verifying State with Java 17+

`isRegisteredAsParallelCapable()` is a `public final boolean` method on `ClassLoader` (since Java 9). It lets you inspect an instance:

```java
boolean capable = loader.isRegisteredAsParallelCapable();
```

Remember to distinguish “registered successfully” from “internally actually thread-safe.” The JVM cannot automatically verify all your shared fields just because the method returns true.

## 5. getClassLoadingLock(String) and Locking Granularity

By default, `getClassLoadingLock(className)` returns:

- If the loader is **not** registered as parallel-capable: **the `this` object itself** (loader-wide lock).
- If the loader **is** registered as parallel-capable: **a dedicated lock object associated with the requested binary name**. Two calls with the same name return the corresponding same monitor; two different names can use different monitors.

```text
Not registered:
  load(A) --\
  load(B) ----> synchronized(this) --> single lock region
  load(C) --/

Registered:
  load(A) ----> lock("A")
  load(B) ----> lock("B")
  load(A) ----> lock("A")   // same name A must wait on each other
```

**This is the default `getClassLoadingLock` behavior.** A subclass can override this method and change its semantics; if doing so, proper synchronization and lock identity must be maintained. Most code should **keep the default**.

### 5.1. Do Not Misinterpret Per-Name Locking as “A Class File Can Be Defined Twice”

Two concurrent requests loading the **same name** through the **same loader instance** are still serialized in the default `loadClass`. The second request checks `findLoadedClass` after the first finishes and normally retrieves the already-existing `Class<?>`, instead of defining it again. That is an essential loader guarantee.

### 5.2. Do Not Infer Two Different Loader Instances Share the Same Monitor

Per-name locks belong to the **loader instance**, not a JVM-wide map keyed by binary name. Two different loader instances can define classes with the same binary name, creating two distinct class identities. This is the basis of plugin isolation and also the source of `ClassCastException` if classes are mixed across loaders.

### 5.3. Do Not Arbitrarily Use String.intern() as a Lock

Do not hand-roll “class-name locking” with:

```java
synchronized (className.intern()) {
    // ...
}
```

This is an **anti-pattern**, because interned `String`s can be accidentally shared across broad scopes of the JVM and create cross-component contention or even deadlock. Use the loader's `getClassLoadingLock(name)` (or better, let the default `loadClass` manage it).

### 5.4. Avoid Overly Broad Locks

If `findClass` contains:

```java
synchronized (this) {
    return loadOrDefine(name);
}
```

this is an **illustrative anti-pattern** if used inside a parallel-capable loader: all names once again contend on one loader-wide monitor, negating the benefit of per-name locking. If shared state needs synchronization, use concurrent data structures or lock only the relevant resource, avoiding slow network/disk I/O inside critical sections where unnecessary.

## 6. Complete Java 17+ Program: Registration, Locks, and Inheritance

**File `ParallelRegistrationDemo.java`**

The example creates four loader classes:

- `LegacyLoader` does not register.
- `BlockedChild` attempts to register, but parent `LegacyLoader` lacks support, so it fails.
- `ParallelLoader` directly extends ClassLoader and registers successfully.
- `ParallelChild` extends ParallelLoader and also registers successfully.

Method `lockFor` only **exposes getClassLoadingLock for the demo**, without overriding or altering its semantics.

```java
public class ParallelRegistrationDemo {
    static class LegacyLoader extends ClassLoader {
        LegacyLoader() {
            super(ParallelRegistrationDemo.class.getClassLoader());
        }

        Object lockFor(String name) {
            return getClassLoadingLock(name);
        }
    }

    static class BlockedChild extends LegacyLoader {
        static final boolean REGISTERED = registerAsParallelCapable();
    }

    static class ParallelLoader extends ClassLoader {
        static final boolean REGISTERED = registerAsParallelCapable();

        ParallelLoader() {
            super(ParallelRegistrationDemo.class.getClassLoader());
        }

        Object lockFor(String name) {
            return getClassLoadingLock(name);
        }
    }

    static class ParallelChild extends ParallelLoader {
        static final boolean REGISTERED = registerAsParallelCapable();
    }

    public static void main(String[] args) {
        LegacyLoader legacy = new LegacyLoader();
        ParallelLoader parallel = new ParallelLoader();
        BlockedChild blocked = new BlockedChild();
        ParallelChild child = new ParallelChild();

        System.out.println("legacy registered = " +
                legacy.isRegisteredAsParallelCapable());
        System.out.println("parallel registration succeeded = " +
                ParallelLoader.REGISTERED);
        System.out.println("parallel registered = " +
                parallel.isRegisteredAsParallelCapable());
        System.out.println("legacy locks on loader = " +
                (legacy.lockFor("sample.A") == legacy));
        System.out.println("legacy shares locks for names = " +
                (legacy.lockFor("sample.A") ==
                 legacy.lockFor("sample.B")));
        System.out.println("parallel same name same lock = " +
                (parallel.lockFor("sample.A") ==
                 parallel.lockFor("sample.A")));
        System.out.println("parallel different names distinct locks = " +
                (parallel.lockFor("sample.A") !=
                 parallel.lockFor("sample.B")));
        System.out.println("blocked child registration = " +
                BlockedChild.REGISTERED);
        System.out.println("blocked child still serial = " +
                !blocked.isRegisteredAsParallelCapable());
        System.out.println("parallel child registration = " +
                ParallelChild.REGISTERED);
        System.out.println("parallel child registered = " +
                child.isRegisteredAsParallelCapable());
    }
}
```

Compile and run with Java 17+:

```bash
javac --release 17 ParallelRegistrationDemo.java
java ParallelRegistrationDemo
```

**Stdout tested on Windows/JDK 24 (Java 17-compatible code):**

```text
legacy registered = false
parallel registration succeeded = true
parallel registered = true
legacy locks on loader = true
legacy shares locks for names = true
parallel same name same lock = true
parallel different names distinct locks = true
blocked child registration = false
blocked child still serial = true
parallel child registration = true
parallel child registered = true
```

### 6.1. Key Takeaways from the Demo

`ParallelLoader` is registered at class initialization time, not when a request starts. `ParallelChild` must also call its own `registerAsParallelCapable()`. `BlockedChild` fails, proving you cannot simply “enable parallel” if the inheritance chain has an unregistered parent.

### 6.2. Why Compare References with ==?

In this example the goal is to check **same monitor object vs. different monitor object**, so identity operators `==` and `!=` are appropriate. Do not compare `toString()` or `hashCode()` because two objects can print identically or have hash collisions.

### 6.3. Is the Static Field REGISTERED Mandatory?

No. A static block can be used:

```java
static {
    if (!registerAsParallelCapable()) {
        throw new ExceptionInInitializerError("not parallel capable");
    }
}
```

The **fail-fast** static block form is generally better for production loaders that genuinely require concurrency. The demo keeps a boolean to illustrate the failure condition too without crashing the program.

### 6.4. Registration Status Does Not Measure Actual Parallelism

`isRegisteredAsParallelCapable() == true` tells you the JVM recorded the loader class as parallel capable. It does not prove your `findClass` has no broad locks, no data races, or is not waiting on I/O. Real class loading paths must be tested.

## 7. Java 17+ Program: Two Locks for Two Names Can Be Held Concurrently

**File `ParallelNameLockDemo.java`**

The program uses `getClassLoadingLock` to obtain monitors for two names, then puts two tasks into critical sections on **two different monitors**. `CountDownLatch` checks that both tasks entered the locked regions before the deadline.

**Limitation:** This is a **locking behavior** demo; it does **not** define bytecode/classes. The real class-defining demo in a later section also tests `findClass` and `defineClass`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ParallelNameLockDemo {
    static final class NamedLoader extends ClassLoader {
        static {
            if (!registerAsParallelCapable()) {
                throw new ExceptionInInitializerError("cannot register");
            }
        }

        Object lock(String name) {
            return getClassLoadingLock(name);
        }
    }

    public static void main(String[] args) throws Exception {
        NamedLoader loader = new NamedLoader();
        CountDownLatch bothInside = new CountDownLatch(2);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        boolean together;
        try {
            Future<Boolean> a = executor.submit(() -> {
                synchronized (loader.lock("plugin.A")) {
                    bothInside.countDown();
                    return bothInside.await(5, TimeUnit.SECONDS);
                }
            });
            Future<Boolean> b = executor.submit(() -> {
                synchronized (loader.lock("plugin.B")) {
                    bothInside.countDown();
                    return bothInside.await(5, TimeUnit.SECONDS);
                }
            });
            together = a.get(8, TimeUnit.SECONDS) &&
                       b.get(8, TimeUnit.SECONDS);
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(8, TimeUnit.SECONDS);
        }

        System.out.println("parallel capable = " +
                loader.isRegisteredAsParallelCapable());
        System.out.println("same name same lock = " +
                (loader.lock("plugin.A") == loader.lock("plugin.A")));
        System.out.println("different names different locks = " +
                (loader.lock("plugin.A") != loader.lock("plugin.B")));
        System.out.println("two name locks overlap = " + together);
        System.out.println("executor stopped = " +
                executor.isTerminated());
    }
}
```

Compile and run:

```bash
javac --release 17 ParallelNameLockDemo.java
java ParallelNameLockDemo
```

**Stdout tested on Windows/JDK 24:**

```text
parallel capable = true
same name same lock = true
different names different locks = true
two name locks overlap = true
executor stopped = true
```

### 7.1. Why Use CountDownLatch?

Both tasks hold their monitors before `bothInside.countDown()`. If both contended on **one monitor**, only one task could hold the monitor at a time; it would wait on the latch while the other task could not enter, causing the test to miss the deadline. With **two different monitors**, both tasks can enter concurrently and bring the latch to 0.

### 7.2. Why Have Timeouts in await?

A concurrency test should not hang forever if the implementation is wrong. `await(5,SECONDS)` and `Future.get(8,SECONDS)` bound the wait time. On overloaded machines, deadlines can cause false negatives; increase deadlines reasonably in CI, but never remove wait limits.

### 7.3. Can One Infer Every Load of Two Names Will Run in Parallel?

No. Default behavior provides **the capability for distinct locks**, yet the parent loader, source I/O, caches, plugin initialization, and other shared resources can still cause serialization. The test strictly verifies that **two separate locks can be held simultaneously**.

### 7.4. Do Not Manage Locks Manually When Unnecessary

In production loaders, there is no need to call `getClassLoadingLock` manually when only overriding `findClass`; the default `loadClass` already calls and synchronizes on it properly. The demo deliberately exposes the lock so learners can see the difference, not to recommend copying it into every piece of code.

## 8. Safe findClass: Bytecode Source and Shared State

For a loader using parent-first delegation:

```java
public final class PluginLoader extends ClassLoader {
    static {
        if (!registerAsParallelCapable()) {
            throw new ExceptionInInitializerError(
                    "PluginLoader must be parallel capable");
        }
    }

    private final Map<String, byte[]> definitions;

    public PluginLoader(ClassLoader parent, Map<String, byte[]> definitions) {
        super(parent);
        this.definitions = Map.copyOf(definitions);
    }

    @Override
    protected Class<?> findClass(String name) throws ClassNotFoundException {
        byte[] bytes = definitions.get(name);
        if (bytes == null) {
            throw new ClassNotFoundException(name);
        }
        return defineClass(name, bytes, 0, bytes.length);
    }
}
```

This is an **illustrative Java 17+ class**, requiring `import java.util.Map;` and valid bytecode sources from the caller; it has no standalone `main`. In production, `byte[]` can still be mutated by the caller even though the map was copied: for safe ownership, **clone byte arrays upon receipt and do not expose them to other writers**. Only load bytes from trusted sources and enforce size limits.

### 8.1. Why Does Map.copyOf Not Freeze byte[]?

`Map.copyOf` creates an immutable map structure, yet **values remain references to mutable `byte[]` arrays**. If the producer keeps the original arrays and writes into them while findClass is reading, you have a data race and can define mid-modified bytecode.

A solid production design needs to snapshot/clone each byte array before publishing to the loader, or use properly managed immutable storage.

### 8.2. Do Not Share a Mutable HashMap Without Synchronization

If multiple threads concurrently modify `HashMap<String,byte[]>` and call `findClass`, parallel-capable registration **does not protect this map**. Use an immutable snapshot for the validated plugin list, or `ConcurrentHashMap` with a clear atomic publication policy.

### 8.3. Default loadClass Already Checks Loaded Classes

If you override only `findClass`, you do not need to write a manual `findLoadedClass` then `defineClass` loop inside `findClass`. When all class loading goes through default `loadClass`, the JVM already holds the per-name lock and avoids calling findClass again for an already-loaded name.

### 8.4. Distinguishing Not Found from Corrupt Bytecode

- Name absent from repository → `ClassNotFoundException`.
- Invalid bytecode → `ClassFormatError`.
- Bytecode name and expected binary name mismatch → linkage/name error.
- Attempting to define a class in a prohibited package such as `java.*` → may throw `SecurityException`.
- Defining the same name twice in the same defining loader → `LinkageError`.

Do not catch every `Throwable` and return ClassNotFoundException: doing so can hide serious class format/definition errors worth investigating.

### 8.5. How Does Parent-First Delegation Help?

The JDK/default loader checks the parent first, reducing the chance of a plugin redefining core classes or shared APIs in conflicting ways. If child-first is needed for plugins, design a whitelist/parent-first policy for Java/platform/shared contracts, and carefully control package ownership, modules, resources, and lock ordering. **Merely wanting parallelism is not a reason to override loadClass to child-first.**

## 9. Java 17+ Demo That Actually Loads Two Differently Named Classes Concurrently

**File `ParallelDefinitionDemo.java`**

The example below works **without needing JAR files, databases, or network**, testing thread safety and default class loading:

1. Creates three **minimal class files** in memory for `demo.parallel.GeneratedAlpha`, `GeneratedBeta`, and `GeneratedGamma`. They have Java class-file version **61** (Java 17), superclass `java.lang.Object`, and no methods/constructors. This data is **solely for testing loading capability**, with no business behavior.
2. Custom `ParallelBytesLoader` registers parallel-capable in its static initializer.
3. Overrides **`findClass`**, without overriding `loadClass`.
4. Two threads load Alpha and Beta; `CountDownLatch` forces both to **have entered `findClass`** before proceeding. A loader using a global lock will not pass this barrier in time.
5. Then submits **16 tasks loading the same name Gamma** via the same loader. Default `loadClass` must ensure only **one `findClass/defineClass` call** for Gamma.
6. Verifies class identity, defining loader, findClass call counts, and ClassNotFoundException.

The program uses `super(null)` **only to bootstrap-delegate `java.lang.Object` without letting the application parent find the three test classes first**. In real loaders, provide an appropriate parent; `super(null)` is not a safe default configuration for production plugins.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ParallelDefinitionDemo {
    static byte[] minimalClass(String binaryName) throws IOException {
        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
             DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(0xCAFEBABE);
            out.writeShort(0);
            out.writeShort(61);
            out.writeShort(5);
            out.writeByte(1);
            out.writeUTF(binaryName.replace('.', '/'));
            out.writeByte(7);
            out.writeShort(1);
            out.writeByte(1);
            out.writeUTF("java/lang/Object");
            out.writeByte(7);
            out.writeShort(3);
            out.writeShort(0x0021);
            out.writeShort(2);
            out.writeShort(4);
            out.writeShort(0);
            out.writeShort(0);
            out.writeShort(0);
            out.writeShort(0);
            return buffer.toByteArray();
        }
    }

    static class ParallelBytesLoader extends ClassLoader {
        static {
            if (!registerAsParallelCapable()) {
                throw new ExceptionInInitializerError("register failed");
            }
        }

        private final Map<String, byte[]> definitions;
        private final ConcurrentHashMap<String, AtomicInteger> findCounts =
                new ConcurrentHashMap<>();
        private final CountDownLatch differentEntered =
                new CountDownLatch(2);

        ParallelBytesLoader(Map<String, byte[]> definitions) {
            super(null);
            this.definitions = Map.copyOf(definitions);
        }

        @Override
        protected Class<?> findClass(String name)
                throws ClassNotFoundException {
            byte[] bytes = definitions.get(name);
            if (bytes == null) {
                throw new ClassNotFoundException(name);
            }

            findCounts.computeIfAbsent(name, k -> new AtomicInteger())
                    .incrementAndGet();

            if (name.endsWith("Alpha") || name.endsWith("Beta")) {
                differentEntered.countDown();
                try {
                    if (!differentEntered.await(5, TimeUnit.SECONDS)) {
                        throw new ClassNotFoundException(
                                "overlap not observed");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new ClassNotFoundException(name, e);
                }
            }
            return defineClass(name, bytes, 0, bytes.length);
        }

        int finds(String name) {
            AtomicInteger count = findCounts.get(name);
            return count == null ? 0 : count.get();
        }

        boolean bothEntered() {
            return differentEntered.getCount() == 0;
        }
    }

    public static void main(String[] args) throws Exception {
        String alpha = "demo.parallel.GeneratedAlpha";
        String beta = "demo.parallel.GeneratedBeta";
        String gamma = "demo.parallel.GeneratedGamma";

        ParallelBytesLoader loader = new ParallelBytesLoader(Map.of(
                alpha, minimalClass(alpha),
                beta, minimalClass(beta),
                gamma, minimalClass(gamma)));

        ExecutorService pool = Executors.newFixedThreadPool(8);
        try {
            Future<Class<?>> fa = pool.submit(
                    () -> loader.loadClass(alpha));
            Future<Class<?>> fb = pool.submit(
                    () -> loader.loadClass(beta));
            Class<?> a = fa.get(8, TimeUnit.SECONDS);
            Class<?> b = fb.get(8, TimeUnit.SECONDS);

            List<Future<Class<?>>> same = new ArrayList<>();
            for (int i = 0; i < 16; i++) {
                same.add(pool.submit(() -> loader.loadClass(gamma)));
            }

            Class<?> first = same.get(0).get(8, TimeUnit.SECONDS);
            boolean allSame = true;
            for (Future<Class<?>> f : same) {
                allSame &= f.get(8, TimeUnit.SECONDS) == first;
            }

            boolean missingRejected = false;
            try {
                loader.loadClass("demo.parallel.Missing");
            } catch (ClassNotFoundException expected) {
                missingRejected = true;
            }

            System.out.println("registered = " +
                    loader.isRegisteredAsParallelCapable());
            System.out.println("different names entered together = " +
                    loader.bothEntered());
            System.out.println("different class objects = " + (a != b));
            System.out.println("defining loader matches = " +
                    (a.getClassLoader() == loader &&
                     b.getClassLoader() == loader));
            System.out.println("alpha findClass calls = " +
                    loader.finds(alpha));
            System.out.println("beta findClass calls = " +
                    loader.finds(beta));
            System.out.println("gamma findClass calls = " +
                    loader.finds(gamma));
            System.out.println("same name same Class object = " + allSame);
            System.out.println("missing class rejected = " +
                    missingRejected);
        } finally {
            pool.shutdownNow();
            pool.awaitTermination(8, TimeUnit.SECONDS);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 ParallelDefinitionDemo.java
java ParallelDefinitionDemo
```

**Stdout tested on Windows/JDK 24:**

```text
registered = true
different names entered together = true
different class objects = true
defining loader matches = true
alpha findClass calls = 1
beta findClass calls = 1
gamma findClass calls = 1
same name same Class object = true
missing class rejected = true
```

### 9.1. Why Generate Minimal Class Files?

So the program is **independent of external files** and can prove the real `defineClass` path, not just mock loadClass. Function `minimalClass` writes a minimal class-file header and constant pool with valid structure for Java 17. The generated class **has no constructor**, so it is not used to create objects or run business logic. In production, **do not** generate bytecode using this approach; use verified compiler/build artifact classfiles.

### 9.2. Why Is two names entered together = true Meaningful?

In `findClass`, Alpha and Beta each decrement `CountDownLatch(2)` and then wait until both have entered the method. If the loader held **one global lock** throughout class lookup, one thread could not enter while the other waited, and the barrier would time out. With per-name locks, two threads can enter `findClass` simultaneously, so the test clears the barrier.

This verifies **a concurrency property** in the example's `findClass` path, not a production throughput benchmark. On overloaded machines, test timeouts can still fail due to scheduling, so pick appropriate CI timeouts.

### 9.3. Why Is gamma findClass calls = 1?

All 16 tasks call `loader.loadClass(gamma)` on **the same loader instance**. Default `loadClass` synchronizes on `getClassLoadingLock(gamma)`, and subsequent runs check `findLoadedClass(gamma)`; thus in the passing example, `findClass` is called only once. If you override `loadClass` yourself and omit locking and loaded-check, this test can catch the bug.

### 9.4. How Does Using ConcurrentHashMap for findCounts Help?

`findClass` for Alpha and Beta can run concurrently, so updating counters with an unsynchronized `HashMap` would be wrong. The code uses `ConcurrentHashMap<String,AtomicInteger>` with `computeIfAbsent` and `incrementAndGet` to count accurately without holding a global loader lock.

### 9.5. Why Is Map.copyOf Enough in the Demo Yet Insufficient in Production?

In the demo, every `byte[]` is created once and never modified again. In production, if input byte arrays have another writer, `Map.copyOf` **does not deep-copy**. You must clone or parse from an immutable artifact with clear ownership. This is an important difference between a test sample and code allowed to handle real plugins/bytecode.

### 9.6. How to Prove Which Loader Owns Class<?>?

`a.getClassLoader() == loader`. This is proof of the **defining loader** in the demo because the test class is not in bootstrap. A class found via parent delegation may have `getClassLoader()` equal to the parent or null (bootstrap), even when the request started at the child loader.

## 10. Class Identity and the Multi-Loader Problem

In the JVM, class identity is tied to **binary name and defining ClassLoader**. Two loaders can define classes with the same name, yet the JVM treats them as two different types.

```text
Loader A defines "plugin.User" -> Class A
Loader B defines "plugin.User" -> Class B

Same name, yet Class A != Class B.
```

A request on a child loader can be satisfied by a parent, so `Class.getClassLoader()` reveals **the actual defining loader**, not necessarily the loader on which you called `loadClass`.

### 10.1. Parallel Loading Does Not Eliminate Class Identity

Calling `registerAsParallelCapable()` only changes the lock model for class loading. It does not mean two different loaders automatically share the same `Class<?>` when names match, nor does it create a JVM-wide deduplication mechanism.

### 10.2. Why Does ClassCastException Still Happen?

Two plugins each load two definitions with the same name for an API contract, and then casting an object from plugin A to the class in plugin B can fail even though the printed names look identical. Design a **shared API loader** / proper parent delegation so components genuinely share the same Class identity when they need to interact.

### 10.3. Per-Name Locks Do Not Cross Multiple Loaders

`loaderA.getClassLoadingLock("plugin.User")` and `loaderB.getClassLoadingLock("plugin.User")` belong to two distinct loader instances. They do not synchronize globally to enforce “only one `plugin.User` Class in the JVM.” That is precisely why multiple class-loader namespaces exist.

## 11. When Must You Override loadClass Yourself?

**Default recommendation: only override findClass.** However, an intentional child-first plugin engine, multi-branch delegation, bytecode transformer, special package routing, or OSGi-like framework may need to override `loadClass`. In that case, you are responsible for implementing the **proper concurrency cycle**:

```java
@Override
protected Class<?> loadClass(String name, boolean resolve)
        throws ClassNotFoundException {
    synchronized (getClassLoadingLock(name)) {
        Class<?> c = findLoadedClass(name);
        if (c == null) {
            // Choose a designed/verified delegation strategy.
            // Try parent first or findClass first per valid policy.
            c = decideAndLoad(name);
        }
        if (resolve) {
            resolveClass(c);
        }
        return c;
    }
}
```

This is **non-standalone pseudocode**: `decideAndLoad(name)` is just a placeholder name for an actual undefined strategy. Do not copy into production and run it. It reminds you of the **steps that must be preserved**, without providing a full child-first implementation.

### 11.1. Do Not Omit the findLoadedClass Check

If you omit the check and just call `defineClass(name,bytes,...)`, two threads with the same name can race, define twice, and throw `LinkageError`. If the class was already parent-delegated, the initiating loader state must also be handled properly per the JVM contract.

### 11.2. Do Not Hold an Unreasonable Global Lock

If the override uses `synchronized(this)` across I/O or recursive delegation, two different names must wait on each other again. Registration remains true, yet actual concurrency reverts to serial.

### 11.3. Do Not Create a New Lock Object on Every Call

Wrong:

```java
synchronized (new Object()) {
    // Does not lock the same monitor across callers at all.
}
```

Two threads enter two different monitors even when requesting the same binary name; this does not prevent races. Use `getClassLoadingLock(name)` (or default loadClass) to have a stable per-name lock.

### 11.4. Can a Concurrent Cache Replace the Lock?

A `ConcurrentHashMap.computeIfAbsent` cache can protect certain cache operations, yet **cannot itself replace all JVM classloading contracts**, especially when code calls `defineClass`, parent delegation, linking, and recursive requests. Keep the proper locking layer around the load path; use concurrent caches to protect **auxiliary data** of the loader.

## 12. Deadlock Bugs with Complex Delegation

In a pure tree parent-first model, one-way delegation is usually simpler. However, many plugin runtimes have **non-hierarchical delegation graphs**, e.g., A looks up classes in B while B can call back into A.

```text
Thread-1: loader A holds lock A then needs loader B
Thread-2: loader B holds lock B then needs loader A

If both use loader-wide locks:
  Thread-1 holds lock A, waits on lock B
  Thread-2 holds lock B, waits on lock A
  -> deadlock.
```

Parallel-capable per-name locking **narrows lock scope** and can avoid loader-wide lock deadlocks in cases involving different class names. ClassLoader Javadoc highlights parallel capability in non-strictly-hierarchical delegation environments.

However, it **does not guarantee eliminating all deadlocks**: if two threads want the same names, or plugin code uses other locks in circular order, deadlock can still occur.

### 12.1. Lock-Order Inversion

Even with per-name locks:

```text
Thread 1: holds lock("plugin.A"), inside findClass needs load("plugin.B")
Thread 2: holds lock("plugin.B"), inside findClass needs load("plugin.A")
```

Two different locks can form a cycle if code loads recursively without consistent ordering. Registration does not detect cycles for you. Design a clear dependency graph, restrict cyclic delegation, and analyze lock ordering.

### 12.2. Do Not Hold Private Locks While Calling Back into Untrusted Plugin Code

If `findClass` calls a plugin callback that might invoke `loadClass` again or acquire multiple other locks, proving absence of cycles is very difficult. Limit `findClass`'s responsibility: locate bytes, validate/define the class, and return; do not execute business logic or start the plugin inside the class-loading region.

### 12.3. Class Initialization Can Also Cause Deadlock

`loadClass(name)` is a **loading/linking** operation, distinct from class **initialization**. `Class.forName(name,true,loader)` triggers initialization; static initializers can acquire other locks or wait on threads. Parallel capability of the loader **does not fix** deadlocks caused by complex static initializers.

## 13. Loading, Linking, and Initialization Differ

In the JVM there are related phases:

1. **Loading**: finding/defining the class.
2. **Linking**: verification, preparation, and resolution when needed.
3. **Initialization**: executing the class's static field initializers and static blocks.

`ClassLoader.loadClass("plugin.Foo")` normally loads/retrieves the Class object **without actively initializing the class**. `Class.forName("plugin.Foo", true, loader)` can trigger initialization.

### 13.1. registerAsParallelCapable Is in the LOADER CLASS Static Initializer

This is a very easy point to confuse: the `registerAsParallelCapable()` call sits in the static block of **the custom ClassLoader class**, not the static block of each plugin class loaded by the loader. Registration takes effect for the loader class's loading behavior, rather than “enabling parallelism” individually for a plugin class.

### 13.2. resolveClass Does Not Automatically Run Static Initializers

In the default `loadClass(String,boolean)`, the `resolve` flag makes the loader call `resolveClass(c)`. This is **linking/resolution**, not executing the target's static block. Therefore, do not write a test expecting “loadClass must always print the plugin's static initializer line.”

### 13.3. Class.forName(name,false,loader) Separates Loading from Init

For runtime tests needing to observe only loading/linking without triggering static initializers, use `Class.forName(name, false, loader)` when appropriate. Yet creating Class objects, resolving dependencies, and class loader callbacks can still trigger other activity; do not assume it never loads dependencies.

## 14. Thread Safety of ClassLoader Internal Data

Parallel-capable registration means `findClass` **can** be called concurrently for two different names. Thus all shared state must have a concurrency model:

| Component in Loader | Risk | Handling Approach |
| --- | --- | --- |
| `HashMap<String,byte[]>` with writers | Data race, inconsistent state | Immutable snapshot or ConcurrentHashMap |
| Mutable byte arrays from caller | Reader sees modified bytecode | Clone/copy bytes before publication |
| Counter `int findCount++` | Lost updates | AtomicInteger/LongAdder |
| Mutable resource cache | Race/duplicate fetch | Concurrent cache + ownership |
| Global `synchronized(this)` | Serializes different names | Per-name locks, shrink critical section |
| Plugin callback in findClass | Re-entrant loading/deadlock | Separate lifecycle, restrict callbacks |
| Concurrent JAR/ZIP access | Depends on API/implementation | Thread-safe storage access, test |
| Parent delegation cycle | Deadlock or circularity | Clear graph, lock ordering |
| Bytecode from untrusted source | Execution of malicious code | Load only trusted artifacts or isolate process |

### 14.1. ConcurrentHashMap Does Not Replace the Whole Design

`ConcurrentHashMap` protects **that map itself**. If class bytes are mutable, or the loader calls `defineClass` twice outside the per-name lock, a concurrent map is still insufficient. A concurrent cache needs clear invalidation policies, class versioning, errors, and visibility.

### 14.2. A ClassLoader Has No Simple Per-Class Unload API

Class loading has long-lived lifecycle effects. You cannot simply delete a map entry and expect the JVM to “forget” a Class already defined in the same loader. Class unloading depends on garbage collection and the entire defining loader/classes becoming unreachable per runtime conditions. If a plugin version needs replacement, typically create a **new loader instance** and release all references to the old loader.

### 14.3. Mutable Configuration Should Remain Stable During Loads

If a request is loading `plugin.Service` while the plugin repository swaps versions simultaneously, the same loader can observe new/inconsistent bytes. Snapshot the artifact version or manage lifecycle swaps when no in-flight loads remain. Avoid writing into files actively being read along the `defineClass` path.

## 15. Security Safety: Parallel Capable Is Not a Sandbox

**`registerAsParallelCapable` must not be viewed as a security API.** It solves concurrency, does not validate class files, does not block malicious code, and does not isolate execution privileges of bytecode loaded by the application.

When designing plugins:

- Load bytecode only from **trusted sources** or those verified by an appropriate mechanism.
- Verify binary name, artifact origin, metadata/version, and signatures/checksums when required.
- Limit input sizes and guard against zip bombs/resource exhaustion.
- Do not let plugins arbitrarily override shared API packages.
- Understand module boundaries, exports/opens, and parent delegation.
- For genuinely **untrusted** code, consider running in a **separate process/container** with appropriate permissions/resource limits; ClassLoader is not a strong enough security boundary.
- Ensure plugin resource cleanup, thread/callback lifecycle, and classloader unloading on reload.

### 15.1. Do Not Define Classes in java.* with Custom Loaders

`defineClass` Javadoc specifies restrictions on class names starting with `java.`, which can throw `SecurityException`. Do not try to use child-first loading to override core Java classes in an application. Keep parent/platform class identity consistent.

### 15.2. ClassLoader Does Not “Verify Trustworthiness” for You

The JVM checks **classfile validity and type rules**, yet does not evaluate whether business bytecode is malicious. A valid classfile can still execute dangerous code upon initialization/invocation. Handling bytecode outside the trust boundary cannot be solved with synchronization or parallel registration alone.

## 16. When Do You NOT Need a Custom Parallel ClassLoader?

Most applications simply use the **system/application class loader** or standard framework class loading. There is no need to subclass ClassLoader and call `registerAsParallelCapable` just because a service has multiple threads. It is only needed when genuinely implementing custom class-loading logic, such as:

- A custom plugin system with a class-byte repository.
- Dynamic modules/runtimes with multiple sources.
- Instrumentation/code-generation tools with loaders managing class identity.
- Loading class files from specialized storage needing controlled parent delegation.
- Frameworks with complex dynamic class resolution.

If a library already provides a battle-tested parallel-capable loader, **prefer using the library** over writing your own class-loader concurrency engine.

### 16.1. URLClassLoader and Custom Loaders

`java.net.URLClassLoader` still exists in Java 17; you can supply URL/JAR paths and appropriate lifecycle management. However, do not assume a custom subclass of URLClassLoader or SecureClassLoader is already registered just because the superclass behaves a certain way. For **subclasses**, check `isRegisteredAsParallelCapable()` and the registration chain per Javadoc.

### 16.2. With the Module System

Java 9+ has JPMS. `ClassLoader` has `findClass(String moduleName,String name)` and module/resource access rules. If your loader serves **named modules**, examine module-aware APIs and resolution rules instead of mechanically applying classpath/unnamed-module solutions.

## 17. Testing Concurrency with Real Value

A good test must genuinely create two workers and **time-coordinate** them to observe overlap. Merely submitting two tasks and observing stdout in arbitrary order does not prove parallelism, because the scheduler could accidentally run them sequentially.

### 17.1. Three Important Test Categories

**Registration tests:**
- An unregistered subclass returns false.
- A registered subclass directly from ClassLoader returns true.
- A subclass of an unregistered parent cannot register.
- A parent/child chain with full registration returns true.

**Per-name locking tests:**
- Same name yields same monitor.
- Different names yield different monitors.
- Two threads can hold two monitors concurrently.
- No global lock held in custom code.

**Actual class definition tests:**
- Two different names enter `findClass` concurrently.
- Same name requested by N threads is still defined only once on the same loader.
- `Class<?>` returned to same-name requests has the same identity.
- Defining different names returns distinct Class objects.
- Class not found throws `ClassNotFoundException`.
- Corrupt bytecode/wrong class name propagates appropriate `LinkageError`/format errors.

### 17.2. Additional Tests to Have

- Parent finds the class: child's `findClass` is **not** called.
- Parent does not find it: child's `findClass` defines it.
- Loading transitive dependencies across different packages.
- Interruption/timeout in custom I/O: avoid hanging locks.
- Concurrent plugin repository updates: snapshot consistency.
- Classloader hierarchy with multiple registered/unregistered layers.
- Class definitions in appropriate modules/packages.
- Reloading the same name from a **different loader instance**: class identity differs when both define it themselves.
- Long-running soak tests for deadlocks, memory leaks, and throughput.
- Plugin reload: no stale `Class<?>`/`ClassLoader` refs retained.
- Error stress tests where multiple threads request the same name concurrently.

### 17.3. Do Not Use Thread.sleep as Concurrency Proof

If you merely put `Thread.sleep(100)` inside two tasks, they can run sequentially and still print the right lines. Use a latch/barrier and timeouts to verify “both entered the critical section simultaneously,” as in the two demos above.

### 17.4. Do Not Assume an 8-Thread Executor Guarantees 8 Concurrent Tasks

Thread schedulers, CPU saturation, and synchronization still affect execution. A pool size of 8 provides **the possibility of up to 8 workers** in the example; there is no guarantee every task starts at the same nanosecond. Therefore, use `CountDownLatch` to test overlap and `Future.get(timeout)` for deadlines.

## 18. Performance and Observability

Parallel-capable can reduce **loader-wide contention** for different class names, especially when `findClass` is slow or the loader graph has complex delegation. However, do not claim it always boosts throughput by a fixed percentage.

Other bottlenecks:

- Parent loader has its own locks or I/O.
- JAR/ZIP reading from the same storage, disk contention.
- Global mutable caches.
- Lock on `this` inside findClass.
- Synchronization in logging/metrics.
- Remote artifact fetching.
- Class verification/resolution.
- Complex static initialization.
- Plugin code or callbacks holding global locks.
- JVM GC or class-loading pressure.

### 18.1. What Should Be Measured?

- Number of `findClass` calls per binary name.
- Average and tail latency of `loadClass`.
- Wait time per per-name lock (if measurable).
- Concurrent class requests and active `findClass` count.
- Frequency of `ClassNotFoundException`/`LinkageError`.
- I/O time reading class bytes.
- Class-load counts and class-unloading/memory metrics.
- Deadlock counts via thread dumps.
- Loading failures during plugin reload/deploy.
- CPU/allocation overhead of caches and instrumentation.

### 18.2. Do Not Benchmark Using println Inside findClass

Logging every class on the hot path can introduce console I/O locking and mask all benefits of per-name locking. If measurement is needed, use proper counters/metrics and benchmark realistic workloads. Java Flight Recorder (JFR), thread dumps, and current Java tooling can aid class loading analysis.

### 18.3. Do Not Attribute Every Slow Startup to Parallel Loading

An application can be slow due to class initialization, static dependency cycles, injection frameworks, annotation scanning, network calls, or JIT. Parallel-capable addresses **locking granularity during class loading**, without automatically parallelizing all startup phases or bean instantiation.

## 19. Common Misconceptions

**1. “Base ClassLoader is parallel capable so every subclass is automatically parallel.”** False: subclasses must register themselves.

**2. “Calling registerAsParallelCapable from main after creating the loader still enables it.”** False: registration must precede instances of the caller.

**3. “A subclass of an unregistered parent still registers successfully.”** False: all superclasses except Object must be registered.

**4. “registerAsParallelCapable is a per-instance method.”** False: protected static, operates on caller class.

**5. “Just call the method without checking the boolean.”** Unsafe: false means not registered.

**6. “After registering, parallel mode can be turned back off.”** There is no unregister mechanism.

**7. “isRegisteredAsParallelCapable has existed since Java 7.”** No: the instance check was added in Java 9; Java 17 has it.

**8. “getClassLoadingLock always returns this.”** False if the loader is registered as parallel-capable.

**9. “Two different names always share the same monitor in a parallel loader.”** False: defaults to per-name locks.

**10. “The same name in one loader will be defined twice if two threads run.”** Not in default `loadClass`; it synchronizes per-name and checks loaded state.

**11. “Per-name locks mean deadlock is impossible.”** False: lock cycles and plugin state can still deadlock.

**12. “Overriding findClass means discarding default loadClass.”** False: usually only `findClass` needs overriding.

**13. “Skipping findLoadedClass when overriding loadClass yourself is fine.”** False: invites races/duplicate definitions.

**14. “registerAsParallelCapable automatically protects a mutable HashMap.”** False: app state must still be thread-safe.

**15. “Map.copyOf clones all byte[] values.”** False: clones map structure, does not deep-copy arrays.

**16. “synchronized(this) in findClass does not hurt throughput.”** False: causes serialization across names.

**17. “new Object() inside every synchronized protects the same name.”** False: each call gets a different monitor.

**18. “String.intern makes a good global lock across loaders.”** Risks cross-component lock contention/cycles.

**19. “ConcurrentHashMap replaces all JVM classloading synchronization.”** False: map thread-safety does not replace define/delegate contracts.

**20. “When parent already has the class, child's findClass is always called anyway.”** False: default parent-first can return the parent's class.

**21. “getClassLoader() is always the loader on which loadClass was called.”** False: parent may have defined it.

**22. “Two loaders with the same binary name share one class identity.”** False: defining loader is part of identity.

**23. “LinkageError always means the class file was not found.”** False: not found is usually ClassNotFoundException; linkage covers other errors.

**24. “ClassNotFoundException covers all bytecode errors.”** False: malformed bytecode can throw ClassFormatError.

**25. “Just retry defineClass on duplicate LinkageError.”** No: fix locking/name/loaded state checks.

**26. “ClassLoader guarantees untrusted bytecode is sandboxed.”** False: class loading is not a complete security boundary.

**27. “super(null) is an appropriate parent for every plugin.”** No: use only intentionally; it may lack platform/shared APIs.

**28. “Parallel capable allows overriding java.* classes.”** False: class definition is restricted by package/name and access rules.

**29. “loadClass always executes the plugin's static initializer.”** No: loading/linking differs from initialization.

**30. “resolveClass is equivalent to Class.forName(name,true,...).”** False: resolving/linking does not mean initializing.

**31. “The registration static block goes inside every plugin class.”** False: it goes inside the ClassLoader subclass.

**32. “Submitting two concurrent load tasks guarantees both findClass calls run concurrently.”** No: verify with a barrier.

**33. “16 tasks for the same Gamma name should call findClass 16 times.”** Not with proper default loadClass and the same loader.

**34. “A loader with registered=true guarantees workers never contend on resources.”** No: storage/caches/parents can still contend.

**35. “You can unload a class just by deleting a Map entry.”** False: class identity/lifetime depends on JVM loader reachability.

**36. “Reloading the same class in the same loader after definition is simple.”** No: a new loader instance is normally needed when changing plugin versions.

**37. “ClassLoader is immutable because the registration API is static.”** False: custom loaders can hold mutable state and must guard it.

**38. “Class initialization cannot deadlock if the loader is parallel.”** False: static initializers have their own locks.

**39. “Every custom ClassLoader should skip parent delegation for speed.”** False: identity/security/module risks.

**40. “One successful demo run proves production will never deadlock.”** No: stress/integration tests and full lock-graph review are needed.

## 20. Code Review Checklist

- [ ] Is there a clear reason a custom ClassLoader is truly needed?
- [ ] Are binary name and defining ClassLoader understood?
- [ ] Is the parent designed properly for the application/framework?
- [ ] By default, is only `findClass` overridden without overriding `loadClass` unless required?
- [ ] Is `registerAsParallelCapable()` registered in a static initializer?
- [ ] Is the `true` return value verified rather than silently continuing on `false`?
- [ ] Is it guaranteed no instance of the loader class exists yet at registration time?
- [ ] Are all superclasses of the loader (except Object) registered?
- [ ] Can status be verified with `isRegisteredAsParallelCapable()` on Java 17+?
- [ ] Is confusing parent registration with child registration avoided?
- [ ] Is overriding `getClassLoadingLock` avoided unless there is a clear technical reason?
- [ ] Does the same name yield the same lock within a loader instance?
- [ ] Can different names proceed concurrently per lock policy?
- [ ] Is `synchronized(this)` around all of `findClass` and slow I/O avoided?
- [ ] If overriding `loadClass`, does it lock per name and check `findLoadedClass`?
- [ ] If overriding `loadClass`, are delegation, resolve, and errors preserved?
- [ ] Is `new Object()` per request avoided as an ineffective monitor?
- [ ] Is `String.intern()` avoided as an arbitrary lock?
- [ ] Is the bytecode repository immutable or concurrent-safe?
- [ ] Is each `byte[]` snapshotted/cloned if other writers exist?
- [ ] Are plugin artifacts prevented from changing during loading?
- [ ] Are metrics/counters updated thread-safely?
- [ ] Do caches avoid unprotected mutable HashMaps?
- [ ] Are class name matching bytes and package policy verified?
- [ ] Is `ClassNotFoundException` distinguished from `LinkageError`/`ClassFormatError`?
- [ ] Is swallowing `Throwable` inside `findClass` avoided?
- [ ] Is parent-first/shared API identity designed properly?
- [ ] Are plugins prevented from overriding `java.*` or shared contract classes?
- [ ] Is the module system considered if using named modules?
- [ ] Are delegation cycles and lock ordering inspected?
- [ ] Are untrusted plugin callbacks avoided inside critical sections?
- [ ] Is loading/linking distinguished from initialization?
- [ ] Is ClassLoader NOT treated as a security sandbox?
- [ ] For untrusted code, is stronger isolation like process/container used?
- [ ] Is there a test with 2 different names entering `findClass` concurrently?
- [ ] Is there a test with multiple threads on the same name where `findClass` runs once?
- [ ] Are there tests for parent fallback, not found, and malformed bytecode?
- [ ] Are there stress/load tests and thread dump diagnostics?
- [ ] Is classloader lifecycle checked upon plugin reload?
- [ ] Are fixed speedup claims avoided without real benchmarks?
- [ ] Are Java 17+ APIs and examples still supported?

## 21. Self-Check Questions

**1.** What is a parallel-capable class loader? — A loader registered and designed to support loading differently named classes concurrently.

**2.** What is the registration API? — `ClassLoader.registerAsParallelCapable()`.

**3.** Is the register method static or instance? — Protected static, acting on the caller class.

**4.** Where is register called? — Static initializer of the custom ClassLoader subclass, before any instance is created.

**5.** What are the two conditions for successful registration? — No instance of the caller exists yet and all superclasses except Object are already registered.

**6.** When does register return false? — When registration conditions are not satisfied.

**7.** Is there an unregister API? — No.

**8.** Is the base ClassLoader already registered? — Yes, by default per Javadoc.

**9.** Is a subclass extending ClassLoader automatically registered? — No; it must register itself.

**10.** What method checks registration status on an instance? — `isRegisteredAsParallelCapable()` (Java 9+).

**11.** What does a non-parallel-capable ClassLoader lock on? — By default `getClassLoadingLock` returns `this`, locking the whole loader.

**12.** What does a parallel-capable loader lock on? — By default a monitor associated with the binary name.

**13.** Can two threads with the same name define the class twice on the same loader? — Not in proper default `loadClass`; same-name synchronization and loaded-checks must be preserved.

**14.** Can two threads with different names enter `findClass` simultaneously? — Potentially yes, if no other resources/locks block them.

**15.** Is overriding `getClassLoadingLock` required to enable parallelism? — No, registering and using the default usually suffices.

**16.** Which method override does Javadoc recommend? — `findClass(String)`, not `loadClass`.

**17.** What are the default `loadClass` steps? — Acquire lock, `findLoadedClass`, parent, `findClass`, resolve if needed.

**18.** What does preferring parent-first accomplish? — Helps preserve shared API/platform class identity and clear delegation.

**19.** When the parent can load the class, is the child's `findClass` called? — Normally no in parent-first default.

**20.** Which method creates a Class from bytes? — `defineClass(name,bytes,offset,length)` inside a subclass.

**21.** What is usually thrown when a class is not found? — `ClassNotFoundException`.

**22.** What can invalid bytecode throw? — `ClassFormatError` and related errors.

**23.** Why can the same binary name in two loaders be different types? — Class identity includes the defining loader.

**24.** Does `Map.copyOf` deep-copy byte arrays? — No.

**25.** What does `ConcurrentHashMap` solve? — Thread safety of map operations, not automatically all class loading rules.

**26.** Why is `synchronized(this)` inappropriate in a parallel `findClass`? — It serializes different names as well.

**27.** Why is `new Object()` per lock wrong? — Callers do not share the same monitor, losing protection for the same name.

**28.** Why is a `String.intern` lock dangerous? — Can cause cross-component lock contention/lock cycles.

**29.** Does parallel registration eliminate all deadlocks? — No; dependency/lock cycles and static initialization remain.

**30.** Does `loadClass` necessarily initialize the class? — No.

**31.** Does `resolveClass` run static initializers? — No, it is not the same as initialization.

**32.** Does the registration static block belong to the loader or the plugin class? — The loader class.

**33.** Why is `CountDownLatch` needed when testing parallelism? — To prove overlap rather than merely having two submitted tasks.

**34.** What does the 16-task Gamma demo verify? — Only one `findClass/defineClass` and the same Class object on one loader.

**35.** Is using `super(null)` in production plugins safe by default? — No; pick a parent according to module/platform/shared API requirements.

**36.** Is a custom ClassLoader a sandbox against malicious bytecode? — No.

**37.** To replace an already-loaded plugin class, is deleting a map entry enough? — No; a new loader instance and releasing old references are usually needed.

**38.** What if a loader has registered=true yet has a HashMap race? — Still broken; registration does not fix state races.

**39.** When is benchmarking needed? — When making performance claims; measure realistic workloads and contention.

**40.** Longest-lasting rule to remember? — **Same name: synchronize a single class definition; different names: allow parallel loading, yet all shared state must be thread-safe**.

## 22. Official Java SE 17 Sources

- [ClassLoader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): parent delegation model, `loadClass`, `findClass`, `getClassLoadingLock`, `registerAsParallelCapable`, `isRegisteredAsParallelCapable`, `defineClass`.
- [Class — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): class identity, defining loader, `Class.forName(name,initialize,loader)`.
- [ConcurrentHashMap — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): thread-safe state/caches.
- [CountDownLatch — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): synchronizing overlap conditions in tests.
- [ExecutorService — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): submitting concurrent tasks, Future, shutdown, and awaitTermination.
- [Java Language Specification §12.2](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html#jls-12.2): loading of classes/interfaces.
- [Java Virtual Machine Specification §5.3](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html#jvms-5.3): creation/loading and class loader namespaces.

**Final takeaway:** A `ClassLoader` subclass wanting parallel loading must call `registerAsParallelCapable()` in its static initializer **before any instance exists**, and all superclasses in the chain must also be registered. With default `loadClass`, an unregistered loader locks the entire loader; a registered loader uses `getClassLoadingLock(name)` so different names can be processed concurrently while the same name avoids duplicate definition. **Prefer overriding `findClass`**, keeping the JDK's parent delegation and loaded-check. Registration only changes the locking model during class loading; all maps, bytecode arrays, caches, and callbacks in the subclass must still be designed thread-safe. Parallel class loading does not mean unconditional parallel class initialization, does not eliminate all deadlocks, and does not create a sandbox for running untrusted code.
