# Nest-based access: Access checks of Reflection and MethodHandles.Lookup in Java 11+

> **Parent topic:** Nest-based access. **Focus:** How the JVM since Java 11 recognizes classes belonging to the same *nest*, its effect on private access checks in **Core Reflection** and **MethodHandles.Lookup**, and why deep access must still respect the **Java Platform Module System (JPMS)**. This lesson uses only currently supported APIs: `Class.getNestHost`, `Class.isNestmateOf`, `AccessibleObject.canAccess`, `trySetAccessible`, `MethodHandles.lookup`, and `MethodHandles.privateLookupIn`. It does not rely on opening internal JDK access via legacy mechanisms.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **same nest** from **same package**, **same module**, **inheritance**, or simply a class name containing the `$` character.
2. Describe JEP 181 and the two class-file attributes `NestHost`/`NestMembers` that enable the JVM to allow *nestmates* to access each other's private members in Java 11.
3. Use `Class.getNestHost()`, `getNestMembers()`, and `isNestmateOf(...)` to inspect nest relationships at runtime.
4. Retrieve private member metadata with `getDeclaredField`/`getDeclaredMethod` without confusing *finding a member* with permission to *use a member*.
5. Understand `Field.canAccess(target)` and `Method.canAccess(target)` with respect to the actual **caller** at check time, without using the deprecated `isAccessible()` API.
6. Understand when `trySetAccessible()` succeeds/fails and why **a module opening a package** is required to allow deep reflection across a module boundary.
7. Create a `MethodHandle` via `MethodHandles.Lookup.findGetter`/`findVirtual` to access private members within the same nest.
8. Recognize `MethodHandles.lookup()` as a **caller-sensitive capability**, distinct from `publicLookup()` and `Lookup.in(...)`.
9. Use `MethodHandles.privateLookupIn(targetClass, callerLookup)` when authorized; do not treat it as a tool to bypass all security boundaries.
10. Practice two runnable examples compiled with **`javac --release 11`**: one program with same-nest/independent classes, and a two-named-module application comparing `exports` with `opens`.
11. Understand when access checks happen, handle exceptions accurately, and avoid leaking a `MethodHandle`/`Lookup` with private privileges.
12. Design tests for reflection, serialization, DI, and runtime code generation libraries without relying on outdated bypasses.

## 2. What is nest-based access?

A **nest** is a set of classes/interfaces that the JVM permits to reference each other's **private members** directly. Typically when writing Java:

~~~java
public class Account {
    private int balance = 100;

    static class Auditor {
        static int read(Account account) {
            return account.balance;
        }
    }
}
~~~

This is an **illustrative snippet**. `Account` and `Account.Auditor` are compiled by Java 11+ `javac` into separate class files yet share the same nest. `Auditor` can directly read `Account`'s `private balance` per Java rules, and the Java 11 JVM understands that relationship thanks to **nest attributes**.

### What does JEP 181 change?

Before Java 11, the compiler often had to generate **synthetic accessor methods** so that a nested class could invoke a private member of an outer class, which older JVMs did not allow different class files to access directly. JEP 181 (Java 11) introduces nestmate access into the **JVM access-control model**, so the compiler no longer needs to emit synthetic accessors just to simulate private access between classes in the same nest.

In newer class files:

- The **nest host** lists its members using the `NestMembers` attribute.
- A **nest member** can point to its host using the `NestHost` attribute.
- The JVM verifies consistency of the relationship and runtime-package conditions per class-file verifier/linker rules; it does not trust merely source names or strings containing `$`.
- If a class has no `NestHost`, it is the host of its own nest (which may be a single-element nest).
- **A class cannot unilaterally decide to join another nest** merely by renaming itself or using reflection.
- The JVM still checks class/module/package visibility, method descriptors, invocation modes, and other conditions when a member is accessed.

### Diagram

~~~text
Nest host: Account
    |
    +-- Account$Auditor           (nestmate)
    |
    +-- Account$Rules             (nestmate)
    |
    +-- Account$Nested$Inside     (may be a nestmate, depending on class-file metadata)

Top-level class OtherAccount     (NOT automatically a nestmate)
Top-level class AuditorService   (NOT automatically a nestmate)
~~~

**Same package is not enough to be in the same nest.** A class in the same package can access package-private members, yet has **no** private access to another class merely by sharing a package.

## 3. Identifying nestmates at runtime in Java 11

Java 11 provides three APIs on `java.lang.Class`:

| API | Meaning | Notes |
| --- | --- | --- |
| `getNestHost()` | Returns `Class<?>` representing the nest host | On a standalone class, typically returns itself |
| `getNestMembers()` | Returns an array of classes belonging to the nest | Do not assume element ordering is a stable contract |
| `isNestmateOf(Class<?> other)` | Checks whether two classes belong to the same nest | True based on JVM metadata/runtime, not on names |

Example inside a method that has access to the classes:

~~~java
boolean sameNest =
        Account.Auditor.class.isNestmateOf(Account.class);

Class<?> host = Account.Auditor.class.getNestHost();

System.out.println("same=" + sameNest);
System.out.println("host=" + host.getSimpleName());
~~~

**Illustrative snippet**, where `Account` is the class from section 2; if compiled with Java 11+, the expected values are `same=true`, host `Account`. The standalone runnable demo in section 7 provides verified stdout.

### Do not rely on Class.getEnclosingClass to grant permissions

`getEnclosingClass()` describes the **lexical/enclosing class** relationship per metadata; `getNestHost()` describes the **nest at the JVM access-control level**. They answer two different questions. For private access across class files, check `isNestmateOf` or directly use the access checks of Reflection/MethodHandles; do not build your own permission rule from name strings or `getEnclosingClass()`.

### Java 8 class files running on Java 11?

A nested class compiled targeting an older Java version may use synthetic accessors and **lack** `NestHost`/`NestMembers` attributes. Having nested classes in source code **does not guarantee** that old files running on a new JVM will suddenly acquire new nest metadata.

Therefore, if you need to test JEP 181 semantics, compile examples with:

~~~bash
javac --release 11 NestAccessDemo.java
~~~

The `--release 11` flag instructs a modern `javac` to use APIs and a class-file target matching Java 11. If using JDK 11 directly, `javac NestAccessDemo.java` may suffice. When debugging, you can inspect class-file attributes using `javap -v` on compiled class files, without editing them by hand.

## 4. Access types to distinguish

Nest-based access **does not erase** Java's other visibility levels.

| Permission or relationship | Automatically grants private access to another class? | Meaning |
| --- | --- | --- |
| Same class declaring the member | **Yes** | Normal private access |
| Two classes in the **same nest** | **Yes**, per JEP 181 and other JVM checks | Outer/member/sibling with valid nest metadata |
| Two top-level classes in the same package | **No** | Only package-private and other applicable permissions |
| Two classes in the same named module | **Not automatically** | Module boundaries differ from Java private visibility |
| Subclass `extends Parent` | **No** for parent's private members | Private does not become directly accessible to subclasses |
| Package `exports` to another module | **No** for private | Primarily for appropriate public API access |
| Package `opens` to another module | **Does not create a nest relationship** | Enables legitimate deep reflection/Lookup, not implicit bytecode private access |
| `trySetAccessible()` succeeds | **May** grant access through that reflected object | Subject to module/package access policy |
| `privateLookupIn` succeeds | Creates a Lookup capable of accessing target's private members | Requires sufficient privileges, module readability, and openness |

**Most common confusion:** if two classes are **not in the same nest**, one class may still obtain a private field of the other via **authorized reflection** when the module permits. That **does not make them nestmates**. Nest membership and deep-reflection permission are **two separate mechanisms**.

## 5. Core Reflection: finding a member is not permission to access it

Example:

~~~java
Field field = SomeClass.class.getDeclaredField("secret");
~~~

`getDeclaredField("secret")` can return an object describing a private field, provided the member exists with that signature and class metadata is available. Yet `field.get(receiver)` or `field.set(receiver, value)` must still pass an **access check** per Reflect API rules.

We must distinguish:

- **Discovery:** `getDeclaredField`, `getDeclaredMethod`, and `getDeclaredConstructor` list/look up declarations, including non-public members.
- **Invocation/use:** `Field.get`/`set`, `Method.invoke`, and `Constructor.newInstance` check permissions when used.
- **Caller:** the class invoking the access operation, not the class that called `getDeclaredField` or received the `Field` from elsewhere.
- **Accessible flag:** if validly enabled, standard Java language access checks for that reflected object are **suppressed**.
- **JPMS:** when attempting to enable the accessible flag, module/package restrictions still apply; you cannot arbitrarily open any private member of the JDK.

### API not to use for checking permissions: isAccessible()

`AccessibleObject.isAccessible()` was **deprecated in Java 9** because its name is misleading: it only reports the **"suppress access checks" flag**, not whether "the current caller has permission to access this member."

Instead:

~~~java
Field field = Example.class.getDeclaredField("secret");

// For an instance field, the receiver must belong to the declaring class.
boolean allowedNow = field.canAccess(example);
~~~

**Illustrative snippet**, requiring `example` of the proper type. `canAccess` accurately reflects the caller/access flag per the API. A private member validly accessed by a nestmate can have `canAccess() == true` even without ever calling `trySetAccessible`.

## 6. canAccess(Object) and receiver-passing rules

`AccessibleObject.canAccess(Object obj)` (Java 9+) checks the **actual caller's** permissions at the time of invocation.

| Reflected member | Correct argument for `canAccess` | Notes |
| --- | --- | --- |
| Instance field | Object of the declaring class or a valid subtype | E.g. `field.canAccess(target)` |
| Instance method | Object of the declaring class or a valid subtype | E.g. `method.canAccess(target)` |
| Static field | `null` | E.g. `staticField.canAccess(null)` |
| Static method | `null` | E.g. `staticMethod.canAccess(null)` |
| Constructor | `null` | E.g. `constructor.canAccess(null)` |

With the wrong argument, `canAccess` can throw **`IllegalArgumentException`**, rather than simply returning `false`.

Example of a nested class compiled in the same nest as the class containing a private field:

~~~java
Field f = NestAccessDemo.class.getDeclaredField("code");
boolean allowed = f.canAccess(target);

if (allowed) {
    int code = f.getInt(target);
    System.out.println(code);
}
~~~

This is an **illustrative snippet** inside a method of `NestAccessDemo.Member`; `target` is an instance of `NestAccessDemo`. In the full example, `allowed == true` even without calling `setAccessible`.

### How does Method.invoke wrap exceptions?

- `IllegalAccessException`: the caller is not permitted to access the member per Reflect API rules.
- `InvocationTargetException`: **the target method was invoked and threw an exception**; use `getCause()` to find the actual business error.
- `IllegalArgumentException`: incompatible receiver or arguments.
- `NoSuchMethodException`: the name/signature being looked up in metadata does not exist.

Do not catch all exceptions and silently return `null`: that can hide access errors or bugs in application code itself.

## 7. Runnable Java 11+ program: nestmate vs. independent class

The program `NestAccessDemo.java` consists of **one public top-level class** with a member class `Member`, and **an independent top-level class** `ExternalProbe` in the same file/default package.

For a fair comparison, both access paths target the same private field `code=73` and private method `reveal()` of `NestAccessDemo`.

### Full source code

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class NestAccessDemo {
    private int code = 73;

    private String reveal() {
        return "private-ok";
    }

    static class Member {
        static void run(NestAccessDemo target) throws Throwable {
            // JEP 181: member class belongs to the same nest.
            System.out.println("nest.same="
                    + Member.class.isNestmateOf(NestAccessDemo.class));
            System.out.println("nest.host="
                    + Member.class.getNestHost().getSimpleName());
            System.out.println("direct.member.read=" + target.code);

            // Reflection does NOT need setAccessible when caller is a nestmate.
            Field field = NestAccessDemo.class.getDeclaredField("code");
            Method method = NestAccessDemo.class.getDeclaredMethod("reveal");

            System.out.println("reflect.member.canAccess="
                    + field.canAccess(target));
            System.out.println("reflect.member.read="
                    + field.getInt(target));
            System.out.println("reflect.member.invoke="
                    + method.invoke(target));

            // Lookup belongs to caller = Member, with nest private access.
            MethodHandles.Lookup lookup = MethodHandles.lookup();

            MethodHandle getter = lookup.findGetter(
                    NestAccessDemo.class, "code", int.class);

            MethodHandle caller = lookup.findVirtual(
                    NestAccessDemo.class, "reveal",
                    MethodType.methodType(String.class));

            System.out.println("mh.member.read="
                    + (int) getter.invokeExact(target));
            System.out.println("mh.member.invoke="
                    + (String) caller.invokeExact(target));
        }
    }

    public static void main(String[] args) throws Throwable {
        NestAccessDemo target = new NestAccessDemo();
        Member.run(target);
        ExternalProbe.run(target);
    }
}

// Not a nested class, so not a nestmate of NestAccessDemo.
class ExternalProbe {
    static void run(NestAccessDemo target) throws Throwable {
        System.out.println("nest.outsider="
                + ExternalProbe.class.isNestmateOf(NestAccessDemo.class));

        Field field = NestAccessDemo.class.getDeclaredField("code");
        System.out.println("reflect.outsider.canAccess="
                + field.canAccess(target));

        boolean reflectDenied = false;
        try {
            field.getInt(target);
        } catch (IllegalAccessException expected) {
            reflectDenied = true;
        }
        System.out.println("reflect.outsider.denied=" + reflectDenied);

        // In the unnamed module, packages are open to deep reflection.
        System.out.println("reflect.outsider.trySetAccessible="
                + field.trySetAccessible());
        System.out.println("reflect.outsider.afterAccess="
                + field.getInt(target));

        // ExternalProbe's default Lookup is not a nestmate.
        MethodHandles.Lookup ordinary = MethodHandles.lookup();
        boolean lookupDenied = false;
        try {
            ordinary.findGetter(
                    NestAccessDemo.class, "code", int.class);
        } catch (IllegalAccessException expected) {
            lookupDenied = true;
        }
        System.out.println("mh.outsider.denied=" + lookupDenied);

        // Can request deep lookup due to sharing the unnamed module.
        MethodHandles.Lookup deep =
                MethodHandles.privateLookupIn(
                        NestAccessDemo.class, ordinary);

        MethodHandle getter = deep.findGetter(
                NestAccessDemo.class, "code", int.class);

        System.out.println("mh.outsider.deepValue="
                + (int) getter.invokeExact(target));

        // publicLookup lacks PRIVATE and MODULE privileges.
        boolean weakDenied = false;
        try {
            MethodHandles.privateLookupIn(
                    NestAccessDemo.class,
                    MethodHandles.publicLookup());
        } catch (IllegalAccessException expected) {
            weakDenied = true;
        }
        System.out.println("mh.publicLookup.deepDenied=" + weakDenied);
    }
}
~~~

### Compile targeting Java 11 and run

~~~bash
javac --release 11 NestAccessDemo.java
java NestAccessDemo
~~~

If using JDK 11 directly, `javac NestAccessDemo.java` is also valid. The program requires no network, database, or libraries outside Java SE.

**Stdout verified by compiling with `javac --release 11` and running on an actual JDK:**

~~~text
nest.same=true
nest.host=NestAccessDemo
direct.member.read=73
reflect.member.canAccess=true
reflect.member.read=73
reflect.member.invoke=private-ok
mh.member.read=73
mh.member.invoke=private-ok
nest.outsider=false
reflect.outsider.canAccess=false
reflect.outsider.denied=true
reflect.outsider.trySetAccessible=true
reflect.outsider.afterAccess=73
mh.outsider.denied=true
mh.outsider.deepValue=73
mh.publicLookup.deepDenied=true
~~~

### Result analysis by group

**Group 1 — nest membership:**

- `Member.class.isNestmateOf(NestAccessDemo.class)` returns `true`.
- `Member.class.getNestHost()` returns `NestAccessDemo.class`; the host has simple name `NestAccessDemo`.
- `ExternalProbe.class.isNestmateOf(NestAccessDemo.class)` returns `false` because `ExternalProbe` is an independent top-level class, even though it is in the **same source file, same default package, and same unnamed module**. One source file containing two classes does not create a nest between two top-level classes.

**Group 2 — direct/private reflection by member:**

- `Member` directly reads `target.code`. Java source permits it, and the Java 11 JVM verifies they share a nest.
- `field.canAccess(target) == true` with caller `Member`, **without needing** `setAccessible(true)`.
- `field.getInt(target)` and `method.invoke(target)` return `73` and `private-ok`, respectively. Reflection honors nest-based private access.

**Group 3 — MethodHandles.Lookup by member:**

- `MethodHandles.lookup()` is called **inside `Member`'s code**, so the lookup class is `Member`.
- `findGetter(NestAccessDemo.class, "code", int.class)` is allowed because the two classes are in the same nest.
- `findVirtual(..., "reveal", MethodType.methodType(String.class))` accesses the private method in the same nest.
- `invokeExact(target)` is called with exact receiver/return types to avoid `WrongMethodTypeException`.

**Group 4 — caller outside the nest:**

- `ExternalProbe` cannot immediately call `field.getInt(target)`; the access check throws `IllegalAccessException`.
- `field.canAccess(target) == false` reflects the caller's permission before enabling the accessible flag.
- `field.trySetAccessible() == true` **is not because of sharing a nest**, but because the classes here are in the **unnamed module**, whose packages are open to deep reflection.
- After enabling the flag on that `Field` instance, `field.getInt(target)` reads `73`.
- `MethodHandles.lookup()` created in `ExternalProbe` **does not** have default private access to `NestAccessDemo`; `findGetter` from this lookup is denied.
- `MethodHandles.privateLookupIn(NestAccessDemo.class, ordinary)` succeeds **in the current privilege/module context** and yields a suitable Lookup to create a MethodHandle reading the private field; it does not turn `ExternalProbe` into a nestmate.
- `MethodHandles.publicLookup()` lacks the privileges needed for `privateLookupIn`, so it is denied.

**Essence:** Direct private access between nestmates and deep reflection between two classes in the same/open module are **two distinct paths**. The program demonstrates both, without relying on flags opening JDK internals.

## 8. Why do Reflection and MethodHandles.Lookup differ?

Both APIs can access fields/methods/constructors, yet **when access checks are performed differs**.

| Factor | Core Reflection | MethodHandles.Lookup |
| --- | --- | --- |
| Starting API | `Class.getDeclaredField`, `getDeclaredMethod` | `MethodHandles.lookup()`, `Lookup.findGetter`, `findVirtual` |
| Finding private metadata | Can be found whenever the member exists | Requires sufficient privileges to create a direct MethodHandle |
| When key access check happens | `Field.get/Method.invoke`, `canAccess`; subject to accessible flag | **When creating the handle** via `Lookup` factory methods |
| Identity/privileges | Caller of the reflection operation, and accessible flag | `lookupClass()`/`lookupModes()` embedded in the Lookup |
| How to request deep access | `trySetAccessible()`/`setAccessible(true)` when policy allows | `MethodHandles.privateLookupIn(...)` when privileges suffice |
| After obtaining access | Reflected object with accessible flag can be used within granted scope | MethodHandle is a **capability**, checked at creation time, invokable by code given the handle |
| Types at call time | `Object`/boxing with reflective invocation | Explicit `MethodType`; `invokeExact` requires exact signature |
| Access error | `IllegalAccessException`, `InaccessibleObjectException` | `IllegalAccessException` during lookup/handle creation |
| Performance difference | Reflection can be optimized by the JVM | MethodHandles can also be optimized by the JVM; not automatically always faster |

### An important security detail

The `MethodHandles.Lookup` Javadoc states clearly: **a MethodHandle, once created, does not repeat per-caller access checks on every invocation**. If trusted code creates a handle to a private member and then **hands out that handle to untrusted code**, the recipient can exercise that capability.

Similarly, passing a `Lookup` with private access to untrusted code grants that code the right to create additional method handles to permitted members. Therefore:

- Do not store a powerful private `Lookup` in a public registry or context accessible to untrusted plugins.
- Do not log/serialize internal capabilities directly to an API.
- If limited access must be granted, design a wrapper API with validation and expose only vetted operations.
- Do not treat `Lookup.in(...)` as a "guaranteed sandbox" without understanding its remaining access modes.

**A public method returning a MethodHandle that already has private access can inadvertently break encapsulation**, even though the target member itself remains declared `private`.

## 9. MethodHandles.lookup(), publicLookup(), and privateLookupIn()

### 9.1. MethodHandles.lookup() is caller-sensitive

~~~java
MethodHandles.Lookup here = MethodHandles.lookup();
System.out.println(here.lookupClass().getName());
~~~

This is an illustrative snippet. `lookup()` binds the **lookup class** to the class that directly invokes `MethodHandles.lookup()`, regardless of which object you intend to access later.

If you call `MethodHandles.lookup()` inside a library helper, you obtain the **helper's Lookup**, not automatically a Lookup carrying the privileges of the business class that called the helper. That is why frameworks typically must accept a `Lookup` from a legitimate caller or use `privateLookupIn` with appropriate module openness.

### 9.2. publicLookup() cannot read private members

~~~java
MethodHandles.Lookup onlyPublic =
        MethodHandles.publicLookup();
~~~

This lookup is only for public members in public types/packages accessible under module rules. It lacks `PRIVATE` and `MODULE` modes for deep-looking up private members of an arbitrary class. `privateLookupIn(target, publicLookup())` is not permitted.

### 9.3. privateLookupIn does not bypass all boundaries

~~~java
MethodHandles.Lookup deep =
        MethodHandles.privateLookupIn(
                Target.class, MethodHandles.lookup());
~~~

This is an **illustrative snippet**, requiring a `Target` class and a valid caller.

In Java 11, a caller Lookup passed to `privateLookupIn` must have **PRIVATE** and **MODULE** access. When crossing to **another module**, you must have:

- A **readability** relationship: the caller module reads the target module;
- The package containing target is **opened** by the target module to the caller module (or is an open module);
- Other permissions per API/module policy.

If target is in the **same module**, deep access conditions are typically satisfied given a caller Lookup with sufficient privileges; this **does not** make the two classes nestmates.

The typical error is `IllegalAccessException` when the module is not opened or the lookup lacks privileges, not "just rename the class/field."

### 9.4. Lookup.in does not escalate privileges

`lookup.in(NewClass.class)` changes the lookup class within API rules, and may **drop lookup modes** when moving to a different class/module/package. It **does not** automatically grant private access to arbitrary classes.

Therefore:

~~~java
MethodHandles.Lookup moved =
        MethodHandles.lookup().in(Target.class);
~~~

is an **illustrative snippet** and must not be treated as equivalent to `MethodHandles.privateLookupIn`. Check `moved.lookupModes()` and test `findGetter`/`findVirtual` at the appropriate time, rather than inferring privileges from `lookupClass()` alone.

### 9.5. Lookup modes (Java 11)

Java 11 has modes such as `PUBLIC`, `PRIVATE`, `PROTECTED`, `PACKAGE`, and `MODULE`. When diagnosing:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

boolean hasPrivate =
        (lookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
boolean hasModule =
        (lookup.lookupModes() & MethodHandles.Lookup.MODULE) != 0;
~~~

Illustrative snippet. **Do not use APIs introduced after Java 11** to explain a Java 11 program, such as relying on lookup modes added in newer JDKs as if they existed in Java 11.

## 10. Reflection: how does trySetAccessible() differ from setAccessible(true)?

Since Java 9, `AccessibleObject.trySetAccessible()` returns a boolean:

~~~java
Field f = Target.class.getDeclaredField("secret");

if (f.trySetAccessible()) {
    // Work with the member only if deep access is genuinely permitted.
} else {
    // Module/package does not allow suppressing access checks.
}
~~~

**Illustrative snippet**, where `Target` is a class with a member named `secret`.

Comparison:

| API | When enabling succeeds | When the module denies enabling |
| --- | --- | --- |
| `trySetAccessible()` | Returns `true` and enables flag | Usually returns **`false`** |
| `setAccessible(true)` | Enables flag | Usually throws `InaccessibleObjectException` |
| `canAccess(receiver)` | Checks current permission | Returns false when caller/flag denies (if receiver is valid) |
| `isAccessible()` | Only returns accessible flag | **Deprecated**; do not use as a modern permission check |

**Do not** use `trySetAccessible()` merely to "try without throwing" and assume you can read private fields if it returns false. There must be a sensible fallback: use a public API, update module declarations, or reject the operation.

### Nestmate's canAccess(true) does not require suppressing the flag

In the Member example in section 7, `field.canAccess(target) == true` because the caller is already granted private access by Java/JVM under **nest-based access**. It does not mean `field` has its accessible flag enabled. That is why `isAccessible()` became misleading and should no longer be used for permission checks.

### Same-module reflective access still does not mean bytecode access

A completely independent class in the same module may successfully call `trySetAccessible` on a private member of another class **under Reflection rules**. Yet direct Java code like `target.secret` from that class still **does not compile** because language-level private access is not relaxed. Reflection has a specific mechanism for requesting deep access.

## 11. JPMS: exports does not equal opens

Outside a nest, the biggest issue is Java 9+'s **module boundary**.

Named module `lib.model` has package `demo.model`, containing public class `Vault` with private field `secret`.

### Case 1: package only exports

~~~java
// File: src/lib.model/module-info.java
module lib.model {
    exports demo.model;
}
~~~

`exports demo.model;` lets other modules read appropriate **public types/members** in the package, yet **does not** allow deep reflection into private fields.

### Case 2: targeted package opens

~~~java
// File: src/lib.model/module-info.java
module lib.model {
    exports demo.model;
    opens demo.model to app.runner;
}
~~~

`opens demo.model to app.runner;` allows module `app.runner` to use legitimate deep reflection on the package, yet **does not** grant it to unlisted modules. This is **qualified opens** and generally restricts scope more tightly than `opens demo.model;` for all modules.

**Opening a package does not create a nest relationship**: `Vault` and `Main` still cannot use Java bytecode to directly read `Vault.secret` if they are not nestmates.

### Summary of module rules

| Declaration in `lib.model` | Public API via compile/access | Private deep reflection from `app.runner` |
| --- | --- | --- |
| Neither `exports` nor `opens` | No ordinary public access across modules | No |
| `exports demo.model;` | Appropriate public access | **No**, exports only |
| `opens demo.model to app.runner;` | Allows deep reflection; does not replace exports as a general compile-time API | Yes if caller has privilege/reads module |
| `exports ...; opens ... to app.runner;` | Has both public API and deep reflection for `app.runner` | Yes |
| `open module lib.model { ... }` | All packages open for deep reflection; still distinct from exports/public access | Yes per API conditions, very broad open scope |

In practice, a DI/ORM/JSON dependency may require `opens my.package to framework.module;` to instantiate/read private fields; this must be **intentionally granted by the module owner**, rather than a library breaking module encapsulation on its own.

## 12. Executed two-named-module program: exports vs. opens

The following example tests **actual JPMS boundaries**, rather than just building a theoretical table.

Directory structure:

~~~text
src/
├── lib.model/
│   ├── module-info.java
│   └── demo/model/Vault.java
└── app.runner/
    ├── module-info.java
    └── demo/app/Main.java
~~~

### 12.1. Module lib.model

Create `src/lib.model/module-info.java`:

~~~java
module lib.model {
    exports demo.model;
}
~~~

Create `src/lib.model/demo/model/Vault.java`:

~~~java
package demo.model;

public class Vault {
    private int secret = 91;

    public String ping() {
        return "ok";
    }
}
~~~

### 12.2. Module app.runner

Create `src/app.runner/module-info.java`:

~~~java
module app.runner {
    requires lib.model;
}
~~~

Create `src/app.runner/demo/app/Main.java`:

~~~java
package demo.app;

import demo.model.Vault;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Field;

public class Main {
    public static void main(String[] args) throws Throwable {
        Vault v = new Vault();
        Field f = Vault.class.getDeclaredField("secret");

        System.out.println(
                "reflect.canAccess=" + f.canAccess(v));
        System.out.println(
                "reflect.trySetAccessible=" + f.trySetAccessible());

        MethodHandles.Lookup caller = MethodHandles.lookup();
        boolean denied = false;

        try {
            MethodHandles.Lookup deep =
                    MethodHandles.privateLookupIn(Vault.class, caller);

            MethodHandle getter = deep.findGetter(
                    Vault.class, "secret", int.class);

            System.out.println(
                    "mh.deepValue=" + (int) getter.invokeExact(v));
        } catch (IllegalAccessException expected) {
            denied = true;
        }

        System.out.println("mh.denied=" + denied);
    }
}
~~~

**Security note:** `Main` runs in `app.runner`; `Vault` resides in `lib.model`. The code has `exports` for public API and `requires` to read the module, yet **no `opens` yet**. `getDeclaredField` still finds metadata; using the private member via deep access must be denied.

### 12.3. Build and run with exports-only

In the project directory containing `src/`:

~~~bash
javac --release 11 -d mods --module-source-path src -m lib.model,app.runner
java --module-path mods -m app.runner/demo.app.Main
~~~

**Stdout verified by actual compilation and execution targeting Java 11:**

~~~text
reflect.canAccess=false
reflect.trySetAccessible=false
mh.denied=true
~~~

Explanation:

- `f.canAccess(v) == false` because `Main` is not a nestmate of `Vault` and the private field is not directly accessible.
- `f.trySetAccessible() == false` because `lib.model` only `exports` the package, **not opens** it to `app.runner`.
- `MethodHandles.privateLookupIn(Vault.class, caller)` throws `IllegalAccessException`: the caller module reads the library, yet the target package is not opened for deep lookup.

### 12.4. Change only module-info.java for targeted opening

In the **same test**, change the content of `src/lib.model/module-info.java` to:

~~~java
module lib.model {
    exports demo.model;
    opens demo.model to app.runner;
}
~~~

Recompile:

~~~bash
javac --release 11 -d mods --module-source-path src -m lib.model,app.runner
java --module-path mods -m app.runner/demo.app.Main
~~~

**Actual verified stdout after opening the package:**

~~~text
reflect.canAccess=false
reflect.trySetAccessible=true
mh.deepValue=91
mh.denied=false
~~~

Why did `reflect.canAccess=false` remain unchanged? Because that line runs **before enabling the accessible flag**, and `opens` only permits **requesting deep reflection**, rather than turning `Main` into a nestmate or a caller with source-level Java private access. After `trySetAccessible() == true`, the program's `Field` is permitted to read the private field; the demo only prints the permission without calling `getInt`.

`privateLookupIn` succeeds once the package is opened, and the handle reading the field returns `91`. This is proof that **qualified opens** governs deep Lookup access according to module policy.

### Notes when running yourself

- Recreate the build directory if `mods/` still contains class files from another test; avoid misleading results from stale files.
- Use the exact module names `lib.model`/`app.runner` and source paths shown.
- `javac --release 11` enforces Java 11 APIs and requires the running JDK to support this `--release`.
- These are **two separate runs** with two different `module-info.java` contents; both declarations do not exist simultaneously.
- Do not pass `--add-opens` to bypass case 1, because the goal of the test is to prove that a closed module blocks deep reflection.

## 13. Why should --add-opens not be the default solution?

In certain migration scenarios, the JVM permits the startup option `--add-opens module/package=targetModule` to open a package in a controlled way when the source module cannot be edited. However:

- This is **relaxing a boundary at runtime**, not giving the code a nestmate relationship.
- It can create security holes if opened too broadly (especially to `ALL-UNNAMED` without review).
- Do not use compatibility options that have expired or been removed in newer JDKs to access JDK internals.
- Java 17+ enforces strong encapsulation of most JDK internals by default; do not assume a trick that worked on a very old JVM remains valid on current JDKs.
- Prefer **public APIs**, qualified `opens` in modules you control, or official framework extension mechanisms.
- When temporary runtime opens must be used, document the scope, owner, reason, migration deadline, tests, and security review.

**Do not attempt to deep-reflect private fields of `java.lang.String` or internal JDK classes for routine work.** Implementation details can change and are not stable public APIs.

## 14. Common mistakes with MethodHandles.Lookup

### 14.1. Lookup created in the wrong caller

~~~java
// This is the Lookup of the exact class calling this line of code:
MethodHandles.Lookup caller = MethodHandles.lookup();
~~~

If you create the lookup inside `ReflectionHelper` instead of a nestmate class, it does not automatically acquire private access to the target. A common mistake is copying a `MethodHandles.lookup()` snippet from another example and placing it inside an unauthorized class.

### 14.2. Assuming privateLookupIn ignores opens

~~~java
MethodHandles.Lookup deep =
        MethodHandles.privateLookupIn(Target.class, caller);
~~~

**Illustrative code**; if another target module does not open the package, the call fails. If the caller lookup lacks `MODULE` or `PRIVATE`, it also fails. Do not retry endlessly or disable encapsulation with legacy flags.

### 14.3. Assuming publicLookup can access every internal public type

`publicLookup` only has public privileges per module exports and accessibility rules. A `public` class in a **non-exported** package of a named module does not become a freely usable public API merely because its Java modifier is `public`.

### 14.4. Assuming Lookup.in escalates privileges

`Lookup.in` creates a new lookup and generally **preserves or reduces** privileges, depending on the target class/module. Do not use it as a substitute for a properly granted `privateLookupIn`.

### 14.5. Confusing findGetter with findStaticGetter

For an instance field `private int code;`, use:

~~~java
MethodHandle getter =
        lookup.findGetter(NestAccessDemo.class, "code", int.class);
~~~

For `private static int counter;`, use:

~~~java
MethodHandle staticGetter =
        lookup.findStaticGetter(
                NestAccessDemo.class, "counter", int.class);
~~~

**These are illustrative snippets** inside a method with a sufficiently privileged lookup and matching classes/members. If the field does not exist by name/signature or static/instance kind mismatches, you may get `NoSuchFieldException` or an access error.

### 14.6. invokeExact with mismatched types

`MethodHandle.invokeExact` relies on **MethodType** and exact argument/return types at the call site. A getter of type `(NestAccessDemo)int` requires the exact receiver type and expects an `int` return:

~~~java
int value = (int) getter.invokeExact(target);
~~~

If assigned directly to `Object` or lacking the expected cast at the call site, you can get `WrongMethodTypeException`. `MethodHandle.invoke(...)` can perform type conversions per method-handle rules, yet cannot fix missing access rights or a mismatched method signature being looked up.

## 15. Combining Reflection and MethodHandles properly

A framework sometimes looks up a member via Reflection, then uses a MethodHandle for faster/more consistent invocation after obtaining the proper capability.

### Creating a MethodHandle from a reflected Method

~~~java
Method method =
        Target.class.getDeclaredMethod("internalOperation");

MethodHandles.Lookup lookup = MethodHandles.lookup();

// Requires the lookup to have access to the member or
// the reflected object to have been permitted to suppress checks per contract.
MethodHandle handle = lookup.unreflect(method);
~~~

**Illustrative snippet**, requiring class `Target` and a caller with appropriate privileges. `unreflect` does not make every private method public. It still must resolve permissions according to the Lookup/accessible object and related conditions.

### Creating a MethodHandle from a reflected Field

~~~java
Field f = Target.class.getDeclaredField("secret");
MethodHandle getter = lookup.unreflectGetter(f);
~~~

**Illustrative code**, requiring an authorized Lookup/field. If you only need typed/atomic field reads/writes, consider **`VarHandle`** (available since Java 9) instead of raw Reflection manipulation; permission to obtain a VarHandle is still checked by Lookup and JPMS.

### Do not cache handles in untrusted registries

If a library caches MethodHandles for optimization, keep the cache inside a protected boundary. A handle already granted private privileges can continue to be invoked by any code that receives it; **do not treat a one-time access check at creation time as a reason to expose the handle publicly**.

### When to choose which API?

| Scenario | Recommendation |
| --- | --- |
| Application code with valid source and compile-time types | Direct Java access within permitted scope |
| Nested classes in the same nest | Java direct private access or Lookup from a nestmate as needed |
| Introspecting class/method structure | Core Reflection + `canAccess`/`trySetAccessible` when needed |
| Frequent runtime invocation with a known signature | `MethodHandle`/`VarHandle` with valid privileges |
| Library needing deep access to another named module | Module owner uses `opens package to framework.module` when policy permits |
| Untrusted plugin | Expose only public/validated APIs; never hand out full-privilege Lookups |
| Fixing pre-Java-11 synthetic accessor workarounds | Compile/run targeting Java 11+; do not assume old classes gain nest metadata automatically |

Do not choose MethodHandles merely because "they are always faster than Reflection." Both can be optimized by the JIT; the choice depends on API fit, types, frequency, maintainability, and real measurement.

## 16. Errors and exceptions to catch properly

| Error / Exception | Where commonly seen | How to handle |
| --- | --- | --- |
| `NoSuchFieldException` | `getDeclaredField`/`findGetter` with wrong name or type | Check actual class, field name, static/instance, signature |
| `NoSuchMethodException` | `getDeclaredMethod`/`findVirtual` with wrong name or MethodType | Check parameter type list and return type |
| `IllegalAccessException` | Reflection calling private from non-nestmate; Lookup lacking privileges | Use public API, proper nest caller, or valid module opening |
| `InaccessibleObjectException` | `setAccessible(true)` rejected by JPMS | Qualified `opens` / fix design instead of bypassing |
| `IllegalArgumentException` | Wrong receiver in `canAccess` or wrong argument in reflection | Exact instance receiver type; `null` for static/constructor |
| `InvocationTargetException` | `Method.invoke` called the method, which then threw an error | Inspect `getCause()`; do not confuse with access failure |
| `WrongMethodTypeException` | `MethodHandle.invokeExact` with mismatched call-site type | Match `MethodType` exactly |
| `ClassCastException` | Wrong cast on Reflection result | Use declared type / safe cast |
| `IllegalAccessError` / `IncompatibleClassChangeError` | Inconsistent bytecode/linkage metadata/nest info | Inspect class files, compiler, and class-loader boundaries |
| `NoClassDefFoundError` | Missing runtime dependency | Fix module/classpath/runtime distribution |

**Do not** turn `IllegalAccessException` into `null` and continue as if the member were valid: that can cause silent bugs and mask misconfigured modules.

## 17. Testing different permissions properly

### Concise test matrix

| Case | Input / relationship | Expected result |
| --- | --- | --- |
| Nest member reads private directly | `Outer.Inner` → `Outer.privateField` | Succeeds on Java 11+ class files in the same nest |
| Nest member reflection | `Field.canAccess` then `Field.get` | `true` and reads successfully |
| Nest member MethodHandle | Lookup created in `Inner`, `findGetter` | Creates handle and invokes successfully |
| Independent top-level class in same package | Direct private field | Invalid at source/bytecode access level |
| Independent top-level class Reflection | `canAccess` before enabling flag | `false` |
| Independent top-level class Reflection | `Field.get` before enabling flag | `IllegalAccessException` |
| Top-level class in unnamed module | `trySetAccessible` on private field | Can succeed due to open package |
| Independent top-level class MethodHandles | `MethodHandles.lookup().findGetter(private)` | `IllegalAccessException` |
| Privileged top-level class | `privateLookupIn(Target, caller)` in same module | Can create deep lookup |
| Weak Lookup | `privateLookupIn(Target, publicLookup)` | `IllegalAccessException` |
| Named module exports-only | Cross-module `trySetAccessible` on private | `false` |
| Named module exports-only | Cross-module `privateLookupIn` | `IllegalAccessException` |
| Named module qualified opens | `trySetAccessible`, `privateLookupIn` for authorized target | Succeeds if privileges/reads match |
| Wrong receiver for `canAccess` | Instance member + `null` | `IllegalArgumentException` |
| Wrong MethodType | `invokeExact` with different type | `WrongMethodTypeException` |
| Leaked MethodHandle | Another caller receives a valid privileged handle | Can invoke; must review security design |
| Old class file without nest metadata | Running on new JVM | Do not assume nest membership like new class files |

### Test assertions for the first demo

In tests, console prints can be replaced with:

~~~java
if (!NestAccessDemo.Member.class.isNestmateOf(NestAccessDemo.class)) {
    throw new AssertionError("Missing expected nest relationship");
}
if (ExternalProbe.class.isNestmateOf(NestAccessDemo.class)) {
    throw new AssertionError("Unexpected nest relationship");
}
~~~

**Illustrative snippet** located in the same package/fixture as the two classes. It checks runtime class metadata, independent of what the source file is named.

### Testing modules and CI

- Compile both **source classes** and **`module-info.java`** on the appropriate Java target.
- Run tests with the **module path** to exercise real JPMS; using only the classpath/unnamed module will not reproduce closed-package errors.
- Include both **exports-only (denied)** and **qualified opens (allowed)** tests.
- Test against production JDK/vendor/patch levels; avoid relying on an IDE that happens to pass `--add-opens`.
- Do not hardcode full exception messages as fixed expected stdout; messages can vary across JDKs.
- For code generation, verify class loaders, modules/packages, and JVM-accepted nest relationships, not just matching class names.

## 18. Common design mistakes

| Misconception | Why it is wrong | Correct approach |
| --- | --- | --- |
| "Private can only be accessed within one class file." | Java 11 supports nestmates across class files | Use JVM nest metadata and JEP 181 rules |
| "Same package = same nest." | Package does not create `NestHost`/`NestMembers` | Check `isNestmateOf` |
| "Two top-level classes in the same file are nestmates." | Source file proximity does not establish a nest | Only valid nest metadata determines it |
| "`getDeclaredField` succeeding means `get` will also succeed." | Discovery differs from access checks | Use `canAccess` or catch `IllegalAccessException` |
| "`isAccessible()` tells whether access is allowed." | Deprecated; only reports the suppress-access flag | Use `canAccess` |
| "Nestmates must always call `setAccessible(true)`." | The JVM grants private access directly | Do not suppress checks when the caller already has access |
| "A private field can never be read reflectively by a non-nestmate." | Legitimate deep reflection can be granted via modules | Use `trySetAccessible` in a controlled manner |
| "`exports` grants deep reflection rights." | Public API export differs from package openness | Use qualified `opens` when policy permits |
| "`opens` turns two classes into nestmates." | `opens` does not alter class-file metadata | Distinguish module openness from nest membership |
| "`privateLookupIn` bypasses all module rules." | Requires full-privilege caller / reads / opens | Grant proper rights, do not bypass |
| "`Lookup.in` always escalates privileges." | Can drop modes, cannot escalate arbitrarily | Use the right API and check `lookupModes` |
| "`publicLookup` creates private handles." | Lacks `PRIVATE`/`MODULE` | Use a legitimate trusted Lookup |
| "`MethodHandle` checks the caller on every `invoke`." | Key access check occurs at **handle creation** | Treat handles as sensitive capabilities |
| "Giving a private `Lookup` to a plugin carries no risk." | The plugin can create handles to private members | Do not expose powerful capabilities |
| "Enabling `opens ALL-UNNAMED` for all packages is a long-term fix." | Widens boundaries excessively | Limit to qualified opens and a migration plan |
| "Reflection is always slower than MethodHandles." | Performance depends on JIT/workload | Benchmark if performance truly matters |
| "`invokeExact` errors are always access errors." | Could be a `MethodType` mismatch | Distinguish lookup permission from call-site type |
| "Java 8 class files automatically gain `NestHost` on Java 11." | The JVM does not synthesize class-file attributes | Compile for the target and inspect bytecode |
| "Opening private JDK members with legacy flags is a stable API." | Strong encapsulation and internals change | Use current public Java APIs |

## 19. Checklist for applying to Java 11+ projects

- [ ] When relying on nestmates, class files are compiled with appropriate Java 11+ metadata.
- [ ] Use `getNestHost`/`isNestmateOf` to verify, rather than inferring from names with `$`.
- [ ] Do not confuse same package/module with same nest.
- [ ] Keep reflection discovery (`getDeclaredField`/`getDeclaredMethod`) separate from access/invocation.
- [ ] Use `canAccess` instead of the deprecated `isAccessible` API.
- [ ] Use `trySetAccessible` only when deep access is needed and there is a clear module/security contract.
- [ ] Do not assume `exports` is equivalent to `opens`.
- [ ] With named modules, open packages only to the exact framework/module needing access when approved.
- [ ] Create `MethodHandles.lookup()` in the caller that genuinely holds the privileges, not in an arbitrary helper.
- [ ] Use `privateLookupIn` only with a Lookup that has `PRIVATE`+`MODULE` and permitted package/module boundaries.
- [ ] Do not treat `Lookup.in` as a tool to grant private privileges on its own.
- [ ] Do not pass privileged `MethodHandle` or `Lookup` instances to untrusted code.
- [ ] Handle `IllegalAccessException`, `InaccessibleObjectException`, and `WrongMethodTypeException` accurately at their source.
- [ ] When using `invokeExact`, verify exact receiver/parameter/return types.
- [ ] Include tests for same nest, outside nest, unnamed module, named module exports-only, and opens.
- [ ] Do not use outdated JDK-internals bypass flags; prefer stable public APIs.
- [ ] Do not relax class/module accessibility merely because a test happened to run on the classpath.

## 20. Self-check questions

**Question 1.** Are two classes in the same package and same module guaranteed to belong to the same nest?

**No.** Nest membership relies on JVM runtime information and `NestHost`/`NestMembers`. Two independent top-level classes can share a package without being nestmates.

**Question 2.** In Java 11, must a nested member class reading a private field of its enclosing host enable `setAccessible(true)`?

**No**, when the member is a valid nestmate. The JVM permits private access within the same nest, and Reflection/MethodHandles can honor this permission.

**Question 3.** `Class.getDeclaredField("secret")` throws no exception yet `Field.get(instance)` throws `IllegalAccessException`; is there a contradiction?

**No.** Discovering metadata and using the member are two distinct steps with different access checks.

**Question 4.** Does `Field.canAccess(instance) == true` prove the accessible flag has been enabled?

**No.** The caller may already have sufficient permission—for example, by being a nestmate—without suppressing access checks.

**Question 5.** Why should `AccessibleObject.isAccessible()` not be used to check permissions?

**Because** it is deprecated and only returns the suppress-access-checks flag; the current API is `canAccess(...)`.

**Question 6.** Named module `lib.model` `exports demo.model`, yet does not `opens` it. Can another module use `privateLookupIn(Vault.class, lookup)` to read a private field?

**No**, without corresponding package openness. `exports` does not automatically grant deep reflection into private members.

**Question 7.** If `opens demo.model to app.runner` is added, do `Vault` and `Main` become nestmates?

**No.** That only changes deep-reflection permission for `app.runner`, not nest metadata.

**Question 8.** Does `MethodHandles.lookup()` called from `ExternalProbe` automatically have private access to `NestAccessDemo`?

**No.** The lookup is bound to caller `ExternalProbe`. In the demo it is denied, while `privateLookupIn` can succeed when module policy permits.

**Question 9.** Should a private MethodHandle be handed to an untrusted plugin because "it is just an object"?

**No.** A handle is a **capability whose access was checked at creation time**; the plugin receiving it can invoke it even if the plugin could not create that handle itself.

**Question 10.** Does calling `invokeExact(target)` with a mismatched return type cause an access error?

**Not necessarily.** It usually results in `WrongMethodTypeException`; the handle may have been validly created with completely valid access permissions.

## 21. Official documentation and still-applicable knowledge

1. [OpenJDK JEP 181 — Nest-Based Access Control](https://openjdk.org/jeps/181): JVM access-check changes since Java 11, `NestHost`/`NestMembers` metadata, and the benefit of avoiding synthetic accessors.
2. [Java SE 11 — `Class`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Class.html): `getNestHost()`, `getNestMembers()`, `isNestmateOf(...)`.
3. [Java SE 11 — `AccessibleObject`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `canAccess`, `trySetAccessible`, `setAccessible`, and how module openness affects deep reflection.
4. [Java SE 11 — `Field`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/reflect/Field.html): `getInt`, `get`, `set`, access checking.
5. [Java SE 11 — `Method`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/reflect/Method.html): `invoke`, `InvocationTargetException`, and access control.
6. [Java SE 11 — `MethodHandles`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup`, `publicLookup`, `privateLookupIn`.
7. [Java SE 11 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): lookup class, lookup modes, `findGetter`/`findVirtual`, access-check timing, and nestmate access.
8. [Java SE 11 — `MethodHandle`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact`, method type, and capability security.
9. [Java SE 11 — `Module`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Module.html): readability/exports/opens.
10. [Java SE 11 — Java Platform Module System](https://docs.oracle.com/en/java/javase/11/docs/specs/jls/jls-7.html#jls-7.7): `module-info.java`, `requires`, `exports`, `opens`.
11. [Java SE 26 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): lookup/private access/nestmate principles remain supported on modern JDKs.
12. [Java SE 26 — `AccessibleObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `canAccess`/`trySetAccessible` APIs continue to be used instead of deprecated `isAccessible`.

**Remember:** Java 11 introduces **nest-based access** into the JVM so classes in the same nest can access each other's private members. **Reflection** checks access when using a member and provides `canAccess`/`trySetAccessible`; **MethodHandles.Lookup** checks access when creating a handle, with privileges tied to the caller/lookup modes. **`exports` ≠ `opens`**, `privateLookupIn` does not bypass module rules, and privileged MethodHandles/Lookups are capabilities that must be protected. Cleanly separating the three conceptual layers **nest membership → access check → module openness** will help you write safe reflection and MethodHandles code that works on modern JDKs.