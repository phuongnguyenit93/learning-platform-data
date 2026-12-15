# Distinguishing --add-exports from --add-opens When Diagnosing Access Errors

> **Chapter:** Reflection Access Control — **Module:** `JAVA_VERSION_JAVA18`. This lesson analyzes the access contract of the Java Platform Module System (JPMS), especially when using `Class`, `Method`, `Field`, `Constructor`, `AccessibleObject`, and `MethodHandles`. The two options `--add-exports` and `--add-opens` remain useful for diagnosing errors on modern JDKs, yet they open **two different permission levels**. Prefer fixing module design or upgrading libraries rather than keeping overly broad permission-opening flags in production.

An `IllegalAccessException` when invoking a public method of a class in an unexported package **is not the same** as an `InaccessibleObjectException` when trying to call `setAccessible(true)` on a private field. The first case typically involves **public API** access across a module boundary; the second involves **deep reflection** — an operation intentionally bypassing Java language access checks.

The two corresponding diagnostic options:

- `--add-exports source.module/package=target.module`: adds *package export* permission so code in the target module can access `public` types and their eligible `public` members when other access conditions are satisfied.
- `--add-opens source.module/package=target.module`: opens the package to the target module for **runtime deep reflection**, including the ability to call `trySetAccessible()` or `setAccessible(true)` to access non-public members.

Neither option turns `private` into `public` in Java source, automatically adds `requires` dependencies for every scenario, or fixes missing method/signature errors. Diagnose the exact boundary before adding flags.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish three concepts in JPMS: **module readability**, **exports**, and **opens**.
2. Choose `--add-exports` when access to a **public API** in an unexported package is needed, especially during compilation or linking.
3. Choose `--add-opens` when a framework needs **deep reflection** into non-public fields/methods/constructors at runtime.
4. Explain the difference between `IllegalAccessException`, `InaccessibleObjectException`, compile errors, and `IllegalAccessError`.
5. Use `AccessibleObject.trySetAccessible()`, `canAccess()`, `Module.isExported()`, and `Module.isOpen()` to gather evidence.
6. Run an example with **two named modules** to observe results before and after each flag.
7. Propose sustainable fixes in `module-info.java` rather than maintaining unlimited permission flags.

## 2. Three Boundaries to Keep Separate

JPMS adds module boundaries alongside Java's `public`, `protected`, package-private, and `private`. To use a type in another module's package, three distinct conditions must be examined.

| Boundary | Example | Effect |
|---|---|---|
| **Readability** | `requires demo.vault;` | Caller module reads the module containing the API |
| **Exports** | `exports vault.api;` | Lets code in other modules use `public` types in the package and their corresponding public members |
| **Opens** | `opens vault.internal to demo.client;` | Lets a specific module perform deep reflective access into the package at runtime |

A module can **be read** while its package remains unexported. A class can be found by name via `Class.forName(...)` yet Java still denies calling its constructor or reading its fields. Being able to **find metadata** does not mean having permission to **use the member**.

### 2.1. `exports` Is Not Equivalent to `opens`

In `module-info.java`:

```java
module demo.vault {
    exports vault.api;
    opens vault.model to demo.client;
}
```

- `vault.api` is exported: callers have normal access to the `public` API when module readability matches. Exporting **does not** automatically grant permission to read private fields via reflection.
- `vault.model` is opened specifically to `demo.client`: at runtime, code in that module can perform deep reflection if it calls the appropriate access-enabling API. Opening a package **does not** grant permission to import classes in that package into another module's source at compile time.

Target-list syntax is supported, such as `exports vault.api to demo.client, demo.tool;` or `opens vault.model to demo.client, demo.tool;`. In real projects, prefer the smallest possible target list.

### 2.2. `opens` Does Not Call `setAccessible` Automatically

Once a package is opened, private fields **remain private**. Reflection code still normally has to request access-check suppression via `trySetAccessible()` or `setAccessible(true)` before `Field.get`, `Field.set`, or `Method.invoke` on private members. `--add-opens` allows that request to succeed, rather than turning private members into public ones automatically.

### 2.3. An Open Package Also Has Runtime Effects for Public Types

At runtime, a package opened to a module is treated as exported to that module in certain access checks. Thus `Module.isExported(pkg, callerModule)` can return `true` when a package is opened via `--add-opens`. However, **compile time** still strictly distinguishes `exports` from `opens`: opening a package does not allow Java source to arbitrarily import classes from that package.

## 3. Comparison Table of the Two Launcher Options

| Criterion | `--add-exports` | `--add-opens` |
|---|---|---|
| Primary goal | Exposes additional **public API surface** of a package | Permits **runtime deep reflection** |
| With `public` types and `public` members | Yes, if language/module permissions match | Can permit reflective access at runtime |
| With `private` fields of a class in another module | Insufficient | Can use `trySetAccessible`/`setAccessible` to access |
| Effective when `javac` compiles code importing APIs? | **Yes**, via `javac --add-exports` when supported | **No**, grants no compile-time import permission |
| Option for `java` launcher? | Yes | Yes |
| Scope | Package of source module to target module | Package of source module to target module |
| Form for libraries running on classpath | `=ALL-UNNAMED` | `=ALL-UNNAMED` |
| Risk | Depends on unpublished public APIs | Exposes all non-public internals to target, easily breaking invariants |
| Long-term alternative | Export the proper API or use another public API | Scoped `opens ... to ...`, SPI/DTO/accessor, upgrade framework |

Standard syntax:

```text
java --add-exports source.module/package.name=target.module ...
java --add-opens   source.module/package.name=target.module ...
```

The `--add-exports=source.module/package.name=target.module` and `--add-opens=source.module/package.name=target.module` forms are also supported by modern launchers.

## 4. Read the Error Message Before Choosing a Flag

Errors can occur at different stages.

| Symptom | Typical Stage | Diagnosis |
|---|---|---|
| Compiler reports package belongs to module X but is not exported | `javac` with import/static type reference | Needs an exported public API; compile-time `--add-exports` can help diagnose |
| `IllegalAccessError` on compiled code | Runtime bytecode linkage/access | Public API not properly exported or mismatch between compile and runtime configs |
| `IllegalAccessException` from `Constructor.newInstance`/`Method.invoke` | Normal Java reflection | Member/package denies access under access rules; check exports, type visibility, instance/static |
| `InaccessibleObjectException` from `setAccessible(true)` | Attempting to enable deep reflection | Package not opened to caller module or non-suppressible case |
| `trySetAccessible() == false` | Attempting to enable deep reflection | Permission request denied; check `opens` and caller module |
| `NoSuchMethodException`, `NoSuchFieldException` | Member lookup | Not a pure module access error; check name/signature, overloads, inheritance |
| `ClassNotFoundException` | Class loading | Check classpath/module path, class loader, and module resolution before adding flags |
| `InvocationTargetException` with business error cause | Target method started running and threw an error | Read `getCause()`; do not assume `--add-opens` is needed |
| `ExceptionInInitializerError` | Class initialization failed | Check static initializer; access flags are not necessarily the cause |

`Class.getDeclaredMethod(...)` or `getDeclaredField(...)` can find metadata for private members without meaning the caller is allowed to invoke/get them. Errors typically appear when actually calling `Method.invoke`, `Field.get`, or attempting `setAccessible(true)`.

### 4.1. Avoid Choosing a Flag Solely from the Word "Access"

An `IllegalAccessException` in reflection does not necessarily stem from a missing `--add-exports`. For instance, you may have found a `private` member without enabling check suppression; exporting the package still will not allow calling it from another module. Conversely, calling a `public` method of a `public` class in an unexported package can fail without touching private data.

Identify whether the member is `public` or non-public, whether the declaring class is `public`, which module owns the package, whether the caller module is named or unnamed, and whether the failure occurs at compile, lookup, access suppression, or invocation.

## 5. Two-Named-Module Experiment

The following experiment uses only learner-created modules. It does not use `jdk.internal.*`, `sun.*`, or techniques modifying JDK private fields. Thus you can compare both flags without depending on volatile internal APIs.

**Objective:** module `demo.vault` contains a `public` class in an **unexported** package; module `demo.client` performs reflection on a public constructor, a public method, and a private field.

### 5.1. Directory Structure

```text
reflection-access-lab/
  src/
    demo.vault/
      module-info.java
      vault/
        internal/
          SecretBox.java
    demo.client/
      module-info.java
      client/
        Main.java
  out/
```

All Java files here are illustrative content for the learner to create in a separate lab directory, not files a worker needs to generate inside the documentation module.

### 5.2. Data-Containing Module: `demo.vault`

File `src/demo.vault/module-info.java`:

```java
module demo.vault {
    // Neither exports nor opens vault.internal.
}
```

File `src/demo.vault/vault/internal/SecretBox.java`:

```java
package vault.internal;

public class SecretBox {
    private final String secret = "private-token";

    public SecretBox() {}

    public String publicSummary() {
        return "public-summary";
    }

    private String privateSummary() {
        return "secret=" + secret;
    }
}
```

Both class `SecretBox` and `publicSummary()` are `public`, yet package `vault.internal` is **not exported**. That is the JPMS boundary. Field `secret` and method `privateSummary()` are non-public members — the deep reflection boundary.

### 5.3. Client Module: `demo.client`

File `src/demo.client/module-info.java`:

```java
module demo.client {
    requires demo.vault;
}
```

`requires demo.vault` lets `demo.client` read the source module and forces that module to be resolved at runtime. However, `requires` **does not** automatically open package `vault.internal`.

File `src/demo.client/client/Main.java`:

```java
package client;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.InaccessibleObjectException;

public class Main {
    public static void main(String[] args) throws Exception {
        Class<?> type = Class.forName("vault.internal.SecretBox");
        Module source = type.getModule();
        Module caller = Main.class.getModule();
        String pkg = type.getPackageName();

        System.out.println("Source module = " + source.getName());
        System.out.println("Caller module = " + caller.getName());
        System.out.println("Exported to caller = " +
                source.isExported(pkg, caller));
        System.out.println("Open to caller = " +
                source.isOpen(pkg, caller));

        Constructor<?> constructor = type.getConstructor();
        Object instance = null;

        try {
            instance = constructor.newInstance();
            System.out.println("Public constructor: SUCCESS");
        } catch (ReflectiveOperationException e) {
            System.out.println("Public constructor: " +
                    e.getClass().getSimpleName());
        }

        if (instance != null) {
            Method publicMethod = type.getMethod("publicSummary");
            System.out.println("Public method: " +
                    publicMethod.invoke(instance));
        }

        Field privateField = type.getDeclaredField("secret");
        boolean deepAccess = privateField.trySetAccessible();
        System.out.println("Private field trySetAccessible = " +
                deepAccess);

        if (deepAccess && instance != null) {
            System.out.println("Private field value = " +
                    privateField.get(instance));
        } else if (!deepAccess) {
            try {
                privateField.setAccessible(true);
            } catch (InaccessibleObjectException e) {
                System.out.println("setAccessible failure = " +
                        e.getClass().getSimpleName());
            }
        }

        Method privateMethod =
                type.getDeclaredMethod("privateSummary");
        boolean privateMethodEnabled =
                privateMethod.trySetAccessible();

        System.out.println("Private method trySetAccessible = " +
                privateMethodEnabled);

        if (privateMethodEnabled && instance != null) {
            System.out.println("Private method result = " +
                    privateMethod.invoke(instance));
        }
    }
}
```

The program **does not import** `vault.internal.SecretBox` in client source; it uses the class name as a string to test runtime permissions. Section 7 illustrates direct compile-time importing.

### 5.4. Compiling Both Modules

From `reflection-access-lab`:

```text
javac --module-source-path src -d out -m demo.vault,demo.client
```

This command does not need `--add-exports`, because the client only uses `Class.forName` and public Reflection APIs; there is no source-level reference to `SecretBox`.

### 5.5. Case A: No Flags

```text
java --module-path out -m demo.client/client.Main
```

Typical output:

```text
Source module = demo.vault
Caller module = demo.client
Exported to caller = false
Open to caller = false
Public constructor: IllegalAccessException
Private field trySetAccessible = false
setAccessible failure = InaccessibleObjectException
Private method trySetAccessible = false
```

The JVM can load `Class<?>` and call `getDeclaredField`, yet refuses to let the caller instantiate via the public constructor in an unexported package. The private field also cannot be made accessible because the package is unopened.

### 5.6. Case B: `--add-exports` Only

```text
java --module-path out --add-exports demo.vault/vault.internal=demo.client -m demo.client/client.Main
```

Typical output:

```text
Source module = demo.vault
Caller module = demo.client
Exported to caller = true
Open to caller = false
Public constructor: SUCCESS
Public method: public-summary
Private field trySetAccessible = false
setAccessible failure = InaccessibleObjectException
Private method trySetAccessible = false
```

`--add-exports` adds permission to use the package's `public` API, yet **does not open private fields/methods**. This test proves exports and opens are distinct.

### 5.7. Case C: `--add-opens` Only

```text
java --module-path out --add-opens demo.vault/vault.internal=demo.client -m demo.client/client.Main
```

Typical output:

```text
Source module = demo.vault
Caller module = demo.client
Exported to caller = true
Open to caller = true
Public constructor: SUCCESS
Public method: public-summary
Private field trySetAccessible = true
Private field value = private-token
Private method trySetAccessible = true
Private method result = secret=private-token
```

At runtime, a package opened to a target is treated as exported to that target; thus `isExported(pkg, caller)` can also return `true`. The decisive difference is `isOpen(pkg, caller)` and `trySetAccessible()`: deep reflection succeeds only when the package is opened to the caller module.

### 5.8. Outcome Matrix and Conclusion

| JVM Run | Public Constructor/Method | Private Field/Method via `trySetAccessible` |
|---|---|---|
| No flags | Denied because package is not exported | Denied because package is not opened |
| Only `--add-exports` | Permitted | Still denied |
| Only `--add-opens` | Accessible at runtime | Permitted after enabling accessibility |
| Both | Permitted | Permitted; usually both are unnecessary if only using runtime reflection |

The examples above assume the program runs strictly as two named modules with no other module directives. Java access checks involve additional conditions regarding declaring type, static/instance, subclasses, qualified exports, and caller context; do not use this table as a substitute for verifying actual code.

## 6. `trySetAccessible`, `setAccessible`, and `canAccess`

Three related yet non-equivalent APIs:

| API | Return / Behavior | When to Use |
|---|---|---|
| `trySetAccessible()` | `true` if access was enabled, `false` if checks cannot be suppressed | Want controlled handling when permission is missing |
| `setAccessible(true)` | Enables access or throws `InaccessibleObjectException` if unable | When failure must be surfaced clearly to the caller |
| `canAccess(receiver)` | Checks whether the current caller can access the member without changing permissions | Diagnostics before acting; pass a valid receiver |

Example checking an instance field:

```java
Field field = type.getDeclaredField("secret");

// canAccess(instance) requires an instance matching the declaring class type.
System.out.println("Before = " + field.canAccess(instance));

if (field.trySetAccessible()) {
    System.out.println("After = " + field.canAccess(instance));
    Object value = field.get(instance);
} else {
    System.out.println("Package has not been opened to caller module");
}
```

For `static` members or constructors, the parameter to `canAccess` must be `null`. For instance fields/methods, the parameter must be a compatible receiver; calling `canAccess` with a `null` or mistyped receiver can throw `IllegalArgumentException`. In the snippet above, `canAccess(instance)` is only used after an instance has been created.

**Do not use** `isAccessible()` to infer whether the caller can access a member: the API name is misleading because it only reflects whether access-check suppression is enabled; that API is deprecated. Use `canAccess` or `trySetAccessible`.

## 7. `--add-exports` at Compile Time vs. Runtime

The experiment in Section 5 did not import types from the internal package. If the client wants to use that class directly from Java source, the compiler must see the package as exported.

### 7.1. Static Public API Access Example

Add file `src/demo.client/client/DirectClient.java` to the illustrative lab directory:

```java
package client;

import vault.internal.SecretBox;

public final class DirectClient {
    public static void main(String[] args) {
        SecretBox box = new SecretBox();
        System.out.println(box.publicSummary());
    }
}
```

Recompiling the modules **without** flags can report that package `vault.internal` belongs to `demo.vault` and is not exported to `demo.client`.

If you need to test depending on an unexported public API, you can temporarily add `--add-exports` to `javac`:

```text
javac --module-source-path src -d out --add-exports demo.vault/vault.internal=demo.client -m demo.vault,demo.client
```

And at runtime:

```text
java --module-path out --add-exports demo.vault/vault.internal=demo.client -m demo.client/client.DirectClient
```

Compiler and runtime have **separate configurations**. A flag given only to `javac` does not automatically appear in the `java` command, container image, IDE run configuration, or service manager.

### 7.2. `--add-opens` Does Not Replace Compiler Export

`--add-opens` is a runtime control. It **does not** create permission to import another module's package at compile time. If code was already compiled validly by another mechanism, an opened package can permit runtime access; adding `--add-opens` to a `javac` command is not the way to fix Java source import errors.

Additional note: with `javac --release`, expanding packages exported by standard/JDK modules for a specified release has specific limitations. Do not treat `--add-exports` as a way to bypass all compiler rules or replace formal dependencies.

### 7.3. Why Production Should Not Rely on Internal Public Packages

An unexported package can change between releases without maintaining an external contract. Using `--add-exports` to force access may make code run today yet break in the next release. For internal JDK packages, the compatibility risk is even greater.

Prioritize:

1. Finding an equivalent stable public API.
2. Updating libraries/frameworks to use supported APIs.
3. Updating the source module to export a sensible API package if you manage that module.
4. Only using narrowly targeted `--add-exports` for diagnostics, white-box testing, or time-boxed migration paths.

## 8. Named Modules and `ALL-UNNAMED`

The target module in a flag must match the module containing the code needing access.

### 8.1. Caller Is a Named Module

If reflection code resides in `demo.client`:

```text
--add-opens demo.vault/vault.internal=demo.client
```

If code uses a public API from `demo.client`:

```text
--add-exports demo.vault/vault.internal=demo.client
```

With multiple named modules requiring dedicated access, the target value can be a comma-separated list:

```text
--add-opens demo.vault/vault.internal=demo.client,demo.tool
```

Grant permission to the module actually performing reflection. When a framework calls `Field.setAccessible`, the **framework** module may be the caller checked, not the module containing the application's `main`.

### 8.2. Caller on the Classpath: Unnamed Module

If the reflection library runs on the classpath, code typically resides in an **unnamed module**. The special target form `ALL-UNNAMED` permits all unnamed modules to access:

```text
--add-opens demo.vault/vault.internal=ALL-UNNAMED
--add-exports demo.vault/vault.internal=ALL-UNNAMED
```

Do not write `=ALL-UNNAMED` when the caller is a named module, because that permission targets unnamed modules. Conversely, granting permission to a specific named module does not automatically grant permission to all classpath libraries.

### 8.3. Use Commas Between Multiple Targets, Not Package Wildcards

One flag opens **one package** in **one source module** to a list of target modules. Do not use hypothetical syntax like `java.base/*` to open every package of a module. When multiple packages are needed, use separate flags; best of all, open only packages genuinely required by the program.

## 9. Sustainable Solutions in `module-info.java`

If you manage the source module, changing declarations can be clearer and more stable than launch flags.

### 9.1. Purposefully Export Public APIs

```java
module demo.vault {
    exports vault.api;
}
```

Client code uses `public` types of `vault.api` normally. No deep reflection is needed to read private state. If a package is strictly an implementation detail, do not export it; build an appropriate public façade or SPI instead.

### 9.2. Open Packages Specifically for Frameworks Needing Reflection

```java
module demo.vault {
    exports vault.api;
    opens vault.model to demo.client;
}
```

`opens ... to ...` is **qualified opens**. It carries runtime meaning for reflection without providing compile-time access like `exports`. For DI, ORM, or serializers, the target should be the actual module name containing the framework's reflection code, not a package name and not necessarily the application module.

### 9.3. `open module` Has a Very Broad Scope

```java
open module demo.vault {
    exports vault.api;
}
```

`open module` opens every package of the module for runtime reflection. This is a major design decision that should not be used merely to get past a single error on one private field. Normally, qualified `opens` has a narrower scope and is easier to audit.

### 9.4. Do Not Open Packages Unnecessarily

Before editing `module-info.java` or adding flags:

- Can a valid public constructor/factory be used?
- Does the framework support Java records, property accessors, or binding via public methods?
- Is there an official API/SPI replacing private field access?
- Can the dependency requiring deep reflection be upgraded?
- Can data be transferred via DTOs/immutable value objects instead of reflecting into implementation classes?

An architectural fix that eliminates the need for deep reflection is usually more sustainable than opening permissions across every environment.

## 10. Connection to `MethodHandles.privateLookupIn`

On modern JDKs, some frameworks use `MethodHandles.Lookup` and `MethodHandles.privateLookupIn(...)` instead of only calling `Field.setAccessible(true)`.

`privateLookupIn` has its own access-control contract: to obtain a private lookup on a class in another module, that class's package must be appropriately **opened** to the caller's module (alongside other `Lookup` and readability conditions). Using `--add-exports` alone is insufficient to automatically open a private lookup.

Example you may encounter:

```java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.privateLookupIn(
        secretClass, MethodHandles.lookup());
```

If access fails, you may receive `IllegalAccessException` under the `MethodHandles` contract rather than `InaccessibleObjectException` from `setAccessible(true)`. Therefore, inspect **which exact API caused the error**; do not lump all "reflection errors" into the same exception class.

Do not use `MethodHandles` to attempt bypassing module boundaries. This API also enforces permissions based on lookup context and module openness.

## 11. Diagnosing Access Permissions Using Runtime Data

A diagnostic utility can record the source module, caller module, and export/open status instead of guessing from a stack trace.

```java
import java.lang.reflect.Field;

public final class AccessDiagnostics {
    public static void printFor(Class<?> targetClass) {
        Module source = targetClass.getModule();
        Module caller = AccessDiagnostics.class.getModule();
        String packageName = targetClass.getPackageName();

        System.out.println("source module: " + source.getName());
        System.out.println("caller module: " + caller.getName());
        System.out.println("package: " + packageName);
        System.out.println("exported to caller: " +
                source.isExported(packageName, caller));
        System.out.println("open to caller: " +
                source.isOpen(packageName, caller));

        for (Field field : targetClass.getDeclaredFields()) {
            System.out.println("field=" + field.getName()
                    + ", type=" + field.getType().getTypeName());
        }
    }
}
```

Do not treat `Module.isExported` and `isOpen` outputs as proof that every field can be read: declaring class/member visibility, caller identity, and whether access suppression is enabled still matter.

When `AccessDiagnostics` sits in a different module from the real caller, the check reflects **the utility's module**, not necessarily the framework module performing reflection. In advanced diagnostics, invoke checks from inside the module containing the reflection code or pass the real caller module into the utility.

### 11.1. Recording Complete Environment Details

A useful access-error report should include:

```text
timestamp:
java.vendor:
java.runtime.version:
java.home:
source_module:
source_package:
caller_module:
target_member:
target_modifier:
operation: lookup / invoke / get / setAccessible / privateLookupIn
exported_to_caller:
open_to_caller:
effective_jvm_flags:
exception_type:
cause:
```

Do not log private field values, passwords, tokens, or sensitive data merely to diagnose JPMS. When temporary flags are needed, record who approved them, which package is opened, which target module receives permission, and when the flags should be removed.

## 12. Misconceptions to Avoid

| Misconception | Correction |
|---|---|
| "The class is public, so any module can call it" | You must still check whether the package is properly exported/opened |
| "`requires` is enough to access every package of another module" | `requires` is readability, not a replacement for `exports`/`opens` |
| "`--add-exports` lets you read private fields" | Exports primarily grant public API access; deep reflection requires opening the package |
| "`--add-opens` makes private into public" | It only permits suppressing access checks when reflection APIs request it |
| "Add `--add-opens` to `javac` to fix import errors" | `opens` does not grant compile-time public access |
| "If `Class.forName` succeeds, `newInstance` will succeed" | Loading metadata does not mean permission to invoke |
| "If `getDeclaredField` succeeds, `Field.get` is guaranteed to succeed" | Access checks still occur when reading or enabling accessibility |
| "`ALL-UNNAMED` means all named modules" | It targets only unnamed modules on the classpath |
| "Every `IllegalAccessException` requires `--add-opens`" | Distinguish public access, private members, module/package, and the failing API |
| "`trySetAccessible() == false` is an unhandleable error" | You can switch to a public accessor/SPI or configure proper package opening |
| "Opening all of `java.base` is safe for production" | Broad opening weakens encapsulation and increases maintenance risk |

### 12.1. Do Not Rely on Legacy Flags

On modern JDKs, do not rely on `--illegal-access=permit`, `warn`, or `debug` to reopen internal packages wholesale as in some guides from the JDK 9–16 transition era. That option became obsolete in JDK 17; when diagnostics are needed, use properly scoped `--add-exports`/`--add-opens` or fix the source.

For internal JDK APIs, prefer updating frameworks and replacing them with public APIs. Even when `--add-exports` temporarily permits access to an internal package, it does not turn that package into a stably committed API.

## 13. Workflow for Choosing `--add-exports` vs. `--add-opens`

When receiving a stack trace in production or CI:

1. **Identify the stage:** did the error occur in `javac`, class loading, linking, `Method.invoke`, `Field.get`, `setAccessible`, or `privateLookupIn`?
2. **Identify the member:** are the type and member `public` or private/package-private/protected? Which module does the package belong to?
3. **Identify the caller:** is the module performing access named or unnamed? Is the framework or the app actually invoking reflection?
4. **Inspect the module:** read `module-info.java`, `requires`, `exports`, `opens`; use `Module.isExported`/`isOpen` at runtime when needed.
5. **Choose the smallest option:** for public APIs, check `exports`; for deep reflection, check `opens`. Do not open packages if code/APIs can be fixed.
6. **Use temporary flags only when needed:** `--add-exports` on `javac`/`java` as appropriate; `--add-opens` at runtime for reflective access; the target module must be exact.
7. **Retry in the exact environment:** IDEs, Gradle/Maven launchers, test runners, service managers, and containers can differ in module path and JVM args.
8. **Evaluate safety:** restrict packages and target modules; assess risks of exposing private internals.
9. **Remove workarounds:** update module descriptors/frameworks or public APIs to minimize dependence on unnecessary flags.

## 14. Self-Check Exercises

1. Does `requires demo.vault` automatically grant access to `vault.internal.SecretBox`? Why?
2. When invoking a public constructor in an unexported package, why can `Class.forName` succeed while `Constructor.newInstance` fails?
3. If `--add-exports` lets a public method be called yet `privateField.trySetAccessible()` still returns `false`, what permission is missing?
4. Does `--add-opens` permit Java source to directly import a class belonging to an unexported package at compile time?
5. Why can `Module.isExported(pkg, target)` return `true` when a package is opened at runtime?
6. How do `trySetAccessible` and `setAccessible(true)` differ when permission cannot be opened?
7. For a classpath library, when is `ALL-UNNAMED` used and when should it not be used?
8. Why should `InaccessibleObjectException` and `IllegalAccessException` be diagnosed at the exact failing operation?
9. When a framework uses `MethodHandles.privateLookupIn`, is adding only `--add-exports` sufficient?
10. If you manage the source module, which solution should be prioritized over adding flags across all environments?
11. Why is `--illegal-access` from older JDK guides no longer an appropriate option?
12. Which data should be logged to reproduce reflection access errors without leaking private field values?

**Completion criteria:** You can look at an access error to determine whether an export or an open is missing, distinguish compile-time effects from runtime effects, apply the right target module in the launcher, and move toward least-privilege module design whenever possible.

## 15. Authoritative References

- [JLS, Chapter 7 — Packages and Modules, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html): semantics of `exports`, `opens`, and `open module` at compile time/runtime.
- [AccessibleObject — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `setAccessible`, `trySetAccessible`, `canAccess`, and module openness conditions.
- [Module — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): `isExported`, `isOpen`, and how opened packages are interpreted at runtime.
- [The java Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): launcher parameters `--add-exports` and `--add-opens`.
- [The javac Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): compile-time `--add-exports` and restrictions when using `--release`.
- [Migrating from JDK 8 to Later JDK Releases — Java SE 26](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html): strong encapsulation and how to use the two flags during migration.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): encapsulation policy for JDK internals, avoiding `--illegal-access` workarounds.
- [MethodHandles — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): permissions for `privateLookupIn` across module boundaries.
