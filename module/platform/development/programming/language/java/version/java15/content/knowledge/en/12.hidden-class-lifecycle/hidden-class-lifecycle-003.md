# Java 15 — `ClassOption.STRONG` and the Class Loader Relationship in Hidden Class Lifecycle

## 1. Learning objectives

A **hidden class** is a class dynamically defined by the JVM from classfile bytes, commonly used by runtime code-generation libraries. Starting in **Java 15 (JEP 371)**, `MethodHandles.Lookup.defineHiddenClass(...)` lets you decide how the hidden class relates to the class loader recorded as its **defining loader**. The **`MethodHandles.Lookup.ClassOption.STRONG`** option makes that relationship **strong**, similar to an ordinary Java class.

This knowledge **still applies on modern JDKs**—it is not a preview or removed API. This lesson focuses on the most easily confused distinction:

> **Default:** a hidden class *can* be unloaded even while its defining class loader remains reachable.  
> **With `STRONG`:** a hidden class can *only* be unloaded when its defining class loader also becomes unreachable and can be reclaimed by GC.

The word "**can**" is crucial. No configuration forces GC to unload a class at a deterministic point in time.

After this lesson, learners can:

- Distinguish **class unloading** from **GC reclaiming object instances** and **GC reclaiming a class loader**.
- Explain the role of `STRONG` in linking a hidden class's lifecycle to its class loader.
- Write and run Java code using `defineHiddenClass(bytes, initialize, ClassOption.STRONG)`.
- Understand why **the same `getClassLoader()` does not imply the same unloading policy**.
- Choose between default mode and `STRONG` in code-generation libraries to avoid class metadata accumulation.
- Know that `STRONG` is **independent of** `NESTMATE`, private access rights, and class name lookup capability.

## 2. Context: class loaders, hidden classes, and class unloading

### 2.1. What is a class loader in this lesson?

A class loader is responsible for loading or defining Java classes under the JVM model. For an **ordinary named Java class**, the class's lifecycle is strongly tied to its **defining class loader**: in principle, a class only becomes eligible for unloading when its loader is no longer reachable and can be reclaimed by GC. `Class.getClassLoader()` reports the loader associated with a class; it is **not** a command requesting loading or unloading.

A hidden class has special properties:

- It still has a `Class<?>` and is associated with an appropriate class loader, package, and module.
- It **has no ordinary binary name** that can be found again via `Class.forName(...)` or `ClassLoader.loadClass(...)`.
- It can implement a known interface/superclass so business code can call it through a stable contract.
- By default, the relationship between a hidden class and the loader recorded as its defining loader is **not strong like an ordinary class**. Consequently, a hidden class can be unloaded while the loader remains alive.

This property is useful when a runtime generates many temporary classes—such as adapters, expression evaluators, or per-configuration generated code. If every class had to live at least as long as an application class loader that survives for the entire process, class metadata costs could accumulate.

### 2.2. What does `ClassOption.STRONG` change?

`STRONG` adjusts the **liveness relationship of the hidden class definition** with its loader:

~~~text
Ordinary named class
    -> lifecycle strongly bound to defining loader

Default hidden class (without STRONG)
    -> can unload independently even while defining loader remains alive

Hidden class + ClassOption.STRONG
    -> strongly bound to defining loader like a named class
    -> not eligible for unloading while loader remains reachable
~~~

This does not mean "`STRONG` turns every object instance into a strong reference." Nor does it **turn a hidden class into a normal named class**. It simply establishes **a lifecycle relationship with the class loader** under the JVM contract.

To distinguish the three cases:

| Class kind | Loader still reachable, no other useful references | Loader no longer reachable |
| --- | --- | --- |
| Ordinary named class | Not eligible for unloading merely because no instances remain | *Can* unload when GC conditions are satisfied |
| Default hidden class | *Can* unload independently of the loader | *Can* unload; no timing guarantees |
| Hidden class with `STRONG` | Not eligible for unloading as long as the loader remains reachable | *Can* unload alongside the loader's lifecycle when eligible |

The table describes **unloading eligibility**, not a prediction of specific GC events. If `Class<?>`, `MethodHandle`, `Lookup`, instances, thread stacks, or related caches are still retained, those references can continue keeping the class and loader alive. Therefore, "no local variable points to the class" is **not enough** to claim the class has been unloaded.

### 2.3. Why is the name `STRONG` easily misunderstood?

The name refers to the **relationship with the class loader**, not:

- "Keep instances alive forever";
- "Define an immortal class that never unloads";
- "Make the class public or give it a binary name";
- "Make code inside the class run faster";
- "Grant private access to the host";
- "Cause GC to ignore all associated memory."

A hidden class with `STRONG` **can still be unloaded** if the loader and all objects retaining it become unreachable and the JVM decides to perform unloading. With an application class loader that normally lives for the entire process lifetime, the difference in memory cost can be substantial.

## 3. Current API: passing `ClassOption.STRONG` to `defineHiddenClass`

Key syntax:

~~~java
MethodHandles.Lookup original = MethodHandles.lookup();

MethodHandles.Lookup generated = original.defineHiddenClass(
        classfileBytes,
        false,
        MethodHandles.Lookup.ClassOption.STRONG);

Class<?> generatedType = generated.lookupClass();
~~~

This is an **illustrative snippet inside a method**, not a standalone runnable Java file. `classfileBytes` must be a `byte[]` containing a valid classfile. Official API signature:

~~~java
MethodHandles.Lookup defineHiddenClass(
        byte[] bytes,
        boolean initialize,
        MethodHandles.Lookup.ClassOption... options)
        throws IllegalAccessException
~~~

| Component | Role |
| --- | --- |
| `bytes` | Valid classfile bytes, package compatible with the lookup class, version supported by the JVM |
| `initialize` | `true` requests initializing the hidden class immediately upon definition; `false` allows deferring until active use |
| `ClassOption.STRONG` | Establishes a **strong relationship with the defining class loader** |
| Without `ClassOption.STRONG` | Applies the default hidden class lifecycle mode |
| Return value `Lookup` | A new lookup whose `lookupClass()` is the newly defined hidden class |

**Privilege note:** calling `defineHiddenClass` requires a `Lookup` with **full privilege access**. Using `MethodHandles.lookup()` in your own host class with bytecode in the same package is a clear way to construct examples. A plain `publicLookup()` lacks authority to arbitrarily define hidden classes in other packages. Malformed classfile bytes, wrong package, or unsupported version can cause definition/linking errors.

**`STRONG` is chosen at class definition time**, not as an attribute that can be toggled later via a setter on the `Class<?>` object. Calling it twice with the same bytes but different options causes the JVM to create **two separate hidden class definitions**.

### 3.1. `STRONG` is a lifecycle choice, not an access choice

`generated.lookupClass().isHidden()` is still `true` when using `STRONG`. The class still has no binary name for other classes to write into their constant pool as an ordinary named class. Differences in member access come from the `Lookup` context, module/nest rules, and the `NESTMATE` option—not from `STRONG`.

## 4. Standalone Java 15+ example: two hidden classes, same loader, different options

To illustrate without installing a bytecode generator, the following program reads the classfile of a **nested class precompiled by `javac`**, then defines one default hidden class and one `STRONG` hidden class from the same bytes.

Save to **`StrongHiddenDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.function.IntUnaryOperator;

public class StrongHiddenDemo {
    public static final class Task implements IntUnaryOperator {
        public Task() {}

        @Override
        public int applyAsInt(int value) {
            return value * 2 + 1;
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes;
        try (InputStream in = StrongHiddenDemo.class
                .getResourceAsStream("StrongHiddenDemo$Task.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing class bytes");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup host = MethodHandles.lookup();
        MethodHandles.Lookup regularHidden =
                host.defineHiddenClass(bytes, false);
        MethodHandles.Lookup strongHidden =
                host.defineHiddenClass(
                        bytes,
                        false,
                        MethodHandles.Lookup.ClassOption.STRONG);

        Class<?> normal = Task.class;
        Class<?> weak = regularHidden.lookupClass();
        Class<?> strong = strongHidden.lookupClass();

        System.out.println("weakHidden=" + weak.isHidden());
        System.out.println("strongHidden=" + strong.isHidden());
        System.out.println("sameLoader=" +
                (weak.getClassLoader() == strong.getClassLoader()));
        System.out.println("loaderIsHost=" +
                (strong.getClassLoader() ==
                        StrongHiddenDemo.class.getClassLoader()));
        System.out.println("threeDifferent=" +
                (weak != strong && strong != normal && weak != normal));

        MethodHandle constructor = strongHidden.findConstructor(
                strong, MethodType.methodType(void.class));
        IntUnaryOperator task =
                (IntUnaryOperator) constructor.invoke();
        System.out.println("result=" + task.applyAsInt(21));

        try {
            Class.forName(strong.getName());
            System.out.println("strongFindableByName=true");
        } catch (ClassNotFoundException expected) {
            System.out.println("strongFindableByName=false");
        }
    }
}
~~~

Run with a modern JDK supporting Java 15 compilation:

~~~bash
javac --release 15 StrongHiddenDemo.java
java StrongHiddenDemo
~~~

**Verified stdout:**

~~~text
weakHidden=true
strongHidden=true
sameLoader=true
loaderIsHost=true
threeDifferent=true
result=43
strongFindableByName=false
~~~

### 4.1. Explanation of each output line

**`weakHidden=true` and `strongHidden=true`**: both definitions are hidden classes. `STRONG` **does not turn the class into an ordinary class**; it only changes the lifecycle relationship with the loader.

**`sameLoader=true` and `loaderIsHost=true`**: both hidden classes and the host share the same class loader in this example. This does **not** mean the two classes share the same unloading mode. The difference lies in the **definition-time option**, not in the return value of `getClassLoader()`.

**`threeDifferent=true`**: `Task.class` is named as compiled by `javac`, while the two `defineHiddenClass` calls create two distinct definitions. They are not the same `Class<?>` despite identical source bytes. If you want to reuse a generated class, you must cache the appropriate factory/handle/class rather than calling define again and expecting the JVM to deduplicate classes.

**`result=43`**: the returned `Lookup` of the hidden class can find its constructor and instantiate it. The instance is invoked via the `IntUnaryOperator` interface known to external code, without directly referencing the hidden class's own name.

**`strongFindableByName=false`**: even when using `STRONG`, `Class.forName(strong.getName())` still cannot locate the hidden class by name. `STRONG` does not give a hidden class an ordinary binary name.

**What this example does not and cannot prove with fixed stdout:** the exact moment the class is unloaded by the garbage collector. The program holds multiple strong references (`Class<?>`, `Lookup`, method handle, instance) to the class while running and terminates quickly. It demonstrates **creation, identity, loader, and invocation**, rather than measuring lifecycle via GC.

## 5. Choosing default vs. `STRONG` based on runtime needs

### 5.1. Default: suitable for short-lived generated classes

When each request or expression may generate a new implementation and that class does not need to live as long as its defining loader, the default **without `STRONG`** is usually more suitable.

For example, a dynamic engine generating many adapters for temporary expressions:

~~~java
MethodHandles.Lookup temporary =
        host.defineHiddenClass(classfileBytes, true);
Class<?> generated = temporary.lookupClass();
~~~

This is an **illustrative snippet** with already-valid `host` and `classfileBytes`. The new class has no strong relationship with the recorded loader, allowing the JVM to consider unloading it even while the loader stays alive, provided no references retain the class.

However, if a framework puts every `Class<?>` or `MethodHandle` into an unbounded `static Map`, they can still be retained. **Omitting `STRONG` does not automatically eliminate memory leaks.**

### 5.2. `STRONG`: when the same lifecycle as the defining loader is needed

In some runtimes, a generated class is a long-lived part of a host component or framework:

- It implements an adapter used for the entire lifetime of a plugin loader;
- It has state or a contract requiring it to exist as long as the loader exists;
- The runtime intentionally wants the hidden class to be **coterminous with a group of ordinary classes** sharing the same loader;
- The framework manages the number of generated classes and accepts the metadata cost for the loader's lifetime.

In that case:

~~~java
MethodHandles.Lookup stable = host.defineHiddenClass(
        classfileBytes,
        true,
        MethodHandles.Lookup.ClassOption.STRONG);
~~~

is a well-founded decision. The Javadoc describes `STRONG` for cases where a hidden class needs to be **coterminous** with ordinary classes/interfaces under the same defining loader.

**Caution:** `STRONG` is not a "more stable, always enable it" option. With an application class loader that lives for the entire process, each strong hidden class can continue holding class metadata until the process or appropriate loader actually goes away. If the number of generated classes grows without bound, memory pressure can increase even after their object instances have been GC'd.

### 5.3. Quick selection rules

| Design question | Recommended direction |
| --- | --- |
| Is the generated class a temporary implementation for an expression/request? | Consider the default **without `STRONG`** |
| Does the class need to live as long as a plugin/component loader? | Consider **`STRONG`**, with a plan to unload the loader |
| Only need to call a functional interface from business code? | You may not need to generate a hidden class manually; use a lambda/ordinary class |
| Does every request define a new class without reuse? | Revisit caching/factories before choosing `STRONG` |
| Want the class to have a name and be found via `Class.forName`? | A hidden class, even with `STRONG`, is **unsuitable** |
| Want the hidden class to have private access to the host? | Look at `NESTMATE` and `Lookup` privileges; `STRONG` does not decide this |
| Want to guarantee "GC must unload after N ms"? | **Cannot** be guaranteed by these options |

## 6. Strong/weak relationships and runtime references

### 6.1. Why might it still not unload after dropping local variables?

A default hidden class can remain alive if runtime entities keep it reachable:

- A `Class<?>`, `MethodHandles.Lookup`, or `MethodHandle` variable associated with the class;
- An instance of the hidden class or a callback still in use;
- A framework cache holding a constructor, factory, lambda, or metadata referencing the class;
- A thread, task, or data structure currently executing or holding code belonging to the class;
- Other strong references keeping the hidden class reachable.

For example, if a framework retains a `MethodHandle` in a cache for reuse, that is a **valid reason for the class to exist**, not necessarily a bug. The problem arises when the cache is unbounded and unneeded entries are never removed.

### 6.2. `STRONG` differs from `java.lang.ref.WeakReference`

`ClassOption.STRONG` describes the relationship between **a hidden class and its defining class loader**. Meanwhile, `WeakReference<T>` is a Java reference type used at the object level. Both relate to reachability, but they are **not opposite options of the same API**.

Even if code holds:

~~~java
java.lang.ref.WeakReference<Class<?>> ref =
        new java.lang.ref.WeakReference<>(generatedType);
~~~

where `generatedType` is the `Class<?>` of a hidden class, doing so **does not disable the strong relationship with the loader** created by `ClassOption.STRONG`. Conversely, a default hidden class can still be kept alive by a strong reference elsewhere. This is an **illustrative snippet with no fixed output**.

### 6.3. "Loader no longer reachable" is a prerequisite, not a forced event

For a hidden class with `STRONG`, unloading eligibility depends on the defining loader being reclaimable by GC. While the loader remains alive, the class is not eligible for unloading **merely because no instances remain**. Once the loader becomes unreachable, the associated classes *can* be unloaded, though the JVM is not forced to do so immediately.

Because references to `Class<?>` also relate to that class's class loader, simply setting a loader variable to `null` while still holding `Class<?>`/instances is not enough to make the loader unreachable.

**Do not write unit tests requiring:**

~~~java
System.gc();
// There is no guarantee that the class has been unloaded at this line!
~~~

`System.gc()` is only a request/hint to the JVM; it depends on the collector, configuration, and reachability state. A test may appear to "pass" on one machine and fail on another if it assumes immediate unloading.

## 7. `STRONG` and `NESTMATE` serve two independent purposes

`MethodHandles.Lookup.ClassOption` has the following common options:

| Option | Purpose |
| --- | --- |
| `STRONG` | **Strong lifecycle relationship with the defining loader** |
| `NESTMATE` | Adds the hidden class to the **nest of the lookup class**, governing private member access among nestmates |
| No option | Default hidden class, selecting neither of the two properties above |

Both options can be passed **together** as varargs because they control **two independent aspects**. Do not use `STRONG` to "fix" an `IllegalAccessException` caused by missing private access; that is a matter of `Lookup` context, nest, package, and module.

### 7.1. Java 15+ example: combining `STRONG` with `NESTMATE`

Save to **`StrongNestmateDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.function.Supplier;

public class StrongNestmateDemo {
    private static String secret() {
        return "nestmate-ok";
    }

    public static class Worker implements Supplier<String> {
        public Worker() {}

        @Override
        public String get() {
            return secret();
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes;
        try (InputStream in = StrongNestmateDemo.class
                .getResourceAsStream(
                        "StrongNestmateDemo$Worker.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing class bytes");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(
                        bytes,
                        true,
                        MethodHandles.Lookup.ClassOption.NESTMATE,
                        MethodHandles.Lookup.ClassOption.STRONG);

        Class<?> hidden = hiddenLookup.lookupClass();
        Supplier<?> action = (Supplier<?>) hiddenLookup
                .findConstructor(hidden,
                        MethodType.methodType(void.class))
                .invoke();

        System.out.println("hidden=" + hidden.isHidden());
        System.out.println("sameNestHost=" +
                (hidden.getNestHost() == StrongNestmateDemo.class));
        System.out.println("message=" + action.get());
    }
}
~~~

~~~bash
javac --release 15 StrongNestmateDemo.java
java StrongNestmateDemo
~~~

**Verified stdout:**

~~~text
hidden=true
sameNestHost=true
message=nestmate-ok
~~~

Explanation: `NESTMATE` lets the hidden class join the nest of `StrongNestmateDemo` and invoke the private method `secret()`; `STRONG` simultaneously establishes a strong relationship with the loader. `hidden=true` confirms this **is still a hidden class**, not turned into a named class. The output demonstrates **a valid combination of the two options**, not direct observation of GC/unloading.

## 8. Class loader, definition privileges, and class identity

### 8.1. The defining loader is recorded, not a name for reloading

Both default and `STRONG` hidden classes have a loader recorded by the JVM as their defining loader. In the `StrongHiddenDemo` example, both return the same value from `getClassLoader()`. Yet a hidden class still **cannot be looked up by name** from that loader.

Therefore:

~~~java
Class<?> hidden = returnedLookup.lookupClass();
System.out.println(hidden.isHidden()); // true
~~~

is the direct way to inspect it once you have the returned `Lookup`. **Do not** use `Class.forName(hidden.getName())` or `loader.loadClass(hidden.getName())` as a re-retrieval mechanism; `ClassOption.STRONG` does not change this rule.

### 8.2. Defining a hidden class requires an appropriate Lookup

`defineHiddenClass(...)` requires a `Lookup` with sufficient privileges and bytecode in the correct package/module under the API contract. `ClassOption.STRONG` does not widen the privilege scope for defining classes, nor does it make untrusted bytecode safe.

Errors that must be handled according to their actual cause include:

- Lookup lacking full privileges → `IllegalAccessException`;
- Classfile in the wrong package relative to the lookup → `IllegalArgumentException`;
- Malformed or invalid bytecode → class format/verification error;
- Classfile version higher than the JVM supports → `UnsupportedClassVersionError`;
- Class defined, but target method/constructor missing or inaccessible → appropriate method-handle lookup error.

A hidden class is **not a sandbox**. Do not execute untrusted bytes simply because the class cannot be looked up by name. Resources, I/O, and bytecode effects still need to be managed like any other Java code.

### 8.3. Definition-time options cannot be inferred from `isHidden()`

`Class.isHidden()` can distinguish hidden from non-hidden classes, but **cannot distinguish** whether a hidden class was defined with `STRONG` or not. If a framework needs to record the lifecycle choice, store the **framework's own metadata** about the creation options rather than inferring it via `isHidden()` or `getClassLoader()`.

## 9. Impact on metadata and resource management

A system generating classes at runtime consumes multiple kinds of resources:

- **Heap:** class instances, `Class<?>` objects, caches, factories, input data;
- **Class metadata / metaspace:** structures and information the JVM needs to represent defined classes;
- **Code cache and compilation/JIT resources:** may be involved when methods are executed repeatedly.

The garbage collector reclaiming **instances** does not by itself prove that **class** metadata has been unloaded. If the loader stays alive and many hidden classes are marked `STRONG`, class metadata can remain alive long after all actual instances are gone.

### 9.1. Operational principles

1. **Reduce the number of classes generated:** if the same configuration/expression can reuse a factory, do not define a new hidden class on every call.
2. **Bound caches:** specify size, TTL, or key scope, and clarify which references removing an entry releases.
3. **Choose options deliberately:** keep the default for short-lived classes; use `STRONG` only when co-lifetime with the loader is genuinely needed.
4. **Have an unloading strategy for custom class loaders:** when a system has plugin/module loaders, unloading a loader must be accompanied by shutting down related tasks, threads, callbacks, and caches.
5. **Monitor class loading/unloading and metaspace:** detect continuous upward trends during stress tests instead of checking heap usage alone.
6. **Do not turn GC timing into business logic:** class unloading is a JVM activity, not a synchronous operation explicitly invoked by the program.

### 9.2. Observing with Unified Logging

On modern HotSpot JVMs, logging can be enabled for **observation**, for example:

~~~bash
java -Xlog:class+load=info,class+unload=info StrongHiddenDemo
~~~

Prerequisite: `StrongHiddenDemo.class` and the nested class file are compiled in the same directory/classpath; the command above uses the current classpath. The log can be very verbose because the JVM also loads library classes. **Seeing no unload log in a short run does not prove the configuration is wrong**: GC may not have run or no class may have become eligible for unloading during the observation window.

For a proper experiment, create a workload that generates many classes, drop application references as designed, and observe behavior under realistic load conditions. Use JDK tooling/profilers and class/metaspace metrics to evaluate; always record the JDK version, collector, measurement scope, and reference conditions. Do not construct hypotheses like "counting exactly N class unloads immediately after `System.gc()`."

## 10. Common misconceptions

**Misconception 1: "`STRONG` = the class never unloads."**  
False. It ties the hidden class to its defining loader like an ordinary class. When the loader becomes unreachable and can be reclaimed, the class *can* unload at the JVM's discretion.

**Misconception 2: "Omitting `STRONG` guarantees the hidden class unloads when the method finishes."**  
False. It only permits unloading independently of the loader when reachability conditions allow. A live `Lookup`, `Class`, instance, or `MethodHandle` can still keep the class alive.

**Misconception 3: "Two hidden classes with the same `getClassLoader()` share the same lifecycle."**  
False. The example demonstrated the same loader, yet one class used the default and one used `STRONG`.

**Misconception 4: "`STRONG` turns a hidden class into a named class."**  
False. `isHidden()` remains true and `Class.forName(strong.getName())` cannot find it.

**Misconception 5: "`STRONG` grants private access like `NESTMATE`."**  
False. `STRONG` governs lifecycle; `NESTMATE` governs nest membership and private access.

**Misconception 6: "`STRONG` keeps all instances alive."**  
False. GC can reclaim unreachable instances; keeping class metadata alive does not keep any object instance alive.

**Misconception 7: "Once no instances remain, no class metadata remains either."**  
False. Metadata belongs to the class definition's lifecycle; a class can outlive all of its instances.

**Misconception 8: "Weak default means you must use `WeakReference<Class<?>>`."**  
False. A hidden class's weak relationship with its loader is a JVM mechanism. `WeakReference` is a separate object-reference API, not a requirement to define a default hidden class.

**Misconception 9: "`System.gc()` is a reliable test for unloading."**  
False. It does not guarantee the collector executes/unloads immediately. Do not write assertions based on specific timing.

**Misconception 10: "Whenever there are many generated classes, enable `STRONG` to be safe."**  
Not always true: if the loader is long-lived, a strong relationship can keep large amounts of unneeded class metadata alive. You need lifecycle design, cache bounds, and measurement.

**Misconception 11: "Simply changing the classfile or loader makes `STRONG` grant definition privileges."**  
No. `Lookup`, package, and module privileges are still checked. The option is not a mechanism to bypass JVM safety.

## 11. Checklist when reviewing a hidden-class-generating runtime

- [ ] Identified the **intended lifecycle** of each generated class.
- [ ] Checked whether it needs to live as long as its defining loader or can unload earlier.
- [ ] When using `STRONG`, there is a specific reason and the number of defined classes is controlled.
- [ ] When not using `STRONG`, caches/instances/handles are still managed to prevent accidental retention.
- [ ] `Class.forName` is not used to look up hidden classes by name.
- [ ] External contracts use stable interfaces/superclasses/`MethodHandle`s.
- [ ] Classfile bytes are generated/read from a trusted source, with matching package and JVM version.
- [ ] `MethodHandles.Lookup` has sufficient privileges to define, and privileged `Lookup`s are not leaked carelessly.
- [ ] `NESTMATE` is used only when nest access is genuinely required, independently of `STRONG`.
- [ ] Load tests measure class counts, metaspace, and unloading behavior; no assertions on exact GC timing.
- [ ] If custom plugin loaders exist, tasks/threads/callbacks/caches that prevent the loader from becoming unreachable have been reviewed.
- [ ] Tested on the target JDK; Java 15 APIs remain supported.

## 12. Self-check exercises

**Question 1.** Can a default hidden class unload while its loader remains reachable?  
**Answer:** Yes, it can, if no references retain the class and the JVM decides to unload it. Immediate occurrence is not guaranteed.

**Question 2.** With `ClassOption.STRONG`, is a hidden class guaranteed to exist forever?  
**Answer:** No. It has a strong relationship with its defining loader, so it becomes eligible for unloading when the loader can be reclaimed, subject to GC/JVM.

**Question 3.** Do two classes created by `defineHiddenClass` with the same bytes—one default and one `STRONG`—have the same `Class<?>`?  
**Answer:** No. Each definition creates a new class. Identical bytes and loader do not mean the same type.

**Question 4.** What does `strongType.isHidden()` return?  
**Answer:** `true`. `STRONG` does not give a hidden class an ordinary name.

**Question 5.** An app keeps thousands of `STRONG` hidden classes under a long-lived application loader; what is the risk?  
**Answer:** Class metadata/metaspace can accumulate even after instances are reclaimed. You must bound the number of classes and control loader/cache lifecycles.

**Question 6.** Can `STRONG` replace `NESTMATE` when generated code needs to call a private method of the host?  
**Answer:** No. The two options serve different purposes; `NESTMATE` relates to nest access relationships.

**Question 7.** If `System.gc()` completes and no unload log appears for a default hidden class, can we conclude the class never unloads?  
**Answer:** No. GC timing is not guaranteed, and live references may still remain.

**Question 8.** In the example, is `sameLoader=true` enough to tell which class has `STRONG`?  
**Answer:** No. You must know the options passed to `defineHiddenClass(...)`, or track metadata recorded by the framework.

**Question 9.** If external code wants to invoke a dynamically generated class, should it rely on `strongClass.getName()`?  
**Answer:** No. Use a known interface or factory/`MethodHandle`. Hidden classes cannot be looked up by ordinary name.

## 13. Applicable official documentation

- [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): goals of hidden classes and lifecycle options.
- [Java SE 26 — `MethodHandles.Lookup.ClassOption`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): definitions of `STRONG`, `NESTMATE`, and effect on the defining loader; `Since: 15`.
- [Java SE 26 — `MethodHandles.Lookup.defineHiddenClass(...)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): contract for defining hidden classes, returned lookup, loader, privilege requirements, and hiddenness.
- [Java SE 15 — `MethodHandles.Lookup.ClassOption`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): reference for the feature introduced in Java 15.
- [Java SE 26 JLS §12.7 — Unloading of Classes and Interfaces](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html#jls-12.7): rules and lack of timing guarantees for unloading ordinary classes.
