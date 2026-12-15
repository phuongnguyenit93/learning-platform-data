# Java 7 — Secure Class Loading: Per-Class-Name Locking via getClassLoadingLock

## 1. What Does This Lesson Solve?

When multiple threads concurrently ask a `ClassLoader` to load classes, lock management directly impacts **correctness, parallelism, and deadlock risk**. Java 7 introduced **parallel-capable class loaders** along with two key APIs:

- `protected Object ClassLoader.getClassLoadingLock(String className)` — obtains the monitor used to coordinate loading a **specific class name**.
- `protected static boolean ClassLoader.registerAsParallelCapable()` — registers a **custom loader's class** as capable of loading different class names concurrently.

Parent topic on the roadmap: **Secure Class Loading**. Direct topic: **Per-Class-Name Locking via getClassLoadingLock**.

This lesson uses Java 17+ and only APIs still valid today. Some utilities in examples such as `ClassLoader.getPlatformClassLoader()` and `isRegisteredAsParallelCapable()` appeared after Java 7 yet remain supported. It does not teach relying on private JDK fields, `sun.misc.Unsafe`, tuning non-portable JVM flags, or obsolete class loading techniques.

After this lesson, you will be able to:

1. Distinguish a loader-wide lock on `this` from a **class-name-specific lock**.
2. Explain how default `ClassLoader.loadClass(name,resolve)` uses `synchronized(getClassLoadingLock(name))`.
3. Know the conditions and right place to call `registerAsParallelCapable()`.
4. Understand that subclass registration **is not automatically inherited** simply because the superclass is registered.
5. Understand the effect of **every superclass of a custom ClassLoader** on parallel-capable registration.
6. Distinguish **the same class name** needing coordination from **two different names** being loadable in parallel.
7. Avoid `LinkageError` from duplicate `defineClass` on a name or malformed bytecode.
8. Prefer overriding `findClass` when still using standard delegation, instead of unnecessarily rewriting `loadClass`.
9. If forced to override `loadClass`, acquire the proper lock and check `findLoadedClass` inside the critical section.
10. Understand class identity: binary name + **defining class loader**.
11. Understand how parent delegation, class initialization, and class resolution differ from the class-loading monitor.
12. Design robust concurrent tests that do not depend on fragile thread scheduling.
13. Know limitations: per-name locks do not automatically handle shared metadata/package state, cyclic dependencies, or application-level side effects.
14. Distinguish `ClassNotFoundException`, `ClassFormatError`, and class initialization errors.
15. Have an operational checklist for custom classloaders in Java 17+.

## 2. Why Is Class Loading Locking Needed?

Suppose two threads concurrently call:

```java
Class<?> a = loader.loadClass("com.example.Widget");
Class<?> b = loader.loadClass("com.example.Widget");
```

This is an **illustrative fragment**; `loader` must be created beforehand and the actual class must exist. If a custom loader creates classes from bytes itself, both threads could both see “not yet loaded” and both call `defineClass`. The Java VM **forbids a defining loader from defining the same binary name twice**; the second attempt can cause `LinkageError`.

```text
        Thread A                      Thread B
           |                             |
    loadClass("Widget")           loadClass("Widget")
           |                             |
    acquire lock("Widget")         wait lock("Widget")
           |                             |
       findLoadedClass                   |
           |                             |
         findClass                       |
           |                             |
        defineClass                      |
           |                             |
       release lock                      |
                                         |
                                  acquire same lock
                                         |
                                  findLoadedClass
                                         |
                                 return existing Class
```

The goal is not “lock everything all the time.” The goal is:
- **Same (loader, class name)**: coordinate so no duplicate definition occurs.
- **Different class names**: can proceed concurrently if the loader is registered and internal code is sufficiently thread-safe.
- **Different loaders**: manage separate class identities and state; exercise caution when delegation/cross-loader dependencies exist.

## 3. How Does Default ClassLoader.loadClass Work?

Java SE 17 Javadoc describes the default sequence of `protected loadClass(String name, boolean resolve)`:

1. Obtain the monitor via `getClassLoadingLock(name)` and enter the synchronized block.
2. Call `findLoadedClass(name)` to check for a class already recorded as loaded by this loader.
3. If not found, ask the **parent loader** to load it.
4. If the parent cannot find it, call the custom loader's `findClass(name)`.
5. If `resolve == true`, call `resolveClass(c)` to link the class.
6. Return `Class<?>`; release the monitor upon exiting the synchronized block.

**Algorithm sketch**, not verbatim JDK source code:

```java
synchronized (getClassLoadingLock(name)) {
    Class<?> c = findLoadedClass(name);
    if (c == null) {
        try {
            c = getParent().loadClass(name);
        } catch (ClassNotFoundException notInParent) {
            c = findClass(name);
        }
    }
    if (resolve) resolveClass(c);
    return c;
}
```

This is solely an **illustrative fragment**: handling of null parent, bootstrap loader, checked exceptions, module classes, and overrides is simplified. **Do not copy** this snippet into production to replace `ClassLoader.loadClass`. The default JDK already implements the needed delegation/locking.

### 3.1. loadClass(String name) Differs from the Protected Overload

`public Class<?> loadClass(String name)` normally equates to `loadClass(name,false)` by implementation. `resolve` concerns **linking**, and does not mean `initializing` static fields/blocks.

### 3.2. Do Not Call findClass Before Delegating by Yourself

When you override only `findClass`, the JDK still runs parent-first by default. When you override `loadClass` for child-first loading, you change **lookup order, locking, and duplicate-definition behavior** all at once; review carefully.

## 4. What Does getClassLoadingLock(String) Return?

In Java 17's default `ClassLoader`:

- If the instance's class is registered as **parallel-capable**, `getClassLoadingLock(name)` returns a monitor **associated with the requested class name**.
- If the instance is **not** parallel-capable, the method returns **the loader itself (`this`)**.
- With a parallel-capable loader, a null class name throws `NullPointerException`.
- The method is `protected`: production code outside the loader should not widen its visibility or use the monitor as a public synchronization primitive.

```text
SERIAL (unregistered):
  load("A") ------+
  load("B") ------+----> monitor = loader instance
  load("C") ------+
  -> loading different names is serialized on the loader lock

PARALLEL-CAPABLE (registered):
  load("A") ----------> monitor for "A"
  load("B") ----------> monitor for "B"
  load("C") ----------> monitor for "C"
  load("A" again) ----> same monitor for "A"
  -> A and B can proceed concurrently
  -> A and A still coordinate via the same monitor
```

### 4.1. “Per-Class-Name Lock” Is Actually Scoped by Loader

Properly understood, it is keyed **by (loader instance, binary name)**, not a JVM-global monitor shared across all custom loaders with the same name. Two different instances have separate monitors.

### 4.2. Not Every ClassLoader Is Parallel-Capable by Default

`java.lang.ClassLoader` itself is registered as parallel-capable. **However, your subclass must register itself** if you want this concurrent model; a superclass being registered does not grant that state to subclasses automatically.

### 4.3. A Stable Lock for the Same Name

`getClassLoadingLock("a.A")` called multiple times on the same parallel-capable instance must return the same monitor to avoid double `defineClass`. If overridden to `return new Object()` every time, two threads receive two different monitors and the critical section no longer protects the same class.

## 5. Program 1 — LockIdentityDemo.java

We expose the protected API through a method in a subclass **solely for learning observation**, and do not recommend exporting monitors to untrusted callers in production.

```java
public final class LockIdentityDemo {
 static final class Serial extends ClassLoader {
   Object lock(String n){return getClassLoadingLock(n);}
 }
 static final class Parallel extends ClassLoader {
   static {
     if(!registerAsParallelCapable())
       throw new IllegalStateException("registration failed");
   }
   Object lock(String n){return getClassLoadingLock(n);}
 }

 public static void main(String[] args) {
   Serial a=new Serial();
   Parallel b=new Parallel();

   System.out.println("serialRegistered="+
       a.isRegisteredAsParallelCapable());
   System.out.println("serialSameLockAllNames="+
       (a.lock("a.A")==a.lock("a.B")));
   System.out.println("serialLockIsLoader="+
       (a.lock("a.A")==a));
   System.out.println("parallelRegistered="+
       b.isRegisteredAsParallelCapable());
   System.out.println("parallelSameNameSameLock="+
       (b.lock("a.A")==b.lock("a.A")));
   System.out.println("parallelDifferentNamesDistinctLocks="+
       (b.lock("a.A")!=b.lock("a.B")));
   System.out.println("parallelLockNotLoader="+
       (b.lock("a.A")!=b));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 LockIdentityDemo.java
java LockIdentityDemo
```

**Tested stdout:**

```text
serialRegistered=false
serialSameLockAllNames=true
serialLockIsLoader=true
parallelRegistered=true
parallelSameNameSameLock=true
parallelDifferentNamesDistinctLocks=true
parallelLockNotLoader=true
```

**Reading the result:** `Serial` did not register, so every name locks on `this`. `Parallel` registered successfully in its static initializer and has per-name monitors. `==` in the demo only checks **monitor identity**, without evaluating internals of ClassLoader.

**Version note:** `getClassLoadingLock`/`registerAsParallelCapable` are Java 7 APIs; `isRegisteredAsParallelCapable()` is a public final accessor introduced in Java 9 and still used on Java 17+.

## 6. Registering Parallel-Capable Properly

A subclass wanting to load differently named classes concurrently should register **in its static initializer**, before creating any instance:

```java
public final class MyParallelLoader extends ClassLoader {
    static {
        if (!registerAsParallelCapable()) {
            throw new ExceptionInInitializerError(
                "Cannot register parallel-capable loader");
        }
    }

    public MyParallelLoader(ClassLoader parent) {
        super(parent);
    }
}
```

This is a **standalone Java class template fragment**, without `main`. When integrating into a system, you also need `findClass` reading class bytes from a trusted source or appropriate delegation.

### 6.1. Conditions from Java SE 17 Documentation

`registerAsParallelCapable()` is documented to succeed when:

1. No instance of **the registering class loader** has been created yet.
2. Every superclass of the caller (except Object) is already registered as parallel-capable.

Registration is bound to **the custom loader's class**, not just one instance, and once succeeded there is no API to revoke that state. Using a static initializer before constructors is portable and well-designed.

**Do not** defer registration until the first `loadClass` or constructor. Do not use a test on one JVM version as an excuse to ignore the Java SE 17 documentation requirements.

### 6.2. Why Must Superclasses Also Be Registered?

A subclass cannot prove the thread safety of class-loading code inherited from a superclass that is not compatible with concurrent loading. Thus Java requires the entire chain of classloaders to be registered.

```text
ClassLoader [parallel capable by default]
   |
BaseParallelLoader [registerAsParallelCapable()]
   |
ChildParallelLoader [registerAsParallelCapable()]
   -> fine-grained named locks

ClassLoader [parallel capable by default]
   |
BaseSerialLoader [no registration]
   |
ChildAttemptsRegister [registerAsParallelCapable() -> false]
   -> loader-wide lock
```

## 7. Program 2 — HierarchyRegistrationDemo.java

```java
public final class HierarchyRegistrationDemo {
 static class SerialBase extends ClassLoader {}

 static class ChildOfSerial extends SerialBase {
   static final boolean REGISTERED=
       registerAsParallelCapable();
 }

 static class ParallelBase extends ClassLoader {
   static final boolean REGISTERED=
       registerAsParallelCapable();
 }

 static class ParallelChild extends ParallelBase {
   static final boolean REGISTERED=
       registerAsParallelCapable();
 }

 public static void main(String[] args) {
   ChildOfSerial a=new ChildOfSerial();
   ParallelChild b=new ParallelChild();

   System.out.println("unregisteredParentCausesFailure="+
       (!ChildOfSerial.REGISTERED));
   System.out.println("serialChildRegistered="+
       a.isRegisteredAsParallelCapable());
   System.out.println("parallelBaseRegistered="+
       ParallelBase.REGISTERED);
   System.out.println("parallelChildRegistrationSucceeded="+
       ParallelChild.REGISTERED);
   System.out.println("parallelChildRegistered="+
       b.isRegisteredAsParallelCapable());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 HierarchyRegistrationDemo.java
java HierarchyRegistrationDemo
```

**Tested stdout:**

```text
unregisteredParentCausesFailure=true
serialChildRegistered=false
parallelBaseRegistered=true
parallelChildRegistrationSucceeded=true
parallelChildRegistered=true
```

**Observation:** `ChildOfSerial` calls registration, yet superclass `SerialBase` is unregistered, so it cannot enable this mode. `ParallelChild` has ancestor `ParallelBase` registered successfully and registers itself as well, so it can use per-name locks.

### 7.1. Should the Return Value Be Ignored?

No. For a loader designed to require parallel loading, the static initializer should check the result and fail fast if false, rather than running as if per-name locks were available.

### 7.2. Adding a Superclass During Refactoring Can Change Behavior

If the inheritance hierarchy changes—for example, inserting an unregistered `BaseLoader` between `ClassLoader` and `MyLoader`—the subclass's registration capability can be lost. Have tests checking the classloader chain structure and registration state.

## 8. Stability of Monitors by Name and Per Instance

A parallel-capable instance must return the same monitor object when called repeatedly with the same name. Two different names receive different locks, and **two loader instances** do not share a common monitor pool by class name.

When a subclass builds a lock map itself:
- Use thread-safe data structures if genuinely overriding.
- Guarantee `same instance + same name` → same stable monitor.
- Do not remove/evict monitors while a class may be loading or threads still hold/wait on the lock.
- Avoid `synchronized(this)` around the entirety of `loadClass` if fine-grained parallelism is desired.
- Do not let external callers hold the monitor and lock in arbitrary order.
- When using the JDK default, **there is no need to build a custom lock ConcurrentHashMap yourself**.

## 9. Program 3 — LockScopeDemo.java

```java
public final class LockScopeDemo {
 static final class Parallel extends ClassLoader {
   static {
     if(!registerAsParallelCapable())
       throw new IllegalStateException();
   }
   Object monitor(String name){
     return getClassLoadingLock(name);
   }
 }

 public static void main(String[] args) {
   Parallel a=new Parallel(),b=new Parallel();

   System.out.println("sameInstanceSameNameSameLock="+
       (a.monitor("p.A")==a.monitor("p.A")));
   System.out.println("sameInstanceDifferentNamesDifferentLocks="+
       (a.monitor("p.A")!=a.monitor("p.B")));
   System.out.println("differentInstancesSameNameDifferentLocks="+
       (a.monitor("p.A")!=b.monitor("p.A")));

   boolean nullRejected=false;
   try { a.monitor(null); }
   catch(NullPointerException e) { nullRejected=true; }

   System.out.println("nullNameRejectedForParallel="+
       nullRejected);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 LockScopeDemo.java
java LockScopeDemo
```

**Tested stdout:**

```text
sameInstanceSameNameSameLock=true
sameInstanceDifferentNamesDifferentLocks=true
differentInstancesSameNameDifferentLocks=true
nullNameRejectedForParallel=true
```

**Limitation:** `null` is not a valid binary name. In the parallel-capable default implementation, `getClassLoadingLock(null)` throws `NullPointerException`. Do not use null to probe capabilities in production; `isRegisteredAsParallelCapable()` is clearer.

## 10. Proper Synchronization: Same Name Defined Only Once

A custom loader performing normal parent-first loading **should override `findClass(String)`**, letting inherited `loadClass` automatically synchronize properly via `getClassLoadingLock`, check `findLoadedClass`, delegate to the parent, and resolve.

```text
8 threads request the SAME class name
               |
       one parallel loader
               |
    synchronized(lock for "Payload")
               |
       findLoadedClass?
        /            \
     absent         already found
       |                 |
   findClass & define    return
       |
    return Class
               |
all callers observe SAME Class<?> for the pair (loader,name)
```

What matters is not 8 threads sequentially creating 8 objects or 8 classes. They should all receive **the single `Class<?>`**, with definition occurring only once.

### 10.1. Why Should Tests Verify Actual findClass Counts?

A test calling `loadClass` once does not detect races. The test below launches 8 tasks nearly together and checks **how many times `findClass` was called to define the class**. The expected count is **1**.

## 11. Program 4 — ConcurrentDefineDemo.java

Self-contained example: nested `Payload` is compiled by `javac` into `ConcurrentDefineDemo$Payload.class`. The custom loader has the **platform loader** as parent, so the parent does not define the application payload. `findClass` reads class bytes from the resource alongside the demo.

```java
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class ConcurrentDefineDemo {
 public static final class Payload {}

 static final class ByteLoader extends ClassLoader {
   static {
     if(!registerAsParallelCapable())
       throw new IllegalStateException();
   }

   final AtomicInteger definitions=new AtomicInteger();

   ByteLoader(){
     super(ClassLoader.getPlatformClassLoader());
   }

   boolean definedHere(String n){
     return findLoadedClass(n)!=null;
   }

   @Override
   protected Class<?> findClass(String name)
       throws ClassNotFoundException {
     if(!name.equals("ConcurrentDefineDemo$Payload"))
       throw new ClassNotFoundException(name);

     definitions.incrementAndGet();
     try(InputStream in=ClassLoader.getSystemResourceAsStream(
         name.replace('.','/')+".class")) {
       if(in==null)throw new ClassNotFoundException(name);
       byte[] bytes=in.readAllBytes();
       return defineClass(name,bytes,0,bytes.length);
     }catch(IOException e){
       throw new ClassNotFoundException(name,e);
     }
   }
 }

 public static void main(String[] args)throws Exception {
   ByteLoader loader=new ByteLoader();
   ExecutorService pool=Executors.newFixedThreadPool(8);
   CountDownLatch start=new CountDownLatch(1);
   List<Future<Class<?>>> jobs=new ArrayList<>();

   try {
     for(int i=0;i<8;i++)jobs.add(pool.submit(()->{
       start.await();
       return loader.loadClass(
           "ConcurrentDefineDemo$Payload");
     }));
     start.countDown();

     Class<?> first=jobs.get(0).get(
         15,TimeUnit.SECONDS);
     boolean same=true;
     for(Future<Class<?>> f:jobs)
       same &= first==f.get(15,TimeUnit.SECONDS);

     System.out.println("allReturnedSameClass="+same);
     System.out.println("definitionCalls="+
         loader.definitions.get());
     System.out.println("definedByCustomLoader="+
         (first.getClassLoader()==loader));
     System.out.println("findLoadedClassRecognizesIt="+
         loader.definedHere(
             "ConcurrentDefineDemo$Payload"));
   }finally{
     pool.shutdownNow();
     if(!pool.awaitTermination(
         15,TimeUnit.SECONDS))
       throw new IllegalStateException(
           "pool not stopped");
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ConcurrentDefineDemo.java
java ConcurrentDefineDemo
```

**Tested stdout:**

```text
allReturnedSameClass=true
definitionCalls=1
definedByCustomLoader=true
findLoadedClassRecognizesIt=true
```

### 11.1. Step-by-Step Explanation

- `registerAsParallelCapable` in the static initializer ensures per-name monitors.
- `ByteLoader` picks `ClassLoader.getPlatformClassLoader()` as parent, while bytes for nested Payload are read from a **system resource** solely to build the example.
- Inherited `loadClass` performs parent-first and then calls `findClass` when the parent cannot find it.
- Even with 8 concurrent tasks, only one task defines Payload; subsequent tasks see the already-loaded class.
- `AtomicInteger` counts calls in the test; it is **not** a replacement for class loading locks.
- If a task fails, `Future.get` propagates the error via `ExecutionException`. `finally` shuts down the executor.

### 11.2. Do Not Copy a Resource Loader into a Production Loader

The demo reads bytes from the system classpath to avoid external dependencies. Production loaders must consider trusted byte sources, package sealing, code sources/protection domains, modules, class format, privilege checks, and memory lifecycles. Use standard/framework loaders when a custom one is not truly needed.

### 11.3. Distinguishing findLoadedClass from “Defined by Loader”

`findLoadedClass` reports that a class is recorded as loaded/initiated with respect to the loader per Javadoc; **a non-null value should not be interpreted as absolute proof it was defined by this loader** in every delegation scenario. Check `c.getClassLoader()` when you need the **defining loader**.

## 12. Two Different Class Names Can Enter findClass Concurrently

A parallel-capable loader allows:

```text
Thread 1: lock("Alpha") -> findClass("Alpha") -> defineClass("Alpha")
Thread 2: lock("Beta")  -> findClass("Beta")  -> defineClass("Beta")
                  ^ independent per-name locks ^
```

That **does not** mean every custom `findClass` is automatically thread-safe:
- If `findClass` uses an unsynchronized shared mutable map, races still occur.
- If `findClass` calls `synchronized(this)`, all parallelization benefits can vanish.
- If every task needs I/O from a global resource with its own lock, contention still exists.
- If two classes depend on/initialize each other, deadlock on other locks can still occur.
- If a custom delegation graph has cycles, lock ordering must be analyzed.

### 12.1. Testing Concurrency Without Timing Benchmarks

Timing 2 threads is sometimes unreliable on busy CI machines. The next example uses `CyclicBarrier(2)` inside `findClass`: each thread only proceeds when **both have entered `findClass` together**. A serial loader with a single lock would not let two calls enter while one has not exited; only a parallel loader with different names satisfies this.

## 13. Program 5 — DifferentNamesConcurrencyDemo.java

```java
import java.io.*;
import java.util.concurrent.*;

public final class DifferentNamesConcurrencyDemo {
 public static final class Alpha {}
 public static final class Beta {}

 static final class Loader extends ClassLoader {
   static {
     if(!registerAsParallelCapable())
       throw new IllegalStateException();
   }

   final CyclicBarrier both=new CyclicBarrier(2);

   Loader(){
     super(ClassLoader.getPlatformClassLoader());
   }

   @Override
   protected Class<?> findClass(String name)
       throws ClassNotFoundException {
     if(!name.equals(
             "DifferentNamesConcurrencyDemo$Alpha")
         &&!name.equals(
             "DifferentNamesConcurrencyDemo$Beta"))
       throw new ClassNotFoundException(name);

     try {
       both.await(10,TimeUnit.SECONDS);
       try(InputStream in=ClassLoader.getSystemResourceAsStream(
           name.replace('.','/')+".class")) {
         if(in==null)throw new ClassNotFoundException(name);
         byte[] bytes=in.readAllBytes();
         return defineClass(name,bytes,0,bytes.length);
       }
     }catch(InterruptedException ex){
       Thread.currentThread().interrupt();
       throw new ClassNotFoundException(name,ex);
     }catch(BrokenBarrierException
           |TimeoutException
           |IOException ex){
       throw new ClassNotFoundException(name,ex);
     }
   }
 }

 public static void main(String[] args)throws Exception {
   Loader loader=new Loader();
   ExecutorService pool=Executors.newFixedThreadPool(2);

   try {
     Future<Class<?>> a=pool.submit(()->loader.loadClass(
         "DifferentNamesConcurrencyDemo$Alpha"));
     Future<Class<?>> b=pool.submit(()->loader.loadClass(
         "DifferentNamesConcurrencyDemo$Beta"));

     Class<?> ca=a.get(15,TimeUnit.SECONDS);
     Class<?> cb=b.get(15,TimeUnit.SECONDS);

     System.out.println(
         "differentNamesEnteredFindClassTogether="+
         (loader.both.getNumberWaiting()==0));
     System.out.println("bothDefinedByCustomLoader="+
         (ca.getClassLoader()==loader
             && cb.getClassLoader()==loader));
     System.out.println("classesDistinct="+(ca!=cb));
   }finally{
     pool.shutdownNow();
     if(!pool.awaitTermination(
         15,TimeUnit.SECONDS))
       throw new IllegalStateException(
           "pool not stopped");
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DifferentNamesConcurrencyDemo.java
java DifferentNamesConcurrencyDemo
```

**Tested stdout:**

```text
differentNamesEnteredFindClassTogether=true
bothDefinedByCustomLoader=true
classesDistinct=true
```

**Why does this prove concurrency?** `CyclicBarrier` has two parties, and each `findClass` must wait for another call to enter. Both futures completing within the deadline proves there was a point where two differently named calls were simultaneously inside `findClass`. The `getNumberWaiting()==0` check only confirms state after passing the barrier; **the crucial proof is that both calls actually passed the barrier without timing out**.

**Not a benchmark:** Do not use this demo to claim an N-fold throughput improvement. If a CI machine is very slow, the 10-second timeout can cause a flaky test; adjust timeouts reasonably and use test frameworks that manage deadlines.

## 14. Parent-First Delegation Affects Locks and Identity

Default ClassLoader model:

```text
loader.loadClass("java.lang.String")
       |
findLoadedClass?
       |
parent.loadClass(...)
       |
Bootstrap / platform supplies String
       |
return java.lang.String Class object
```

If the parent already has the class, the child's `findClass` may **not be called**. This matters when custom loaders load plugins:
- Parent-first prevents redefining core Java classes.
- Child-first should only be used with chosen and evaluated names/packages.
- A class name can be defined by the parent instead of the custom loader.
- Child concurrency can be limited by the parent or resource loader.
- Do not infer that “loaded via child” means the child “defined” the class.

## 15. Program 6 — ParentDelegationDemo.java

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class ParentDelegationDemo {
 static final class Loader extends ClassLoader {
   AtomicInteger finds=new AtomicInteger();

   @Override
   protected Class<?> findClass(String name)
       throws ClassNotFoundException {
     finds.incrementAndGet();
     throw new ClassNotFoundException(name);
   }

   boolean definedHere(String n){
     return findLoadedClass(n)!=null;
   }
 }

 public static void main(String[] args)throws Exception {
   Loader loader=new Loader();
   Class<?> a=loader.loadClass("java.lang.String");
   Class<?> b=loader.loadClass("ParentDelegationDemo");

   System.out.println("stringFromParent="+
       (a==String.class));
   System.out.println("appClassFromParent="+
       (b==ParentDelegationDemo.class));
   System.out.println("findClassCalls="+
       loader.finds.get());
   System.out.println("stringNotDefinedHere="+
       (!loader.definedHere("java.lang.String")));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ParentDelegationDemo.java
java ParentDelegationDemo
```

**Tested stdout in the demo's standard environment:**

```text
stringFromParent=true
appClassFromParent=true
findClassCalls=0
stringNotDefinedHere=true
```

**Explanation:** `String` and the demo itself were provided by the parent/bootstrap loader, so custom `findClass` did not need to run. The `stringNotDefinedHere` value is what is observed in this configuration; do not use it to redefine the full contract of `findLoadedClass` across every VM/delegation path. To confirm the defining loader, inspect `a.getClassLoader()` (bootstrap is typically `null`).

## 16. Class Identity: Same Name Can Still Be Two Different Classes

In the JVM, class identity involves **binary name and defining loader**. Two different loaders can define two classes with the same binary name. Then:

```text
Loader A --- defines ---> demo.Plugin  ---> Class<?> A
Loader B --- defines ---> demo.Plugin  ---> Class<?> B

same text name, different defining loader
A != B
Instances may not be assignable across class boundaries.
```

This is a common cause of `ClassCastException` in plugin systems/app servers even when logged class names look identical.

### 16.1. getClassLoadingLock Does Not Span Two Loaders

Loader A's lock for `"demo.Plugin"` does not synchronize with loader B's lock for the same name. That makes sense because two loaders are permitted to define **two separate class identities** (within delegation/module/security rules).

## 17. Program 7 — ClassIdentityDemo.java

```java
import java.io.*;

public final class ClassIdentityDemo {
 public static final class Payload {}

 static final class Isolated extends ClassLoader {
   static {
     if(!registerAsParallelCapable())
       throw new IllegalStateException();
   }

   Isolated(){
     super(ClassLoader.getPlatformClassLoader());
   }

   @Override
   protected Class<?> findClass(String name)
       throws ClassNotFoundException {
     if(!name.equals("ClassIdentityDemo$Payload"))
       throw new ClassNotFoundException(name);
     try(InputStream in=ClassLoader.getSystemResourceAsStream(
         name.replace('.','/')+".class")) {
       if(in==null)throw new ClassNotFoundException(name);
       byte[] b=in.readAllBytes();
       return defineClass(name,b,0,b.length);
     }catch(IOException ex){
       throw new ClassNotFoundException(name,ex);
     }
   }
 }

 public static void main(String[] args)throws Exception {
   Isolated a=new Isolated(),b=new Isolated();
   Class<?> ca=a.loadClass("ClassIdentityDemo$Payload");
   Class<?> cb=b.loadClass("ClassIdentityDemo$Payload");

   System.out.println("sameBinaryName="+
       ca.getName().equals(cb.getName()));
   System.out.println("distinctClassObjects="+
       (ca!=cb));
   System.out.println("separateDefiningLoaders="+
       (ca.getClassLoader()==a
           && cb.getClassLoader()==b));
   System.out.println("notAssignable="+
       (!ca.isAssignableFrom(cb)));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ClassIdentityDemo.java
java ClassIdentityDemo
```

**Tested stdout:**

```text
sameBinaryName=true
distinctClassObjects=true
separateDefiningLoaders=true
notAssignable=true
```

**Note:** the example uses a custom loader for an application class under its own name for experimentation, without defining `java.*` classes. Production plugin systems need parent delegation, package/module boundaries, isolation policies, and checks for class loader leaks.

## 18. loadClass, resolveClass, and Class Initialization Differ

A directly related confusion when reasoning about “how long the loader lock is held”:

- **Loading:** finding or defining the `Class<?>` object.
- **Linking:** verification/preparation/resolution; `resolveClass` links.
- **Initialization:** executing static initializers and certain static field initializations when the class is used per Java rules.

`loadClass` does not mean static initializers run immediately. `Class.forName(name,false,loader)` requests not initializing, whereas `Class.forName(name,true,loader)` requests initializing the class.

**Important:** the JVM has its own **class initialization** synchronization mechanism, which is not replaced by the per-name `getClassLoadingLock` monitor. Deadlocks due to cyclic static initialization/dependencies can still happen even if the loader is parallel-capable.

## 19. Program 8 — InitializationBoundaryDemo.java

```java
public final class InitializationBoundaryDemo {
 static int initCount=0;

 public static final class Payload {
   static {
     InitializationBoundaryDemo.initCount++;
   }
 }

 public static void main(String[] args)throws Exception {
   ClassLoader loader=
       ClassLoader.getSystemClassLoader();
   Class<?> loaded=loader.loadClass(
       "InitializationBoundaryDemo$Payload");

   System.out.println("loadedClassFound="+
       (loaded!=null));
   System.out.println("afterLoadInitCount="+
       initCount);

   Class.forName(
       "InitializationBoundaryDemo$Payload",
       false,loader);
   System.out.println("afterForNameFalseInitCount="+
       initCount);

   Class.forName(
       "InitializationBoundaryDemo$Payload",
       true,loader);
   System.out.println("afterForNameTrueInitCount="+
       initCount);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InitializationBoundaryDemo.java
java InitializationBoundaryDemo
```

**Tested stdout:**

```text
loadedClassFound=true
afterLoadInitCount=0
afterForNameFalseInitCount=0
afterForNameTrueInitCount=1
```

**Lesson:** you can have a `Class<?>` and link a class without having run its static initializer yet. Do not use the class-loading lock to synchronize static side effects of initializers.

## 20. synchronized Is Reentrant on the Same Monitor

Java intrinsic monitors are **reentrant**: a thread already holding a monitor can re-enter `synchronized(monitor)` before releasing it. For the same class name, the default parallel-capable loader provides **the same monitor**, so a thread can enter a nested synchronized block on that exact monitor.

Reentrancy avoids deadlock from **one thread trying to re-acquire the same monitor itself**, yet does not solve:
- Two threads each holding monitor A/B and waiting on the other monitor.
- Infinite recursive reentrant calls due to a faulty algorithm.
- Cyclic class initialization.
- Shared metadata races when loading two different class names.

## 21. Program 9 — ReentrantMonitorDemo.java

```java
public final class ReentrantMonitorDemo {
 static final class Parallel extends ClassLoader {
   static {
     if(!registerAsParallelCapable())
       throw new IllegalStateException();
   }

   Object monitor(String name){
     return getClassLoadingLock(name);
   }
 }

 public static void main(String[] args) {
   Parallel loader=new Parallel();
   Object lock=loader.monitor("example.Widget");
   int counter=0;

   synchronized(lock) {
     counter++;
     synchronized(loader.monitor("example.Widget")) {
       counter++;
     }
   }

   System.out.println("sameMonitorReentrant="+
       (counter==2));
   System.out.println("sameNameIdentity="+
       (lock==loader.monitor("example.Widget")));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ReentrantMonitorDemo.java
java ReentrantMonitorDemo
```

**Tested stdout:**

```text
sameMonitorReentrant=true
sameNameIdentity=true
```

**For learning only:** do not expose this monitor object to application code or synchronize business state on it. The loader implementation reserves the right to change how it manages locks; avoid creating external lock-order dependencies.

## 22. When Must You Override loadClass?

Java 17 Javadoc **encourages overriding `findClass`** in custom loaders that still obey parent-first delegation. Inherited `loadClass` already handles:
- Checking `findLoadedClass` inside the critical section.
- Parent delegation.
- Falling back to `findClass`.
- Calling `resolveClass` when resolve=true.
- Using `getClassLoadingLock(name)` in the proper scope.

Only override `loadClass` when you genuinely need to alter the delegation strategy, such as **child-first for an intentional class name prefix** in a plugin environment, with proper security review.

### 22.1. If Overriding Yourself, Do Not Omit the Lock

A **bounded** protected override pattern:

```java
@Override
protected Class<?> loadClass(String name,boolean resolve)
    throws ClassNotFoundException {
    if(!name.equals("MySpecialPlugin"))
        return super.loadClass(name,resolve);

    synchronized(getClassLoadingLock(name)) {
        Class<?> c=findLoadedClass(name);
        if(c==null) c=findClass(name);
        if(resolve) resolveClass(c);
        return c;
    }
}
```

This is an **illustrative fragment**, requiring a classloader subclass supporting `findClass`. This is not a general child-first pattern for all packages. Do not arbitrarily override `java.*` and core platform packages; do not load bytes from untrusted sources or drop parent delegation for shared APIs.

### 22.2. Why Must findLoadedClass Be Inside the Lock?

An unsafe sequence:

```java
if (findLoadedClass(name) == null) {
    // Another thread could define the same class here.
    return findClass(name);
}
```

This is an **illustrative anti-pattern**, lacking a full method wrapper. Two threads can both observe “not present” and define duplicately. Wrap the entire **check → find/define → resolve** sequence inside the same per-name monitor by design.

### 22.3. Do Not Synchronize the Entire Instance Method

`synchronized protected Class<?> loadClass(...)` or overly broad `synchronized(this)` can turn a parallel-capable loader **serial** at the implementation level, losing the benefits of per-name locks. Some custom loaders still need other locks for shared state, so use proper ownership and critical sections.

## 23. Program 10 — OverrideLoadClassDemo.java

An example with child-first **only for a single binary name in the demo**, while all other classes delegate by default. This is a real use case for overriding protected `loadClass`.

```java
import java.io.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class OverrideLoadClassDemo {
 public static final class Payload {}

 static final class ChildFirst extends ClassLoader {
   static {
     if(!registerAsParallelCapable())
       throw new IllegalStateException();
   }

   final AtomicInteger defines=new AtomicInteger();

   ChildFirst(){
     super(ClassLoader.getPlatformClassLoader());
   }

   @Override
   protected Class<?> loadClass(String name,boolean resolve)
       throws ClassNotFoundException {
     if(!name.equals("OverrideLoadClassDemo$Payload"))
       return super.loadClass(name,resolve);

     synchronized(getClassLoadingLock(name)) {
       Class<?> result=findLoadedClass(name);
       if(result==null)result=findClass(name);
       if(resolve)resolveClass(result);
       return result;
     }
   }

   @Override
   protected Class<?> findClass(String name)
       throws ClassNotFoundException {
     if(!name.equals("OverrideLoadClassDemo$Payload"))
       throw new ClassNotFoundException(name);

     defines.incrementAndGet();
     try(InputStream in=ClassLoader.getSystemResourceAsStream(
         name.replace('.','/')+".class")) {
       if(in==null)throw new ClassNotFoundException(name);
       byte[] b=in.readAllBytes();
       return defineClass(name,b,0,b.length);
     }catch(IOException ex){
       throw new ClassNotFoundException(name,ex);
     }
   }
 }

 public static void main(String[] args)throws Exception {
   ChildFirst loader=new ChildFirst();
   ExecutorService e=Executors.newFixedThreadPool(4);

   try {
     Future<?>[] futures=new Future<?>[8];
     for(int i=0;i<futures.length;i++) {
       futures[i]=e.submit(()->{
         try {
           return loader.loadClass(
               "OverrideLoadClassDemo$Payload");
         }catch(ClassNotFoundException ex){
           throw new IllegalStateException(ex);
         }
       });
     }

     Object expected=futures[0].get(
         15,TimeUnit.SECONDS);
     boolean same=true;
     for(Future<?> f:futures)
       same &= f.get(15,TimeUnit.SECONDS)==expected;

     System.out.println("sameClassForSameName="+same);
     System.out.println("defineCalls="+
         loader.defines.get());
     System.out.println("customClassLoader="+
         (((Class<?>)expected).getClassLoader()==loader));
   }finally{
     e.shutdownNow();
     if(!e.awaitTermination(
         15,TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OverrideLoadClassDemo.java
java OverrideLoadClassDemo
```

**Tested stdout:**

```text
sameClassForSameName=true
defineCalls=1
customClassLoader=true
```

**Explanation:** 8 tasks enter the loader; because it is the same binary name, `defineClass` runs only once. Upon returning, each Future receives the same Class object. Other class names continue using the parent-first default.

**Warning:** Changing class delegation order is a major security/compatibility decision; a small example does not replace review of OSGi/JPMS/app server plugin frameworks. Usually it is still best to **override only `findClass`**.

## 24. When a Class Is Not Found: ClassNotFoundException

If the parent cannot find it and `findClass` also cannot find the binary name, `loadClass` throws `ClassNotFoundException`. Examples include misspelled names, missing JARs/modules/resources, or missing dependencies.

Do not catch `ClassNotFoundException` and immediately:
- Bypass mandatory security checks.
- Attempt loading from an untrusted HTTP server.
- Arbitrarily define another class with the same name.
- Allow loading any class from user-entered paths.

Instead, diagnose classpath/modulepath, JARs, plugin services, dependency versions, classloader parent/visibility, and the exact binary name.

## 25. Program 11 — MissingClassDemo.java

```java
public final class MissingClassDemo {
 static final class Simple extends ClassLoader {
   @Override
   protected Class<?> findClass(String name)
       throws ClassNotFoundException {
     throw new ClassNotFoundException(name);
   }
 }

 public static void main(String[] args) {
   Simple loader=new Simple();
   boolean notFound=false;
   try {
     loader.loadClass("not.existing.Dummy");
   }catch(ClassNotFoundException e){
     notFound=true;
   }

   System.out.println("unknownBinaryNameNotFound="+
       notFound);
   System.out.println("unregisteredSerialLoader="+
       (!loader.isRegisteredAsParallelCapable()));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MissingClassDemo.java
java MissingClassDemo
```

**Tested stdout:**

```text
unknownBinaryNameNotFound=true
unregisteredSerialLoader=true
```

The demo uses a loader not registered as parallel, yet the class-not-found error is **not an inherent consequence** of being serial: the byte source simply does not exist. Distinguish configuration/classpath errors from locking bugs.

## 26. ClassFormatError Differs from ClassNotFoundException

A class name may be located, yet the bytes are not a valid class file. When `defineClass` receives invalid bytes, `ClassFormatError` can occur.

- `ClassNotFoundException`: the system found no valid class on the lookup path.
- `ClassFormatError`: data was found that does not conform to class file format.
- `NoClassDefFoundError`: a prior class definition/resolution had an issue or a dependency class could not be found at runtime; analyze the specific cause.
- `LinkageError`: the linking error family, including many cases of duplicate or incompatible definitions.
- `ExceptionInInitializerError`: static initialization failed.
- `SecurityException`: violation of class/package/protection domain privileges/security rules.

**Important:** Do not broadly catch `Error` and keep running as if the class were usable normally. Log the cause, limit arbitrary retries, and treat initialization/verification errors seriously.

## 27. Program 12 — BadClassBytesDemo.java

```java
public final class BadClassBytesDemo {
 static final class BadLoader extends ClassLoader {
   @Override
   protected Class<?> findClass(String n)
       throws ClassNotFoundException {
     if(!n.equals("InvalidPayload"))
       throw new ClassNotFoundException(n);

     byte[] bad={1,2,3,4};
     return defineClass(n,bad,0,bad.length);
   }
 }

 public static void main(String[] args) {
   boolean caught=false,wrongCatch=false;
   try {
     new BadLoader().loadClass("InvalidPayload");
   }catch(ClassFormatError e){
     caught=true;
   }catch(ClassNotFoundException e){
     wrongCatch=true;
   }

   System.out.println("classFormatErrorCaught="+caught);
   System.out.println("notClassNotFoundException="+
       (!wrongCatch));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BadClassBytesDemo.java
java BadClassBytesDemo
```

**Tested stdout:**

```text
classFormatErrorCaught=true
notClassNotFoundException=true
```

**For learning only:** the program intentionally supplies corrupt class bytes. In production, do not catch `ClassFormatError` to continue executing an untrusted plugin; reject loading/inspect the byte source, log appropriate diagnostics, and isolate the failing component.

## 28. Deadlock: Per-Name Locks Reduce Some Risks, Not All Risks

With a **non**-parallel-capable loader, the entire class loading process can hold a single loader monitor. When loaders have non-hierarchical delegation or cyclic callbacks, threads can lock against each other:

```text
Thread A:
  hold loader-X lock -> request loader-Y

Thread B:
  hold loader-Y lock -> request loader-X

Both wait on the lock held by the other.
```

Parallel-capable loaders using per-class-name monitors help **eliminate certain loader-wide bottlenecks/lock cycles**, especially when two threads load **two different names**. However:
- Two threads can acquire lock(A) and lock(B) respectively and request the reverse.
- Static initializers have separate JVM initialization locks.
- Shared maps, package definitions, resource loaders, and caches have their own locks.
- Threads can wait on I/O, network, futures, or database locks.
- Thread pool starvation also causes tasks to wait on each other even if monitors do not deadlock.

**There is no rule** that “registering parallel-capable makes all deadlocks disappear.” The entire delegation graph, class dependencies, lock ordering, and lifecycle must be analyzed.

### 28.1. Do Not Write Tests That Intentionally Deadlock Forever

A practical example of intentional deadlock can hang the JVM/CI. Use thread dumps or observation tools with **timeouts**, rather than running unbounded lock-cycle code in production or CI.

### 28.2. A Parallel-Capable Loader Can Still Be Slow

Despite different per-name monitors, both classes may simultaneously need:
- A serial parent loader.
- A JAR stream/filesystem lock.
- A global transform cache.
- A network service or trust validation.
- A synchronized `findClass` or synchronized helper.

Optimize by profiling, rather than assuming “per-name lock = N-times speedup.”

## 29. Races Outside the Per-Name Lock: Packages and Metadata

When loading differently named classes **within the same package**, two threads can simultaneously update **package metadata**, signer/certificate info, caches, transformed bytes caches, loader-local metrics, or package sealing information.

If a custom `findClass` does this itself:

```java
if (getDefinedPackage("com.example") == null) {
    definePackage("com.example",
        null,null,null,null,null,null,null);
}
```

This is an **illustrative fragment** inside a custom ClassLoader, not a standalone program. Such a check-then-act can race when two differently named classes define the same package concurrently.

**Advice:**
- Avoid defining packages manually unless needed; default `defineClass` handles packages per contract.
- If sealed/versioned packages are needed, guard `definePackage` operations with **package-level coordination**, not just the per-class-name lock.
- Do not catch all `IllegalArgumentException`s and assume “package already exists so it's safe”; verify metadata/sealing.
- Use concurrent data structures for shared caches, or immutable snapshots.
- Distinguish class-level locks from invariants of broader scope.

## 30. Why Avoid Overriding getClassLoadingLock Unnecessarily?

Default `ClassLoader` already provides per-name monitors for parallel-capable loaders. Unnecessary custom overrides introduce risks:

1. `return new Object()` every time → same name no longer gets the same monitor, causing duplicate definition races.
2. `return this` despite registering → locks the entire loader, losing parallelism.
3. Using unsynchronized `HashMap` → races or map corruption.
4. Removing entries while threads still hold locks → two locks for the same name.
5. Acquiring another global lock inside `getClassLoadingLock` and in `findClass` in reverse order → deadlock.
6. Using a short-lived object's monitor and clearing the map arbitrarily.
7. Exposing monitors publicly → callers outside the loader can hold locks long or deadlock.
8. Ensuring stable monitors yet leaving class byte caches/defines un-thread-safe → still broken.
9. Using unvalidated input names as filesystem resource paths.
10. Creating monitor management state that prevents GC lifecycle of the loader.

If a different locking scheme is truly needed, you must prove **stable per-name identity, safe publication, no double definition, package state safety, and delegation correctness** via tests.

## 31. Distinguishing Classes to Load from Resources to Read

A binary name looks like `"com.example.Foo"`. A class file resource typically has the name `"com/example/Foo.class"`, **not the exact same string**. For nested classes:

```text
Binary name:  com.example.Outer$Inner
Resource:     com/example/Outer$Inner.class
```

Demos use:

```java
name.replace('.','/') + ".class"
```

This is an illustrative fragment converting a name into a resource path. When loading external files, enforce **allowlisted paths/names**, anti-path-traversal, resource management, byte size limits, and provenance verification. Do not merely trust that the user entered a valid className and read an arbitrary file.

### 31.1. Not All Resources Are Visible via getSystemResourceAsStream

For Java modules, class loaders/same packages can have different visibility/encapsulation rules; resources can live in JARs, module images, custom storage, or embedded assets. Test demos use `.class` files on the application classpath; production loaders use resource mechanisms suited to the deployment.

## 32. Parallelism and Correctness of findClass

A custom loader registered as parallel-capable **declares** it can handle concurrent calls loading different class names. This requires:

- No unsynchronized shared mutable state.
- Thread-safe class bytes transformations.
- Shared caches with proper publication/ownership mechanisms.
- Not overriding `loadClass` while omitting the `findLoadedClass` check.
- Not calling `defineClass` twice for the same `(loader, name)`.
- Properly managed package sealing/protection domains/metadata.
- Controlled and validated class bytes/sources.
- Parent/resource delegation that does not create unexpected cycles.
- No lock inversion across class names or loaders.
- Error paths that do not leave a permanent “currently loading” state.
- Interrupted/cancelled threads not leaving open resource handles behind.
- Realistic tests with multiple threads and plugin dependencies.

If not confident in these conditions, **do not register parallel-capable just for benchmarks**. Fix the design and test thread safety first; registration does not automatically synchronize shared maps.

## 33. Common Mistakes

1. Thinking `getClassLoadingLock` is a public method on all loaders.
2. Thinking child ClassLoaders are automatically parallel-capable because base ClassLoader is registered.
3. Forgetting the registration static initializer.
4. Forgetting superclasses in the hierarchy must also be registered.
5. Failing to check the boolean returned by `registerAsParallelCapable`.
6. Calling registration after the loader is already in use rather than at class initialization.
7. Thinking a per-name lock is a JVM-global lock for the same class name.
8. Thinking a parallel loader can define the same `(loader,name)` multiple times.
9. Skipping `findLoadedClass` and calling `defineClass` immediately.
10. Checking `findLoadedClass` outside the synchronized block and defining inside.
11. `synchronized(this)` around all of `loadClass` despite being registered.
12. `return new Object()` on every `getClassLoadingLock`.
13. Deleting lock-map entries while threads are still waiting.
14. Using unsynchronized HashMaps inside concurrent `findClass`.
15. Not testing two-names concurrency.
16. Not testing same-name single definition.
17. Calling `findClass` before parent without a compatibility reason.
18. Child-first for all packages, including core Java packages.
19. Confusing `loadClass` with static class initialization.
20. Confusing `Class.forName(...,true,...)` with non-initializing `loadClass`.
21. Thinking `findLoadedClass` is always proof of defining loader.
22. Comparing class name Strings without checking `getClassLoader` when debugging ClassCastException.
23. Calling `defineClass` with a binary name mismatching the bytes.
24. Using the deprecated `defineClass(byte[],int,int)` overload without a name instead of the named API.
25. Using class bytes from untrusted sources.
26. Skipping package sealing/signature/security checks.
27. Catching `ClassNotFoundException` and hiding `LinkageError` failures.
28. Thinking `ClassFormatError` means “JAR missing class” like CNFE.
29. Timing a single test run to conclude concurrent safety.
30. Using `Thread.sleep` as primary test synchronization.
31. Thinking per-name locks eliminate all deadlocks/cyclic initializations.
32. Thinking parallel class loading also makes business static fields thread-safe.
33. Keeping references to loaders/classes forever, causing classloader leaks.
34. Using Thread Context ClassLoader as proof of class identity.
35. Using the deprecated SecurityManager API as a new plugin isolation solution.
36. Equating package locks with class-name locks.
37. Overriding `getClassLoadingLock` even though the default suffices.
38. Omitting timeouts/cleanup during concurrency stress tests.
39. Logging raw secrets/code sources from untrusted plugins.
40. Building a custom class loader in production when `URLClassLoader`/modules/plugin frameworks already meet the need.

## 34. Java 17+ Custom ClassLoader Development Checklist

- [ ] Clear reason why a custom loader is necessary.
- [ ] Parent/delegation policy established first.
- [ ] Prefer overriding `findClass`; keep inherited `loadClass`.
- [ ] If parallel-capable is needed, register in the static initializer.
- [ ] All ClassLoader superclasses are registered.
- [ ] Registration returns true; tested with `isRegisteredAsParallelCapable()`.
- [ ] Understood the lock is per **instance + binary name**, not global.
- [ ] Same name → same stable monitor; different names → independent monitors.
- [ ] No `new Object()` temporary lock per call.
- [ ] No `synchronized(this)` bottleneck if parallelism is desired.
- [ ] In `loadClass` overrides, wrap check → find/define → resolve with the named lock.
- [ ] Never call `defineClass` twice for the same loader/name.
- [ ] Shared state/caches/metrics/packages are thread-safe.
- [ ] Package sealing, certificates, and code sources are handled.
- [ ] Do not define `java.*` from custom untrusted loaders.
- [ ] Byte sources are trusted and resource-bounded.
- [ ] No leaks of privileged handles/classes/loaders.
- [ ] Understood `getClassLoader()` is the defining loader identity indicator.
- [ ] Loading/linking not confused with initialization.
- [ ] Do not rely on ClassLoader locks to protect static initializer side effects.
- [ ] Same-name concurrent tests with 8+ workers exist.
- [ ] Different-name concurrent progress test exists when needed.
- [ ] Tests exist for delegation, identity, and bad/missing bytes.
- [ ] No deadlock tests without timeouts.
- [ ] Thread dumps/diagnostic plan ready for production.
- [ ] Uses Java SE 17+ APIs still supported today.
- [ ] No modifying JDK internals, module encapsulation, or legacy hacks.
- [ ] Performance optimizations only after real measurements.

## 35. Self-Check Questions

**1.** Is `getClassLoadingLock` `public`? **No, protected**.

**2.** For a non-parallel-registered ClassLoader, what does `getClassLoadingLock("A")` return? **this**.

**3.** What does a registered loader return when called twice for the same name? **The same monitor for that name per default implementation**.

**4.** Does a registered loader use the same monitor for two different names? **No, default uses dedicated per-name monitors**.

**5.** Are monitors shared between two loader instances? **No by default, scoped per instance**.

**6.** Which method registers a parallel-capable loader? **registerAsParallelCapable()**.

**7.** Where should registration be placed? **The subclass's static initializer**.

**8.** Does merely having the ClassLoader superclass registered make subclasses automatically registered? **No**.

**9.** If an intermediate superclass is unregistered, can child registration succeed? **No per contract**.

**10.** Should the boolean return value of register be checked? **Yes**.

**11.** Public method checking registration status in Java 17? **isRegisteredAsParallelCapable()**.

**12.** Which monitor does default `loadClass` use? **getClassLoadingLock(name)**.

**13.** Default order before `findClass`? **findLoadedClass, parent delegation, then findClass**.

**14.** Should `findClass` or `loadClass` be overridden for a typical parent-first loader? **findClass**.

**15.** What checks must a `loadClass` override keep inside the lock? **findLoadedClass and define/resolve**.

**16.** Can the same name be defined twice in the same defining loader? **No**.

**17.** If two loaders define the same binary name, are the Class objects identical? **Not necessarily; they can differ**.

**18.** Are two classes with the same name but different defining loaders assignable by default? **No**.

**19.** Does `ClassLoader.loadClass` run static initializers? **Not by default**.

**20.** Does `Class.forName(name,true,loader)` request initialization? **Yes**.

**21.** Is the class initialization lock the `getClassLoadingLock` monitor? **Should not be equated; the JVM has a separate mechanism**.

**22.** `getClassLoadingLock(null)` on a default parallel-capable loader? **NPE**.

**23.** How does `synchronized(this)` around all `loadClass` calls affect concurrency? **Serializes all names on the loader lock**.

**24.** Is `return new Object()` in `getClassLoadingLock` safe? **No for the same name; unstable locks**.

**25.** What is `CyclicBarrier(2)` used to test? **Two differently named `findClass` calls can enter concurrently**.

**26.** Does an `AtomicInteger` definition counter replace named locks? **No**.

**27.** Can parent-first loading of `java.lang.String` invoke the child's `findClass`? **Normally no if the parent already found it**.

**28.** Are `ClassNotFoundException` and `ClassFormatError` the same? **No, not found vs. malformed bytes**.

**29.** Can deadlock still happen even if the class loader is parallel-capable? **Yes**.

**30.** Can package metadata need separate locking? **Yes, when shared mutation happens across different names**.

**31.** Does a nested class use a dot `Outer.Inner` in its binary name? **No, typically `Outer$Inner`**.

**32.** Has `ClassLoader.getPlatformClassLoader()` existed since Java 7? **No, added later; present in Java 17**.

**33.** Has `isRegisteredAsParallelCapable()` existed since Java 7? **No, since Java 9; still current in Java 17**.

**34.** If plugin isolation is desired, should `java.*` classes be overridden arbitrarily? **No**.

**35.** To load classes safely, is `getClassLoadingLock` alone enough? **No; also delegation, byte trust, packages, modules, and lifecycle**.

## 36. Official Java 17 Documentation

- [ClassLoader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): `getClassLoadingLock`, `registerAsParallelCapable`, `isRegisteredAsParallelCapable`, `loadClass`, `findClass`, `findLoadedClass`, `defineClass`, `resolveClass`, `getPlatformClassLoader`.
- [Class — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): `Class.forName(name,initialize,loader)`, `getClassLoader`, class initialization and resolution.
- [ClassNotFoundException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassNotFoundException.html): class lookup failure.
- [ClassFormatError — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassFormatError.html): malformed class bytes.
- [LinkageError — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/LinkageError.html): class linkage errors.
- [ConcurrentHashMap — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): thread-safe caching when genuinely needed.
- [CyclicBarrier — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): deterministic concurrency coordination in tests.
- [ExecutorService — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): futures, lifecycle, shutdown.
- [InputStream — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html): reading bytes and try-with-resources.
- [The Java Language Specification, Java SE 17, Chapter 12](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html): loading, linking, initialization.
- [The Java Virtual Machine Specification, Java SE 17, Chapter 5](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html): loading, defining loaders, and class identity.

**Summary:** `getClassLoadingLock(name)` coordinates loading **the same class name** via a stable monitor. For a custom loader not registered as parallel-capable, the monitor is `this`; for a registered loader, the default provides a per-name lock, allowing differently named classes to proceed concurrently while avoiding double-definition within the same loader. Register properly in the static initializer, watch all superclasses, and prefer overriding `findClass` to reuse the standard `loadClass` algorithm. If overriding `loadClass` yourself, the entire `findLoadedClass → find/define → resolve` sequence must stay inside `synchronized(named lock)`. Per-name locking solves part of concurrency and deadlocks, yet **does not by itself guarantee class byte security, package state, class initialization, module compatibility, or thread safety of application code**.
