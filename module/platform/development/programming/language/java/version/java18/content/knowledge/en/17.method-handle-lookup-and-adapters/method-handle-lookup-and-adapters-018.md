# Caching Handles and Adapters by Class, Signature, Access Privileges, and Class-Loader Lifetime

> **Chapter:** Lookup and Adapters  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Objective:** Design `MethodHandle` and adapter caches keyed by `Class<?>`, `MethodType` signature, member kind, and `Lookup` privileges; use `static final`, `ClassValue`, or plugin-scoped caches with sound justification; avoid leaking private privileges and leaking class loaders on modern JDKs.
>
> **Scope:** `MethodHandle` and `MethodHandles.Lookup` have been public APIs since before Java 18. JEP 416 (Java 18) reimplemented core reflection using method handles; that neither turns every handle into a JVM-wide cache nor alters access checks. This lesson covers only APIs still used today, without `sun.*`/`jdk.internal.*` or legacy reflection mechanisms.

## 1. Problem: You Cannot Cache Handles by Method Name Alone

Serializers, mappers, dependency injection containers, or plugin loaders may need to look up methods dynamically:

~~~java
MethodHandle label = MethodHandles.publicLookup().findVirtual(
        type, "label", MethodType.methodType(String.class));
~~~

Looking up on every request can repeat unnecessary lookup and adapter work. However, a map keyed solely by the string `"label"` is insufficient, because:

- Two different classes can share the same method name.
- Two class loaders can define **two distinct `Class` objects** with the same binary name.
- The same method name can have overloads with different parameters or return descriptors.
- `static`, instance, constructor, and field accessors have different lookup forms.
- Callers may require adapters with different `MethodType`s.
- One lookup may hold private privileges while another holds only public privileges.
- A plugin may unload while a long-lived map retains the plugin's `MethodHandle` or `Class`.

The goal is not merely increasing cache-hit rate. A cache must preserve **the right target, right contract, right authority, and right lifetime**.

A flawed cache can cause `WrongMethodTypeException`, `ClassCastException`, invoking the wrong method, or vulnerabilities from leaking privileged handles.

## 2. Separating Lookup, Adaptation, and Invocation

~~~text
Input: Class + name + descriptor + operation + privileges
                     |
               Lookup.find...
                     |
                     v
              Target MethodHandle
                     |
                asType / bindTo /
               filters / combinators
                     |
                     v
              Adapted MethodHandle
                     |
               invokeExact / invoke
                     |
                     v
                  Result
~~~

The three stages have distinct characteristics:

| Stage | Role | When Caching Helps |
|---|---|---|
| Lookup | Locate member and check Java/module access | Member is used repeatedly |
| Adaptation | Build a handle with suitable signature or conversion pipeline | Adapter has stable parameters/types |
| Invocation | Invoke target, convert arguments, handle result and exceptions | Still runs every time; caching does not skip execution |

A `MethodHandle` created by `findVirtual` is not the same object as an adapter returned by `asType`. Caching only the target while rebuilding `asType` every time still repeats adaptation setup. Conversely, caching an adapter under a key missing target identity can return a handle that invokes the wrong method.

### 2.1. Caching Does Not Alter Semantics

Suppose a target has type `(Counter,int)int` and an adapter has type `(Object,Integer)Integer`:

~~~text
Object receiver -> cast Counter
Integer value  -> unbox int
invoke Counter.add(int)
int result     -> box Integer
~~~

The adapter performs conversions on invocation. Caching the adapter does not skip casts, unboxing, boxing, or the access privileges verified at lookup time.

## 3. `MethodType` and Member Kind Are Essential Parts of the Key

`java.lang.invoke.MethodType` holds the return type and parameter types. Each `Class<?>` inside the descriptor carries runtime identity, not merely a string name.

~~~java
MethodType a = MethodType.methodType(int.class, int.class);
MethodType b = MethodType.methodType(long.class, long.class);

System.out.println(a); // (int)int
System.out.println(b); // (long)long
~~~

`methodType(returnType, parameters...)` puts the return type first in the factory, while `toString()` renders `(parameters)return`.

### 3.1. `findVirtual` Places the Receiver Into the Resulting Handle

Example:

~~~java
public final class Counter {
    public int add(int delta) { return delta; }

    public static int twice(int value) { return value * 2; }

    public Counter(int initial) {}
}
~~~

Looking up an instance method:

~~~java
MethodHandle virtual = lookup.findVirtual(
        Counter.class,
        "add",
        MethodType.methodType(int.class, int.class));
~~~

The descriptor used to look up the member is `(int)int`, while `virtual.type()` is `(Counter,int)int`. The receiver is prepended at the **front** of the resulting handle type.

Looking up a static method:

~~~java
MethodHandle statik = lookup.findStatic(
        Counter.class,
        "twice",
        MethodType.methodType(int.class, int.class));
~~~

`statik.type()` is `(int)int`, with no receiver.

Looking up a constructor:

~~~java
MethodHandle ctor = lookup.findConstructor(
        Counter.class,
        MethodType.methodType(void.class, int.class));
~~~

The descriptor passed to `findConstructor` returns `void`; the resulting constructor handle has type `(int)Counter`.

Field getters also have distinct shapes: an instance getter `(Counter)int` vs. a static getter `()int`. Hence, operation kind is part of lookup identity.

### 3.2. Identification Table

| Operation | Lookup API | Values Required in Key |
|---|---|---|
| Instance method | `findVirtual` | Owner, name, declared method type |
| Static method | `findStatic` | Owner, name, declared method type |
| Constructor | `findConstructor` | Owner, constructor descriptor |
| Instance field getter | `findGetter` | Owner, field name, field type |
| Static field getter | `findStaticGetter` | Owner, field name, field type |
| Field setter | `findSetter`/`findStaticSetter` | Owner, field name, field type, kind |
| Special invocation | `findSpecial` | Owner, name, descriptor, special caller/authority |

Do not collapse distinct operations under one key simply because their resulting handles share the same type.

## 4. Dimensions of a Cache Key

A logical key normally considers:

| Dimension | Example | Reason |
|---|---|---|
| Owner `Class<?>` | `Customer.class` | Identifies the type and defining loader |
| Member name | `"score"`, `"read"` | Identifies the member |
| Operation kind | `VIRTUAL`, `STATIC`, `GETTER` | Avoids looking up the wrong member kind |
| Declared descriptor | `MethodType` or field type | Overloads, return, parameter types |
| Adapter descriptor | `(Object)Object` | Callers expect a different type |
| Adapter pipeline | `asType`, bound receiver, filter | Same signature can still differ in semantics |
| Lookup authority | Public/private, caller/module/special caller | Prevents leaking privileged capabilities |
| Owner generation | Plugin/schema version when needed | Clean invalidation when configuration changes |

Not every dimension must sit in a single Java record. For instance, when `ClassValue` already partitions by owner, the per-class map key can omit the owner field. When a cache builds handles exclusively via `publicLookup()`, authority is constant across the cache scope.

**Rule:** Omit a key dimension only when that dimension is **genuinely invariant** across the entire cache scope.

### 4.1. Key for Public Methods With Implicit Owner

~~~java
enum Kind { VIRTUAL, STATIC }

record Key(
        String name,
        MethodType declaredType,
        MethodType exposedType,
        Kind kind) {}
~~~

The owner is supplied via `ClassValue.get(owner)`. Every entry uses `MethodHandles.publicLookup()`.

This key suffices for public `findStatic` and `findVirtual` examples, yet **does not** support private lookups, constructors, `findSpecial`, or dynamic filters. When adding capabilities, extend the key or separate registries accordingly.

## 5. Class Identity Is Not Equivalent to Binary Name

In the JVM, a class is identified by **binary name and defining class loader**. Two class loaders can define two distinct types both named `plugin.Handler`:

~~~text
Plugin loader A                      Plugin loader B
      |                                    |
      v                                    v
Class A: plugin.Handler             Class B: plugin.Handler
      |                                    |
      v                                    v
Handle expecting receiver Class A    Handle expecting receiver Class B
~~~

Therefore:

~~~java
classA != classB
classA.getName().equals(classB.getName()) // true
~~~

is a real scenario whenever two loaders define the same binary name.

This cache is insufficient:

~~~java
String key = type.getName() + "#" + methodName;
~~~

Retrieving Class A's handle to invoke on an object of Class B causes type errors or adapter mismatches. Do not concatenate loader name + class name to stand in for a `Class` object: loader names are not reliable unique identifiers.

### 5.1. `MethodType` Also Carries Type Identity

A `(plugin.Model)String` descriptor may hold `Class<?>` from loader A or loader B. Even though their printed strings look identical, the two descriptors are not equivalent in runtime type identity.

Store `MethodType` directly with real `Class<?>` instances inside the key. If serializing keys via text, resolve type loading separately within the exact loader and trust context.

## 6. `Lookup` Privileges Are the Cache's Safety Boundary

`MethodHandles.Lookup` carries a lookup class, modes, and access privileges governed by Java language access and JPMS. It is not a stateless factory.

| Lookup | Usage Scope |
|---|---|
| `MethodHandles.publicLookup()` | Public members accessible to public lookup |
| `MethodHandles.lookup()` | Privileges of the class invoking `lookup()` |
| `MethodHandles.privateLookupIn(target, caller)` | Private target access when lookup/JPMS conditions are met |
| `lookup.in(type)` | Moves/restricts lookup per API; never generates new privileges |

`findVirtual`/`findStatic` can throw `NoSuchMethodException` or `IllegalAccessException`. These two errors mean different things: missing descriptor vs. lacking permission to use the member.

### 6.1. JPMS `exports` and `opens`

For named modules:

- `exports p` allows accessing public APIs in package `p` under module access rules.
- `opens p to framework.module` allows intentional deep reflection/private lookup under additional conditions.
- `privateLookupIn` does not succeed automatically for every class: callers need full lookup modes, module readability, and openness.

Example:

~~~java
module customer.model {
    exports com.example.customer.api;
    opens com.example.customer.internal to mapper.framework;
}
~~~

Module `mapper.framework` can be authorized for deep lookup into the internal package when conditions hold. Other modules do not inherit that privilege.

### 6.2. A `MethodHandle` Is a Capability Once Lookup Succeeds

A validly created handle can be passed to other code and continue invoking its target; access permissions are not simply re-checked per consumer the way a fresh `Lookup.findVirtual` is.

This is how a cache can **leak privileges**:

1. Component A holds a private lookup and obtains a handle to a sensitive method.
2. A stores the handle in a global registry keyed only by `Class` and method name.
3. Component B holds only public authority yet fetches the same entry.
4. B receives the capability to invoke the private target through the handle A created.

`asType` does not drop a handle's privileges. Even when an adapter exposes signature `(Object)Object`, it still invokes the same target.

**Design rule:** A public cache must construct only shareable public handles. Private caches belong inside trusted components and must never hand privileged handles to untrusted callers.

### 6.3. `lookupModes` Is Not a Complete Authority Token

Never use `lookup.lookupModes()` alone as an authority key. Two `Lookup`s with identical mode bits can still differ in lookup class, module, protected receiver restrictions, and special-caller context.

If multiple trust domains must use caching, prefer **separating caches per owner/trust domain** and controlling capability-granting APIs. Never accept an arbitrary `Lookup` from a request and cache its results as a shared resource.

## 7. Fixed Members: `static final` Is the Simple Choice

When the target is known at coding time:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class FixedHandle {
    public static int twice(int value) {
        return value * 2;
    }

    private static final MethodHandle TWICE = findTwice();

    private static MethodHandle findTwice() {
        try {
            return MethodHandles.lookup().findStatic(
                    FixedHandle.class,
                    "twice",
                    MethodType.methodType(int.class, int.class));
        } catch (NoSuchMethodException | IllegalAccessException failure) {
            throw new ExceptionInInitializerError(failure);
        }
    }

    public static void main(String[] args) throws Throwable {
        int result = (int) TWICE.invokeExact(21);
        System.out.println(result);
    }
}
~~~

Output:

~~~text
42
~~~

Benefits: one-time lookup, stable target, and opportunities for the JIT to specialize the call site. However, a `static final MethodHandle` is not a Java compile-time constant; JIT optimizations depend on runtime and workload.

If the lookup is wrong, class initialization fails with `ExceptionInInitializerError`. This is clean fail-fast behavior with a startup trade-off. Never replace that error with `null` and let the program fail later with a contextless `NullPointerException`.

If you can invoke `twice(21)` directly without reflection or dynamic dispatch, an ordinary Java call is usually easier to maintain.

## 8. `ClassValue` for Members Dependent on Runtime `Class`

`ClassValue<T>` is the standard Java mechanism attaching a computed value per `Class<?>`. For mappers processing arbitrary classes:

~~~text
Class A -> ClassValue.get(A) -> handle A
Class B -> ClassValue.get(B) -> handle B
Class C -> ClassValue.get(C) -> handle C
~~~

`ClassValue` avoids forcing frameworks to maintain a strong-key global map `Map<Class<?>, ...>` for per-class lookups.

### 8.1. Example `ClassValueHandleDemo.java`

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Objects;

public final class ClassValueHandleDemo {
    public static final class Product {
        public String label() {
            return "Java Product";
        }
    }

    // Uses publicLookup only: cache grants no private privileges.
    private static final ClassValue<MethodHandle> LABELS =
            new ClassValue<>() {
                @Override
                protected MethodHandle computeValue(Class<?> type) {
                    try {
                        MethodHandle exact =
                                MethodHandles.publicLookup().findVirtual(
                                        type,
                                        "label",
                                        MethodType.methodType(String.class));

                        // From (Product)String to (Object)String.
                        return exact.asType(
                                MethodType.methodType(
                                        String.class, Object.class));
                    } catch (NoSuchMethodException
                             | IllegalAccessException failure) {
                        throw new IllegalArgumentException(
                                "No accessible public label() on "
                                        + type.getName(), failure);
                    }
                }
            };

    public static String label(Object target) throws Throwable {
        Objects.requireNonNull(target, "target");
        MethodHandle handle = LABELS.get(target.getClass());
        return (String) handle.invokeExact(target);
    }

    public static void main(String[] args) throws Throwable {
        Product product = new Product();

        System.out.println(label(product));
        System.out.println(label(product));

        MethodHandle a = LABELS.get(Product.class);
        MethodHandle b = LABELS.get(Product.class);
        System.out.println("sameCachedHandle=" + (a == b));
    }
}
~~~

Compile and run:

~~~shell
javac -encoding UTF-8 --release 18 -d out ClassValueHandleDemo.java
java -cp out ClassValueHandleDemo
~~~

Expected output:

~~~text
Java Product
Java Product
sameCachedHandle=true
~~~

This code has clear constraints: class and `label()` method must be `public`, visible to `publicLookup`, zero-argument, and return `String`. In a named module that does not `exports` the package, `publicLookup` may not access it even though the member is declared `public`.

### 8.2. `computeValue` Is Not "Exactly Once"

Under the `ClassValue` contract, two racing threads can execute `computeValue` multiple times for the same type, even though the cache ultimately retains a single corresponding value.

Therefore:

- Never put non-idempotent side effects inside `computeValue`.
- Do not treat compute invocations as an exact cache-miss counter.
- Avoid opening sockets, registering listeners, or allocating uncleaned resources.
- If `computeValue` throws an exception, `get` fails; a subsequent `get` may recompute.
- `ClassValue.remove(type)` allows explicit invalidation, yet does not terminate already-running invocations.

`ClassValue` partitions automatically by `Class`, **not by caller public/private authority**.

## 9. Caching Multiple Handles and Adapters for One Class

A class can have many members. You can store a `ConcurrentHashMap<Key, MethodHandle>` inside `ClassValue`:

~~~text
Class owner
  |
  v
ClassValue.get(owner)
  |
  +-- Key(name, declaredType, exposedType, kind)
  |        -> MethodHandle
  |
  +-- Key(...) -> MethodHandle
~~~

The example below supports only public virtual/static methods. The key includes member name, declared method type, adapter type, and kind. Owner and authority are fixed by the cache's scope.

### 9.1. `MethodHandleCacheDemo.java`

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.concurrent.ConcurrentHashMap;

public final class MethodHandleCacheDemo {

    public static final class Fixture {
        public int triple(int number) {
            return number * 3;
        }

        public static String surround(String text) {
            return "[" + text + "]";
        }
    }

    private enum Kind {
        VIRTUAL, STATIC
    }

    private record Key(
            String name,
            MethodType declaredType,
            MethodType exposedType,
            Kind kind) {}

    private static final ClassValue<ConcurrentHashMap<Key, MethodHandle>>
            PUBLIC_CACHE = new ClassValue<>() {
                @Override
                protected ConcurrentHashMap<Key, MethodHandle> computeValue(
                        Class<?> type) {
                    return new ConcurrentHashMap<>();
                }
            };

    private static MethodHandle cachedPublic(Class<?> owner, Key key) {
        return PUBLIC_CACHE.get(owner).computeIfAbsent(key, k -> {
            try {
                MethodHandles.Lookup lookup =
                        MethodHandles.publicLookup();

                MethodHandle target = switch (k.kind()) {
                    case STATIC -> lookup.findStatic(
                            owner, k.name(), k.declaredType());
                    case VIRTUAL -> lookup.findVirtual(
                            owner, k.name(), k.declaredType());
                };

                return target.asType(k.exposedType());

            } catch (NoSuchMethodException
                     | IllegalAccessException failure) {
                throw new IllegalArgumentException(
                        "Cannot resolve public " + k.kind()
                                + " method " + owner.getName()
                                + "." + k.name(), failure);
            }
        });
    }

    public static void main(String[] args) throws Throwable {
        Key virtualKey = new Key(
                "triple",
                MethodType.methodType(int.class, int.class),
                MethodType.methodType(
                        Integer.class, Object.class, Integer.class),
                Kind.VIRTUAL);

        MethodHandle virtual =
                cachedPublic(Fixture.class, virtualKey);

        // Target: (Fixture,int)int
        // Adapter: (Object,Integer)Integer
        Object receiver = new Fixture();
        Integer argument = Integer.valueOf(7);
        Integer result = (Integer)
                virtual.invokeExact(receiver, argument);

        System.out.println("virtual=" + result);
        System.out.println("cached="
                + (virtual == cachedPublic(Fixture.class, virtualKey)));

        Key staticKey = new Key(
                "surround",
                MethodType.methodType(String.class, String.class),
                MethodType.methodType(Object.class, Object.class),
                Kind.STATIC);

        MethodHandle staticHandle =
                cachedPublic(Fixture.class, staticKey);

        // Adapter: (Object)Object
        Object input = "vi";
        Object wrapped = (Object) staticHandle.invokeExact(input);
        System.out.println("static=" + wrapped);
    }
}
~~~

Compile and run:

~~~shell
javac -encoding UTF-8 --release 18 -d out MethodHandleCacheDemo.java
java -cp out MethodHandleCacheDemo
~~~

Expected output:

~~~text
virtual=21
cached=true
static=[vi]
~~~

**Why does this output make sense?**

- `findVirtual` finds `triple(int)`, producing type `(Fixture,int)int`.
- `asType` produces `(Object,Integer)Integer`: casts receiver, unboxes argument, boxes return.
- `findStatic` finds `surround(String)`, then adapts to `(Object)Object`.
- The same owner and key share the cached entry; identity comparison confirms returning the exact same object.
- If `exposedType` differs, the key differs and an adapter must be created under the new contract.

### 9.2. What Are the Limits of `ConcurrentHashMap`?

`computeIfAbsent` handles map entries atomically per key. The mapping function must be brief, avoid recursive updates back into the same map, and perform no heavy side effects.

If lookup throws an exception, no entry is stored for a valid `MethodHandle`. A later request can retry the lookup. Do not cache failures by default; in particular, `NoSuchMethodException` and `IllegalAccessException` must remain distinct.

The example uses `record` and switch expressions—syntax finalized before Java 18 and supported on modern JDKs.

## 10. Adapter Type Must Be a Key Dimension

One target can have multiple adapters:

~~~text
target: (Counter,int)int
             |
      +------+---------------------+
      |                            |
      v                            v
(Object,Integer)Integer       (Counter,int)Object
      |                            |
caller generic                 caller typed
~~~

`MethodHandle.asType` adapts parameters from adapter type to target type, and the return from target type to adapter type. For fixed-arity handles, parameter counts must match.

The resulting adapter can be constructed once per desired `MethodType` and reused with `invokeExact` under the exact descriptor.

### 10.1. One Target With Many Adapters

You can design a two-level structure:

~~~text
Class -> Map<MemberKey, target MethodHandle>
                        |
                        v
              Map<MethodType, adapted MethodHandle>
~~~

Separating two levels reuses the target lookup, at the cost of extra memory and concurrency complexity. If the number of adapters is small, a single map key combining member and desired type—as in section 9—is usually clearer.

### 10.2. Same `MethodType` Does Not Mean Same Adapter Semantics

When also using `bindTo`, `insertArguments`, `filterArguments`, `filterReturnValue`, `permuteArguments`, `asCollector`, or `asSpreader`, two adapters can share the **exact same type** while invoking different operations or holding different bound values.

Therefore, the key must include **adapter pipeline identity**, or the cache must live within a pipeline-fixed context. Never rely on `MethodType` alone to declare two adapters equivalent.

### 10.3. Adaptation Errors Differ From Invocation Errors

`asType` can throw `WrongMethodTypeException` when conversions or arity are incompatible. A validly constructed adapter can still throw `ClassCastException` or `NullPointerException` at invocation time due to a wrong runtime reference type or unboxing `null`.

Never cache a failed adapter as if it were usable, and never turn a conversion exception into `NoSuchMethodException` when member lookup already succeeded.

**Foundational conclusion:** Cache keys must represent the actual target, adapter type, and policy; caching makes sense only once privileges and lifetimes are clearly defined.

## 11. Never Mix Public Caches With Privileged Caches

A controllable architecture:

~~~text
PUBLIC CACHE
  - lookup source is always publicLookup()
  - fixed lookup policy, easy to audit
  - contains no privileged handles
  - API returns handles strictly within public capability scope

PRIVATE CACHE
  - owned by a trusted component/module
  - Lookup granted privileges within its own context
  - never exports private handles into public registries
  - cleaned up with owner lifetime
~~~

`privateLookupIn` can be used when the target module opens the appropriate package and the caller lookup holds sufficient privileges:

~~~java
MethodHandles.Lookup privateLookup =
        MethodHandles.privateLookupIn(
                targetClass,
                MethodHandles.lookup());
~~~

The snippet above is an excerpt, with no guarantee of success for arbitrary `targetClass`. When JPMS conditions are unmet, the API throws `IllegalAccessException`.

### 11.1. Why Not Cache by `lookupModes`?

`lookup.lookupModes()` is merely a mode bitmask. Two lookups with identical mode bits can still differ in lookup class, module, protected receiver restrictions, or special-caller context. A key like this is inadequate:

~~~java
String key = type.getName() + "|" + lookup.lookupModes();
~~~

It neither distinguishes `Class` objects across loaders nor fully identifies authority.

Instead, pin authority to **cache scope**: public caches use only `publicLookup()`; privileged caches live inside separate trusted components. Never accept an arbitrary `Lookup` from a request and share cached results across all callers.

### 11.2. `findSpecial` and Protected Receivers

`findSpecial` carries special invocation semantics tied to the special caller. For `protected` instance access in another package, the receiver can also be restricted by caller.

Hence a generic cache keyed solely by `(Class, name, MethodType)` can mix handles with differing semantics. If an application genuinely uses `findSpecial`, cache per caller/special-caller or isolate authority domains and write dedicated tests.

## 12. Cache Poisoning and Business Authorization

Distinguish **Java access control** from **business authorization**.

For example:

1. A trusted framework successfully looks up a private method on `Customer`.
2. The `MethodHandle` is cached in a privileged registry.
3. User A is authorized to invoke the operation, so the framework runs it.
4. User B is no longer authorized, yet code sees a cache hit and invokes the handle anyway.

At step 4, the bug is in application authorization. The JVM never checks whether User B holds business permission.

Rules:

- Never treat a cache hit as proof that a request is authorized.
- Authorize at every operation boundary when policy requires it.
- Never expose direct privileged handles to untrusted callers.
- Separate metadata caches from per-user/per-tenant authorization decisions.
- Policy changes must force business permissions to be re-evaluated rather than relying on stale caches.

### 12.1. `asType` Does Not Downgrade Privileges

~~~java
MethodHandle generic =
        privateHandle.asType(
                MethodType.methodType(Object.class, Object.class));
~~~

If the type adaptation is valid, the adapter still invokes the target authorized at lookup time. A `(Object)Object` signature neither makes a private method public nor strips the handle's capability.

To restrict behavior, design APIs carefully, control handle issuance, and authorize requests; never treat a type adapter as a security boundary.

## 13. Caches and Class-Loader Lifetimes

A global registry:

~~~java
static final Map<Class<?>, MethodHandle> GLOBAL =
        new ConcurrentHashMap<>();
~~~

can act as a strong-reference GC root inside a long-lived framework.

~~~text
Framework Class (long-lived loader)
       |
       v
  static global registry
       |
       +---- key: PluginClass
       |              |
       |              v
       |        PluginClassLoader
       |
       +---- value: MethodHandle -> PluginClass
~~~

When a plugin is uninstalled, the registry still retains the class and handle, preventing the class loader from being collected. This is a lifecycle and memory issue, not merely a cache hit/miss question.

### 13.1. `ClassValue` Helps, Yet Does Not Replace a Plugin Manager

`ClassValue` attaches metadata to `Class` and avoids needing a global strong-key map for truly per-class data. However, it does not:

- Stop threads, executors, callbacks, or network connections.
- Unregister listeners created by a plugin.
- Enforce per-request authorization policies.
- Force GC/class unloading to occur at a deterministic instant.
- Remove references from other registries retaining the plugin.

For unloadable plugins, you always need an application-layer lifecycle manager.

### 13.2. `ClassValue` Values Can Also Hold Cross-Loader References

If a `ClassValue` is attached to a long-lived framework class while its value retains a plugin's `MethodHandle`:

~~~text
Long-lived FrameworkClass
       |
       v
ClassValue value -> PluginMethodHandle
                       |
                       v
                 PluginClassLoader
~~~

then that value still keeps the plugin loader alive. Choose the **owner `Class`** and **value scope** to match data lifetimes; `ClassValue` is not an automatic fix for every cross-loader reference.

## 14. Why `WeakHashMap<Class, MethodHandle>` Is Not Enough

`WeakHashMap` uses weak keys yet holds values by strong references. If the `MethodHandle` value references the key class, it forms:

~~~text
Long-lived WeakHashMap
       |
       v
strong value MethodHandle
       |
       v
Class (which is also the weak key)
~~~

The `Class` remains strongly reachable via the value, so the key is never garbage collected as expected. Swapping `ConcurrentHashMap` for `WeakHashMap` mechanically creates a false sense of safety.

`ClassValue` is usually better suited for per-class metadata. For registries spanning multiple classes and plugins, analyze reference graphs, explicit eviction, strong/weak value strategies, and lifecycle policies.

### 14.1. Do Not Make Everything a Weak Reference

If handles are held via weak values while callers retain no strong references long enough, handles get collected and lookup/adapter work repeats needlessly. Some caches need strong references **while the owner stays alive** and explicit cleanup when the owner shuts down.

The goal is not "make everything weak," but **strong references with intentionally designed lifetimes**.

## 15. `MethodType` and Bound Values Can Retain Loaders Too

It is not only `Class<?>` in the map key that matters:

| Component | Can Retain References To |
|---|---|
| `MethodType` | Return and parameter `Class<?>` objects |
| Target `MethodHandle` | Declaring class and metadata |
| `bindTo(receiver)` | Receiver object and its class loader |
| `insertArguments` | All bound values |
| `filterArguments`/`filterReturnValue` | Converter handles and their classes |
| Registry lambdas/closures | Captured context, objects, and loaders |
| Cached exceptions | Causes, stack frames, and context depending on case |

Example:

~~~java
MethodHandle bound = virtualHandle.bindTo(pluginService);
~~~

If `bound` sits in a global registry, it can keep `pluginService` alive even after the plugin stops serving requests.

### 15.1. Choosing an Owner for Each Cache

| Scenario | Appropriate Owner / Cache | Cleanup Strategy |
|---|---|---|
| Single fixed application method | `static final MethodHandle` | Follows class lifetime |
| Pure metadata per runtime class | `ClassValue` | Follows class lifecycle / `remove` when warranted |
| Multiple members of a class | `ClassValue<Map<Key,Handle>>` | Bound entries appropriately |
| Generation-based schema | Per-schema registry | Drop registry when schema changes |
| Hot-reloaded plugin | Per-plugin context | Explicit stop/unregister/release |
| Per-request bound adapter | Request scope | Ends with request |
| Long-lived shared public registry | Map with eviction/policy | Invalidation and memory budget |

Never place an adapter holding a user or tenant receiver into a global static cache just because their callable signatures match.

## 16. When to Invalidate a Cache?

A cache must be refreshed when:

- An old plugin unloads and a new plugin loads in a different class loader.
- A schema or configuration selects a different method or converter.
- An adapter pipeline changes, even if `MethodType` stays the same.
- Application permissions or trust-domain mappings change.
- A new runtime-generated class replaces an older class.
- Tests need to isolate one JDK/module configuration from another.

With a new loader, the `Class` object is new; caches keyed by `Class` identity distinguish them automatically. With string-name-keyed caches, stale entries can be picked by mistake.

Within the same `Class`, if configuration changes, you must:

1. Include version/generation in the key.
2. Or swap out the registry instance.
3. Or explicitly remove/evict old entries under clear concurrency rules.

`ClassValue.remove(type)` removes the current `ClassValue` entry for that type; it does not clear other external maps or terminate invocations already holding an old handle.

### 16.1. Class Redefinition Is a Special Case

JVM instrumentation supports class redefinition/retransformation within certain limits. Never assume every cached handle necessarily keeps old code or updates seamlessly across every change. If a system relies on instrumentation, check the specification and JDK implementation and test directly on the target runtime.

## 17. Thread Safety and Avoiding Recursive Cache Computation

`MethodHandle` and `MethodType` are immutable by contract, making them safe to share across threads once properly constructed. Still, the cache structure itself must be thread-safe.

Mistakes to avoid:

- Concurrent access to an unguarded mutable `HashMap`.
- `computeIfAbsent` calling back into the same map/key inside its callback.
- `ClassValue.computeValue` performing non-idempotent side effects despite potentially running multiple times.
- Circular static initializers calling into another class and back.
- Storing per-request bound objects in a cached singleton.
- Swapping caches while in-flight requests hold old handles without a lifecycle policy.

### 17.1. Minimize Critical Sections

Once a `MethodHandle` is retrieved, invoke it outside cache management locks:

~~~text
lookup cache -> get MethodHandle -> release lock
                                 |
                                 v
                           invoke target
~~~

Targets can block on I/O or locks; holding a cache lock across invocation stalls the framework.

`ConcurrentHashMap.computeIfAbsent` has atomic per-entry semantics; callbacks should be short, avoid recursive map updates, and avoid heavy external side effects.

### 17.2. Multi-Threaded Testing

Have multiple tasks concurrently fetch the same owner/key. Verify no map corruption, no deadlocks, identical handle semantics, and no authority mix-ups.

Do not assert that `ClassValue.computeValue` runs strictly once. When measuring, separate factory execution counts from stored entry counts. Concurrency tests alone also **do not** prove class loaders can unload.

## 18. Should You Cache Failed Lookups?

Common errors:

- `NoSuchMethodException`: lookup could not find method/descriptor.
- `NoSuchFieldException`: matching field not found.
- `IllegalAccessException`: lookup not permitted.
- `WrongMethodTypeException`: adapter cannot be built.
- `ClassCastException`/`NullPointerException`: valid adapter, invalid runtime input.

Never collapse all of these into a single `"not found"` result.

If lookup under `publicLookup()` throws `IllegalAccessException`, that does not prove a private lookup must fail too. Any negative cache must be tied to the **privileges and lifetime** of the lookup context.

When negative misses are rare, the simplest choice is **not caching failures**. In the `computeIfAbsent` example, the callback throws an exception and the map stores nothing; subsequent requests can retry.

If metrics justify caching failures, ensure:

- Missing members are separated from inaccessible members.
- Bounded version/TTL/eviction policies.
- Error messages do not leak private member details.
- Exception objects and class-loader contexts are not retained indefinitely.
- Denials from one trust domain are never reused for another.

## 19. Performance: Measure Setup and Invocation Separately

JEP 416 notes opportunities for the JIT to optimize stable reflective objects. Yet it does not guarantee every `ClassValue` cache is faster than every instance field, map, or direct call.

| Component | Question to Measure |
|---|---|
| Member lookup | Does every request still call `findVirtual`/`findStatic`? |
| Adapter setup | Is `asType` called repeatedly? |
| Cache access | Is `ClassValue.get`/`Map.get` significant? |
| Invocation | Is `invokeExact` monomorphic or polymorphic? |
| Boxing/casts | Which conversions must the adapter perform? |
| Business target | Does the method perform I/O or heavy computation? |
| Memory | Does the cache grow entries per schema/plugin? |
| Unloading | Is the old loader collected when a plugin stops? |

### 19.1. Arithmetic Illustration

Suppose a request takes 20 ms and lookup/adaptation takes 0.2 ms. Eliminating that completely reduces total latency to 19.8 ms: only a **1%** reduction in this hypothetical example.

This is not a benchmark on any specific JDK. For a mapper traversing millions of properties, lookup share can be much larger; for network-bound apps, the gain may be negligible.

### 19.2. Benchmarking on a Real Runtime

Use JMH with warmup, forks, and iterations; compare direct calls, lookup-per-call, cached target, cached adapter, and cache-map access. Measure cold-start, throughput, allocations, GC, and memory/class-loader retention.

Record JDK vendor/version, VM flags, CPU, OS, framework version, and workload. Never use a handful of `System.nanoTime()` loops to extrapolate whole-application speedups.

## 20. Controlled Plugin Hot-Reload Workflow

A plugin system can manage each generation:

~~~text
Framework
   |
   +-- PluginContext generation=1
   |     +-- Loader1
   |     +-- Registry1
   |     +-- Handles / adapters1
   |
   +-- PluginContext generation=2
         +-- Loader2
         +-- Registry2
         +-- Handles / adapters2
~~~

When replacing a plugin:

1. Stop accepting new requests for the old context.
2. Drain or cancel in-flight invocations per policy.
3. Close executors, listeners, scheduled tasks, and network resources.
4. Remove the registry/context from long-lived framework structures.
5. Release references to `Class`, `MethodType`, `MethodHandle`, and bound receivers.
6. Give GC a chance to collect the old loader.
7. Use a heap profiler or reference-graph inspector if memory grows across reloads.

Never assert that GC must run within a fixed number of milliseconds; class unloading has no deterministic deadline in ordinary application APIs.

## 21. Correctness and Security Test Plan

### 21.1. Testing Lookup and Adaptation

Create a fixture class with `static String title(String)`, `int add(int)`, overload `int add(int,int)`, a constructor taking `int`, and field `int score`.

Verify:

1. `findVirtual` input descriptor excludes receiver; resulting handle includes receiver.
2. `findStatic` has no receiver.
3. `findConstructor` takes a `void`-returning descriptor; resulting handle returns the instance.
4. Cache never mixes overloads, getters/setters, or static/virtual methods.
5. Two distinct exposed `MethodType`s do not collide on the same entry.
6. `invokeExact` enforces exact call-site types.
7. Invalid `asType` throws `WrongMethodTypeException`.
8. Invalid runtime cast/unboxing throws the corresponding runtime exception.

### 21.2. Testing JPMS and Authority

Create two named modules: one with a public exported package and an internal package opened only to a trusted framework.

Verify the public cache never returns private handles, private lookup succeeds only when authorized, and untrusted callers cannot pull capabilities from another cache.

Change business permissions between two requests to verify the framework still authorizes despite a cached handle.

### 21.3. Testing Two Defining Loaders

Use two class loaders that **actually define separate classes** with the same binary name—not two initiating loaders delegating to one shared definition.

Compare `Class` identity, handle types, cache results, and verify cleanup. Do not assert exact GC timing.

### 21.4. Testing Thread Safety

Have multiple threads access the same entry concurrently; verify no deadlocks, no recursive map updates, and no cross-user data leaks. Passing a map race test alone is not proof that class loaders do not leak.

## 22. Quick Diagnostic Table

| Symptom | Likely Cause | What to Check |
|---|---|---|
| `WrongMethodTypeException` | Adapter/call-site type mismatch | Print `handle.type()` and expected descriptor |
| `ClassCastException` between same-named classes | Class identity from different loader | Compare `Class<?>` and defining loaders |
| `NoSuchMethodException` | Wrong overload, declared descriptor, or kind | Inspect `MethodType` passed to lookup |
| `IllegalAccessException` | Lookup/module denies access | Check lookup class, `exports`/`opens` |
| Private handle leaked via public API | Registry mixes trust domains | Separate public and private caches |
| Wrong plugin version invoked | String-name key or missing generation | Use `Class` identity and invalidation |
| Class loader fails to unload | Global refs, bound receivers, or callbacks | Heap / reference graph |
| Memory grows after reloads | Cache lacks owner or eviction | Per-plugin context registry |
| Repeated lookup errors | `computeIfAbsent` throws and stores nothing | Log cause; consider failure policy |
| Initialization deadlock | Recursive lookup or class-init cycle | Minimize side effects in callbacks |
| Adapter has right type yet wrong result | Key lacks filter/bound identity | Include pipeline context |
| High cache hit rate yet little latency change | Lookup is a tiny fraction of total time | End-to-end benchmark/profiler |

## 23. Common Misconceptions

| Misconception | Actual Rule |
|---|---|
| Class name suffices as key | Class identity depends on defining loader |
| Method name is the whole key | Requires descriptor, operation kind, and adapter |
| `findVirtual` input descriptor includes receiver | Receiver sits in the resulting handle |
| `findConstructor` resulting handle returns `void` | Input descriptor returns `void`; handle returns instance |
| `ClassValue` separates caller privileges automatically | Values are keyed by `Class`; authority needs separate scope |
| Caching a private handle re-checks permissions on every invoke | A handle is an already-authorized capability |
| `lookupModes` suffices to identify all authority | Lookup class, module, and special caller matter too |
| `static final Map` makes entries immutable | Only the field reference is `final` |
| `WeakHashMap<Class,MethodHandle>` always unloads | Strong values can keep the key `Class` alive |
| `ClassValue.computeValue` always runs exactly once | Concurrency may invoke it multiple times |
| Adapter keys need only `MethodType` | Target and bound/filter semantics matter too |
| Business authorization is unnecessary after a cache hit | Users/requests still require authorization |
| Unloading a plugin means only clearing one cache | Threads, callbacks, and other registries may hold refs |
| JEP 416 delivers a fixed speedup ratio | Must measure on actual runtime and workload |
| `asType` bypasses JPMS permissions | Adapters grant no new lookup privileges |

## 24. Practice Exercises

### Exercise 1 — Complete Cache Key

Two classes share a binary name across different loaders, with two overloads `read(int)` and `read(String)` and two adapter types.

**Criteria:** Key never mixes `Class` identity, overloads, kind, exposed type, or authority.

### Exercise 2 — Running `ClassValueHandleDemo`

Use the code from section 8, compile, and test with two distinct target classes.

**Criteria:** Each `Class` gets its own entry; `(Object)String` adapter works with `invokeExact`.

### Exercise 3 — Extending `MethodHandleCacheDemo`

Add a static overload or change a key's `exposedType`.

**Criteria:** Cache never returns an old adapter with the wrong descriptor.

### Exercise 4 — Public and Privileged Caches

Create a module opening an internal package only to one trusted module; test public lookup vs. private lookup.

**Criteria:** No private handles leak into shared public registries.

### Exercise 5 — Class-Loader Retention

Sketch the reference graph of a plugin system and its lifecycle cleanup procedure.

**Criteria:** Covers `Class`, `MethodType`, `MethodHandle`, bound values, listeners, and threads.

### Exercise 6 — Choosing the Right Cache

Contrast three cases: fixed member, mapper over dynamic classes, and hot-reloaded plugins.

**Criteria:** Justify choosing `static final`, `ClassValue`, and per-plugin registries rather than one pattern for all cases.

### Exercise 7 — Benchmarking

Use JMH to compare lookup-per-call, cached target, cached adapter, and direct calls on the same target and workload.

**Criteria:** Report JDK, warmup, forks, and allocations; never extrapolate whole-system performance from one ns/op number.

## 25. Production Readiness Checklist

- [ ] Key on `Class<?>` identity, not just string class names.
- [ ] Key includes member name, declared descriptor, and operation kind.
- [ ] Key includes desired adapter `MethodType` when needed.
- [ ] Bound/filter adapters carry pipeline identity or dedicated cache scope.
- [ ] Public and private caches have clear authority boundaries.
- [ ] Never use `lookupModes()` alone as an authority key.
- [ ] Never return privileged handles to untrusted callers.
- [ ] Still perform business authorization per request.
- [ ] Use `static final` for appropriate fixed targets.
- [ ] Use `ClassValue` for genuinely per-class metadata.
- [ ] Do not rely on `WeakHashMap` while ignoring strong value references.
- [ ] Inspect cross-loader references in `MethodType` and adapters.
- [ ] Invalidate when plugins, schemas, or policies change.
- [ ] Clean up registries, listeners, executors, and bound objects.
- [ ] Ensure mapping functions are thread-safe, non-recursive, and non-blocking.
- [ ] Do not assume `ClassValue.computeValue` runs once.
- [ ] Distinguish missing members from access denials.
- [ ] Scope and expire negative caches if used.
- [ ] Test overloads, static/virtual methods, constructors, and adapter types.
- [ ] Test JPMS permissions and two defining class loaders.
- [ ] Measure lookup, adaptation, invocation, and memory separately when optimizing.
- [ ] Avoid reflection internals or legacy techniques.

## 26. Official References

1. [MethodHandles.Lookup — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): lookup kinds, caller authority, `findVirtual`, `findStatic`, `findConstructor`, `findSpecial`.
2. [MethodHandles — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html): `publicLookup()`, `privateLookupIn()`, adapter combinators.
3. [MethodHandle — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): `asType`, `type()`, `invokeExact`, and bound handles.
4. [MethodType — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodType.html): method descriptors and type identity.
5. [ClassValue — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassValue.html): per-Class values, concurrent computation, and `remove`.
6. [Class — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html): `getClassLoader()` and runtime Class.
7. [ConcurrentHashMap — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): `computeIfAbsent`.
8. [WeakHashMap — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/WeakHashMap.html): weak keys, strong value reference caution.
9. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context, does not alter `MethodHandle` permissions.
10. [Java Virtual Machine Specification §5](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-5.html): class loading and initialization.
11. [JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): benchmarking with warmup/forks and statistics.

**Target Outcome:** You can design `MethodHandle`/adapter caches keyed by `Class` identity, signature, lookup kind, and privileges; select `static final`, `ClassValue`, or per-plugin registries appropriately by lifecycle; identify references keeping class loaders alive; and never trade away security or correctness just to boost cache hits. These principles remain applicable on modern JDKs.
