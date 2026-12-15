# `setAccessible(true)` and `InaccessibleObjectException` When Module Boundaries Do Not Permit It

## 1. When Reflection Finds a Member Yet Cannot Access It

A framework can use `getDeclaredField()`, `getDeclaredMethod()`, or `getDeclaredConstructor()` to locate `private`, `protected`, and package-private members of a class. However, **finding metadata does not mean having permission to read the field, invoke the method, or instantiate the object**.

For example:

```java
import java.lang.reflect.Field;

Field field = SomeType.class.getDeclaredField("secret");

// Having the Field object does not mean secret can be read.
field.setAccessible(true);
```

On modern JDKs with the **Java Platform Module System (JPMS)**, calling `setAccessible(true)` can throw `java.lang.reflect.InaccessibleObjectException` when the package containing the member has not been opened for deep reflection to the calling module by the owning module. `InaccessibleObjectException` is a `RuntimeException`; the error occurs when trying to **suppress access checks**, not because the field name could not be found.

This knowledge applies from Java 18 through modern JDKs. Java 18 introduced JEP 416 changing the core reflection implementation to build on MethodHandles, yet it did not remove the access barriers defined by JPMS. This lesson belongs to the **Reflection Access Control** chapter of module `JAVA_VERSION_JAVA18` and focuses on the public API contract rather than old implementation workarounds.

**Main message:** `setAccessible(true)` requests permission to bypass certain Java language access checks; it is **not an unconditional command to break another module's encapsulation**.

## 2. Three Different Questions: Found, Invocable, Openable

When working with a reflected member, separate three layers:

1. **Does the member exist?** For instance, does `getDeclaredField("secret")` find the field or throw `NoSuchFieldException`.
2. **Can the caller access it under normal rules?** For instance, does `field.canAccess(object)` return `true` or `false`.
3. **Can the caller request access-check suppression?** `field.trySetAccessible()` or `field.setAccessible(true)` is subject to JPMS conditions.

```mermaid
flowchart TD
    A["getDeclaredField / getDeclaredMethod"] --> B{"Member found?"}
    B -- "No" --> C["NoSuchFieldException / NoSuchMethodException"]
    B -- "Yes" --> D{"canAccess(receiver)?"}
    D -- "Yes" --> E["Usable via reflection"]
    D -- "No" --> F{"trySetAccessible()?"}
    F -- "true" --> E
    F -- "false" --> G["Denied: need public API, opens, or valid configuration"]
    G --> H["setAccessible(true) will throw InaccessibleObjectException"]
```

The diagram depicts the typical branches when trying to access a non-public member. In practice, you also need to pass the right receiver, matching parameter types, check target exceptions, and respect special restrictions on `final` fields.

### 2.1. Choosing the Right API

| API | Question Answered | Notable Behavior |
| --- | --- | --- |
| `getDeclaredField(name)` | Is the field declared on this exact class? | Can return a private field; does not grant read permission |
| `getDeclaredMethod(name, types...)` | Is the method declared directly on this class? | Can return a private method; does not grant invoke permission |
| `getField(name)` | Is there a matching public field, including inherited ones? | Only finds public members; still subject to class/module access limits |
| `canAccess(receiver)` | Can the current caller use this reflected object? | Evaluates normal access or the access-check suppression flag |
| `trySetAccessible()` | Can the access-check suppression flag be enabled? | Returns `true` on success, `false` if JPMS denies it |
| `setAccessible(true)` | Requests enabling the access-check suppression flag | Throws `InaccessibleObjectException` if unable |
| `setAccessible(false)` | Restores normal access checks | Does not change module configuration |
| `Method.invoke`, `Field.get` | Performs the operation on the member | Can throw `IllegalAccessException` if unpermitted |

`AccessibleObject` is the base class of `Field`, `Method`, and `Constructor`. The same principles regarding the accessible flag and module boundaries apply to all three.

## 3. Exact Contract of `setAccessible(true)`

According to the Java SE 24 Javadoc, suppose a caller in class `C` wants to enable deep reflection for a member of declaring class `D`. Calling `setAccessible(true)` can succeed if **at least one** of the following conditions holds:

1. `C` and `D` are **in the same module**.
2. The member is `public`; `D` is a public class and `D`'s package is `exports`ed by its owning module to at least `C`'s module.
3. The member is `protected static`; `D` is a public class in a package exported to the caller and `C` is a subclass of `D`.
4. `D`'s package is `opens`ed by its owning module to at least `C`'s module.

For unnamed modules and `open module`s, packages are opened appropriately under the JPMS contract, so enabling accessibility can succeed when the object conditions are met.

### 3.1. Practical Interpretation Table

| Member | Module/Package Relationship | `setAccessible(true)` |
| --- | --- | --- |
| Private field | Caller and target in the same module | Can succeed |
| Public member of a public class | Package exported to caller | Can succeed |
| Protected static member | Caller is a valid subclass and package is exported | Can succeed |
| Private member | Different named module, package only exported | **Insufficient permission** |
| Private member | Different named module, package opened to caller | Can succeed |
| Package-private member | Different named module, package not opened | **Insufficient permission** |
| Protected instance method | Different named module, package not opened | **Insufficient permission to enable deep reflection** |
| Member in unnamed/open module | Package opened under module policy | Can succeed per contract |

Important point: the `protected static` exception for subclasses is a condition specifically documented in the Javadoc. **Do not** extrapolate this condition to private members or protected instance members when the package is not opened.

### 3.2. The Accessible Flag Is Not License to Modify Any Data

When `setAccessible(true)` succeeds, the reflected object suppresses certain Java language access checks when used. This **does not mean** rules for type safety, receiver, module ownership, or `final` field restrictions disappear.

In particular, the Javadoc specifies that `setAccessible(true)` cannot be used to enable **write** access for non-modifiable `final` fields such as:

- `static final` fields.
- `final` fields in hidden classes.
- `final` fields in record classes.

For such fields, enabling the accessible flag may only allow **reading**, not writing. Do not use Reflection to alter immutability, `final` fields, or internal JDK members as a routine application strategy.

## 4. How Does `exports` Differ from `opens`?

JPMS distinguishes normal API accessibility from deep reflection capability.

| Declaration | Purpose | Grants Deep Reflection on Private Members from Another Module? |
| --- | --- | --- |
| `requires com.example.model;` | Consumer declares dependency to read a module | Does not grant access by itself |
| `exports com.example.model.api;` | Publishes public types/members for API usage | **No** |
| `exports com.example.model.api to com.example.client;` | Conditionally publishes public API to a specified module | **No** |
| `opens com.example.model.api;` | Opens package for deep reflection from other modules | Yes |
| `opens com.example.model.api to com.example.inspector;` | Targeted opening to a specified module | Yes, for that module |
| `open module com.example.model { ... }` | Opens all packages of the module | Yes, though with broader scope |

**`exports` is not equivalent to `opens`.** A public class in an exported package allows users in another module to compile and call public APIs when the dependency is present. Attempting to read a `private` field of that class is a separate deep reflection requirement.

`opens` specifies the boundary the owning module approves for frameworks, serializers, ORMs, or introspection tools to access deeply. In projects where you control both modules, choose `opens package to module;` rather than opening everything.

### 4.1. `opens` Does Not Substitute for `exports` at Compile Time

If a module only declares:

```java
module com.example.model {
    opens com.example.model.api to com.example.inspector;
}
```

code in the consumer module is not necessarily allowed to `import com.example.model.api.Account;` at compile time: `opens` targets runtime reflection, not publishing public APIs for direct source-code references.

If the consumer needs both public API calls and deep reflection, the owning module can declare both:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.api to com.example.inspector;
}
```

Expose only the exact packages needed. In real designs, you can place DTOs, configuration models, or persistence models in a separate package to avoid unnecessarily opening the entire API.

## 5. Hands-On with Two Named Modules: Reproducing the Error When Only `exports` Is Present

Suppose there are two modules:

- `com.example.model` owns a public class with a `private` field.
- `com.example.inspector` is the consumer, which can call the public API yet tries to read the private field via Reflection.

Source layout:

```text
src/
  com.example.model/
    module-info.java
    com/example/model/api/Account.java
  com.example.inspector/
    module-info.java
    com/example/inspector/Main.java
```

This example is built in the learner's own test project and does not require modifying library or JDK source code.

### 5.1. Owning Module: Only Exporting Public API

File `src/com.example.model/module-info.java`:

```java
module com.example.model {
    exports com.example.model.api;
}
```

File `src/com.example.model/com/example/model/api/Account.java`:

```java
package com.example.model.api;

public class Account {
    private final String id = "DEMO-001";

    public String publicId() {
        return id;
    }
}
```

Because the package is exported, callers have permission to reference the public class `Account` and call `publicId()`. The `id` field remains a private member and does not become part of the public API just because the package is exported.

### 5.2. Consumer Module: Requesting to Read the Model

File `src/com.example.inspector/module-info.java`:

```java
module com.example.inspector {
    requires com.example.model;
}
```

File `src/com.example.inspector/com/example/inspector/Main.java`:

```java
package com.example.inspector;

import com.example.model.api.Account;
import java.lang.reflect.Field;
import java.lang.reflect.InaccessibleObjectException;

public class Main {
    public static void main(String[] args) throws Exception {
        Account account = new Account();
        Field field = Account.class.getDeclaredField("id");

        Module owner = field.getDeclaringClass().getModule();
        Module caller = Main.class.getModule();
        String packageName = field.getDeclaringClass()
                .getPackageName();

        System.out.println("public API: " + account.publicId());
        System.out.println("owner module: " + owner.getName());
        System.out.println("caller module: " + caller.getName());
        System.out.println("exported to caller: "
                + owner.isExported(packageName, caller));
        System.out.println("opened to caller: "
                + owner.isOpen(packageName, caller));

        System.out.println("canAccess before: "
                + field.canAccess(account));

        boolean enabled = field.trySetAccessible();
        System.out.println("trySetAccessible: " + enabled);

        try {
            field.setAccessible(true);
            System.out.println("private field: " + field.get(account));
        } catch (InaccessibleObjectException ex) {
            System.out.println("setAccessible failed: "
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Verification points:

- `getDeclaredField("id")` finds the private field and produces a `Field`.
- `publicId()` is still callable via `exports`.
- `owner.isExported(packageName, caller)` is `true`.
- `owner.isOpen(packageName, caller)` is `false`.
- `field.canAccess(account)` is initially `false`.
- `field.trySetAccessible()` returns `false`, without enabling the access flag.
- `field.setAccessible(true)` throws `InaccessibleObjectException`.

### 5.3. Compiling and Running

From the directory containing `src`, run on JDK 18+:

```bash
javac -d mods --module-source-path src -m com.example.model,com.example.inspector

java --module-path mods -m com.example.inspector/com.example.inspector.Main
```

This syntax uses `--module-source-path` with the directory structure shown above. If multiple JDKs are installed, make sure `javac` and `java` belong to compatible versions.

Illustrative output (unimportant details omitted):

```text
public API: DEMO-001
owner module: com.example.model
caller module: com.example.inspector
exported to caller: true
opened to caller: false
canAccess before: false
trySetAccessible: false
setAccessible failed: InaccessibleObjectException
```

This is a valid module-boundary error under the contract, **not a bug in `getDeclaredField()`**, nor proof that the JDK lost the field.

## 6. Proper Fix: Targeted Package Opening with `opens ... to ...`

If module `com.example.model` genuinely intends to allow consumer `com.example.inspector` deep access, update the owning module's declaration:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.api to com.example.inspector;
}
```

Recompile and run the same command as in Section 5. Now:

```text
exported to caller: true
opened to caller: true
canAccess before: false
trySetAccessible: true
private field: DEMO-001
```

`canAccess before` is still `false` because the private field has not yet had its access-check suppression flag enabled. Once `trySetAccessible()` succeeds, `setAccessible(true)` also succeeds; `field.get(account)` can read the value.

### 6.1. Why Open to the Exact Module?

The declaration:

```java
opens com.example.model.api to com.example.inspector;
```

grants deep reflection on that package to the specified module rather than to **all** modules. This is a powerful capability because not only the field in the example but other non-public members in the package can be accessed by eligible code in the target module.

Consider separating packages dedicated to serialization/ORM and opening only those packages. Opening an entire module usually grants broader scope than a framework requires.

### 6.2. Inside the Same Module That Owns the Code, Is `opens` Needed?

Not necessarily. According to the `setAccessible` Javadoc, if the caller and declaring class are in the **same module**, requesting accessibility for a member is generally allowed under same-module conditions (still without bypassing special field restrictions).

What needs to be verified is **module identity**, not just package name. Two classes with the same package name but belonging to different modules or class loaders do not necessarily share the same reflection permissions.

## 7. When You Cannot Edit the Module Declaration: Targeted `--add-opens`

In testing or integration environments, sometimes the source module belongs to a third-party library and `module-info.java` cannot be edited. The Java launcher supports configuring package opening at startup:

```bash
java --module-path mods --add-opens com.example.model/com.example.model.api=com.example.inspector -m com.example.inspector/com.example.inspector.Main
```

Syntax:

```text
--add-opens <source-module>/<package>=<target-module>
```

With the command above, module `com.example.model` opens package `com.example.model.api` to `com.example.inspector` **for that Java process**. The command does not modify compiled class files or `module-info.java`.

If the framework runs on the **classpath** (unnamed modules), you may see the syntax:

```bash
java --add-opens com.example.model/com.example.model.api=ALL-UNNAMED --class-path app.jar com.example.Main
```

`ALL-UNNAMED` represents all unnamed modules. Use this configuration only when genuinely needed for a trusted system, as it opens the package to all classpath code; a qualified named target is generally narrower.

### 7.1. `--add-exports` Does Not Replace `--add-opens`

These two runtime options serve different purposes:

| Option | Primary Effect | Permits Private Deep Reflection? |
| --- | --- | --- |
| `--add-exports source/pkg=target` | Exports package for public API access | No, if package is not open |
| `--add-opens source/pkg=target` | Opens package for deep reflection to target | Yes, subject to JPMS conditions |

If an application hits `InaccessibleObjectException` when reflecting a private field in another module, adding only `--add-exports` usually will not solve it.

**Priority:** have the owning module expose an appropriate public API; if a framework needs deep reflection, declare targeted `opens`. Only use `--add-opens` as a deployment configuration with a clear explanation of scope and risk, rather than broadly opening all internal JDK packages.

## 8. Using `trySetAccessible()` and `canAccess()` to Handle the Contract

### 8.1. `trySetAccessible()`: Returns `false` When Opening Is Not Possible

For a member permitted to be opened, `trySetAccessible()` sets the suppression flag and returns `true`. For a member blocked by a module boundary, it returns `false` rather than throwing `InaccessibleObjectException` like `setAccessible(true)`.

```java
Field field = Account.class.getDeclaredField("id");
Account account = new Account();

if (field.trySetAccessible()) {
    System.out.println(field.get(account));
} else {
    System.err.println(
            "Owning module has not opened package for deep reflection");
}
```

This pattern fits when deep reflection is **optional**: if not opened, the framework can use a public getter or decline the feature cleanly.

Do not call `trySetAccessible()`, ignore the boolean, and assume opening succeeded.

### 8.2. `canAccess(receiver)`: Checking Current Caller Permissions

`canAccess(Object)` checks whether the caller can use the reflected object, taking into account the accessible flag and current access-control rules.

```java
Field field = Account.class.getDeclaredField("id");
Account account = new Account();

System.out.println(field.canAccess(account)); // false before opening

if (field.trySetAccessible()) {
    System.out.println(field.canAccess(account)); // true
}
```

Notes about the receiver:

- For **instance fields/methods**, pass an object that is an instance of the declaring class or a compatible subtype.
- For **static members** or constructors, pass `null`.
- If you pass `null` for an instance member, or a receiver of the wrong type, `canAccess` throws `IllegalArgumentException` rather than merely returning `false`.

`canAccess` returns `true` for a public member to which the caller already has normal access, **even if `setAccessible(true)` was never called**. Therefore it is better suited to answer "can it be used right now?".

### 8.3. Do Not Use `isAccessible()` for New Access Checks

`AccessibleObject.isAccessible()` is deprecated because its name is misleading: it only reflects the state of the access-check suppression flag, **not** whether the caller can access the member under Java rules.

Use `canAccess(receiver)` when you want to check current permission, or `trySetAccessible()` when you want to request opening access with a fallback path.

## 9. Distinguishing Exceptions When Reflecting Members

| Error Location | Common Exception | Interpretation |
| --- | --- | --- |
| `getDeclaredField("missing")` | `NoSuchFieldException` | Field does not exist on the queried class |
| `getDeclaredMethod("missing")` | `NoSuchMethodException` | No method matching name + parameter types |
| `setAccessible(true)` | `InaccessibleObjectException` | Cannot disable Java language access checks due to access/module boundaries |
| `trySetAccessible()` | Value `false` | Request to enable flag was denied; no exception used for this branch |
| `field.get(target)` / `method.invoke(target)` | `IllegalAccessException` | Caller lacks current access permission |
| `method.invoke(target)` | `InvocationTargetException` | Target method threw an exception; the exception is wrapped |
| `canAccess(receiver)` | `IllegalArgumentException` | Receiver incompatible or `null` rule violated |
| `MethodHandles.privateLookupIn(...)` | `IllegalAccessException` | Missing privilege/reads/opens for lookup |

Example of layered error handling:

```java
import java.lang.reflect.Field;
import java.lang.reflect.InaccessibleObjectException;

static Object readRequiredField(Object target, String name)
        throws ReflectiveOperationException {
    Field field = target.getClass().getDeclaredField(name);

    try {
        field.setAccessible(true);
    } catch (InaccessibleObjectException ex) {
        throw new IllegalStateException(
                "No deep reflection access to "
                        + field.getDeclaringClass().getModule().getName()
                        + "/" + field.getDeclaringClass().getPackageName(),
                ex);
    }

    return field.get(target);
}
```

In a framework, report a clear configuration error and stop the feature requiring that permission if it cannot be opened. Do not catch `RuntimeException` and silently ignore all errors, as doing so makes it very hard to separate access errors from application logic bugs.

### 9.1. `IllegalAccessException` vs. `InaccessibleObjectException`

- `InaccessibleObjectException` occurs **when requesting access opening** via `setAccessible(true)` and JPMS denies it.
- `IllegalAccessException` can occur **when using a member** while still lacking access, such as calling `Method.invoke` on a private method without accessibility enabled.

Therefore, inspect the stack trace and the failing operation before deciding whether `opens` is needed or the API or receiver must be changed.

## 10. Observing Module Permissions with the `Module` API

In large applications, exceptions usually log the target module and package name. You can inspect them using public APIs:

```java
Class<?> targetType = Account.class;
Module targetModule = targetType.getModule();
Module callerModule = Main.class.getModule();
String targetPackage = targetType.getPackageName();

System.out.println("target module: " + targetModule.getName());
System.out.println("caller module: " + callerModule.getName());
System.out.println("exports to caller: "
        + targetModule.isExported(targetPackage, callerModule));
System.out.println("opens to caller: "
        + targetModule.isOpen(targetPackage, callerModule));
System.out.println("caller reads target: "
        + callerModule.canRead(targetModule));
```

These checks help describe **the module graph and package-opening permissions** in the current process.

Carefully note one detail of `Module.isExported(package, other)`: a package that is **opened** to the other module is also considered exported at **runtime**, so `isExported(...) == true` does not necessarily prove `module-info.java` contains an `exports` directive. To know whether deep reflection is allowed, check `isOpen(package, callerModule)` and the `setAccessible` conditions.

Neither `isOpen` nor `isExported` checks the read edge on its own; if diagnosing Module MethodHandles, also check `canRead`. For core reflection, the `AccessibleObject` Javadoc states that access checks on reflected objects **assume readability**, so reflection results should not be equated with every requirement of `MethodHandles.Lookup`.

### 10.1. Do Not Inspect Only the Package Name

A package is part of a runtime identity made up of module and class loader. When classes are loaded across multiple layers or plugins, two classes with the same name belonging to different modules/class loaders can have different access rights. Log `getModule()` and class loader when analyzing a hard issue.

## 11. `MethodHandles.privateLookupIn` Also Respects Module Boundaries

Core reflection and MethodHandle are both modern APIs, yet **`MethodHandles.privateLookupIn(...)` is not an unconditional shortcut** to obtain private access when a module has not opened a package.

`privateLookupIn(targetClass, callerLookup)` requires the caller lookup to have appropriate privileges. If the two classes belong to different modules, the Javadoc also specifies:

- The caller module **reads** the target module.
- The target module **opens** the package containing the target class to the caller module.

Example when the package is already opened:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

var lookup = MethodHandles.privateLookupIn(
        Account.class, MethodHandles.lookup());

VarHandle idHandle = lookup.findVarHandle(
        Account.class, "id", String.class);

String id = (String) idHandle.get(new Account());
System.out.println(id);
```

If the required permissions are missing, creating the private lookup can throw `IllegalAccessException`. Unlike `setAccessible(true)`, it does not use `InaccessibleObjectException` as the standard error for the lookup-granting step.

Use `MethodHandle`/`VarHandle` when a tool needs efficient dynamic invocation or access and has valid permissions. Do not replace `setAccessible` with `privateLookupIn` merely hoping to bypass encapsulation.

## 12. Better Design Than Arbitrarily Opening Private Members

In production systems, the goal is not always "make Reflection able to access it". Identify the data that needs to be exchanged and the trust boundary.

### 12.1. Prefer Explicit Public APIs

If an external module only needs an Account's ID, calling `account.publicId()` is a more stable solution than reading `private String id` with reflection.

Advantages:

- Does not depend on the class's internal structure.
- Does not require opening a package specifically for deep reflection.
- Less affected when fields are refactored.
- Easier to test and authorize the contract.

For serialization, consider appropriate DTO/record APIs instead of letting a framework read every private field of domain models.

### 12.2. When a Framework Truly Needs Reflection

If an ORM, DI container, serializer, or test framework must inspect non-public members:

1. Identify **the module actually executing the reflection code**.
2. Identify **the package containing the declaring class**.
3. Open the exact package to the exact module using `opens ... to ...`, when possible.
4. Only use `--add-opens` when you do not control the module declaration.
5. Re-verify with `trySetAccessible()` and integration tests.
6. Document the opened scope in build/deployment docs.
7. Avoid passing privileged MethodHandles or lookups to untrusted code.

If the framework sits on the classpath, an `ALL-UNNAMED` configuration has wider scope; consider modularizing or choosing a suitable adapter API.

### 12.3. Do Not Habitually Open Internal JDK Packages

Some `InaccessibleObjectException` errors appear when a library tries to introspect private fields of `java.base` or other JDK modules. Adding `--add-opens java.base/...=ALL-UNNAMED` may get the application running in one environment, yet it increases reliance on internal details and widens the access surface.

Prefer library versions that support JPMS, public APIs, or official framework configurations. Only open internal JDK packages when there is a clearly understood requirement, limited scope, and a plan to remove that dependency.

## 13. Test Matrix: Distinguishing export and open

With the `Account` example in Section 5, you can test these variations:

| Configuration of `com.example.model` | Expectation for Public `publicId()` | `trySetAccessible()` on Private `id` |
| --- | --- | --- |
| Only `exports com.example.model.api;` | Callable from consumer with `requires` | `false` |
| `exports` and `opens ... to com.example.inspector;` | Callable | `true` |
| Only `exports`, runtime adds `--add-opens` to inspector | Callable | `true` |
| `open module com.example.model` and appropriate public API export | Callable | `true` |
| Caller and target in the same module | Per class/member access rules | Can open private member |

These are checks for a **private instance field declared in a normal class**; special member kinds such as non-modifiable final fields have their own limits and must not be generalized from the table.

### 13.1. Write Tests Verifying Outcomes Instead of Relying on Error Messages

`InaccessibleObjectException.getMessage()` usually includes the unopened package and module names. The exact message wording is not a stable API to assert verbatim across JDK releases or vendors.

You should test:

- The exception class is `InaccessibleObjectException` when calling `setAccessible(true)` in a blocked configuration.
- `trySetAccessible()` returns `false`.
- `Module.isOpen(package, caller)` reflects the configuration.
- After opening the right package, `trySetAccessible()` returns `true` and a valid read operation succeeds.
- The public API continues to work before and after opening the package.

Do not use substrings of error messages as permission-decision logic.

## 14. Misconceptions to Avoid

| Misconception | Correct According to the Modern Contract |
| --- | --- |
| `getDeclaredField()` finding a private field means it can be read immediately | Metadata and permission to use a member are two separate layers |
| `setAccessible(true)` always bypasses `private` in every module | JPMS can reject it and throw `InaccessibleObjectException` |
| Having `exports` is enough for an ORM to read every private field | Deep reflection generally requires `opens` |
| `--add-exports` substitutes for `--add-opens` | The two launcher options serve different purposes |
| `trySetAccessible()` failure throws `InaccessibleObjectException` | Normally returns `false` when opening is not permitted |
| `canAccess(receiver)` and the accessible flag are always the same value | `canAccess` also considers normal caller access |
| `isAccessible()` is the modern way to query access | This method is deprecated; use `canAccess` |
| `privateLookupIn` can cross an unopened module boundary | Requires sufficient lookup privilege, read edge, and package `opens` |
| Permission to read a private final field means permission to write it | Some final fields do not permit enabling write access |
| Simply adding module-opening flags is sustainable design | Prefer public APIs, targeted opening, and least privilege |

## 15. Self-Check Exercises

**Exercise 1.** Why can `Account.class.getDeclaredField("id")` find the field yet `field.get(account)` still throw `IllegalAccessException`?

*Answer:* `getDeclaredField` only returns metadata. Reading the field must pass access checks; a private field has not been permitted to the caller or has not successfully enabled accessibility.

**Exercise 2.** Module A `exports p;`, module B has `requires A;`. Can B call `setAccessible(true)` to read a private field of a public class in `p`?

*Answer:* Not from `exports` alone. A must open `p` to B via `opens p to B;` or a corresponding runtime option, unless another condition of `setAccessible` is satisfied.

**Exercise 3.** What is the difference between `setAccessible(true)` and `trySetAccessible()` when a module does not permit deep reflection?

*Answer:* `setAccessible(true)` throws `InaccessibleObjectException`; `trySetAccessible()` returns `false` when the flag cannot be enabled.

**Exercise 4.** When do you pass `null` to `canAccess(obj)`?

*Answer:* When the reflected object is a static field/method or a constructor. For instance fields/methods, pass a receiver matching the declaring class or a subtype.

**Exercise 5.** State the syntax to open package `com.example.model.api` from module `com.example.model` to module `com.example.inspector` when launching the JVM.

*Answer:* `--add-opens com.example.model/com.example.model.api=com.example.inspector`.

**Exercise 6.** Does `Module.isExported(package, other)` returning `true` prove that `module-info.java` has an `exports` line?

*Answer:* No. A package that is `opens`ed to the other module is also treated as exported at runtime. Use `isOpen(package, other)` to check deep reflection capability.

**Exercise 7.** Should you apply `--add-opens java.base/java.lang=ALL-UNNAMED` by default to resolve every Reflection error?

*Answer:* No. Diagnose the specific module/package, prefer public APIs or JPMS-compatible libraries, and only open narrow, controlled scopes.

**Exercise 8.** If `MethodHandles.privateLookupIn` fails with `IllegalAccessException`, does that prove `setAccessible(true)` must fail identically?

*Answer:* Not completely. The two APIs have different access-check contracts; `privateLookupIn` also requires a read edge across modules and a caller lookup with full privilege access. Check the conditions of the specific API being used.

## 16. Remember

`setAccessible(true)` is not a key that unlocks every private member. On modern JDKs, suppressing access checks must satisfy JPMS conditions; if the owning module does not permit it, `InaccessibleObjectException` indicates the request was denied. `trySetAccessible()` lets you check whether opening access is possible via a boolean return value.

**`exports` is for public APIs; `opens` is for deep reflection.** When opening to another module is needed, open the exact package to the exact consumer, or configure targeted `--add-opens`. Do not broadly open internal JDK packages or use Reflection as a substitute for public API design.

Java 18 and onward have a more modern Reflection implementation, yet this contract remains valid: finding a member, having access to it, and being allowed to disable access checks are distinct issues. Good design means **using public APIs first, and only using deep reflection when justified and permitted by the owning module**.

### Official Reference Documentation

- [Oracle Java SE 24 — AccessibleObject: setAccessible, trySetAccessible, canAccess](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Oracle Java SE 24 — InaccessibleObjectException](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html).
- [Oracle Java SE 24 — Module: isOpen, isExported, canRead](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html).
- [Oracle JDK 24 — java command: --add-opens and --add-exports](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html).
- [Oracle Java SE 24 — MethodHandles.privateLookupIn](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.html).
- [Oracle Java SE 24 — Field](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/reflect/Field.html).
- [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
