# `privateLookupIn` and Cross-Module Access Conditions

`MethodHandles.privateLookupIn(targetClass, callerLookup)` was added in Java 9 to create a `MethodHandles.Lookup` with private access to a target class. This API is useful when a library or framework needs to operate on private members using a Method Handle or VarHandle while the application runs on the Java Platform Module System (JPMS).

`privateLookupIn` respects module boundaries. Private access is granted only when the caller lookup has sufficient privileges, the caller module reads the target module, and the package containing the target class is opened to the caller module when the two classes reside in different modules. A package that is `exports` is not necessarily `opens`.

## 1. What is `MethodHandles.Lookup`?

`MethodHandles.Lookup` is an object representing the access rights that a piece of code can use to look up or create a Method Handle. It acts as a capability: the lookup's privileges are determined at the point where the lookup is created and are constrained by the class, package, module, and lookup modes.

`MethodHandles.lookup()` creates a lookup bound to the current calling class. Therefore, the location where this method is called is critical:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
```

If the line above resides in `com.example.Service`, the lookup is bound to `Service` and the privileges that class possesses. A helper in another module that calls `MethodHandles.lookup()` receives the helper's privileges, and does not automatically inherit the privileges of the helper's caller.

`MethodHandles.publicLookup()` only provides broad public access. It does not have private privileges to serve as the caller lookup for `privateLookupIn`.

## 2. What does `privateLookupIn` do?

Signature:

```java
public static MethodHandles.Lookup privateLookupIn(
    Class<?> targetClass,
    MethodHandles.Lookup callerLookup
) throws IllegalAccessException
```

The method creates a new lookup whose `lookupClass()` is `targetClass`. The new lookup allows access to the private members of the target class, within the bounds of the privileges permitted by the Java module system.

Example when the target class and calling class are in the same module:

```java
MethodHandles.Lookup privateLookup =
    MethodHandles.privateLookupIn(Target.class, MethodHandles.lookup());

VarHandle value = privateLookup.findVarHandle(
    Target.class, "value", int.class);
```

In this case, the package does not need to declare `opens` to its own module. However, the caller lookup must still have both `PRIVATE` and `MODULE` privileges.

When the target class is in another module, additional conditions regarding readability and package openness apply.

## 3. Required conditions for the caller lookup

The caller lookup passed to `privateLookupIn` must have both lookup modes:

- `MethodHandles.Lookup.PRIVATE`: allows the lookup to represent the private access rights of the calling class.
- `MethodHandles.Lookup.MODULE`: allows the lookup to perform privilege transfer across module boundaries according to the API's rules.

Quick check:

```java
MethodHandles.Lookup caller = MethodHandles.lookup();
int modes = caller.lookupModes();

boolean hasPrivate =
    (modes & MethodHandles.Lookup.PRIVATE) != 0;
boolean hasModule =
    (modes & MethodHandles.Lookup.MODULE) != 0;
```

If either privilege is missing, `privateLookupIn` throws `IllegalAccessException`. `publicLookup()` does not satisfy this requirement. A lookup whose privileges have been reduced via `dropLookupMode(...)` may also no longer qualify.

Do not create a caller lookup from a location without appropriate privileges and expect `privateLookupIn` to elevate its privileges. This method is not a mechanism to bypass access control.

## 4. Readability: the caller module must read the target module

When the two classes reside in different named modules, the module containing the caller lookup must read the module containing the target class.

Typically, a read relationship is established with `requires` in `module-info.java`:

```java
module caller.mod {
    requires target.mod;
}
```

`requires target.mod` creates a readability relationship from `caller.mod` to `target.mod`. Without a read relationship, `privateLookupIn` throws `IllegalAccessException`, even if the target package has been opened to the caller.

This relationship can be observed using the module API:

```java
Module callerModule = caller.lookupClass().getModule();
Module targetModule = targetClass.getModule();

boolean canRead = callerModule.canRead(targetModule);
```

At runtime, a read edge can be added using the option:

```bash
--add-reads caller.mod=target.mod
```

This option only adds readability. It does not automatically open private packages of the target module.

## 5. Package openness: `opens` differs from `exports`

This is the most common point of confusion when using `privateLookupIn` across modules.

| Declaration | Permits | Does not automatically permit |
| --- | --- | --- |
| `exports p` | Other modules access exported public types and public members in package `p`, following Java access rules. | Private access to classes in the package. |
| `opens p` | Opens package `p` for deep reflection/runtime access by other modules. | Making the package importable at compile time. |
| `opens p to caller.mod` | Opens package `p` only to module `caller.mod`. | Opening the package to all modules. |
| `open module target.mod` | Opens all packages of the module for deep reflection. | Automatically exporting all packages at compile time. |

Example of a module exporting a public API while opening an internal package only to one caller:

```java
module target.mod {
    exports target.api;
    opens target.internal to caller.mod;
}
```

In this example:

- The caller can import public types in `target.api`.
- The caller cannot obtain private access in `target.api` merely because the package is exported.
- The caller can use `privateLookupIn` with classes in `target.internal` if the caller has readability and sufficient lookup modes.
- `target.internal` still does not become a package that can be imported directly from the source code of `caller.mod`, because it has not been exported.

Therefore, a package can be opened for private lookup without being exported. When the target type cannot be imported, the application can obtain `Class<?>` through an appropriate class-loading mechanism, and then use the lookup to find constructors or members.

## 6. Complete conditions when crossing module boundaries

With caller and target in two different named modules, the following must be satisfied simultaneously:

1. The caller lookup has `PRIVATE` and `MODULE` modes.
2. The module of the caller lookup reads the module containing the target class.
3. The target module opens the package containing the target class to the caller module.

If any condition is not met, `privateLookupIn` throws `IllegalAccessException`.

Package openness can be checked with:

```java
String packageName = targetClass.getPackageName();
boolean isOpen = targetModule.isOpen(packageName, callerModule);
```

Do not use `targetModule.isExported(packageName, callerModule)` as a substitute for the `isOpen` check. Export and open are two different permissions.

## 7. Privileges of the returned lookup

`privateLookupIn` returns a new lookup bound to the target class. The caller's lookup is not modified.

When the two classes are in the same module, the new lookup has full privilege access within that module, provided the caller lookup meets the requirements.

When crossing to another module, the new lookup retains `PRIVATE` privilege for the target class but loses `MODULE` privilege. Therefore:

- `lookupClass()` is the target class.
- `PRIVATE` mode is still present.
- `MODULE` mode is no longer present.
- `hasFullPrivilegeAccess()` returns `false` for a cross-module lookup.

This means the new lookup can access private members of the target class, but does not have all the special privileges that a full-privilege lookup within the target module has. Do not confuse private access to a single class with full privilege access across the entire module.

Check:

```java
System.out.println(privateLookup.lookupClass());
System.out.println(
    (privateLookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0);
System.out.println(
    (privateLookup.lookupModes() & MethodHandles.Lookup.MODULE) != 0);
System.out.println(privateLookup.hasFullPrivilegeAccess());
```

`hasFullPrivilegeAccess()` is available in current JDKs such as Java 17. When writing code compatible with Java 9, note that the privilege-checking API has evolved across JDK versions.

## 8. Complete example with three modules

This example creates three modules:

- `target.mod` contains a class with a private field. Package `target.internal` is selectively opened to `caller.mod` and `caller.noread`, but not exported.
- `caller.mod` has `requires target.mod`, so it reads the target module.
- `caller.noread` does not declare `requires target.mod`, so it has no readability.

Directory structure:

```text
src/
  target.mod/
    module-info.java
    target/api/PublicBox.java
    target/api/SameModuleProbe.java
    target/internal/SecretBox.java
  caller.mod/
    module-info.java
    caller/app/Main.java
  caller.noread/
    module-info.java
    caller/noread/Main.java
```

**`src/target.mod/module-info.java`**

```java
module target.mod {
    exports target.api;
    opens target.internal to caller.mod, caller.noread;
}
```

**`src/target.mod/target/api/PublicBox.java`**

```java
package target.api;

public class PublicBox {
    private String secret = "public-but-not-open";
    public PublicBox() {}
}
```

**`src/target.mod/target/internal/SecretBox.java`**

```java
package target.internal;

public class SecretBox {
    private int value = 7;
    public SecretBox() {}
}
```

**`src/target.mod/target/api/SameModuleProbe.java`**

```java
package target.api;

import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import target.internal.SecretBox;

public class SameModuleProbe {
    private SameModuleProbe() {}

    public static void run() throws Exception {
        MethodHandles.Lookup lookup = MethodHandles.privateLookupIn(
            SecretBox.class, MethodHandles.lookup());
        VarHandle value = lookup.findVarHandle(
            SecretBox.class, "value", int.class);

        SecretBox instance = new SecretBox();
        value.set(instance, 42);
        System.out.println("same-module private access: " + value.get(instance));
        System.out.println(
            "same-module full privilege: " + lookup.hasFullPrivilegeAccess());
    }
}
```

This code runs inside `target.mod`, so it can open a private lookup into another package in the same module without needing `opens target.internal` declared to itself.

**`src/caller.mod/module-info.java`**

```java
module caller.mod {
    requires target.mod;
}
```

**`src/caller.mod/caller/app/Main.java`**

```java
package caller.app;

import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;
import target.api.PublicBox;
import target.api.SameModuleProbe;

public class Main {
    public static void main(String[] args) throws Throwable {
        SameModuleProbe.run();

        MethodHandles.Lookup caller = MethodHandles.lookup();
        Class<?> targetClass = Class.forName("target.internal.SecretBox");
        MethodHandles.Lookup privateLookup =
            MethodHandles.privateLookupIn(targetClass, caller);
        VarHandle value = privateLookup.findVarHandle(
            targetClass, "value", int.class);

        Object instance = privateLookup.findConstructor(
            targetClass, MethodType.methodType(void.class)).invoke();

        System.out.println("cross-module before: " + value.get(instance));
        value.set(instance, 42);
        System.out.println("cross-module after: " + value.get(instance));
        System.out.println("cross-module PRIVATE mode: "
            + ((privateLookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0));
        System.out.println("cross-module MODULE mode: "
            + ((privateLookup.lookupModes() & MethodHandles.Lookup.MODULE) != 0));
        System.out.println("cross-module full privilege: "
            + privateLookup.hasFullPrivilegeAccess());

        try {
            MethodHandles.privateLookupIn(PublicBox.class, caller);
            throw new AssertionError("exported but unopened package was accepted");
        } catch (IllegalAccessException expected) {
            System.out.println("exported but not opened: IllegalAccessException");
        }

        try {
            MethodHandles.privateLookupIn(targetClass, MethodHandles.publicLookup());
            throw new AssertionError("public lookup gained private access");
        } catch (IllegalAccessException expected) {
            System.out.println("lookup without PRIVATE: IllegalAccessException");
        }
    }
}
```

The caller does not import `target.internal.SecretBox`, because that package is not exported. `Class.forName` obtains `Class<?>`; the lookup with private privileges then finds the constructor and field.

**`src/caller.noread/module-info.java`**

```java
module caller.noread {
}
```

**`src/caller.noread/caller/noread/Main.java`**

```java
package caller.noread;

import java.lang.invoke.MethodHandles;

public class Main {
    public static void main(String[] args) throws Exception {
        Class<?> target = Class.forName("target.internal.SecretBox");
        try {
            MethodHandles.privateLookupIn(target, MethodHandles.lookup());
            throw new AssertionError("module without readability was accepted");
        } catch (IllegalAccessException expected) {
            System.out.println("module without readability: IllegalAccessException");
        }
    }
}
```

Compile all three modules with JDK 17:

```bash
javac --release 17 -Xlint:all -d out --module-source-path src -m target.mod,caller.mod,caller.noread
```

Run the module with readability:

```bash
java --module-path out -m caller.mod/caller.app.Main
```

Run the module without readability:

```bash
java --module-path out --add-modules target.mod -m caller.noread/caller.noread.Main
```

Exact stdout:

```text
same-module private access: 42
same-module full privilege: true
cross-module before: 7
cross-module after: 42
cross-module PRIVATE mode: true
cross-module MODULE mode: false
cross-module full privilege: false
exported but not opened: IllegalAccessException
lookup without PRIVATE: IllegalAccessException
module without readability: IllegalAccessException
```

The example confirms three points: same-module does not require `opens`; cross-module requires both readability and qualified `opens`; an `exports`-only package is insufficient for private lookup.

## 9. Opening a package with runtime options

If `module-info.java` of the target module cannot be modified, the runtime environment can open a specific package using `--add-opens`:

```bash
java --module-path out --add-opens target.mod/target.internal=caller.mod -m caller.mod/caller.app.Main
```

If the caller also does not yet read the target module, a read edge can be added:

```bash
java --module-path out --add-reads caller.mod=target.mod --add-opens target.mod/target.internal=caller.mod -m caller.mod/caller.app.Main
```

`--add-opens` and `--add-reads` address two different conditions. `--add-exports` only opens public access at the package level; it does not replace `--add-opens` when private lookup is needed.

For production applications, prefer declaring `opens p to caller.mod` explicitly in the module descriptor if you control the target module. Use command-line options when needed for deployment configuration, testing, or integration with external modules.

## 10. Distinguishing access errors from member-lookup errors

`privateLookupIn` may succeed while the subsequent member lookup still fails. Distinguish the steps:

| Step | Possible error | Meaning |
| --- | --- | --- |
| Create private lookup | `IllegalAccessException` | Missing PRIVATE/MODULE, missing readability, or package not opened. |
| Find field/method/constructor | `NoSuchFieldException`, `NoSuchMethodException` | Member name or type does not match. |
| Find member without corresponding privilege | `IllegalAccessException` | Lookup lacks sufficient privilege for that member. |
| Invoke MethodHandle with wrong descriptor | `WrongMethodTypeException` | Argument types or return type do not match MethodType. |
| Invoke handle with wrong runtime object type | `ClassCastException` | Reference cast failed at runtime. |

For example, `privateLookupIn` grants access to the target class but does not itself verify that a field named `value` exists. `findVarHandle(targetClass, "value", int.class)` still requires the correct field name and type.

## 11. Diagnosing `IllegalAccessException`

When `privateLookupIn` throws `IllegalAccessException`, check in order:

1. Does `callerLookup.lookupModes()` have both `PRIVATE` and `MODULE`?
2. Does `callerLookup.lookupClass().getModule()` read `targetClass.getModule()`?
3. Is the package of `targetClass` opened specifically to the module of the caller lookup?
4. Does the package name in `opens` match the target class's package?
5. Does the qualified `opens` specify the exact caller module name?
6. If using `--add-opens` or `--add-reads`, are the options being passed to the actual running JVM process?

Diagnostic snippet:

```java
MethodHandles.Lookup caller = MethodHandles.lookup();
Class<?> targetClass = Target.class;
Module callerModule = caller.lookupClass().getModule();
Module targetModule = targetClass.getModule();
String packageName = targetClass.getPackageName();

System.out.println("caller modes: " + caller.lookupModes());
System.out.println("caller reads target: " + callerModule.canRead(targetModule));
System.out.println("target package open: "
    + targetModule.isOpen(packageName, callerModule));
```

Do not look only at `exports` when diagnosing. A package can export a public API while remaining closed to private lookup.

## 12. Design and security principles

- **Create the lookup at the right trust boundary:** call `MethodHandles.lookup()` in a class with valid privileges and pass the lookup to the exact component that needs it.
- **Do not distribute private lookups indiscriminately:** a lookup is a capability; the recipient can use it to find private members permitted by the lookup.
- **Open packages selectively:** prefer `opens package.name to trusted.module` instead of opening the entire module.
- **Keep module descriptors explicit:** document which module needs to read and which package is opened to it.
- **Do not treat `exports` as deep reflection permission:** public API and private access serve different purposes.
- **Check privileges before creating handles:** distinguish errors at the lookup step from errors when invoking handles.
- **Do not use private lookup as a substitute for API design:** if multiple modules frequently need access to private state, consider providing a public API with a stable contract.
- **Avoid storing high-privilege lookups in untrusted shared areas:** limit the lifetime and sharing scope of the capability.

`privateLookupIn` is a tool for frameworks, adapters, and integrations that need controlled access. It should not become the default way to access internals across every module.

## 13. Common mistakes

1. **Confusing `exports` with `opens`.** Exporting a public API does not permit private lookup; the package must be opened.
2. **Declaring only `opens` and forgetting readability.** The caller module must still read the target module.
3. **Adding only `--add-reads`.** Readability does not automatically open packages; `opens` or `--add-opens` is required.
4. **Using `publicLookup()`.** This lookup lacks the required `PRIVATE` and `MODULE` modes.
5. **Creating the lookup in an unprivileged helper.** Privileges are tied to the class that executes `MethodHandles.lookup()`, not automatically taken from an external caller.
6. **Assuming a cross-module private lookup has full privilege.** The returned lookup loses `MODULE`, so `hasFullPrivilegeAccess()` is `false`.
7. **Importing a package that is only opened.** `opens` permits deep access at runtime but does not allow importing the package at compile time.
8. **Assuming `privateLookupIn` mutates the caller lookup.** The method returns a new lookup; the original lookup is unchanged.
9. **Confusing lookup creation errors with field-lookup errors.** `IllegalAccessException` at `privateLookupIn` differs from `NoSuchFieldException` from `findVarHandle`.
10. **Opening an entire module when only one package is needed.** Use qualified `opens` to limit privileges.

## 14. Key takeaways

1. `MethodHandles.privateLookupIn` was introduced in Java 9 to create a lookup with private access to a target class.
2. The caller lookup requires both `PRIVATE` and `MODULE` modes.
3. When caller and target are in different modules, the caller module must read the target module.
4. The package containing the target class must be opened to the caller module; `exports` does not substitute for `opens`.
5. Within the same module, opening the package to itself is not required, but the caller lookup still needs sufficient modes.
6. A cross-module lookup retains `PRIVATE` but loses `MODULE`, so `hasFullPrivilegeAccess()` returns `false`.
7. `--add-opens` opens packages; `--add-reads` adds readability; the two options do not replace each other.
8. A lookup is a sensitive capability; share it only with trusted components and open packages only to the extent necessary.