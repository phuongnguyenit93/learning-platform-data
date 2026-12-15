# Unloading Hidden Classes Independently of the Class Loader (Java 15+)

## 1. Why does a hidden class have a different lifecycle from an ordinary Java class?

Starting in **Java 15**, the `MethodHandles.Lookup.defineHiddenClass` API allows the JVM to create a **hidden class** from bytecode. Hidden classes serve runtime code-generation tools, such as frameworks that need to create many short-lived helper classes. One of their key properties is **the ability for class unloading to occur independently of whether the class loader remains alive**.

For an ordinary Java class, the class's lifecycle is tightly coupled to its **defining class loader**: under class unloading rules, an ordinary class can only be unloaded when the class loader that defined it can be reclaimed by the garbage collector. If the loader still needs to stay alive to serve many other classes, the loader's ordinary classes are typically retained as well.

**A default hidden class differs in this regard:** a hidden class defined **without `ClassOption.STRONG`** can be unloaded **even when the class loader recorded as its defining loader is still reachable**. This is a capability, **not a promise that the JVM will unload the class immediately or deterministically on every run**.

Conversely, `MethodHandles.Lookup.ClassOption.STRONG` brings the hidden class back to a **strong relationship with the defining loader like an ordinary class**: it can only be unloaded when the defining loader itself becomes eligible for reclamation.

Thus, the lifecycle choice sits right inside the call that creates the hidden class:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

// Default: hidden class can be unloaded independently of the loader.
MethodHandles.Lookup weakHidden =
        lookup.defineHiddenClass(classBytes, false);

// STRONG: unloading is tied to the defining loader's lifecycle.
MethodHandles.Lookup strongHidden =
        lookup.defineHiddenClass(
                classBytes,
                false,
                MethodHandles.Lookup.ClassOption.STRONG);
```

This is **illustrative** code in a context where valid `classBytes` already exist. The second parameter `false` is `initialize` (do not request immediate execution of the class initializer), **not an on/off switch for unloading**. Unloading behavior is determined by the presence of `ClassOption.STRONG`.

## 2. Three concepts to distinguish

### 2.1. Class definition

When `defineHiddenClass` receives a valid class file, the JVM creates a **new hidden class identity**, associating it with the runtime package, protection domain, and class loader as specified by `Lookup`.

Each call to `defineHiddenClass` creates a new class identity, even when two calls use the **same bytecode array**. Therefore, two hidden classes can have:

- The same bytecode shape and the same method names.
- The same defining loader.
- Yet two `Class<?>` objects carrying **two distinct class identities**.
- Separate initialization states, `static` fields, and individual class-unloading eligibility.

This allows a runtime to create temporary helper classes and avoid retaining them longer than necessary.

### 2.2. Class initialization

Initialization is the point at which the JVM executes `<clinit>` code compiled from `static` field initializers and `static { ... }` blocks.

In the API:

```java
lookup.defineHiddenClass(bytes, true);  // Request immediate initialization
lookup.defineHiddenClass(bytes, false); // Do not request immediate initialization yet
```

`true` / `false` only decides **the timing of initialization during this call**. They **do not determine** whether the class can be unloaded before its loader.

A hidden class can be initialized successfully and later still be unloaded if it becomes unused and satisfies JVM conditions. **Initializing once does not mean keeping the class in memory forever.**

### 2.3. Class unloading

Class unloading is the JVM reclaiming metadata and runtime resources associated with a class when unloading is permitted and the JVM performs an appropriate collection.

- **Ordinary class / `STRONG` hidden class:** unloading lifecycle is tied to the defining loader.
- **Default hidden class (without `STRONG`):** *can* be unloaded when the class is no longer kept alive, **even if its loader remains reachable**.
- **Both kinds:** a program cannot rely on an exact unloading moment; class unloading is an optimization decided by the JVM/garbage collector.

Class unloading is **not** calling `close()` or `dispose()` on a `Class<?>` object. The `Class` API provides no standard method to request "unload this class now."

## 3. The class loader is still the defining loader of both kinds of hidden classes

The phrase "class unloading independent of the class loader" can mislead learners into thinking a hidden class **has no class loader**. That is wrong.

When using `defineHiddenClass`, the hidden class is still recorded as having a **defining loader**, typically the class loader associated with the lookup class. You can inspect it via `hiddenClass.getClassLoader()`.

The difference lies in the **liveness relationship**:

| Class kind | Has a defining loader? | Can it unload while the loader is still reachable? | Meaning |
| --- | --- | --- | --- |
| Ordinary class | Yes | **No**, under standard class unloading rules | Lifecycle is tied to the loader. |
| Default hidden class, without `STRONG` | Yes | **Can** | The JVM has the right to reclaim it individually when the class is no longer kept alive. |
| Hidden class with `STRONG` | Yes | **No**, due to the specified strong relationship | Unloading is tied to the loader's lifecycle like an ordinary class. |

**"Can" is the key word.** The JVM is not required to reclaim immediately when all application references vanish. It may defer class unloading, not run GC yet, or choose not to unload a particular class at the moment you observe.

**Nor does `STRONG` mean "forever":** if the defining loader later becomes unreachable and GC chooses to reclaim it, the classes associated with that loader can be unloaded. However, `STRONG` causes the hidden class to **lose the advantage of independent unloading while the loader remains alive**.

## 4. Runnable Java example: same loader, two lifecycle policies

The example intentionally **does not depend on garbage collection timing**. It demonstrates what can be verified deterministically: both hidden classes are created via the same `Lookup`, both are hidden classes, both share the same loader, yet they have distinct class identities. The difference in unloading policy is specified using `ClassOption.STRONG` according to the Java API.

Create **two Java files in the same directory**, in the same package (here the default package is used).

### File `HiddenPayload.java`

```java
class HiddenPayload {
    static String message() {
        return "READY";
    }
}
```

### File `HiddenLifetimeDemo.java`

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenLifetimeDemo {
    public static void main(String[] args) throws Throwable {
        byte[] bytes = Files.readAllBytes(
                Path.of("HiddenPayload.class")
        );
        MethodHandles.Lookup host = MethodHandles.lookup();

        MethodHandles.Lookup defaultLookup =
                host.defineHiddenClass(bytes, false);
        MethodHandles.Lookup strongLookup =
                host.defineHiddenClass(
                        bytes,
                        false,
                        MethodHandles.Lookup.ClassOption.STRONG
                );

        Class<?> normalLifetime = strongLookup.lookupClass();
        Class<?> independentlyUnloadable =
                defaultLookup.lookupClass();
        ClassLoader appLoader =
                HiddenLifetimeDemo.class.getClassLoader();

        System.out.println(
                "weakHidden=" + independentlyUnloadable.isHidden()
        );
        System.out.println(
                "strongHidden=" + normalLifetime.isHidden()
        );
        System.out.println(
                "sameDefiningLoader=" +
                (independentlyUnloadable.getClassLoader() == appLoader
                        && normalLifetime.getClassLoader() == appLoader)
        );
        System.out.println(
                "differentClassObjects=" +
                (independentlyUnloadable != normalLifetime)
        );

        MethodHandle call = defaultLookup.findStatic(
                independentlyUnloadable,
                "message",
                MethodType.methodType(String.class)
        );
        System.out.println("invoke=" + (String) call.invokeExact());
    }
}
```

Compile **both files** with JDK 17+; the `--release 15` option keeps syntax/APIs within Java 15 scope:

```bash
javac --release 15 -encoding UTF-8 HiddenPayload.java HiddenLifetimeDemo.java
java HiddenLifetimeDemo
```

Run the commands from the directory containing the two files so that `Path.of("HiddenPayload.class")` locates the generated class file.

**Output compiled and run successfully with JDK 24, `--release 15`:**

```text
weakHidden=true
strongHidden=true
sameDefiningLoader=true
differentClassObjects=true
invoke=READY
```

Explanation:

1. `weakHidden=true`: the default hidden class was indeed created; `Class.isHidden()` returns `true`.
2. `strongHidden=true`: adding `STRONG` does not turn it into a normal class. It **remains a hidden class**.
3. `sameDefiningLoader=true`: both hidden classes are associated with the same loader as the calling class.
4. `differentClassObjects=true`: two definitions create two separate class identities despite identical bytecode.
5. `invoke=READY`: the runtime can invoke a method of the hidden class through the appropriate `Lookup` and `MethodHandle`.

**The example does not print "the class was unloaded."** Running the method only proves the class is usable at that moment; it does **not** prove the default hidden class will be unloaded before `main` exits. Being unloadable while the loader remains alive is an **API contract**, not a mandatory outcome in every GC cycle.

## 5. Why does `ClassOption.STRONG` exist?

The weak default allows releasing temporary hidden classes, but there are cases where a helper class must live **coterminously with a primary class** or for the entire lifetime of a loader.

Examples of design rationale:

- A framework generates thousands of hidden classes to execute short-lived transformations; all that class metadata should not be retained just because an application loader is long-lived.
- A system generates a helper class tightly bound to the correctness or lifecycle of a long-lived runtime class; it may require a strong relationship like ordinary classes.
- A tool needs to explicitly choose between **allowing early unloading** and **retaining until the loader can be reclaimed**.

Java provides `MethodHandles.Lookup.ClassOption.STRONG`:

```java
MethodHandles.Lookup lifetimeWithLoader =
        host.defineHiddenClass(
                bytes,
                false,
                MethodHandles.Lookup.ClassOption.STRONG
        );
```

`STRONG` means **the hidden class has a strong relationship with the class loader marked as its defining loader**, just as an ordinary class or interface has with its loader.

The unloading policy choice is **fixed when defining the class** and **cannot be changed later** for that same class identity. There is no `lookup.setStrong(false)`, `Class.setUnloadable(true)`, or standard capability to change the liveness mode after the class has been created.

If you want a new hidden class with a different policy, you can **define a new class identity** from appropriate bytecode with different options; doing so does not alter the old class's policy and does not transfer `static` data from the old class to the new class.

### 5.1. What about `NESTMATE`?

`ClassOption.NESTMATE` is an option concerning **nest membership** and access to `private` members within the same nest. It does **not replace** `STRONG`.

They can be combined:

```java
MethodHandles.Lookup hidden = host.defineHiddenClass(
        bytes,
        false,
        MethodHandles.Lookup.ClassOption.NESTMATE,
        MethodHandles.Lookup.ClassOption.STRONG
);
```

The snippet above only illustrates syntax in a context where `host` and suitable `bytes` already exist. The `NESTMATE` option affects access privileges; `STRONG` affects the unloading relationship with the loader; `initialize=false` affects initialization timing.

## 6. Which references keep a default hidden class alive?

**Weak by default does not mean "will unload even while the program is using it."** For the JVM to reclaim a class, the class must no longer have necessary liveness-retaining sources. Consider what the runtime may be holding:

| Reference / Situation | Why does it matter? |
| --- | --- |
| `Class<?> hiddenClass` strongly held in a variable, collection, or cache | A reachable `Class` object can prevent the hidden class from being unloaded. |
| `MethodHandles.Lookup hiddenLookup` held long-term | The lookup is tied to its lookup class, which can keep the hidden class reachable. |
| `MethodHandle` pointing to a method/constructor/field of the hidden class | The handle may retain metadata, members, and the associated class; caching handles can extend class lifetime. |
| An instance of the hidden class is still alive | An instance needs its class to function; the class cannot be unloaded merely because no separate `Class<?>` variable remains. |
| A stack frame actively executing code of the hidden class | The JVM needs the class currently in use for the running call. |
| A framework holding caches, callbacks, class metadata, or indirect references | Even if local variables are dropped, other references can still keep the class alive. |

**Design principle:** If you want to benefit from independent unloading, do not accidentally cache `Class<?>`, `Lookup`, `MethodHandle`, instances, or other objects associated with temporary classes indefinitely. If caching is used, design appropriate capacity limits, scopes, and expiration mechanisms.

Assigning `hiddenClass = null` is **not sufficient to prove** the class will unload: a `Lookup`, handle, instance, JVM resource, or other references may still remain.

Conversely, if you **want to keep a default hidden class alive**, you can keep its `Class<?>` reachable as documented by `Lookup`; not every scenario requires `STRONG`. However, you must understand the default policy and manage liveness deliberately.

## 7. `WeakReference<Class<?>>` and GC: observation only, no guarantees

`WeakReference` helps **observe the reclaimability** of a `Class<?>` object, but it **does not force the JVM to run GC**, does not guarantee when `get()` turns `null`, and is not a deterministic test for class unloading.

An illustrative snippet showing how to hold a *weak reference* instead of a strong one:

```java
import java.lang.invoke.MethodHandles;
import java.lang.ref.WeakReference;

// Place this method in a class permitted to define hidden classes.
static WeakReference<Class<?>> makeWeakCandidate(byte[] bytes)
        throws IllegalAccessException {

    MethodHandles.Lookup temporaryLookup =
            MethodHandles.lookup().defineHiddenClass(bytes, false);

    Class<?> temporaryClass = temporaryLookup.lookupClass();

    // Return a weak reference; do not return Lookup or Class directly.
    return new WeakReference<>(temporaryClass);
}
```

This is an **illustrative method snippet**, which must be placed inside a suitable class and passed valid bytecode in the same package. In the example, after the method returns and no other strong references remain, the hidden class **may become eligible** for the JVM to reclaim. That does not mean a single `System.gc()` call will make it vanish.

If a program tries to observe it:

```java
WeakReference<Class<?>> candidate = makeWeakCandidate(bytes);

System.gc(); // Only a hint; the JVM does not have to execute it.
System.out.println(candidate.get() == null);
```

then the result **can be `true` or `false`** depending on reachability state, JVM, GC, timing, and class-unloading policy. This snippet is **illustrative in a context where `bytes` is already available**, with no fixed stdout guaranteed.

**Do not write unit tests like `assertNull(candidate.get())` after `System.gc()`.** Such tests can fail intermittently on CI even when the application is correct. Test deterministic business behavior; when studying class unloading, use JVM observation tools and evaluate data under specific conditions.

### 7.1. Observing GC/class unloading on HotSpot

With HotSpot in OpenJDK, unified logging can be enabled:

```bash
java -Xlog:class+unload=info HiddenLifetimeDemo
```

This option allows tracking class unloading events **if they occur**. A short program run producing no unload log **does not prove** the default class is retained forever; the JVM may simply not have run an appropriate GC/unloading phase.

In realistic load experiments, you should:

1. Create many hidden classes within a controlled lifecycle.
2. Drop all unnecessary strong references, including `Lookup` and `MethodHandle` caches.
3. Keep the loader alive during observation to evaluate **independent class unloading capability**.
4. Collect class unload logs and class metadata/metaspace usage using tools appropriate for the running JVM.
5. Compare against defining with `STRONG` while the same loader stays alive.

`-Xlog:class+unload` is an option for JVM environments supporting unified logging; the log syntax and specific events are implementation diagnostic tools, **not a standard Java API guaranteeing a fixed unloading order**.

## 8. Why is independent unloading useful for memory?

The JVM uses metadata to describe a class: type structure, methods, fields, linkage information, and other runtime resources. When an application continuously generates many helper classes, the number of live classes can create memory pressure **even after business objects are no longer in use**.

Typical example:

- A framework creates a hidden class for each execution command or dynamic adapter, then drops references once the work finishes.
- The application's class loader remains alive because it manages many other components.
- If every helper class were forced to live until the loader disappeared, class metadata could grow with the total number of helpers ever created.
- Default hidden classes give the JVM the **opportunity** to reclaim metadata of unused helpers while the loader keeps running.

This is a **lifecycle management** advantage. It does not promise immediate memory release for every workload, nor does it fix unbounded caches or unnecessary object retention.

When considering `STRONG`, ask yourself: "Must this helper class exist for **the entire lifetime of the loader**, or only **while still in use**?" For classes generated in large numbers with short lifetimes, omitting `STRONG` usually benefits reclaimability. For classes whose lifecycle is tightly bound to the loader, `STRONG` may be more appropriate.

Nothing replaces measurement: track live class count, metaspace trends, class-generation rate, runtime caches, and actual GC/class-unloading cycles.

## 9. Comparing class unloading with object garbage collection

This is a major source of confusion:

- **Object GC:** the JVM can reclaim an **ordinary object** when it is no longer reachable.
- **Class unloading:** the JVM can reclaim a **class definition and metadata** when JVM conditions permit. A class is not automatically unloaded immediately simply because a particular instance is GC'd.
- **Class loader reclamation:** the JVM can reclaim a **class loader object** when it is no longer kept alive; this is closely tied to unloading ordinary classes and `STRONG` hidden classes.
- **Default hidden class:** can be unloaded independently of when its loader is reclaimed, provided actual liveness conditions allow.

Visualize the two cases:

```text
Normal class / STRONG hidden class:
    loader still reachable -> class not yet eligible for independent unloading

Default hidden class:
    loader still reachable
        |
        +-- hidden class A still has references -> must still exist
        |
        +-- hidden class B has no references -> can be unloaded independently
```

The diagram only illustrates **unloading eligibility**, does not depict a fixed GC algorithm, and does not mean the JVM must unload class B immediately.

## 10. Limitations and common mistakes

| Misconception / Wrong practice | Why is it incorrect? | Accurate understanding |
| --- | --- | --- |
| "A hidden class has no class loader." | A hidden class still has a defining loader. | The difference is in the **unloading relationship**, not the absence of a loader. |
| "Omitting `STRONG` means the class unloads immediately." | Unloading depends on reachability and JVM/GC decisions. | It **can** be unloaded independently if no longer kept alive. |
| "Passing `STRONG` turns a hidden class into a normal class." | `Class.isHidden() == true` still holds, along with not being discoverable by normal name. | `STRONG` only selects a strong relationship with the loader. |
| "`initialize=false` is weak; `true` is strong." | `initialize` relates to `<clinit>`, not unloading policy. | Use `ClassOption.STRONG` to control the unloading relationship. |
| "`NESTMATE` keeps the class alive like `STRONG`." | `NESTMATE` serves nest access rights. | Each `ClassOption` has its own distinct meaning. |
| "Same bytecode means the same class sharing static state." | `defineHiddenClass` creates a new identity on each definition. | Each hidden class has its own identity/lifetime. |
| "Setting the `Class` variable to `null` guarantees GC." | `Lookup`, handles, caches, instances, stacks, and runtime structures may still retain the class. | Audit **all** sources of strong references. |
| "`System.gc()` proves class unloading." | It is only a GC suggestion; reclamation has no guaranteed timing. | Use logging/monitoring and avoid synchronous unload assertions. |
| "Weak can be changed to `STRONG` after definition." | The unloading policy is fixed at class creation time. | Choose the option before `defineHiddenClass`. |
| "`Class.forName` will find a hidden class when `STRONG` is passed." | Hidden classes have no binary name loadable via ordinary lookup. | Use the `Lookup`, `Class<?>`, and `MethodHandle` obtained. |

One more detail: **independent unloading is not a promise to unload even while references are actively in use**. The JVM must preserve safe semantics for the running program.

## 11. Sensible lifecycle design practices

When writing a runtime/framework that dynamically generates classes:

1. **Determine the liveness relationship:** Should the helper class exist until a single call completes, until a cache expires, or for the full lifetime of the class loader?
2. **Choose `ClassOption` deliberately:** Use the default if early unloading capability is needed; use `STRONG` if you want to bind the class to the loader like an ordinary class.
3. **Do not cache all metadata indefinitely:** `Lookup`, `Class<?>`, and `MethodHandle` can all keep the class reachable.
4. **Separate initialization policy:** `initialize=true/false` addresses when `static` code runs, not metadata reclamation.
5. **Test functionality first:** Ensure the class is created, method handles can be invoked, and behavior is correct; only then measure memory/GC using JVM tools.
6. **Measure under realistic conditions:** Class generation load, cache size, how long the loader lives, metaspace usage, and unloading cycles.
7. **Do not rely on GC to handle business side effects:** If a helper registers callbacks, holds resources, or spawns threads, manage those resources directly; class unloading is no substitute for application cleanup.

Note: `defineHiddenClass` requires a `Lookup` with **full privilege access** and bytecode whose class is in the same runtime package per API requirements. Hidden classes are designed to support internal runtime operations; do not use them as a way to bypass access controls or replace module-managing class loaders.

## 12. Self-check questions

**Question 1.** Can a default hidden class be unloaded while its defining loader is still kept alive by the application?

**Answer:** **Yes, it can.** That is the default characteristic of a hidden class per the API. However, only when liveness conditions permit and the JVM/GC chooses to perform it; there is no guaranteed timing.

**Question 2.** Can a hidden class with `ClassOption.STRONG` unload independently of a reachable loader?

**Answer:** **No**, under the `STRONG` policy. It has a strong relationship with the defining loader like an ordinary class, and can be unloaded when the loader becomes unreachable, if the JVM performs unloading.

**Question 3.** Does passing `initialize=false` help a hidden class unload earlier?

**Answer:** `false` does not select an unloading policy; it only avoids requesting immediate initialization during the call. To determine the unloading relationship, check whether `ClassOption.STRONG` is passed.

**Question 4.** If a cache retains a `MethodHandle` to a hidden class's method, is the class guaranteed to unload once the `Class<?>` variable is dropped?

**Answer:** **No.** A method handle can keep the class and its associated metadata reachable. All reference paths must be evaluated.

**Question 5.** If `System.gc()` runs and `WeakReference<Class<?>>.get()` is still non-`null`, does that prove independent unloading does not work?

**Answer:** **No.** The JVM does not guarantee immediate GC/unloading; strong references may also still exist. Use proper monitoring and understand the runtime conditions.

## Key takeaways

- **A default hidden class can be unloaded independently of its defining loader**, even when the loader remains reachable.
- **`ClassOption.STRONG` makes the unloading relationship strong like an ordinary class**, so it can only unload when the loader becomes eligible for reclamation.
- **`initialize`, `NESTMATE`, and `STRONG` address different aspects**: initialization, nest access, and class-unloading lifecycle.
- **Same loader does not mean same identity**, and the same bytecode can create multiple distinct hidden classes.
- **Reachability and GC behavior determine actual unloading**; `System.gc()` does not guarantee results, and unit tests should not depend on unloading timing.
- **Default hidden classes do not automatically fix poorly designed caches or resource lifecycles**: manage references and measure metaspace under realistic load.

### Applicable official documentation

- [Oracle Java 15 – MethodHandles.Lookup.ClassOption](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): definition of `STRONG` and the class-loader unloading relationship, available since Java 15.
- [Oracle Java 25 – MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, hidden class liveness, specific unloading rules, and `Lookup` privileges.
- [Oracle Java 25 – MethodHandles.Lookup.ClassOption](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): meaning of `STRONG` and `NESTMATE` on modern JDKs.
- [Java Language Specification §12.7 – Unloading of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.7): unloading rules for ordinary Java classes.
- [OpenJDK JEP 371 – Hidden Classes](https://openjdk.org/jeps/371): motivation for hidden classes and lifecycle options introduced in Java 15.
