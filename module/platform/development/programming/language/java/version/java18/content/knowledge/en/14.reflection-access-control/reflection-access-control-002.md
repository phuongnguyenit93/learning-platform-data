# Distinguishing Finding Metadata from Permission to Invoke or Access a Member

## 1. The Problem: Seeing a Description Does Not Mean Being Allowed to Use It

In Java Reflection, there are two distinct questions:

1. **Can metadata for a member be found?** For example, obtaining a `Method` object describing a `private` method, or a `Field` object describing a non-public field.
2. **Does the current code have permission to perform an operation on that member?** For example, calling `Method.invoke(...)`, reading `Field.get(...)`, writing `Field.set(...)`, or instantiating via `Constructor.newInstance(...)`.

Obtaining metadata is the **structural discovery** step; performing the action is the **access checking and actual invoke/read/write** step. Both steps have their own conditions. A framework can obtain the `Method` for a `private` method using `getDeclaredMethod(...)` yet still receive `IllegalAccessException` when calling `invoke(...)`.

This lesson is part of the **Reflection Access Control** chapter of `JAVA_VERSION_JAVA18`, belonging to Java 18 learning material that remains valid on modern JDKs. Internal changes to Core Reflection starting in Java 18 do not erase the fundamental distinction between metadata, Java language access checks, and module boundaries. The content uses public APIs that remain supported, matching the requirement to verify API contracts on the running JDK.

General model:

```text
Class<?> target
    |
    +-- getDeclaredMethod / getDeclaredField
    |       |
    |       +-- returns Method / Field: metadata obtained
    |               |
    |               +-- canAccess(receiver): accessible right now?
    |               |
    |               +-- trySetAccessible(): can suppression of normal
    |               |                      access checks be enabled?
    |               |
    |               +-- invoke / get / set: execute, may still fail
    |
    +-- Member not found: NoSuchMethodException /
                          NoSuchFieldException
```

**Core rule:** Do not treat a successful `getDeclaredMethod(...)` or `getDeclaredField(...)` call as proof that `invoke(...)` or `get(...)` is guaranteed to succeed.

## 2. APIs Used for Metadata Discovery

Reflection provides two important groups of methods on `java.lang.Class`:

| API | Members It Can Find | Key Point to Remember |
|---|---|---|
| `getMethod(name, parameterTypes...)` | Matching `public` method, including inherited public members per the API contract | Does not by itself prove the caller has permission to invoke when modules or inaccessible classes are involved |
| `getDeclaredMethod(name, parameterTypes...)` | Method declared directly on the type, including `private`, `protected`, package-private, and `public` | Does not automatically search inherited declarations |
| `getField(name)` | Matching `public` field, including inherited fields | Does not guarantee actual read/write permission |
| `getDeclaredField(name)` | Directly declared field, regardless of modifier | A `private` field can still be described |
| `getConstructor(parameterTypes...)` | Matching `public` constructor | Only a lookup step, does not instantiate an object |
| `getDeclaredConstructor(parameterTypes...)` | Directly declared constructor with any access level | Can obtain a `private` constructor even without permission to call it |

Plural variants such as `getDeclaredMethods()` or `getDeclaredFields()` are also primarily for **listing descriptions**. Seeing a name, parameter types, return type, or modifiers does not equal permission to invoke, read, or write.

Conceptual example:

```java
Method method = SomeType.class.getDeclaredMethod("secretAction");
System.out.println(method.getName());       // Metadata present
System.out.println(method.getModifiers());  // Modifiers present

// The next two operations are a separate question:
// method.invoke(receiver);
// method.trySetAccessible();
```

`Class.getDeclaredMethod(...)` can throw `NoSuchMethodException` if there is no declaration matching the name and parameter type list. That is a **lookup** error, distinct from `IllegalAccessException` caused by **lack of execution permission**.

## 3. Complete Example: Finding a `private Method` Without Being Able to Call It

Save the following code into a file named `ReflectionAccessDemo.java` on the **classpath** of a regular Java application. The two classes here are **two independent top-level classes** in the same default package; `Settings` is not a nested class of `ReflectionAccessDemo`. Organizing it this way clearly illustrates `private` access checks.

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class ReflectionAccessDemo {
    public static void main(String[] args)
            throws ReflectiveOperationException {

        Settings receiver = new Settings();

        // Public member: lookup and invocation succeed.
        Method publicMethod = Settings.class.getMethod("label");
        System.out.println(publicMethod.invoke(receiver));

        // Private member: obtaining metadata still succeeds.
        Method privateMethod =
                Settings.class.getDeclaredMethod("secretLabel");

        System.out.println(privateMethod.getName());
        System.out.println(privateMethod.canAccess(receiver));

        try {
            privateMethod.invoke(receiver);
        } catch (IllegalAccessException expected) {
            System.out.println(expected.getClass().getSimpleName());
        }

        // On a standard classpath, packages of the unnamed module
        // are open for reflection, so this operation succeeds.
        boolean enabled = privateMethod.trySetAccessible();
        System.out.println(enabled);
        System.out.println(privateMethod.canAccess(receiver));

        if (enabled) {
            System.out.println(privateMethod.invoke(receiver));
        }

        // Private field has the same metadata vs access-permission distinction.
        Field field = Settings.class.getDeclaredField("code");
        System.out.println(field.canAccess(receiver));

        if (field.trySetAccessible()) {
            System.out.println(field.get(receiver));
        }
    }
}

class Settings {
    private final String code = "A-17";

    public String label() {
        return "settings";
    }

    private String secretLabel() {
        return "private:" + code;
    }
}
```

Expected output when run in a standard classpath environment:

```text
settings
secretLabel
false
IllegalAccessException
true
true
private:A-17
false
A-17
```

Points to explain:

1. `getMethod("label")` finds the `public` method. Because the caller and target class are in the same package on the classpath, `invoke(receiver)` is permitted.
2. `getDeclaredMethod("secretLabel")` finds a `private` method. The metadata lookup step does not throw an error merely because the member has `private` access.
3. `privateMethod.canAccess(receiver)` returns `false` before special access is enabled: code in `ReflectionAccessDemo` does not have permission to call a `private` method of the top-level class `Settings` under normal Java access rules.
4. `privateMethod.invoke(receiver)` throws `IllegalAccessException` due to missing access permission; `secretLabel()` itself is never executed.
5. `trySetAccessible()` returns `true` in this scenario. Afterward, `canAccess(receiver)` returns `true` and `invoke(receiver)` can execute the method.
6. `getDeclaredField("code")` likewise finds metadata for a `private` field; permission to read via `Field.get(receiver)` is a separate step.

This example intentionally demonstrates the access mechanism. In production code, prefer public APIs designed for the actual use case rather than reading internal state directly.

### What Happens If You Pick the Wrong Lookup Method?

If you replace the line:

```java
Settings.class.getDeclaredMethod("secretLabel");
```

with:

```java
Settings.class.getMethod("secretLabel");
```

then `getMethod(...)` does not find the `private` member and throws `NoSuchMethodException`. When using `getDeclaredMethod(...)`, the lookup step succeeds, yet `invoke(...)` can still throw `IllegalAccessException` if access has not been granted.

Therefore, clearly distinguish:

- **Not found:** `NoSuchMethodException` / `NoSuchFieldException` at the metadata lookup step.
- **Found but not permitted:** `IllegalAccessException` when invoking, reading, or writing.
- **Invoked successfully but target code threw an error:** with `Method.invoke(...)`, exceptions thrown by the target method are typically wrapped in `InvocationTargetException`.

## 4. Which Questions Do `canAccess()` and `trySetAccessible()` Answer?

`java.lang.reflect.AccessibleObject` is the base class of `Method`, `Field`, and `Constructor`. The modern APIs to understand accurately include:

| API | Purpose | Result or Note |
|---|---|---|
| `canAccess(receiver)` | Checks whether the current caller can access the member in its current state | Returns `boolean`; pass an appropriate receiver for instance methods/fields |
| `trySetAccessible()` | Attempts to enable suppression of normal access checks | Returns `true` if enabled; `false` if prevented by access boundaries, such as an unopened module package |
| `setAccessible(true)` | Requests enabling the same mode, but signals failure with an exception | Can throw `InaccessibleObjectException` when module rules prevent enabling it |
| `setAccessible(false)` | Clears the access-check suppression flag on that reflection object | Does not alter the `private`/`public` modifier of the original member |

`canAccess(...)` is a check of **current accessibility**; it does not modify permissions. `trySetAccessible()` attempts to change the flag on a specific reflection object. Not every case can enable this flag: the Java Platform Module System (JPMS) controls deep access across module boundaries.

Note how to pass the receiver:

```java
Method instanceMethod = Settings.class.getDeclaredMethod("label");
boolean a = instanceMethod.canAccess(new Settings());

Method staticMethod = Integer.class.getMethod(
        "parseInt", String.class);
boolean b = staticMethod.canAccess(null);
```

For an **instance** method, a non-null receiver that is a compatible instance of the declaring class is required. For **static** methods and constructors, the argument to `canAccess(...)` is `null`. Passing the wrong kind of receiver to `canAccess(...)` can cause `IllegalArgumentException`; it does not simply return `false` for all invalid inputs.

**Do not check once and assume everything will definitely succeed:** receiver data, signature, operation kind, and target code exceptions must still be handled during actual invocation. For frameworks, the safe approach is to use `trySetAccessible()` while checking its result, or to design APIs/modules so access is valid from the start.

## 5. JPMS: `exports` and `opens` Solve Two Different Needs

Since Java 9, the **named module** model adds access boundaries alongside `public`, `protected`, package-private, and `private`. Distinguish the two declarations:

- `exports package.name`: allows modules that read this module to **access `public` types and `public` members** in the package under normal rules. It **does not by default allow** reflection to reach deeply into `private` members.
- `opens package.name`: allows **deep reflection** into the package under the API's conditions; for example, a framework can attempt `trySetAccessible()` on non-public members. `opens` **does not by itself grant compile-time permission to import types** the way `exports` does.

If both kinds of access are needed, a module can declare both `exports` and `opens` for the same package.

### Two Separate Modules Example

In module `example.model`, suppose there is a data class:

```java
// example.model/api/Profile.java
package example.model.api;

public final class Profile {
    private final String token;

    public Profile(String token) {
        this.token = token;
    }

    public String displayName() {
        return "profile";
    }
}
```

The target module declares:

```java
// example.model/module-info.java
module example.model {
    exports example.model.api;
    opens example.model.api to example.reflector;
}
```

The calling module declares:

```java
// example.reflector/module-info.java
module example.reflector {
    requires example.model;
}
```

In code belonging to module `example.reflector`, you can write (inside a method handling reflection exceptions):

```java
Profile profile = new Profile("sample-token");

Method publicMethod =
        Profile.class.getMethod("displayName");
System.out.println(publicMethod.invoke(profile)); // profile

Field privateField = Profile.class.getDeclaredField("token");
System.out.println(privateField.canAccess(profile)); // false

boolean allowed = privateField.trySetAccessible();  // true due to opens
System.out.println(allowed);

if (allowed) {
    Object value = privateField.get(profile);
    System.out.println(value instanceof String);    // true
}
```

Assume `Profile`, `Method`, and `Field` are imported and checked exceptions are handled. This illustrates how module declarations operate; in real usage, you should not print or expose sensitive values of the `token` field.

If module `example.model` **only** has:

```java
module example.model {
    exports example.model.api;
}
```

then `example.reflector` can still use `Profile`'s `public` constructor and methods. It can also **find the metadata** of `token` with `getDeclaredField("token")`, but `trySetAccessible()` to read the `private` field from another module returns `false` because the package is not opened to the calling module. Calling `setAccessible(true)` when access cannot be enabled may throw `InaccessibleObjectException`.

If `exports` is removed while keeping `opens`, frameworks can have an appropriate deep reflection path, but external classes cannot simply `import example.model.api.Profile` to use it as a public API at compile time.

### Access Comparison Table Between Named Modules

Assume the caller is in module **A**, and the `Method`/`Field` belongs to module **B**:

| Package Status in B | Public API in A | Deep Reflection from A |
|---|---|---|
| Package `exports` to A, not `opens` | Permitted according to module readability and Java access rules | Not automatically permitted to access private members |
| Package `opens` to A, not `exports` | Does not become a public API for importing | Can attempt to enable deep access |
| Package both `exports` and `opens` to A | Access to public API | Can attempt to enable deep access |
| Package neither `exports` nor `opens` to A | Normal public API access not allowed | Cannot use reflection flags to cross module boundary |
| Caller and member in the same module | Normal access rules apply | Can enable deep access within the same module |

The table above assumes other conditions are met, such as module readability, receiver, modifiers, and caller rights. Declarations can narrow scope using `exports ... to ...` or `opens ... to ...`; only named modules receive the corresponding access.

**Common pitfall:** a `Method` object for a `public` method in an **unexported** package can still appear during metadata discovery, yet `invoke(...)` from an external module can be rejected by access checks. A method's `public` modifier is necessary but not sufficient across named module boundaries.

## 6. Distinguishing Error Types by Execution Step

To debug effectively, identify **which step** the error occurs at:

| Operation | Symptom | Typical Cause | Resolution |
|---|---|---|---|
| `getDeclaredMethod(...)` | `NoSuchMethodException` | Wrong name, wrong parameter type list, or method is only inherited | Pick the right name/signature or use `getMethod(...)` |
| `getDeclaredField(...)` | `NoSuchFieldException` | No field declared directly in the class | Check the actual declaring class and inheritance rules |
| `Method.invoke(...)` | `IllegalAccessException` | Caller is not allowed to invoke the member | Check modifiers, declaring class, module exports/opens |
| `Field.get(...)` / `Field.set(...)` | `IllegalAccessException` | Caller is not allowed to read/write the field | Access via public API or open the package appropriately |
| `Constructor.newInstance(...)` | `IllegalAccessException` | Constructor or declaring class is inaccessible | Use a public constructor or design a factory |
| `trySetAccessible()` | `false` | Cannot enable deep access mode | Adjust module descriptor if deep reflection is genuinely required |
| `setAccessible(true)` | `InaccessibleObjectException` | Cannot enable deep access mode, usually because the module has not opened the package | Check `opens`; do not force access into JDK internals |
| `Method.invoke(...)` | `InvocationTargetException` | Target method **was invoked** and threw an exception | Inspect `getCause()` to separate business logic errors |
| `Method.invoke(...)` | `IllegalArgumentException` | Wrong argument count/types or incompatible receiver | Verify signature and invocation receiver |

Note: `IllegalAccessException` is **different** from `IllegalArgumentException`. Having proper access while passing the wrong receiver or arguments still fails. Conversely, valid arguments do not replace access permissions.

If the target method body throws `IllegalStateException`, reflection wraps that exception as the cause of `InvocationTargetException`:

```java
try {
    method.invoke(receiver);
} catch (java.lang.reflect.InvocationTargetException e) {
    Throwable fromTarget = e.getCause();
    // Classify / handle the error thrown by the target method's own logic.
}
```

This case proves an important difference: **failures due to lack of access** occur before target code runs; **failures from the target code itself** occur after reflection has successfully invoked the method.

## 7. Java Language Access Rules Still Matter

JPMS does not replace all Java language access checks. Even inside a module with `opens`, normal access still depends on:

- `public`: public type/member, though with named modules the package and module must also permit it.
- `protected`: access depends on package, subclass relationship, and receiver context.
- **Package-private** (no explicit modifier): primarily for code in the same runtime package under language/runtime rules.
- `private`: restricted to the declaring scope and Java access rules (including nestmates), unless reflection is permitted to suppress normal checks.

In modern Java, **nestmates** can access each other's private members under JVM rules. Therefore, when demonstrating `IllegalAccessException`, do not casually place the caller inside a nested class of the target class and assume `private` is guaranteed to be inaccessible. The example in Section 3 uses two separate top-level classes to avoid this confusion.

Additionally, calling an overridable instance method via `Method.invoke(...)` still performs virtual dispatch based on the receiver. Obtaining a `Method` from a superclass does not mean reflection skips access checks or skips the subclass's override implementation. **Access permission** and **method body selection** are two distinct mechanisms.

## 8. Designing Frameworks and Applications with Least Privilege

A serializer, test framework, dependency injection container, or ORM often needs to read metadata to determine mappings. Recommended implementation practices on modern JDKs:

1. **Discover first, confirm access second.** Use `getDeclared...` when non-public members must be inspected; check access with `canAccess(receiver)` or try `trySetAccessible()` while handling `false`.
2. **Prefer public APIs.** Public factories, constructors, accessors, or stable interfaces reduce dependence on implementation details and `opens`.
3. **Open only the necessary packages to the right frameworks.** When deep reflection is genuinely required, consider `opens some.package to framework.module` instead of opening every package broadly.
4. **Do not assume every JVM runs on the classpath.** Code that works in the unnamed module can fail once modularized into named modules due to different access boundaries.
5. **Classify errors by cause.** `NoSuchMethodException` is a metadata/signature issue; `IllegalAccessException` is an access issue; `InvocationTargetException` contains an error from target code.
6. **Do not use reflection to mutate `final` fields as a routine configuration technique.** Being able to read or set the accessible flag does not guarantee every `final field` can be modified; modern JDKs continue to restrict and control mutating immutable state.
7. **Do not depend on internal JDK APIs.** Non-public or unopened packages in the JDK are not stable interfaces for deep access.

When using `MethodHandles.Lookup`, the same mindset about access control still applies: looking up a method handle is also checked against the lookup context's permissions; `privateLookupIn(...)` has corresponding access and module requirements. Do not switch from reflection to method handles assuming module restrictions automatically vanish.

## 9. Verifying on Your Current JDK

To distinguish API contracts from environment assumptions, you can build the following test matrix:

| Test Scenario | Expected Result |
|---|---|
| Look up a `private` method using `getDeclaredMethod` | Obtains metadata if the declaration exists |
| Look up the same method using `getMethod` | `NoSuchMethodException` because it is not a public method |
| Invoke a `private` method from a top-level caller without access or enabled flag | `IllegalAccessException` |
| On classpath, call `trySetAccessible` on an application's private member | Succeeds in the example's standard configuration |
| From another named module, package only `exports` | Public API works; enabling access to private members is denied unless otherwise opened |
| From another named module, package `opens` to caller | Can enable deep reflection appropriately |
| Invoke a target method that intentionally throws an exception | Receives `InvocationTargetException` and inspect `getCause()` |
| Pass an incompatible receiver type to an instance method | `IllegalArgumentException` |

Test on both classpath and module path when the application truly supports both packaging modes, rather than drawing conclusions from a single mode. When testing modules, explicitly record **caller module**, **target class module**, whether the package has `exports` or `opens`, and the return value of `trySetAccessible()`.

### Self-Check Questions

1. Why can `SomeClass.class.getDeclaredField("password")` succeed, yet `field.get(object)` still throw `IllegalAccessException`?
2. How do `getDeclaredMethod(...)` and `getMethod(...)` differ when the method is `private`?
3. In named modules, what does `exports` permit and why is it still insufficient to read a `private` field from another module?
4. When should `trySetAccessible()` be used, and how should a `false` result be handled?
5. Distinguish `NoSuchMethodException`, `IllegalAccessException`, and `InvocationTargetException` by when they occur.
6. Is a public method in a non-exported package necessarily callable via `Method.invoke(...)` from an external module?

**Remember:** Obtaining a `Method`, `Field`, or `Constructor` only confirms that the code discovered metadata. Permission to invoke/read/write is evaluated according to Java access rules, access-override state, and module boundaries on the current JDK. Identifying each step accurately helps design reflection that is safe, easy to debug, and compatible across JDK upgrades.
