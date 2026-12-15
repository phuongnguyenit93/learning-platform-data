# IllegalAccessException and NoSuchMethodException: Distinguishing Permissions, Signatures, and Missing Members

> **Scope:** Chapter **Lookup and Adapters**, module `JAVA_VERSION_JAVA18`. The `java.lang.invoke.MethodHandles.Lookup`, `MethodType`, and `MethodHandle` APIs remain active on modern JDKs. This lesson focuses on classifying `NoSuchMethodException` and `IllegalAccessException` when **creating a method handle**, and separating them from `WrongMethodTypeException` or target-code errors when **invoking a handle**. Java 18 introduced JEP 416 reimplementing core reflection on top of method handles; that is an internal change that does not alter the public API contract. Use only current knowledge and APIs, avoiding internal classes or legacy mechanisms.

## 1. Core Question: Member Not Found or Not Permitted to Use the Member?

Suppose an application wants to obtain a handle to a method:

~~~java
MethodHandles.Lookup lookup = MethodHandles.publicLookup();

MethodHandle handle = lookup.findVirtual(
        Service.class,
        "process",
        MethodType.methodType(String.class, String.class));
~~~

There are two independent questions:

1. **Right member?** Does `Service` have an instance method named `process` with the matching signature?
2. **Does the lookup have access?** Are the declaring class, the member itself, and the types in the signature accessible to that `Lookup`?

If the name or signature does not exist, the API can throw **`NoSuchMethodException`**. If the member exists yet the access request is invalid, the API can throw **`IllegalAccessException`**.

According to the `MethodHandles.Lookup` Javadoc, access checks occur primarily **when creating the handle**, and are not re-performed as general access checks on every handle invocation. Thus, succeeding in creating a handle normally means the lookup held permission to create the corresponding capability.

~~~text
Request: refc + name + MethodType + lookup kind
                    │
                    ▼
           MethodHandles.Lookup
                    │
          ┌─────────┼─────────────┐
          │         │             │
   Member not    Member exists  Member exists and
   found for     but lacks      privileges are
   signature     rights/kind    sufficient
          │         │             │
          ▼         ▼             ▼
NoSuchMethod-  IllegalAccess-   MethodHandle
Exception      Exception           │
                                   ▼
                         invokeExact / invoke
                                   │
                                   ▼
                        Call-site/target errors
~~~

**Do not lump every failure into "method does not exist."** An access-permission failure requires fixing module design or lookup privileges; a signature failure requires fixing the name, return type, parameter types, or requested member kind.

## 2. MethodType Must Match Name, Return Type, and Parameters

`MethodType` is a descriptor containing the **return type** and the ordered list of **parameter types**:

~~~java
import java.lang.invoke.MethodType;

MethodType textToText =
        MethodType.methodType(String.class, String.class);

MethodType intToText =
        MethodType.methodType(String.class, int.class);

MethodType integerToText =
        MethodType.methodType(String.class, Integer.class);
~~~

These three method types have distinct descriptors:

~~~text
(String)String
(int)String
(Integer)String
~~~

The syntax `methodType(returnType, parameterTypes...)` puts the **return type first**. When `Lookup.findVirtual` or `findStatic` looks up an ordinary method, the `MethodType` must describe the exact method being sought.

For example, given a class with:

~~~java
public String format(String value) { return "text:" + value; }
public String format(int value)    { return "number:" + value; }
~~~

Table:

| Lookup Request | Outcome With Example Class |
|---|---|
| `format`, `(String)String` | Finds the public method accepting `String`. |
| `format`, `(int)String` | Finds the overload accepting `int`. |
| `format`, `(Integer)String` | `NoSuchMethodException`; no overload accepts `Integer`. |
| `format`, `(String)Object` | `NoSuchMethodException` in the example class; return type mismatches descriptor. |
| `missing`, `()void` | `NoSuchMethodException`; method name does not exist. |

**Note on return type:** `Lookup.findVirtual` takes a `MethodType` including the return type, unlike core reflection's `Class.getDeclaredMethod(name, parameterTypes)` (which does not take a return type). Java bytecode may also contain bridge methods or methods with special descriptors due to generics/covariant returns; when debugging, inspect the actual methods present on the class rather than inferring solely from source-level overloads by name.

**No automatic boxing at lookup time.** A method accepting `int` is not automatically matched by a descriptor using `Integer`. If you want type conversion when **invoking**, look up the exact handle first and then use `asType(...)` or `invoke(...)` within allowed limits.

## 3. Different Lookups Carry Different Privileges

`MethodHandles.Lookup` is not an unrestricted search tool. It carries a **lookup class** and access modes used when checking member permissions.

Common ways to obtain one:

~~~java
MethodHandles.Lookup local = MethodHandles.lookup();
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
~~~

| Lookup | Meaning |
|---|---|
| `MethodHandles.lookup()` | Carries privileges of **the class calling `lookup()`** under Java/JPMS rules. Can access non-public members if the lookup class actually has permission. |
| `MethodHandles.publicLookup()` | Restricted to public members of public types in appropriately exported packages. Cannot be used to get private members. |
| `MethodHandles.privateLookupIn(Target.class, callerLookup)` | Creates a lookup with private access to `Target` **if** the caller lookup and module boundaries allow deep reflection. |
| `lookup.in(Other.class)` | Switches the lookup class under corresponding privilege loss/reduction rules; not an automatic privilege-elevation tool. |

For instance, `publicLookup` cannot retrieve a private `secret()` method on a public class, even when its name and `MethodType` are exact. In that case, the right diagnosis is **`IllegalAccessException`**, not changing the signature or assuming the method is missing.

### Access Checks Happen When Creating the Handle

~~~java
MethodHandle publicHandle = publicOnly.findVirtual(
        Service.class,
        "process",
        MethodType.methodType(String.class, String.class));
~~~

If `findVirtual` succeeds, `publicHandle` can be invoked with matching types. Never use `asType` to "try elevating privileges": an adapter only alters how arguments and return values are passed, without creating capability to access a member the original lookup was denied.

This is an important contrast with `java.lang.reflect.Method.invoke`, where reflective execution also obeys core reflection's access-checking contract. `MethodHandles.Lookup` ties permissions to **handle creation capability**, making a handle handed out to other code a capability that must be carefully managed.

## 4. Wrong Lookup Kind: The Method Exists, Yet Still Throws IllegalAccessException

A very common mistake is calling `findStatic` to retrieve an instance method, or `findVirtual` to retrieve a static method.

The `MethodHandles.Lookup` Javadoc explicitly specifies:

- `findStatic` can throw `IllegalAccessException` if the located method **is not static**.
- `findVirtual` can throw `IllegalAccessException` if the located method **is static**.

Example class:

~~~java
public String format(String s) { return s; }
public static int sum(int a, int b) { return a + b; }
~~~

| Lookup | Expectation | Cause |
|---|---|---|
| `findVirtual(Service.class, "format", (String)String)` | Succeeds if sufficiently privileged | Instance method matches kind. |
| `findStatic(Service.class, "format", (String)String)` | `IllegalAccessException` | `format` exists but is not static. |
| `findStatic(Service.class, "sum", (int,int)int)` | Succeeds if sufficiently privileged | Static method matches kind. |
| `findVirtual(Service.class, "sum", (int,int)int)` | `IllegalAccessException` | `sum` exists but is static. |

Do not jump from this to concluding "every invalid lookup throws IllegalAccessException." If the name or `MethodType` fails to match an existing method, it can still be `NoSuchMethodException`. **Isolate one broken condition per test case** to pinpoint the exact cause.

### The Receiver Is Excluded From the MethodType Passed to findVirtual

~~~java
MethodHandle virtual = lookup.findVirtual(
        Service.class,
        "format",
        MethodType.methodType(String.class, String.class));
~~~

The requested `MethodType` is `(String)String` — the type of the **target method itself, without the receiver**. When creating the handle, `findVirtual` prepends `Service` as the first parameter:

~~~text
Requested MethodType:   (String)String
Returned MethodHandle: (Service,String)String
                           ^ receiver
~~~

With `findStatic`, no receiver is prepended:

~~~text
Requested MethodType:   (int,int)int
Returned MethodHandle: (int,int)int
~~~

If you mistakenly include `Service.class` in the `MethodType` passed to `findVirtual`, the lookup searches for **another overload that does not exist**, throwing `NoSuchMethodException`.

## 5. Verifying Private Cases and Module Permissions Separately

Suppose `Service` is a public class with a private method:

~~~java
public static final class Service {
    private String secret() {
        return "classified";
    }
}
~~~

A public lookup cannot create a handle for a private method:

~~~java
MethodHandles.Lookup publicOnly =
        MethodHandles.publicLookup();

publicOnly.findVirtual(
        Service.class,
        "secret",
        MethodType.methodType(String.class));
// IllegalAccessException.
~~~

If code **is genuinely permitted** to perform deep reflection, use `privateLookupIn`:

~~~java
MethodHandles.Lookup privateLookup =
        MethodHandles.privateLookupIn(
                Service.class,
                MethodHandles.lookup());

MethodHandle handle = privateLookup.findVirtual(
        Service.class,
        "secret",
        MethodType.methodType(String.class));
~~~

In a simple example where `Service` is in the same module, this can be valid. Across two distinct named modules, `privateLookupIn` requires `PRIVATE`/`MODULE` privileges, readability of the target module, and the target package being opened via `opens` to the caller's module.

For example:

~~~java
// module-info.java of the module containing Service:
module example.services {
    exports example.services.api;
    opens example.services.internal to example.consumer;
}
~~~

Key distinctions:

- `exports` allows clients to use public types/members in the exported package.
- `opens` permits deep reflection strictly within the specified package/module scope.
- `publicLookup()` does not gain access to private members just because a package has `opens`.
- `privateLookupIn` does not bypass module policy if the target module has not opened the corresponding package.

Do not recommend opening every JDK package or using switches that disable encapsulation globally. Rather than bypassing permissions, prefer designing public APIs or opening only the specific package actually required.

### Beware Nestmates

On modern JDKs, nested classes and their enclosing class can be **nestmates** with private access rights under the JVMS. Therefore, testing `MethodHandles.lookup()` from an enclosing class against a private method of a nested class can **succeed**.

To reliably demonstrate an **insufficient-privilege** case, the example below deliberately uses `publicLookup()`. Do not use `MethodHandles.lookup()` from the same nest and claim private members are always denied.

## 6. Java 18+ Example: Classifying Lookup Failures in One Program

The following example is self-contained, needs no external libraries, has no DNS dependency, opens no modules, and uses no preview features. It covers:

- Success with instance methods, static methods, and constructors.
- `NoSuchMethodException` on wrong name, wrong parameter type, or wrong return type.
- `IllegalAccessException` when a private method is not accessible.
- `IllegalAccessException` when picking the wrong `findStatic`/`findVirtual`.
- Success with a private member using validly authorized `privateLookupIn`.
- `WrongMethodTypeException` **after a successful lookup** if the `invokeExact` call site mismatches.
- `bindTo`/`asType` adapters applied only after obtaining a valid handle.

Save as `LookupFailureDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class LookupFailureDemo {

    public static final class Service {
        public Service() {
        }

        public String format(String value) {
            return "text:" + value;
        }

        public String format(int value) {
            return "number:" + value;
        }

        public static int sum(int left, int right) {
            return left + right;
        }

        private String secret() {
            return "private-ok";
        }
    }

    @FunctionalInterface
    private interface CheckedAction {
        void run() throws Throwable;
    }

    // Catch Throwable ONLY in this harness to classify specific errors.
    private static void expect(
            String label,
            Class<? extends Throwable> expected,
            CheckedAction action) {
        try {
            action.run();
            throw new AssertionError("Expected " + expected.getName());
        } catch (Throwable failure) {
            if (!expected.isInstance(failure)) {
                throw new AssertionError(
                        "Unexpected failure for " + label, failure);
            }
            System.out.println(label + ": "
                    + failure.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup publicOnly =
                MethodHandles.publicLookup();

        MethodType formatTextType =
                MethodType.methodType(String.class, String.class);
        MethodType sumType =
                MethodType.methodType(int.class, int.class, int.class);

        // 1. Successful lookups: instance and static methods.
        MethodHandle format = publicOnly.findVirtual(
                Service.class, "format", formatTextType);

        MethodHandle sum = publicOnly.findStatic(
                Service.class, "sum", sumType);

        MethodType expectedFormatHandleType = MethodType.methodType(
                String.class, Service.class, String.class);

        if (!format.type().equals(expectedFormatHandleType)
                || !sum.type().equals(sumType)) {
            throw new AssertionError("Unexpected handle type");
        }

        Service service = new Service();
        System.out.println("INSTANCE_OK="
                + (String) format.invokeExact(service, "hi"));
        System.out.println("STATIC_OK="
                + (int) sum.invokeExact(3, 4));

        // 2. Non-existent member or mismatched signature.
        expect("NO_NAME", NoSuchMethodException.class,
                () -> publicOnly.findVirtual(
                        Service.class,
                        "missing",
                        MethodType.methodType(void.class)));

        expect("NO_PARAMETER_SIGNATURE", NoSuchMethodException.class,
                () -> publicOnly.findVirtual(
                        Service.class,
                        "format",
                        MethodType.methodType(
                                String.class, Integer.class)));

        expect("NO_RETURN_SIGNATURE", NoSuchMethodException.class,
                () -> publicOnly.findVirtual(
                        Service.class,
                        "format",
                        MethodType.methodType(
                                Object.class, String.class)));

        // 3. Private member exists, but lookup lacks permission.
        expect("PRIVATE_DENIED", IllegalAccessException.class,
                () -> publicOnly.findVirtual(
                        Service.class,
                        "secret",
                        MethodType.methodType(String.class)));

        // 4. Wrong kind: method exists, but static/virtual mismatches.
        expect("INSTANCE_AS_STATIC", IllegalAccessException.class,
                () -> publicOnly.findStatic(
                        Service.class, "format", formatTextType));

        expect("STATIC_AS_INSTANCE", IllegalAccessException.class,
                () -> publicOnly.findVirtual(
                        Service.class, "sum", sumType));

        // 5. Private permission validly obtained within the same module.
        MethodHandles.Lookup privateForService =
                MethodHandles.privateLookupIn(
                        Service.class, MethodHandles.lookup());

        MethodHandle secret = privateForService.findVirtual(
                Service.class,
                "secret",
                MethodType.methodType(String.class));

        System.out.println("PRIVATE_ALLOWED="
                + (String) secret.invokeExact(service));

        // 6. Constructors have their own lookup API, requiring void return.
        MethodHandle constructor = publicOnly.findConstructor(
                Service.class, MethodType.methodType(void.class));

        Service newService = (Service) constructor.invokeExact();
        System.out.println("CONSTRUCTOR_OK=" + (newService != null));

        expect("NO_CONSTRUCTOR", NoSuchMethodException.class,
                () -> publicOnly.findConstructor(
                        Service.class,
                        MethodType.methodType(void.class, int.class)));

        // 7. Handle creation succeeded, yet invokeExact call site has wrong return.
        expect("WRONG_CALL_SITE", WrongMethodTypeException.class,
                () -> {
                    Object unused =
                            (Object) format.invokeExact(service, "hi");
                });

        // 8. Adapters are used only after a successful lookup.
        MethodHandle bound = format.bindTo(service);
        System.out.println("BOUND_OK="
                + (String) bound.invokeExact("bound"));

        MethodHandle generic = bound.asType(
                MethodType.methodType(Object.class, Object.class));

        Object adapted =
                (Object) generic.invokeExact((Object) "adapted");
        System.out.println("ADAPTER_OK=" + adapted);
    }
}
~~~

Compile and run with JDK 18+:

~~~shell
javac LookupFailureDemo.java
java LookupFailureDemo
~~~

Expected output:

~~~text
INSTANCE_OK=text:hi
STATIC_OK=7
NO_NAME: NoSuchMethodException
NO_PARAMETER_SIGNATURE: NoSuchMethodException
NO_RETURN_SIGNATURE: NoSuchMethodException
PRIVATE_DENIED: IllegalAccessException
INSTANCE_AS_STATIC: IllegalAccessException
STATIC_AS_INSTANCE: IllegalAccessException
PRIVATE_ALLOWED=private-ok
CONSTRUCTOR_OK=true
NO_CONSTRUCTOR: NoSuchMethodException
WRONG_CALL_SITE: WrongMethodTypeException
BOUND_OK=text:bound
ADAPTER_OK=text:adapted
~~~

This is the **expected output according to the contract**, not a log from an actual execution. Per STEP_4 requirements, the example was authored only and has not been run through build, test, or specialist Content QA passes.

## 7. Analyzing Each Error Group From the Example

### 7.1. NoSuchMethodException: Wrong Name or MethodType

The three probes:

~~~java
findVirtual(Service.class, "missing", methodType(void.class));
findVirtual(Service.class, "format",
        methodType(String.class, Integer.class));
findVirtual(Service.class, "format",
        methodType(Object.class, String.class));
~~~

all request a member **with no matching descriptor in the example**, even though `Service` has other `format` methods.

Resolution: inspect the name, overload, `int.class` vs. `Integer.class`, return type, and parameter count/order. Never replace `publicLookup` with a higher-privilege lookup to "fix" a wrong descriptor.

### 7.2. IllegalAccessException: Insufficient Privileges

~~~java
publicOnly.findVirtual(
        Service.class, "secret",
        MethodType.methodType(String.class));
~~~

The name and descriptor of private `secret` are accurate; the problem is that `publicLookup()` lacks permission. Resolution: check the lookup class and package/module policy. If deep reflection is genuinely necessary and permitted, use `privateLookupIn` within the appropriate scope.

**Do not automatically convert `IllegalAccessException` into `NoSuchMethodException` to mask the error.** Those two pieces of information are very valuable for diagnostics, even if end-user messages may need to avoid exposing internal member details.

### 7.3. IllegalAccessException: Wrong Static/Instance Kind

~~~java
publicOnly.findStatic(
        Service.class, "format",
        MethodType.methodType(String.class, String.class));

publicOnly.findVirtual(
        Service.class, "sum",
        MethodType.methodType(int.class, int.class, int.class));
~~~

In both cases, the method exists, yet the factory requests **an incompatible invocation kind**. The Javadoc explicitly assigns this failure branch to `IllegalAccessException`.

Resolution: pick `findVirtual` for instance methods and `findStatic` for static methods. For constructors use `findConstructor`, not the internal JVM name `"<init>"` via `findVirtual`.

### 7.4. WrongMethodTypeException: Lookup Finished, Error at Invoke

~~~java
MethodHandle format = publicOnly.findVirtual(
        Service.class,
        "format",
        MethodType.methodType(String.class, String.class));

// Handle type: (Service,String)String
Object wrong = (Object) format.invokeExact(new Service(), "hi");
~~~

`findVirtual` already succeeded. `WrongMethodTypeException` happens **when calling `invokeExact`** because the call site demands return type `Object`, while the handle returns `String`. This is neither a missing-member error nor a permission error.

You can use `invoke` or an `asType` adapter when valid conversions are needed, yet an adapter cannot solve an initial `Lookup` lacking permissions.

## 8. Constructors, Special Lookups, and Field Lookups

`Lookup` has distinct factories, so do not apply a single error rule to all of them:

| API | Requirement | Error When Missing | Error When Denied |
|---|---|---|---|
| `findVirtual` | Instance method, `MethodType` excludes receiver. | `NoSuchMethodException` | `IllegalAccessException` |
| `findStatic` | Static method, `MethodType` matches method. | `NoSuchMethodException` | `IllegalAccessException` |
| `findConstructor` | Constructor with `MethodType` having **return `void`**. | `NoSuchMethodException` | `IllegalAccessException` |
| `findSpecial` | `invokespecial`-style call with `specialCaller` and extra privileges. | `NoSuchMethodException` | `IllegalAccessException` |
| `findGetter`, `findSetter` | Instance field and field type. | `NoSuchFieldException` | `IllegalAccessException` |
| `findStaticGetter`, `findStaticSetter` | Static field and field type. | `NoSuchFieldException` | `IllegalAccessException` |

### Constructors Have a Special Return Type

~~~java
MethodHandle ctor = publicOnly.findConstructor(
        Service.class,
        MethodType.methodType(void.class));

System.out.println(ctor.type()); // ()Service
~~~

The factory accepts `void.class` because that is the JVM constructor's descriptor type. **The returned handle**, however, returns `Service` — the newly created instance. Passing `MethodType.methodType(Service.class)` as the input type to `findConstructor` violates the contract rather than asking the handle to return `Service`.

### findSpecial Has Its Own Access Rules

`findSpecial(refc, name, type, specialCaller)` is designed for `invokespecial`-style calls (such as invoking a super implementation while bypassing normal dynamic dispatch). Beyond seeing the member, it requires valid `specialCaller`/`Lookup` relationships and privileges.

Therefore `findSpecial` can throw `IllegalAccessException` **even when the method is public**, if the `specialCaller` request is invalid. Do not use `findSpecial` as a generic workaround to dodge `IllegalAccessException` from `findVirtual`.

## 9. Adapters Do Not Change Access-Check Outcomes

After creating a handle `(Service,String)String`:

~~~java
MethodHandle bound = format.bindTo(service);
// bound.type(): (String)String

MethodHandle generic = bound.asType(
        MethodType.methodType(Object.class, Object.class));
// generic.type(): (Object)Object
~~~

Two operations:

- `bindTo(service)` fixes a valid receiver on the handle, so the new handle no longer has a receiver parameter.
- `asType(...)` creates a view with a different signature, applying permitted reference/primitive conversions under the contract.

Neither operation requires a new `Lookup` or re-runs access checks. However, that also means code holding an authorized handle can exercise that capability in any signature allowed by adapters. **Do not share handles to private members with untrusted code** unless you intend to grant execution rights for that member.

### Errors at the Adapter and Call-Site Layer

| Error | When | Is It a Member-Lookup Error? |
|---|---|---|
| `WrongMethodTypeException` | `invokeExact` has wrong descriptor, or `invoke`/`asType` cannot adapt the types. | No. |
| `ClassCastException` | Adapter could be built, yet runtime object has wrong type on cast/unboxing. | No. |
| `NullPointerException` | Unboxing `null` or a receiver/argument required to be non-null. | No. |
| Target's `Throwable` | Method actually executed and threw an error. | No. |

`MethodHandle` does not wrap target throwables in `InvocationTargetException` the way core reflection's `Method.invoke` does. For diagnostics, record clearly the **lookup**, **adapter**, **invocation**, and **target execution** stages.

## 10. Diagnostic Sequence When Errors Occur

Follow this sequence instead of randomly retrying:

1. **Identify the factory:** `findVirtual`, `findStatic`, `findConstructor`, `findSpecial`, or field lookup?
2. **Verify owner/`refc`:** is it the exact `Class<?>`? Did another class loader load a type of the same name?
3. **Verify member name and descriptor:** right arity, order, and primitive vs. wrapper? For methods, is the return type right?
4. **Verify static vs. instance:** does the factory match the member kind?
5. **Check `Lookup` privileges:** `lookup.lookupClass()`, `lookup.lookupModes()`, appropriate public/package/private/protected/module access?
6. **Check JPMS:** is the package exported for public access? If private access is needed, does the target module open the package to the caller?
7. **If lookup succeeded:** print `handle.type()`, then compare it with the `invokeExact` or `invoke` descriptor at the call site.
8. **If an adapter was created:** inspect runtime values, `null`, and casts/boxing/unboxing. If the target already ran, inspect the target's exception.

Example diagnostic logging:

~~~java
System.out.println("lookupClass=" + lookup.lookupClass().getName());
System.out.println("lookupModes=" + lookup.lookupModes());

MethodHandle handle = lookup.findVirtual(
        Service.class, "format",
        MethodType.methodType(String.class, String.class));

System.out.println("handle.type=" + handle.type());
~~~

Do not log sensitive data or full private member metadata to public logs. Permission info and member names are helpful to operators, yet can also expose internal structure.

### Do Not Rely on Check Ordering When Multiple Errors Coexist

If a method is both private and requested with the wrong return type, or a class is both non-public and lacks a method of that name, do not assume every JDK reports the same error first. The cleanest testing practice is **violating only one condition per test case**.

## 11. Practical Test Cases to Cover

| Test Case | Isolated Condition | Expected Result |
|---|---|---|
| Valid public instance method | Public class, right `MethodType`, `findVirtual`. | Handle `(Receiver,...)Return`. |
| Valid public static method | Right `MethodType`, `findStatic`. | Handle `(...)Return`. |
| Wrong name | Public class, non-existent name. | `NoSuchMethodException`. |
| Wrong parameter type | Overload takes `int`, ask for `Integer`. | `NoSuchMethodException`. |
| Wrong return type | Ask for `Object` when test class only has `String`-returning method. | `NoSuchMethodException`. |
| Private method, `publicLookup` | Member exists, `publicLookup` lacks privilege. | `IllegalAccessException`. |
| Instance method via `findStatic` | Member exists, wrong kind. | `IllegalAccessException`. |
| Static method via `findVirtual` | Member exists, wrong kind. | `IllegalAccessException`. |
| Private method with valid `privateLookupIn` | Same module or validly opened package. | Handle created successfully. |
| Public no-arg constructor | `findConstructor` with `()void`. | Handle returns class instance. |
| Missing constructor signature | `findConstructor` with `(int)void` when class only has `()void`. | `NoSuchMethodException`. |
| Handle created, `invokeExact` wrong return type | Right lookup descriptor, wrong call-site descriptor. | `WrongMethodTypeException`. |
| Bound/`asType` handle | Create adapter after valid lookup. | New adapter signature applies. |

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Cannot call it means the member doesn't exist." | Changing valid names/overloads when privileges are actually missing. | Separate `NoSuchMethodException` from `IllegalAccessException`. |
| Forgetting return type in `MethodType` | Descriptor fails to match member. | Write `methodType(returnType, parameterTypes...)` explicitly. |
| Mixing up `int.class` and `Integer.class` | Looking up the wrong overload. | Use exact type; convert in an adapter after lookup. |
| Adding receiver to `findVirtual`'s `MethodType` | Looking up a nonexistent signature. | Receiver appears only in the **returned handle**. |
| Using `findStatic` for an instance method | `IllegalAccessException` even though method exists. | Pick the right factory. |
| Using `publicLookup` for private members | `IllegalAccessException`. | Use public APIs or `privateLookupIn` when authorized. |
| Assuming `opens` = `exports` | Wrong JPMS permission model. | Distinguish public APIs from deep reflection. |
| Thinking `lookup.in(...)` upgrades privileges | Still faces access checks from the new lookup. | Understand `lookupClass`, `lookupModes`, and reduced privileges. |
| Using `findSpecial` to bypass permissions | Can fail due to invalid `specialCaller`. | Pick the factory meant for the purpose. |
| Using `asType` to fix `IllegalAccessException` | Cannot create the initial handle at all. | Fix permissions/design first, adapt later. |
| Calling `invokeExact` with wrong return type and catching `NoSuchMethodException` | Catching the wrong error layer. | Diagnose `WrongMethodTypeException` at the call site. |
| Using JVM-internal reflection to access privates | Breaks when JDK internals change. | Use public APIs and properly scoped JPMS. |

## 13. Self-Assessment Questions

1. Why can a private method with the exact right name and signature still cause `publicLookup.findVirtual` to throw `IllegalAccessException`?
2. Can `NoSuchMethodException` arise if only the **return type** is wrong?
3. For `findVirtual`, why does the input `MethodType` exclude the receiver?
4. According to Javadoc, what error is thrown when an instance method is requested via `findStatic`?
5. Why can `MethodHandles.lookup()` from an enclosing class see private members of a nested class on modern JDKs?
6. What conditions does `privateLookupIn` require when the target is in another named module?
7. Which two distinct needs do `exports` and `opens` address?
8. When does `WrongMethodTypeException` appear even though `findVirtual` already succeeded?
9. Do `bindTo` and `asType` escalate private access privileges?
10. What return type does `findConstructor` take, and what type does the returned handle return?
11. Why should you not catch both exceptions automatically and return `null`?
12. If a method is both private and requested by a wrong name, why should you separate two test cases rather than relying on the JVM's check ordering?

**Key Takeaways:** `MethodHandles.Lookup` checks permissions when **creating** a handle. `NoSuchMethodException` primarily indicates that no member exists with that name and `MethodType`; `IllegalAccessException` indicates either that the lookup lacks permission or that the factory requested the wrong static/instance kind per Javadoc. Once a handle exists, errors such as `WrongMethodTypeException`, `ClassCastException`, or target throwables belong to the **invocation/adapter stage**, not member lookup. Choose the right factory, verify complete descriptors, and respect access rules and JPMS on the JDK in use.

## Official References

- [Java SE 26: `MethodHandles.Lookup` – factories, permission checks, and exceptions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).
- [Java SE 26: `MethodHandles` – `lookup`, `publicLookup`, `privateLookupIn`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html).
- [Java SE 26: `MethodType` – return type and parameter types](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html).
- [Java SE 26: `MethodHandle` – `invokeExact`, `invoke`, and `asType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [OpenJDK JEP 416 – Reimplement Core Reflection with Method Handles (Java 18)](https://openjdk.org/jeps/416).
- [Java Language Specification, Chapter 6 – Names, access control, and member accessibility](https://docs.oracle.com/javase/specs/jls/se26/html/jls-6.html).
