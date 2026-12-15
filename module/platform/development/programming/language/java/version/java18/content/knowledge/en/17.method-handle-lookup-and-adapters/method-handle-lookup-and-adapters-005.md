# unreflect() and unreflectConstructor(): Converting Reflection Metadata Into Properly Privileged Handles

## 1. Goal: From Metadata to Typed Invocation

In Java, the reflection API allows discovering class members:

- `java.lang.reflect.Method` describes a method.
- `java.lang.reflect.Constructor` describes a constructor.
- `java.lang.invoke.MethodHandle` represents a typed invocation capability defined by a `MethodType`.

Two methods on `MethodHandles.Lookup` bridge these APIs:

```java
MethodHandle methodHandle = lookup.unreflect(method);
MethodHandle constructorHandle = lookup.unreflectConstructor(constructor);
```

This is a **Lookup and Adapters** topic in module `JAVA_VERSION_JAVA18`: learning how to verify the Reflection and MethodHandle contract using APIs still supported on modern JDKs. Java 18 moved Core Reflection onto a method-handle-based implementation (JEP 416), yet the contracts around **caller privileges**, **handle types**, and **invocation exceptions** are things an application must understand independently of JVM implementation details.

Distinguish three questions:

1. **Was the metadata found?** `Class.getDeclaredMethod(...)` can return a `Method` for a `private` method.
2. **Is creating a handle permitted?** `Lookup.unreflect(...)` evaluates access permissions based on the lookup and the access-check-suppression state of the `Method` object.
3. **Is it invoked with the right types and target object?** `invokeExact(...)` requires the call-site signature to match `handle.type()`.

**Important point:** `unreflect(...)` does not automatically grant privileges to metadata. If access permissions are not yet met, converting metadata into a handle can fail right at handle creation with `IllegalAccessException`.

## 2. The Two APIs and the Handle Types They Produce

| API | Input | Output Handle Type | Example |
|---|---|---|---|
| `lookup.unreflect(method)` | An already-obtained `Method` | Static method: keeps parameter list; instance method: prepends receiver as first parameter | `Greeter.hello(int):String` → `(Greeter,int)String` |
| `lookup.unreflectConstructor(constructor)` | An already-obtained `Constructor<?>` | Keeps constructor parameter list, returns an instance of the declaring class | `new Greeter(String)` → `(String)Greeter` |

For a `static` method:

```java
// Example Method describing: public static long twice(long n)
MethodHandle mh = lookup.unreflect(method);
System.out.println(mh.type()); // (long)long
```

There is no receiver, because this is a static method.

For an instance method:

```java
// Example Method describing: public String hello(int count)
MethodHandle mh = lookup.unreflect(method);
System.out.println(mh.type()); // (Greeter,int)String
```

The handle's first parameter is `Greeter`, serving as the receiver. By contrast, the Reflection API accepts the receiver as a separate argument to `Method.invoke(receiver, args...)`.

For a constructor:

```java
// Example Constructor describing: public Greeter(String greeting)
MethodHandle ctor = lookup.unreflectConstructor(constructor);
System.out.println(ctor.type()); // (String)Greeter
```

A constructor handle **does not take an existing receiver**; it allocates and initializes a new object on each invocation. In `Constructor`, a constructor has no declared return type like an ordinary method; the returned `MethodHandle`, however, **does** have the constructed class as its return type.

### Differences From `findVirtual()` and `findConstructor()`

There are two paths to create a handle:

```text
Path A: Already have Method / Constructor
Class.getMethod(...) / Class.getConstructor(...)
                   |
                   v
       Lookup.unreflect(...)
       Lookup.unreflectConstructor(...)
                   |
                   v
             MethodHandle

Path B: Know class, name, and MethodType upfront
Lookup.findVirtual(refc, name, methodType)
Lookup.findConstructor(refc, methodType)
                   |
                   v
             MethodHandle
```

- `unreflect(Method)` takes an already-selected `Method` object; there is no need to repeat the method name or parameter type list in a new `MethodType`.
- `unreflectConstructor(Constructor<?>)` takes an already-selected `Constructor`; there is no need to pass a `MethodType` returning `void` as with `findConstructor(...)`.
- `findConstructor(...)` **requires** the input `MethodType`'s return type to be `void`; the returned handle still has the target class as its return type. With `unreflectConstructor(...)`, `Constructor<?>` directly supplies the already-resolved signature.

When a framework has scanned annotations and already holds reflection objects, `unreflect` and `unreflectConstructor` are the natural way to transition to a typed invocation model. If you do not yet have metadata and already know the exact name and signature, `find...` methods can eliminate a preparation step at the application level; measure on your actual workload if performance is the deciding factor.

## 3. Runnable Example: Public Methods and Constructors

Save the following code in `UnreflectDemo.java`. It runs on modern JDKs with no external dependencies:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

public final class UnreflectDemo {
    public static final class Greeter {
        private final String greeting;

        public Greeter(String greeting) {
            this.greeting = greeting;
        }

        public String hello(int repeat) {
            return greeting.repeat(repeat);
        }

        public static int twice(int value) {
            return value * 2;
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // Step 1: look up metadata for public members.
        Constructor<Greeter> reflectionCtor =
                Greeter.class.getConstructor(String.class);
        Method reflectionHello =
                Greeter.class.getMethod("hello", int.class);
        Method reflectionTwice =
                Greeter.class.getMethod("twice", int.class);

        // Step 2: use a privileged Lookup to create handles.
        MethodHandle ctor = lookup.unreflectConstructor(reflectionCtor);
        MethodHandle hello = lookup.unreflect(reflectionHello);
        MethodHandle twice = lookup.unreflect(reflectionTwice);

        System.out.println(ctor.type());   // (String)Greeter
        System.out.println(hello.type());  // (Greeter,int)String
        System.out.println(twice.type());  // (int)int

        // Step 3: invoke matching each handle's exact signature.
        Greeter greeter = (Greeter) ctor.invokeExact("Hi ");
        String message = (String) hello.invokeExact(greeter, 2);
        int doubled = (int) twice.invokeExact(21);

        System.out.println(message);
        System.out.println(doubled);

        // Step 4: an adapter with a more generic type.
        MethodType genericType = MethodType.methodType(
                Object.class, Object.class, Object.class);

        MethodHandle genericHello = hello.asType(genericType);
        Object genericResult = (Object) genericHello.invokeExact(
                (Object) greeter, (Object) Integer.valueOf(2));

        System.out.println(genericHello.type());
        System.out.println(genericResult);
    }
}
```

Expected output:

```text
(String)Greeter
(Greeter,int)String
(int)int
Hi Hi 
42
(Object,Object)Object
Hi Hi 
```

The `asType(...)` section illustrates an **adapter**, without altering the target method. Because the original handle takes `(Greeter,int)` and returns `String`, the `(Object,Object)Object` adapter must check/cast the receiver to `Greeter`, unbox `Integer` to `int`, and return `String` under reference type `Object`. An adapter can introduce type-conversion overhead; create and cache it if it is reused many times.

The lines `(Greeter) ctor.invokeExact(...)`, `(String) hello.invokeExact(...)`, and `(int) twice.invokeExact(...)` also matter: `invokeExact` checks the **return type at the call site**, not only the passed-in arguments.

## 4. Having Metadata Does Not Guarantee Permission to Create a Handle

A common misconception is: "`getDeclaredMethod(...)` retrieved a `private` `Method`, so `unreflect(...)` will definitely create a handle." In reality, **discovery** and **access** are separate steps.

```text
getDeclaredMethod / getDeclaredConstructor
             │
             ▼
       Metadata found
             │
             ▼
        unreflect / unreflectConstructor
             │
      ┌──────┴─────────┐
      │                │
      ▼                ▼
Valid privileges  Insufficient privileges
      │                │
      ▼                ▼
  MethodHandle     IllegalAccessException
```

### What Can `Lookup` Do?

`MethodHandles.lookup()` creates a `Lookup` bound to the **calling class**, carrying its corresponding access capabilities. It does not automatically hold privileges over every `private` member of every class.

`MethodHandles.publicLookup()` has a more limited scope, suitable for public types and members accessible under appropriate module conditions.

You can use `MethodHandles.privateLookupIn(targetClass, callerLookup)` to request a lookup with deep access rights for a target class, **if** the caller lookup has sufficient capabilities and access/module conditions allow it. Across different named modules, the target package must normally be `opens` to the caller's module. This is a deliberate control mechanism, not an automatic way to bypass JPMS.

### The Metadata Access-Override Flag

`Method` and `Constructor` extend `AccessibleObject`. An **access override** state can be requested via `trySetAccessible()` or `setAccessible(true)`. For `unreflect(...)` and `unreflectConstructor(...)`, once access override has been validly enabled on that specific metadata object, the member's access check via `Lookup` can be bypassed according to the API contract.

However:

- `trySetAccessible()` **can return `false`**; enabling the flag must satisfy package/module boundaries.
- `setAccessible(true)` **can throw `InaccessibleObjectException`** if enabling deep access is not allowed.
- Obtaining the metadata **does not** implicitly enable this flag.
- Successfully enabling access override does not bypass type requirements when invoking the handle, nor does it suppress exceptions thrown by the target code.

Accordingly, the two valid paths are normally **a `Lookup` with sufficient privileges from the outset** or **metadata permitted to enable access override**. Do not design applications assuming every private member can always be opened via reflection.

## 5. Permission Example: Two Independent Top-Level Classes

To test the `private` case cleanly, use two **top-level** classes in the same file `AccessToHandleDemo.java`. Do not declare `SecretBox` as a nested class inside `AccessToHandleDemo`, because **nestmates** in modern Java can access each other's private members under special rules.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

public final class AccessToHandleDemo {
    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // Metadata lookup succeeds, even though the members are private.
        Method secret = SecretBox.class.getDeclaredMethod("message");
        Constructor<SecretBox> hiddenCtor =
                SecretBox.class.getDeclaredConstructor(String.class);

        try {
            lookup.unreflect(secret);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("Method: access denied");
        }

        try {
            lookup.unreflectConstructor(hiddenCtor);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("Constructor: access denied");
        }

        // In this classpath / unnamed module example,
        // same module allows attempting to enable deep access.
        boolean methodOpened = secret.trySetAccessible();
        boolean ctorOpened = hiddenCtor.trySetAccessible();

        System.out.println(methodOpened);
        System.out.println(ctorOpened);

        if (methodOpened && ctorOpened) {
            MethodHandle create = lookup.unreflectConstructor(hiddenCtor);
            MethodHandle reveal = lookup.unreflect(secret);

            System.out.println(create.type());  // (String)SecretBox
            System.out.println(reveal.type());  // (SecretBox)String

            SecretBox box = (SecretBox) create.invokeExact("safe");
            String message = (String) reveal.invokeExact(box);

            System.out.println(message);
        }
    }
}

// Separate top-level class, not a nestmate of AccessToHandleDemo.
class SecretBox {
    private final String value;

    private SecretBox(String value) {
        this.value = value;
    }

    private String message() {
        return "value=" + value;
    }
}
```

Expected output in a standard classpath environment:

```text
Method: access denied
Constructor: access denied
true
true
(String)SecretBox
(SecretBox)String
value=safe
```

At the initial step, metadata for `Method` and `Constructor` was obtained, yet the `Lookup` belonging to top-level class `AccessToHandleDemo` lacked private access to `SecretBox`, so converting them to handles was denied.

After `trySetAccessible()` succeeds in the example environment, `Lookup.unreflect(...)` and `Lookup.unreflectConstructor(...)` can create the handles. That is the **result of validly granted access**, not a bypass of Java's protection.

**Do not carry this assumption verbatim into named modules.** If the target class belongs to another named module whose package is not opened to the caller, `trySetAccessible()` can return `false` and handle creation must still be handled as insufficient privilege.

### Using `privateLookupIn(...)` When Designing Intentional Privileges

To work with private members purely through the MethodHandle API from the start, you can obtain an appropriate lookup:

```java
MethodHandles.Lookup caller = MethodHandles.lookup();
MethodHandles.Lookup privateLookup =
        MethodHandles.privateLookupIn(SecretBox.class, caller);

MethodHandle create = privateLookup.findConstructor(
        SecretBox.class,
        java.lang.invoke.MethodType.methodType(void.class, String.class));
```

This snippet assumes the caller has privileges to create `privateLookup` (as when both classes are in the same unnamed module in the example). When looking up with `findConstructor`, the request uses return type `void`, while the returned handle has type `(String)SecretBox`.

If you already hold `Constructor<SecretBox>`, you can also call:

```java
MethodHandle create = privateLookup.unreflectConstructor(hiddenCtor);
```

Across distinct named modules, you must verify `opens` conditions and lookup capabilities; `privateLookupIn(...)` can throw `IllegalAccessException`. In production code, when deep access is unnecessary, a public factory or public constructor usually provides a clearer contract.

## 6. `exports` and `opens` in Named Modules

Java Platform Module System (JPMS) boundaries affect both Reflection and MethodHandle. For a `public` member on a `public` type:

- `exports some.package` allows modules reading this module to access the package's public API under Java rules.
- `opens some.package` permits **deep reflection** into the package under deep-access rules, yet is not equivalent to exporting the public API for compile-time imports.

Suppose module `example.model` contains public class `example.model.api.Account` with `public String id()` and `private Account(String)`. Module `example.bridge` is the caller.

| Package Declaration in `example.model` | `unreflect` Public Method With Valid Lookup in Another Module | Private Constructor From Another Module |
|---|---|---|
| `exports example.model.api;` | Can create handle if public access conditions are met | `getDeclaredConstructor` can fetch metadata; deep access is not granted by default |
| `opens example.model.api to example.bridge;` | Depends on privileges and how caller accesses the type; `opens` is not `exports` for imports | Can try `trySetAccessible` / `privateLookupIn` if conditions hold |
| Both `exports` and `opens` to caller | Public API is accessible | Valid deep reflection can be used |
| Neither `exports` nor `opens` to caller | No normal access from outside | Cannot enable deep access on its own |

Example of a target module granting controlled public and private access to a framework:

```java
module example.model {
    exports example.model.api;
    opens example.model.api to example.bridge;
}
```

Calling module:

```java
module example.bridge {
    requires example.model;
}
```

Other conditions (module reads, target class, original lookup privileges, and access-override state) must still be satisfied. Do not simply see `public` or a successful `getDeclared...` call and assume `unreflect` is always allowed.

**Design tip:** open only the specific package to the specific module needing reflection (`opens ... to ...`) when the application genuinely requires deep access. Avoid depending on JDK-internal packages or requiring entire modules to be opened as a normal operating condition.

## 7. `MethodHandle` Retains Method Execution Semantics

Once a valid handle is created, invocation behavior also depends on the member kind:

| Reflected Member | Handle Type | Execution Behavior |
|---|---|---|
| Normal overridable instance method | `(DeclaringClass,args...)Result` | Receiver as first parameter; virtual dispatch according to runtime object type |
| `final` instance method | `(DeclaringClass,args...)Result` | No overrides to dispatch among |
| `static` method | `(args...)Result` | No receiver |
| Constructor | `(args...)DeclaringClass` | Allocates and initializes a new object |
| Validly accessed private method | `(DeclaringClass,args...)Result` | Private methods do not participate in ordinary overriding |

### Verifying Virtual Dispatch

```java
public static class Parent {
    public String kind() { return "parent"; }
}

public static class Child extends Parent {
    @Override
    public String kind() { return "child"; }
}
```

Assume both classes reside in a valid test class with necessary imports. Invocation code:

```java
Method m = Parent.class.getMethod("kind");
MethodHandle mh = MethodHandles.lookup().unreflect(m);

Parent receiver = new Child();
String result = (String) mh.invokeExact(receiver);
System.out.println(result); // child
```

`m.getDeclaringClass()` is still `Parent.class`, yet the handle of an overridable instance method selects `Child.kind()` based on the actual receiver. `unreflect` is not the default way to force-call the superclass body like `super.kind()`; when special invocation semantics are required, you must study `Lookup.unreflectSpecial(...)` and its specific privilege rules.

### Notes on Arguments and Types for `invokeExact`

`invokeExact(...)` demands that **call-site types** match `handle.type()`. For a handle `(Greeter,int)String`, these two differ:

```java
String ok = (String) hello.invokeExact(greeter, 2);

// Wrong if the expression forces return type Object at the call site.
Object wrong = (Object) hello.invokeExact(greeter, 2);
```

How to receive it into an `Object` while preserving the original call-site type:

```java
Object okAsObject = (Object) (String) hello.invokeExact(greeter, 2);
```

Or explicitly build an adapter with `asType(...)` as in section 3. Using `invoke(...)` can also apply valid conversions under MethodHandle rules. Do not assume `MethodHandle` automatically converts arbitrary input types the way `Method.invoke(Object,Object...)` does.

## 8. Exceptions: Lookup Failures vs. Invocation Failures

| Timing | Exception / Result | Explanation |
|---|---|---|
| Finding metadata | `NoSuchMethodException` | No method/constructor with matching name and parameter types |
| `unreflect(...)` / `unreflectConstructor(...)` | `IllegalAccessException` | Lookup or access-override state does not allow accessing the member |
| `privateLookupIn(...)` | `IllegalAccessException` | Deep access conditions—including module boundaries—are not satisfied |
| `trySetAccessible()` | `false` | Unable to enable access-check suppression under current conditions |
| `setAccessible(true)` | `InaccessibleObjectException` | Enabling access override was denied |
| `invokeExact(...)` | `WrongMethodTypeException` | Call-site signature does not match the handle's type |
| `invoke(...)` / adapter | `WrongMethodTypeException`, `ClassCastException`, or appropriate conversion error | Requested type cannot be converted or actual runtime value is invalid |
| Running target code | Exception thrown by method/constructor | MethodHandle typically propagates the original exception directly |

Distinguishing how target-thrown exceptions are handled:

```java
public static class Task {
    public void execute() {
        throw new IllegalStateException("failed");
    }
}
```

With reflection, `Method.invoke(...)` **wraps** the target's exception in `InvocationTargetException`. With `MethodHandle.invokeExact(...)`, the `IllegalStateException` thrown by the target is typically propagated directly:

```java
Method m = Task.class.getMethod("execute");
MethodHandle mh = MethodHandles.lookup().unreflect(m);

try {
    mh.invokeExact(new Task()); // handle has type (Task)void
} catch (IllegalStateException expected) {
    System.out.println(expected.getMessage()); // failed
}
```

This snippet is placed in an appropriate `Throwable`-handling context with an accessible `Task` class. This difference matters when migrating a framework from `Method.invoke(...)` to MethodHandles: review exception classification and wrapping branches to stay compatible with application APIs.

## 9. Caching Handles and Adapters Without Breaking the Permission Contract

After converting a `Method` or `Constructor` into a valid handle, frameworks often cache the handle in a mapping for reuse. A sound workflow:

1. Discover metadata by name, signature, or annotation.
2. Determine the access mechanism: public member, sufficiently privileged lookup, or validly granted access override.
3. Create the `MethodHandle` via `unreflect` / `unreflectConstructor`.
4. If the framework needs a generic type, create `asType(...)` once and store it in the same mapping.
5. Verify `handle.type()` and error branches before deploying.
6. Reuse the handle on the hot path instead of repeating metadata lookup and adapter setup per request.

Example of a class holding a public handle:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Method;

public final class Invoker {
    private final MethodHandle call;

    public Invoker(Class<?> serviceType) throws ReflectiveOperationException {
        Method method = serviceType.getMethod("run", String.class);
        call = MethodHandles.publicLookup().unreflect(method);
    }

    public Object invoke(Object service, String input) throws Throwable {
        // invoke(...) allows converting an Object receiver to
        // the declaring class when compatible at runtime.
        return call.invoke(service, input);
    }
}
```

This example requires `serviceType` to be a public type with a `public` `run(String)` method accessible from `publicLookup()`; not every class or package meets those conditions. When `invoke(...)` targets a `void`-returning method, the framework API must define a policy for handling the result rather than assuming every method returns an object.

With respect to privileges, a successfully created handle represents an **invocable capability**. Do not expose handles accessing private members freely to untrusted software; safeguarding `MethodHandle` instances is part of trust-boundary design.

Regarding performance, JEP 416 does not guarantee that `MethodHandle` is always faster than Reflection on every JDK and in every scenario. When comparing, separate the costs of metadata lookup, access checks, adapter creation, and target execution, and run proper benchmarks on the target JDK. Avoid drawing conclusions from a single isolated call's timing.

## 10. Contract Verification Cases

Verify at least the following cases:

| Test Case | Action | Expected Result |
|---|---|---|
| Public instance method | `unreflect(Greeter.hello(int))` | `handle.type()` equals `(Greeter,int)String` |
| Public static method | `unreflect(Greeter.twice(int))` | `handle.type()` equals `(int)int`, no receiver |
| Public constructor | `unreflectConstructor(Greeter(String))` | `handle.type()` equals `(String)Greeter` |
| Exact invocation | `hello.invokeExact(greeter, 2)` with `String` return cast | Returns expected string |
| Generic adapter | `hello.asType((Object,Object)Object)` | Valid `Object` inputs are converted properly |
| Private metadata | `getDeclaredMethod(...)` | Still returns `Method` if the member exists |
| Under-privileged lookup | `unreflect(privateMethod)` without access override | `IllegalAccessException` |
| Valid access override | `trySetAccessible()` then `unreflect(...)` | Can create handle in permitted environments |
| Unopened module | Attempt deep reflection into private member of another module without `opens` | Cannot self-grant privilege via reflection |
| Wrong call-site type | `invokeExact(...)` with mismatched return type | `WrongMethodTypeException` |
| Target throws error | Invoke handle whose target throws `IllegalStateException` | Original exception propagates to caller |

When testing named modules, document the caller/target module names, whether packages have `exports` or `opens`, which lookup is used, and the metadata's access-override state. Classpath results are not proof for all JPMS configurations.

### Self-Check Questions

1. Why can `getDeclaredMethod("secret")` succeed while `lookup.unreflect(method)` still throws `IllegalAccessException`?
2. How does a `MethodHandle` type created from an instance method differ from that of a static method? Where does the receiver sit?
3. Why does `unreflectConstructor(constructor)` return a handle whose return type is the created class even though constructors declare no return type?
4. How do `trySetAccessible()` and `privateLookupIn(...)` address permission issues, and how can named modules block both mechanisms?
5. When migrating from `Method.invoke(...)` to `MethodHandle.invokeExact(...)`, how do exceptions thrown by the target change?
6. When should you cache a `MethodHandle` and adapter instead of recreating them on every request?

**Key Takeaways:** `Lookup.unreflect(Method)` and `Lookup.unreflectConstructor(Constructor)` convert Reflection metadata into strongly typed `MethodHandle` instances. **Finding metadata does not automatically grant access privileges.** Verify `Lookup` privileges or valid access override, check `handle.type()`, and only then invoke or build adapters. This is the contract to maintain on modern JDKs.
