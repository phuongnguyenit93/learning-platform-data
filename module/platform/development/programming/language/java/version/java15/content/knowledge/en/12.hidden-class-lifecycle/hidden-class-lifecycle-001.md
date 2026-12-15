# References to Class, Instances, and MethodHandle in Hidden Class Lifecycle (Java 15)

> **Goal:** Understand how references to `Class<?>`, instances, `MethodHandles.Lookup`, and `MethodHandle` affect the **lifecycle (liveness)** of a hidden class; distinguish between a default hidden class that can be unloaded independently of its class loader and a hidden class using `ClassOption.STRONG`; and design caches that do not unintentionally retain classes for too long. This knowledge is based on **JEP 371 and stable APIs from Java 15 that are still used in modern Java**, for example running with **Java 17+**, without using preview or legacy mechanisms.

## 1. Why does a hidden class have a different lifecycle from an ordinary class?

Hidden classes were standardized in **JDK 15** via [JEP 371](https://openjdk.org/jeps/371). Frameworks can use `MethodHandles.Lookup.defineHiddenClass(...)` to define an implementation from bytecode without creating a class with an ordinary binary name that can be looked up by `Class.forName`.

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(classBytes, true);

Class<?> hiddenType = hiddenLookup.lookupClass();
~~~

This is a **code snippet placed inside a method**; `classBytes` must be a valid class file whose package matches the lookup class, and the lookup needs **full privilege access**. The complete program is in section 6.

An ordinary named class normally has its lifecycle tightly bound to its **defining class loader**: under the JVM class unloading model, that class can be unloaded when the defining loader becomes unreachable. A hidden class has another option:

- **Default (without passing `STRONG`):** the hidden class **can be unloaded** even when its defining class loader **is still reachable**, provided accessibility/liveness constraints no longer keep the class alive. This is useful when generating many short-lived classes.
- **With `ClassOption.STRONG`:** the hidden class has a **strong relationship with the defining class loader**, similar to an ordinary class. It can be unloaded **if and only if** the defining loader becomes unreachable and can be reclaimed by GC. If the loader lives for the entire lifetime of the application, a large number of `STRONG` hidden classes may also remain alive for a very long time.

**"Can be unloaded" does not mean "will be unloaded immediately."** The actual decision and timing belong to the JVM and garbage collector, not to a `System.gc()` call or assigning a variable to `null`. The Java API does not provide a command guaranteeing immediate unloading of a hidden class.

## 2. Two axes to distinguish: class identity and liveness

When defining a hidden class, you obtain a real `Class<?>` and can instantiate it, reflect on class information, or obtain method handles:

~~~java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(bytes, true);
Class<?> type = hiddenLookup.lookupClass();

System.out.println(type.isHidden()); // true
~~~

**Class identity:** Each successful call to `defineHiddenClass` with the same `byte[]` can create **a different hidden class**. Having identical class file contents does not mean having the same `Class<?>`. Two classes may be defined by the same class loader and still have distinct identities.

**Liveness:** A hidden class that **is reachable from relevant strong references** cannot be reclaimed as if it were completely unused. You need to distinguish between code still *knowing about* it through an object/handle/cache and still *using* a class-name lookup path.

Example:

~~~java
Class<?> first = firstLookup.lookupClass();
Class<?> second = secondLookup.lookupClass();

System.out.println(first == second); // typically false if defined twice
~~~

This is **illustrative code inside a method**, assuming `firstLookup` and `secondLookup` are the results of **two independent calls to `defineHiddenClass`**. Do not infer that merely having the same class file bytes makes two classes equivalent in type identity: an instance of the first hidden class is **not** an instance of the second hidden class.

## 3. References that keep a hidden class reachable

| Reference held by the application | Relationship to the hidden class | Consequence while still reachable |
| --- | --- | --- |
| `Class<?> hiddenType` | `Class` object directly representing the hidden class | Acts as a **direct strong reference**; can prevent class unloading |
| Instance `Object obj` of the hidden class | Instance whose runtime class is the hidden class | Keeping the instance alive means the JVM must preserve the class needed to operate on it |
| `MethodHandles.Lookup hiddenLookup` | Lookup returned by `defineHiddenClass` stores the **lookup class** context | Keeping the lookup in a cache can keep the hidden class reachable |
| `MethodHandle` to a constructor/method/field of the hidden class | Direct handle and `MethodType` may hold references to the member's class and receiver/return types | Caching handles can keep the class alive; do not assume it is "only a weak code pointer" |
| `MethodHandle` bound via `bindTo(instance)` | Handle with a bound receiver **instance** | Keeping a bound handle typically keeps the **instance**, thereby keeping the class |
| `WeakReference<Class<?>>` | Only a **weak** reference to `Class` | **Does not by itself prevent** the `Class` object from being reclaimed by GC |
| `WeakReference<Object>` to an instance | Weak reference to an instance | Does not by itself keep the instance alive |
| `byte[]` containing the input class file | Bytecode data before the JVM defines the class | **Not** a reference to an already-defined hidden class; the bytes can be used to define a new class |

Note that Java GC examines the **entire reachability graph**, not just a single variable visible to the programmer. If you remove `Class<?>` from one collection but still retain a `MethodHandle`, `Lookup`, instance, or reflection wrapper in another collection, the class can still be retained.

**Not every `MethodHandle` is guaranteed to have the same internal structure.** What matters for design is that a handle to a hidden method/constructor is associated with the class and `MethodType`; **do not rely on internal GC details to treat a handle cache as weak references**. If an application retains a handle to invoke the hidden class's behavior in the future, the class must remain usable at that point in time.

## 4. Strong and weak references are not synonymous with the `STRONG` option

The naming can be misleading:

- **Strong reference (GC):** a relationship from a reachable object to another object, for example a `Map<String, Class<?>>` field storing `Class` values.
- **WeakReference:** the `java.lang.ref.WeakReference<T>` wrapper; if the target object is no longer strongly reachable, the referent can be reclaimed by GC.
- **`Lookup.ClassOption.STRONG`:** **a hidden class lifecycle policy with respect to the defining class loader**, decided **at class definition time**. It does **not** turn every field or local reference into a strong reference, nor is there a method to turn `STRONG` off afterward.

A **non-`STRONG`** hidden class can still live for a very long time if a static cache retains its `Class`, instance, lookup, or handle. Conversely, dropping all application references to a **`STRONG`** hidden class does not allow the JVM to reclaim it independently while its defining loader remains alive.

Example of choosing the policy:

~~~java
MethodHandles.Lookup shortLived =
        lookup.defineHiddenClass(bytes, true);

MethodHandles.Lookup loaderBound =
        lookup.defineHiddenClass(
                bytes,
                true,
                MethodHandles.Lookup.ClassOption.STRONG);
~~~

Both calls define hidden classes. They differ in **unloading policy**, not in package rules or lookup privileges. `STRONG` does not give the class an ordinary binary name, does not make `Class.forName` find it, and does not automatically grant private access.

**Practical design:** If a framework creates numerous temporary implementations, the default mode usually aligns with that goal. If a hidden class must live alongside a stable class/loader due to linkage structure or runtime design, consider `STRONG` **after** understanding the impact on Metaspace footprint. Do not choose it merely thinking "`STRONG` is probably faster."

## 5. How `MethodHandle` relates to `Class` and instances

`java.lang.invoke.MethodHandle` is an object representing an invocable operation; from a lookup on a hidden class, we can create handles for:

~~~java
Class<?> type = hiddenLookup.lookupClass();

MethodHandle ctor = hiddenLookup.findConstructor(
        type, MethodType.methodType(void.class, String.class));

MethodHandle greet = hiddenLookup.findVirtual(
        type, "greet",
        MethodType.methodType(String.class, String.class));

MethodHandle twice = hiddenLookup.findStatic(
        type, "twice", MethodType.methodType(int.class, int.class));
~~~

Suppose the input class file declares a constructor taking `String`, an instance method `String greet(String)`, and a static method `int twice(int)`. Then:

- `ctor.type().returnType() == type`: the constructor method handle has the **hidden class as its return type**.
- `greet.type().parameterType(0) == type`: the handle for the virtual method has the **hidden class as its receiver type** in the first parameter.
- `twice.type()` contains `int` parameter and return types, with no receiver; even though the visible signature does not contain the hidden type, the handle is still bound to a **member** belonging to the hidden class.
- `greet.bindTo(instance)` creates a handle with a **pre-bound receiver**, so this handle can retain the instance. After binding, the handle's parameter count decreases by one.

Distinguish two ways of invoking:

~~~java
String a = (String) greet.invoke(instance, "Java");

MethodHandle bound = greet.bindTo(instance);
String b = (String) bound.invoke("Java");
~~~

Both can return the same result. With **`invoke`**, the JVM is allowed to perform certain valid `MethodHandle` type conversions; `invokeExact` requires the call-site descriptor to match exactly. Because a hidden type has no ordinary source-level name to write in a strongly typed Java expression, the lesson examples use `invoke` for ease of execution and explanation.

**Do not think `bindTo` copies the receiver's data.** It binds the **receiver reference**, so if a bound handle is kept in a long-lived cache, the instance may remain alive as long as the cache.

## 6. Complete example: two hidden classes and their reference paths

This section uses **two source files** in the same package `demo.hiddenlife`. `javac` compiles a normal class file from `Payload`; the `HiddenLifeDemo` program reads the bytes and defines them as two **independent hidden classes** — one in default mode, one with `STRONG`.

Structure:

~~~text
demo/
  hiddenlife/
    Payload.java
    HiddenLifeDemo.java
~~~

### 6.1. `demo/hiddenlife/Payload.java`

~~~java
package demo.hiddenlife;

public class Payload {
    private final String prefix;

    public Payload(String prefix) {
        this.prefix = prefix;
    }

    public String greet(String name) {
        return prefix + name;
    }

    public static int twice(int number) {
        return number * 2;
    }
}
~~~

### 6.2. `demo/hiddenlife/HiddenLifeDemo.java`

~~~java
package demo.hiddenlife;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.ref.WeakReference;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenLifeDemo {
    record Handles(
            Class<?> type,
            Object instance,
            MethodHandles.Lookup hiddenLookup,
            MethodHandle constructor,
            MethodHandle greet,
            MethodHandle boundGreet,
            MethodHandle twice) {}

    private static Handles define(byte[] bytes, boolean strong) throws Throwable {
        MethodHandles.Lookup original = MethodHandles.lookup();
        MethodHandles.Lookup hiddenLookup = strong
                ? original.defineHiddenClass(bytes, true,
                    MethodHandles.Lookup.ClassOption.STRONG)
                : original.defineHiddenClass(bytes, true);
        Class<?> type = hiddenLookup.lookupClass();
        MethodHandle constructor = hiddenLookup.findConstructor(
                type, MethodType.methodType(void.class, String.class));
        Object instance = (Object) constructor.invoke("Hi, ");
        MethodHandle greet = hiddenLookup.findVirtual(
                type, "greet", MethodType.methodType(String.class, String.class));
        MethodHandle boundGreet = greet.bindTo(instance);
        MethodHandle twice = hiddenLookup.findStatic(
                type, "twice", MethodType.methodType(int.class, int.class));
        return new Handles(type, instance, hiddenLookup, constructor,
                greet, boundGreet, twice);
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes = Files.readAllBytes(
                Path.of("out/demo/hiddenlife/Payload.class"));
        Handles standard = define(bytes, false);
        Handles strong = define(bytes, true);
        System.out.println("defaultHidden=" + standard.type().isHidden());
        System.out.println("strongHidden=" + strong.type().isHidden());
        System.out.println("distinctIdentity=" + (standard.type() != strong.type()));
        System.out.println("sameLoader=" + (standard.type().getClassLoader()
                == strong.type().getClassLoader()));
        System.out.println("crossInstance=" + strong.type().isInstance(
                standard.instance()));
        System.out.println("instanceClassMatches="
                + (standard.instance().getClass() == standard.type()));
        System.out.println("constructorReturnsHidden="
                + (standard.constructor().type().returnType() == standard.type()));
        System.out.println("virtualReceiverHidden="
                + (standard.greet().type().parameterType(0) == standard.type()));
        System.out.println("boundArity=" + standard.boundGreet().type()
                .parameterCount());
        System.out.println("lookupTargetsHidden="
                + (standard.hiddenLookup().lookupClass() == standard.type()));
        System.out.println("directCall="
                + (String) standard.greet().invoke(standard.instance(), "Java"));
        System.out.println("boundCall="
                + (String) standard.boundGreet().invoke("team"));
        System.out.println("staticCall=" + (int) standard.twice().invoke(21));

        WeakReference<Class<?>> classObserver = new WeakReference<>(standard.type());
        WeakReference<Object> objectObserver = new WeakReference<>(standard.instance());
        System.out.println("classWhileHeld="
                + (classObserver.get() == standard.type()));
        System.out.println("instanceWhileHeld="
                + (objectObserver.get() == standard.instance()));
        try {
            Class.forName(standard.type().getName());
            System.out.println("byName=UNEXPECTED");
        } catch (ClassNotFoundException expected) {
            System.out.println("byName=ClassNotFoundException");
        }
    }
}
~~~

**Why is `record Handles` needed?** It groups the references together so they can be observed simultaneously. `record` has been standard since Java 16, so the program uses `--release 17`. While the `Handles` object remains reachable, its fields are **strong references** to the `Class`, instance, lookup, and handles; this experiment **intentionally does not trigger hidden class unloading**.

### 6.3. Compile and run commands

From the directory containing `demo`:

~~~bash
javac --release 17 -encoding UTF-8 -d out demo/hiddenlife/Payload.java demo/hiddenlife/HiddenLifeDemo.java
java -cp out demo.hiddenlife.HiddenLifeDemo
~~~

`-d out` generates `out/demo/hiddenlife/Payload.class`; the program reads this file using a relative path. No `--enable-preview`, `--add-opens`, or `jdk.internal` APIs are required.

**Exact verified stdout:**

~~~text
defaultHidden=true
strongHidden=true
distinctIdentity=true
sameLoader=true
crossInstance=false
instanceClassMatches=true
constructorReturnsHidden=true
virtualReceiverHidden=true
boundArity=1
lookupTargetsHidden=true
directCall=Hi, Java
boundCall=Hi, team
staticCall=42
classWhileHeld=true
instanceWhileHeld=true
byName=ClassNotFoundException
~~~

### 6.4. Interpreting the output in terms of lifecycle

1. `defaultHidden=true` and `strongHidden=true`: both are hidden classes; `STRONG` only changes the relationship with the defining loader.
2. `distinctIdentity=true`: two definitions from the **same bytes** create **two different `Class<?>` objects**.
3. `sameLoader=true`: using the same loader does not give two classes the same identity.
4. `crossInstance=false`: an instance of the first hidden class is not an instance of the second hidden class.
5. `instanceClassMatches=true`: the instance's runtime class is indeed the `Class<?>` obtained from the first lookup.
6. `constructorReturnsHidden=true`: the return type of the constructor method handle contains the hidden class.
7. `virtualReceiverHidden=true`: the receiver of the virtual method handle is also the hidden class. `boundArity=1` because the receiver has already been bound into the handle.
8. `lookupTargetsHidden=true`: the returned lookup targets the hidden class itself.
9. `directCall=Hi, Java`, `boundCall=Hi, team`, `staticCall=42`: method handles can still use the class while the references remain alive.
10. `classWhileHeld=true` and `instanceWhileHeld=true`: the weak references **observe** that both objects currently still have strong references in `standard`. **There is no GC test here**, and these two lines must not be treated as evidence of unloading timing.
11. `byName=ClassNotFoundException`: a hidden class cannot be looked up by its runtime name using the ordinary `Class.forName` mechanism.

**What the program does not verify:** It does **not** assert that the default class was unloaded, does not prove that `STRONG` always persists indefinitely, and does not measure GC speed. Those are conditional rules/lifecycle behaviors, not deterministic stdout obtainable from a single run.

## 7. Reachability diagram to understand why a cache can retain a class

Suppose an application holds a `MethodHandle` bound via `bindTo(instance)` in a cache:

~~~text
GC root (static field, cache, or live stack frame)
    |
    v
Map / object holding MethodHandle
    |
    v
Bound MethodHandle
    |
    v
Instance of the hidden class
    |
    v
Runtime Class / metadata needed for the instance
~~~

If the cache holds `Class<?>` directly, the path is shorter:

~~~text
GC root -> Cache -> Class<?> of the hidden class
~~~

A cache storing a `Lookup` or an unbound method handle can also retain the associated class/member; **do not infer** that replacing `Class<?>` with `MethodHandle` will automatically release the hidden class.

When **no strong references remain** from GC roots along these paths, a default hidden class **can** become a candidate for unloading even while its loader remains alive. However, other references such as callbacks, running tasks, static caches, reflection objects, method types, or framework data can still retain the class.

**Do not simply set one variable to `null` and assume the class has been freed.** A local variable is not the full picture of the reference graph, and the JVM has no obligation to reclaim it immediately.

### Example of a cache that needs lifecycle bounds

~~~java
import java.lang.invoke.MethodHandle;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class GeneratedCodeCache {
    private final Map<String, MethodHandle> methods =
            new ConcurrentHashMap<>();

    void put(String key, MethodHandle handle) {
        methods.put(key, handle);
    }

    void evict(String key) {
        methods.remove(key);
    }
}
~~~

This is an **illustrative class**, not a standalone program; it may reside in a system that does not only use hidden classes. When a cache stores method handles to dynamically generated classes, entries still holding handles can keep the associated classes/instances reachable. `evict` only **removes one reference source**; if another place still holds a handle, instance, or lookup, the class may still stay alive.

If the cache must be short-lived, consider limiting the entry count, time-to-live, deliberate eviction, and ownership boundaries. Do not merely add a `WeakReference` in one place and assume every other reference path disappears.

## 8. `WeakReference` is for observation, not an "unload command"

Java provides `java.lang.ref.WeakReference<T>`. For example:

~~~java
WeakReference<Class<?>> observer =
        new WeakReference<>(hiddenType);
~~~

`observer` is **not a strong reference** to `hiddenType`. If no other strong roots remain and the JVM reclaims the referent, `observer.get()` can return `null`. However, this does **not** happen on a fixed deadline.

A diagnostic snippet (placed inside a method) might use:

~~~java
WeakReference<Class<?>> ref = new WeakReference<>(type);

// In other steps of the system: drop all related strong references,
// including Class, instance, Lookup, MethodHandle, caches, and running tasks.
// Dropping all roots cannot be proven by a single line `type = null`.

Class<?> observed = ref.get();
if (observed == null) {
    System.out.println("Class object no longer available through this weak ref");
} else {
    System.out.println("Class object still observable");
}
~~~

This is **illustrative code**, not a test script with fixed stdout; `type` is assumed to be an existing `Class<?>`. In particular, inside a method that is still using `type`, calling `ref.get()` may observe the class as still reachable. Do not embed this snippet into a unit test asserting that after one round of `System.gc()`, it must deterministically return `null`.

**Why should you not test with `System.gc()`?**

- It is only a **GC hint/request**; the JVM may not collect immediately or may ignore it.
- Unloading conditions for a class may not yet be satisfied because hidden/other references remain reachable.
- The runtime may require multiple GC/class-unloading phases; timing is unstable across JDKs, GCs, and workloads.
- If a test uses `WeakReference.get() == null` with a short timeout, it becomes flaky without reflecting a logic bug.

For unit tests, test **identity, behavior, and ownership cleanup** deterministically. To evaluate unloading outside a production environment, use an appropriate profiler/JFR/JVM diagnostics and observe under realistic load rather than relying on a single GC call.

## 9. What does `STRONG` change and what does it not change?

The option:

~~~java
MethodHandles.Lookup strongLookup = lookup.defineHiddenClass(
        bytes,
        true,
        MethodHandles.Lookup.ClassOption.STRONG);
~~~

According to the Javadoc, a hidden class with `STRONG` has a **strong relationship with the class loader marked as its defining loader**, similar to an ordinary class. This means:

- If the loader remains reachable, a `STRONG` hidden class is not unloaded independently like a default hidden class.
- Only when the loader becomes unreachable and GC can reclaim it can the class be unloaded according to JVM conditions.
- This choice is set **at class definition time**; there is no operation to switch a default hidden class to `STRONG` later.
- Using `STRONG` for thousands or millions of dynamically generated classes can cause metadata/class footprint to grow just like creating many ordinary classes with a long-lived loader.

`STRONG` does **not**:

- Turn a hidden class into a class lookable via `Class.forName`.
- Automatically keep any **instance** alive if there is no reference to that instance.
- Mean `NESTMATE`; `NESTMATE` is an access-privilege relationship for **nest/private members**, not an unloading policy.
- Bypass the rules for **bytes in the same package**, **full privilege lookup**, or valid bytecode.
- Guarantee that the class stays in memory until process exit when the class loader is short-lived and becomes unreachable.

**Choose `STRONG` deliberately**, not because of its appealing name. If a framework wants hidden classes to be independent of a long-lived application loader, the default behavior is one of the primary reasons hidden classes were designed.

## 10. Retaining `Class<?>` and `MethodHandle` for later invocation

A hidden class has no ordinary binary name; the following will not make long-term re-lookup work:

~~~java
String runtimeName = hiddenType.getName();

// For a hidden class, this is not an ordinary loadable binary name.
Class.forName(runtimeName); // ClassNotFoundException
~~~

Therefore, an application that wants to invoke the code later must retain an **actual reference capability**: `Class<?>`, `Lookup`, instance, `MethodHandle`, or an appropriate configuration wrapper.

| Need | What to retain | What to manage |
| --- | --- | --- |
| Create many instances over a period of time | Constructor `MethodHandle` or `Class<?>` + appropriate creation rights | Retention of the hidden class via the handle/class; close/clear the cache when no longer needed |
| Invoke a method on different instances | Unbound instance `MethodHandle` | The handle is associated with the method and receiver type |
| Create a callback bound to a specific instance | Bound `MethodHandle` | The bound receiver is kept alive together with the handle |
| Discover and create new handles | Returned `MethodHandles.Lookup` | The lookup is a privileged capability; only pass it to trusted code |
| Check type at runtime | Returned `Class<?>` | `Class.isInstance()` is true for that **specific class identity** |
| No longer using the generated code | Remove references from caches/listeners/callbacks | Immediate GC cannot be guaranteed; this only makes unloading possible |

**Do not use a hidden class's runtime name as a reconstruction key.** The name may contain a JVM-specific suffix and is not a normal loadable name. If a framework needs to cache lookup logic, use a separate business ID for metadata and retain the capability directly only for as long as genuinely needed; upon release/eviction, avoid retaining extra unnecessary references.

Also remember that **two hidden classes from the same bytes do not have the same type**: `someOtherHiddenClass.isInstance(instanceOfFirst)` can be `false`, even when interfaces/methods appear identical. When polymorphism is needed, consider an ordinary named interface as a pre-designed common type.

## 11. Framework lifecycle example: avoiding retaining callbacks indefinitely

A system generating classes for callbacks or adapters might go through these steps:

~~~text
1. Generate bytecode in an authorized package
2. defineHiddenClass(bytes, initialize, options)
3. Create the needed MethodHandle / instance
4. Attach to a task, listener, or cache with a specific lifecycle
5. Execute; return results according to contract
6. Unregister listener, cancel cache entry, clear task references
7. Let the JVM decide when GC/unloading actually occurs
~~~

In step 4, you should not hold a `MethodHandle` bound to an instance in a static field forever if the callback only serves a single request. Conversely, if a callback must live for the entire lifetime of a subsystem, **do not** use an uncontrolled weak reference that allows the callback to disappear before fulfilling its duty.

**Clear ownership matters more than "forcing GC":** Document who may hold the lookup, who owns the cache, who is permitted to evict, and when a running job must finish. Use application resource-management entities (scope/request/session/plugin lifecycle) to control strong references; the JVM handles GC for the rest.

**Do not treat class unloading as a mechanism for closing business resources.** If a class/instance opens files, sockets, native memory, or other resources, close them via `AutoCloseable`/try-with-resources or an explicit lifecycle. Do not wait for hidden class unloading to ensure file descriptors or connections are released.

## 12. Security and accessibility considerations

A `Lookup` object is not only a reference affecting liveness, but also a **capability controlling method handle access rights**. `defineHiddenClass` requires a full-privilege lookup and class bytes in the same package. Storing the lookup in an object accessible to external plugins not only prolongs the class's lifecycle, but can also leak access rights that the framework did not intend to grant.

How to handle this:

- Keep the lookup inside trusted components; only expose **selected `MethodHandle`s** or business interfaces when genuinely needed.
- Do not accept untrusted bytecode and define it under application privileges expecting a hidden class to sandbox itself. A hidden class is **not a security boundary**.
- Do not use `ClassOption.NESTMATE` unless private access across a nest is needed. This option is **unrelated** to faster unloading.
- Do not change `ClassLoader` or modules solely to force lifetime; loading/unloading design must serve actual requirements and respect package/module rules.

**A subtle point:** a `MethodHandle` can be invoked later without repeating reflection-style access checks on every call. Therefore, if an application shares a handle to a sensitive member, it is granting a capability to invoke that behavior; protect handles architecturally just as you protect lookups.

## 13. Common mistakes

1. **"The hidden class will disappear as soon as the class-defining method returns."** False: if a `Class`, instance, lookup, handle, or cache reference remains, the class can stay reachable.
2. **"While the class loader is alive, a default hidden class always stays alive."** False: by default, a hidden class **can be unloaded independently** of its loader.
3. **"`STRONG` means object instances are never GC'd."** False: `STRONG` binds **the class to the loader**, not automatically keeping every instance alive.
4. **"Dropping `Class<?>` is enough."** False: method handles, instances, `Lookup`, or reflection wrappers can still retain the class.
5. **"Only storing a bound `MethodHandle` guarantees the instance will be freed."** False: `bindTo(instance)` retains the receiver inside the handle.
6. **"An unbound handle holds no reference to the class if the descriptor only has primitives."** Do not speculate about internals: the handle still represents a member of the class. Caching handles can maintain reachability.
7. **"`WeakReference<Class<?>>` will delete the class immediately."** False: a weak ref does not dictate GC; it simply does not hold the referent via a strong reference.
8. **"`System.gc()` always triggers immediate class unloading and tests can assert on it."** False: it is nondeterministic; such unit tests are prone to flakiness.
9. **"Two definitions of the same bytes produce the same `Class<?>`."** False: identity belongs to the new definition; they are two distinct hidden classes.
10. **"Once you have `Class.getName()`, `Class.forName` can find it."** False: a hidden class has no ordinary binary name for lookup.
11. **"`STRONG` makes `Class.forName` or `NESTMATE` work automatically."** False: loading policy, naming, and nest access are independent mechanisms.
12. **"Rely on class unloading to close files/sockets."** False: application resources must be closed explicitly.
13. **"Keep all generated handles in a static map for speed at zero cost."** False: it can retain class metadata, objects, and bytecode/runtime structures longer than necessary.
14. **"Unloading observed in one GC run proves every JDK/GC behaves identically."** False: the rules are conditional and depend on reachability and runtime configuration.

## 14. Appropriate testing and monitoring

**Deterministic unit tests** should verify:

- Two classes defined from the same bytes have distinct `Class<?>` identities.
- `isHidden()` is `true` for both default and `STRONG`.
- An instance created via the constructor handle has `getClass() == hiddenType`.
- `findVirtual` and `findStatic` invoke behavior with expected inputs/outputs.
- `constructor.type().returnType()`, the receiver type of an unbound method handle, and `lookup.lookupClass()` refer to the exact hidden class.
- A bound method handle has one fewer parameter and still invokes the instance.
- `Class.forName(hiddenType.getName())` fails as expected for a hidden class.
- Cleanup code actually **removes the cache/listener/registry entries** created by the system itself.

**Integration/performance tests**, if unloading is an important requirement, can observe JFR/profilers supporting class-unloading events and Metaspace trends across many cycles of creating/using/discarding generated classes. Run under a representative workload and define appropriate thresholds, rather than requiring "GC within 1 second" as a mandatory API contract.

Example of a test you **should not** write:

~~~java
// Do not use this as a pass/fail unit test:
Class<?> oldType = hiddenLookup.lookupClass();
WeakReference<Class<?>> ref = new WeakReference<>(oldType);
oldType = null;
hiddenLookup = null;
System.gc();
// assert ref.get() == null;  // Wrong: GC/unloading is not guaranteed.
~~~

This is an **example of a testing anti-pattern**. If surrounding code still holds a `MethodHandle` or instance, setting `oldType = null` is even further from proving the class is eligible for unloading.

## 15. Exercises and grading criteria

**Exercise 1 — Reference graph.** Draw the graph GC root → static cache → bound MethodHandle → instance → hidden class. **Pass** when you can explain why merely dropping the `Class<?>` variable may still not allow unloading.

**Exercise 2 — Two classes from the same bytes.** Run the experiment and predict `distinctIdentity` and `crossInstance`. **Pass** when you get `true` and `false`, and clearly state that class identity is independent of identical bytes and sharing a loader.

**Exercise 3 — `MethodType` and receiver.** Identify the return type of the constructor handle, the receiver type of the virtual method handle, and the parameter count after `bindTo`. **Pass** when they respectively refer to the hidden class, the hidden class, and one remaining parameter.

**Exercise 4 — Default vs. `STRONG`.** Suppose a loader lives for the entire application lifetime, while all direct references to generated classes are released. **Pass** when you explain that a default hidden class **can be unloaded** independently of the loader, whereas `STRONG` ties its lifecycle to the loader, without asserting exact GC timing.

**Exercise 5 — `WeakReference` is not an unload command.** Create a `WeakReference<Class<?>>` and remove the references you control. **Pass** when you point out why `get()` can differ across runs and do not use `System.gc()` to make hard timing assertions.

**Exercise 6 — Cache inspection.** Design a bounded cache for generated method handles with an eviction operation, and explain the lifetime of bound receivers. **Pass** when you describe how to remove all strong retention sources owned by the application without promising immediate class unloading.

**Exercise 7 — Reusing a hidden class.** Explain how to instantiate or call methods at a point in time after `defineHiddenClass` has returned. **Pass** when you retain the `Class` or needed handles/capabilities instead of relying on `Class.forName`.

**Exercise 8 — Off-heap/external resources.** A generated instance holds a socket; what should happen after the request completes? **Pass** when you require actively closing the resource, removing callbacks/caches, and letting the JVM manage unloading afterward.

## 16. Official documentation

- [JEP 371 — Hidden Classes, JDK 15](https://openjdk.org/jeps/371): motivation, hidden class model, and lifecycle.
- [Oracle Java SE 25 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass` contract, default loader-independent unloading of hidden classes, full privilege access, `STRONG` option.
- [Oracle Java SE 25 — Lookup.ClassOption](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): official meaning of `NESTMATE` and `STRONG`.
- [Oracle Java SE 25 — MethodHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invoke`, `invokeExact`, `bindTo`, `type`, and member invocation.
- [Oracle Java SE 25 — MethodType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): `returnType()`, `parameterType()`, and describing method handle signatures.
- [Oracle Java SE 25 — WeakReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/WeakReference.html): weak reference behavior and GC.
- [Java Language Specification §12.7 — Unloading of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.7): class unloading principles in the JVM.

**Key takeaway:** A hidden class **does not automatically vanish** simply because the defining method has finished. `Class<?>`, instances, `Lookup`, and `MethodHandle` are all **reference paths to inspect** when managing liveness. By default, a hidden class **can be unloaded while its loader remains alive**, whereas `ClassOption.STRONG` ties the class to the loader's lifecycle like an ordinary class. Manage ownership and eviction of dynamically generated code; do not use `System.gc()` or hidden class names to simulate a strictly predictable lifecycle.
