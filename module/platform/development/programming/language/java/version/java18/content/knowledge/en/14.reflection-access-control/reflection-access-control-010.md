# Qualified opens in module-info.java to Restrict Which Modules Can Reflect

> **Scope:** This lesson belongs to the **Reflection Access Control** chapter of module `JAVA_VERSION_JAVA18`. When learning the Java 18 changes that still apply on modern JDKs, it is important to understand that JEP 416 changed how the JDK implements core reflection, while the access contract between named modules still obeys the Java Platform Module System (JPMS). This lesson guides you through using **qualified `opens`** in `module-info.java` to permit **specific designated modules** to perform deep reflection on a package, accompanied by verification examples and error diagnostics. Only officially supported Java mechanisms are used.

## 1. The Problem: Having Metadata Does Not Guarantee Access Permission

Suppose a domain library is packaged in a **named module** and declares a class:

~~~java
package demo.domain.internal;

public final class InternalConfig {
    private final String region;

    private InternalConfig(String region) {
        this.region = region;
    }

    private String describe() {
        return "region=" + region;
    }
}
~~~

A framework or metadata inspection tool might want to use reflection to find a constructor, read a field, or invoke a private method:

~~~java
Class<?> type = Class.forName("demo.domain.internal.InternalConfig");
var constructor = type.getDeclaredConstructor(String.class);
~~~

`getDeclaredConstructor` returning metadata **does not mean** code from another module has permission to invoke the constructor. If you call `constructor.setAccessible(true)` when the package is not appropriately opened, the JDK can throw `java.lang.reflect.InaccessibleObjectException`. If you call `constructor.trySetAccessible()`, the API can return `false`.

JPMS lets a module owner explicitly decide **which module** is permitted deep access to its package via the declaration:

~~~java
opens demo.domain.internal to demo.inspector;
~~~

This is **qualified opens**: package `demo.domain.internal` is opened to the module named `demo.inspector`. Other modules do not gain deep reflection permission merely because the package was opened to `demo.inspector`.

### Three Questions to Keep Separate

1. **Can the class be loaded?** Depends on class lookup, module/class loader, and how the module participates in the module graph.
2. **Can metadata be retrieved?** `getDeclaredField` / `getDeclaredMethod` can locate declared private members without granting execution permission.
3. **Can access checks be relaxed to invoke/read/write?** Depends on normal access control and whether the module/package is opened to the exact caller.

`opens` addresses the third question within the module system; it does not make a class appear or resolve errors in signatures, arguments, constructors, or dependencies.

## 2. Qualified opens Syntax and Matching Names

Example `module-info.java` belonging to the data-owning module:

~~~java
module demo.domain {
    opens demo.domain.internal to demo.inspector;
}
~~~

In the declaration above:

| Component | Meaning |
|---|---|
| `demo.domain` after `module` | Name of the **owning module** containing the target package and class |
| `demo.domain.internal` after `opens` | Exact **package name** opened for reflection at runtime |
| `demo.inspector` after `to` | Name of the **named module receiving** deep access permission |
| Keyword `opens` | Permits deep reflection within the scope defined by JPMS |
| Keyword `to` | Restricts opening the package to the listed modules |

Permission can be granted to multiple modules:

~~~java
module demo.domain {
    opens demo.domain.internal
            to demo.inspector, demo.serializer;
}
~~~

The list after `to` contains **module names**, not package names, Maven artifact names, Java class names, or `groupId:artifactId` strings. A third-party library's module name must be verified from how the library is actually packaged on the module path, not guessed from the JAR filename.

Qualified opens restricts by **package and target module**:

- Opening `demo.domain.internal` does not automatically open subpackage `demo.domain.internal.extra`.
- You cannot open a single class or a single field using `opens`; the smallest unit of the directive is a **package**.
- The module named `demo.inspector` is permitted to perform deep reflection on the opened package; there is no `opens ... to <class name>` syntax.
- The target list consists of **named modules**. Code running in an unnamed module on the classpath has no module name to write directly after `to`.

If the code invoking reflection runs inside the same module that owns the class, it has different internal access capabilities under the reflection API; this lesson focuses on **callers in another module**.

## 3. How Do `exports`, `opens`, and `open module` Differ?

Choose the directive based on what package consumers need.

| Declaration in Owning Module | Who Benefits | Primary Purpose | Deep Reflection on Private Members |
|---|---|---|---|
| `exports p;` | Other modules, per module system rules | Allows using public types in `p` as an API at compile time and runtime | Not granted by `exports` alone |
| `exports p to a;` | Named module `a` | Restricts who can use the public API of `p` | Not granted by `exports ... to` alone |
| `opens p;` | Other modules at runtime | Broadly opens the package for deep reflection | Can be permitted per reflection rules |
| `opens p to a;` | Named module `a` at runtime | Selectively opens the package for a specific framework/caller | Can be permitted for `a` |
| `open module m { ... }` | Other modules at runtime | Broadly opens the module's packages | Broader than needed when opening only one package |

In the table, `p` is a package and `a` is an illustrative named module.

Key points to grasp:

- **`exports`** publishes a **public API** for code in other modules to use under Java rules. `exports` alone does not allow accessing private members from another module via `setAccessible(true)`.
- **`opens`** serves **runtime reflection**, including requesting suppression of normal Java access checks when permitted by the module system. It does not turn the package into a public API for importing/compiling source code in another module.
- **Qualified opens** is the right choice when a framework needs to read private fields or call non-public constructors, while the application does not want to publish that package as a compile-time API.
- You do not need to `exports` the same package solely for a named module to use **deep reflection** on that package. If the recipient also needs to import public types from that package in source, the solution may also need an appropriate `exports`.
- `open module` opens a broad scope; avoid such a wide declaration when the requirement is simply letting one framework access a specific package.

Example of a module that both publishes a public API and opens an internal model to one framework module:

~~~java
module demo.domain {
    exports demo.domain.api;
    opens demo.domain.model to demo.inspector;
}
~~~

Code in `demo.inspector` can use the public API at `demo.domain.api` if module dependencies are fully declared, and can deep-reflect package `demo.domain.model`. Opening the model package does not mean code in `demo.inspector` can `import demo.domain.model.SomeClass;` if the model package is not appropriately exported.

## 4. Complete Example with Two Named Modules

The example uses **JDK 18 or later**, needing only `javac` and `java`. We create module `demo.domain` containing an internal class along with module `demo.inspector` using reflection. The opened package is **not exported**; the caller uses the class name as a string for analysis.

### 4.1. Project Structure

~~~text
qualified-opens-demo/
├── src/
│   ├── demo.domain/
│   │   ├── module-info.java
│   │   └── demo/domain/internal/InternalConfig.java
│   └── demo.inspector/
│       ├── module-info.java
│       └── demo/inspector/Main.java
└── out/                         # Created after compilation
~~~

The `src/<module-name>/` directory structure fits `javac`'s `--module-source-path src` option in the example. No Maven, Gradle, or external dependencies outside the JDK are needed to test this mechanism.

### 4.2. Owning Module: `demo.domain`

File `src/demo.domain/module-info.java`:

~~~java
module demo.domain {
    opens demo.domain.internal to demo.inspector;
}
~~~

File `src/demo.domain/demo/domain/internal/InternalConfig.java`:

~~~java
package demo.domain.internal;

public final class InternalConfig {
    private final String region;

    private InternalConfig(String region) {
        this.region = region;
    }

    private String describe() {
        return "region=" + region;
    }
}
~~~

The constructor, field, and method are all `private` to clearly show the need for **deep reflection**. The class itself is `public`, yet its package is not exported.

### 4.3. Permitted Module: `demo.inspector`

File `src/demo.inspector/module-info.java`:

~~~java
module demo.inspector {
    requires demo.domain;
}
~~~

`requires demo.domain` describes the module dependency and ensures the domain module is resolved in the module graph when running the example. It **does not by itself grant** deep reflection access; the corresponding permission lies in `demo.domain`'s `opens ... to demo.inspector`.

File `src/demo.inspector/demo/inspector/Main.java`:

~~~java
package demo.inspector;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public final class Main {
    public static void main(String[] args)
            throws ReflectiveOperationException {

        // Load by binary name without importing the internal package.
        Class<?> type =
                Class.forName("demo.domain.internal.InternalConfig");

        Module owner = type.getModule();
        Module caller = Main.class.getModule();

        System.out.println("Owner module: " + owner.getName());
        System.out.println("Caller module: " + caller.getName());
        System.out.println("Open to caller: " +
                owner.isOpen("demo.domain.internal", caller));

        Constructor<?> constructor =
                type.getDeclaredConstructor(String.class);
        if (!constructor.trySetAccessible()) {
            throw new IllegalStateException(
                    "Constructor access denied by module rules");
        }
        Object config = constructor.newInstance("ap-southeast");

        Field region = type.getDeclaredField("region");
        if (!region.trySetAccessible()) {
            throw new IllegalStateException(
                    "Field access denied by module rules");
        }
        System.out.println("Private field: " + region.get(config));

        Method describe = type.getDeclaredMethod("describe");
        if (!describe.trySetAccessible()) {
            throw new IllegalStateException(
                    "Method access denied by module rules");
        }
        System.out.println("Private method: " +
                describe.invoke(config));
    }
}
~~~

The three `trySetAccessible()` calls specifically verify whether the caller is allowed to relax access checks for the private members. `Module.isOpen(packageName, callerModule)` helps diagnose package-opening configuration before making the calls.

Here only the class name appears as a string; `demo.inspector.Main` does not access types in `demo.domain.internal` at compile time.

### 4.4. Compiling and Running

From the `qualified-opens-demo` directory, using PowerShell on Windows:

~~~powershell
javac -encoding UTF-8 --module-source-path src -d out -m "demo.domain,demo.inspector"

java --module-path out -m demo.inspector/demo.inspector.Main
~~~

On Linux/macOS, the equivalent commands:

~~~sh
javac -encoding UTF-8 --module-source-path src -d out -m demo.domain,demo.inspector
java --module-path out -m demo.inspector/demo.inspector.Main
~~~

Expected output:

~~~text
Owner module: demo.domain
Caller module: demo.inspector
Open to caller: true
Private field: ap-southeast
Private method: region=ap-southeast
~~~

**Interpretation:**

1. `demo.domain` owns class `InternalConfig` and opens its exact package to `demo.inspector`.
2. `Main` calls `Class.forName` and obtains constructor, field, and method metadata from the owning class.
3. `trySetAccessible()` succeeds thanks to the `opens ... to demo.inspector` directive.
4. Reflection instantiates the private constructor, reads the private field, and invokes the private method.
5. The output only proves access in the **current module configuration**. It does not allow inferring that another module would have the same permission.

This lesson records a complete example for you to verify on your running JDK. In STEP 4, content is verified by re-reading the file; compilation runs and Content QA proceed according to the corresponding testing workflow.

## 5. Verifying Denial When Qualified opens Is Missing

To clearly see the directive's effect, in the sample project **temporarily** change `src/demo.domain/module-info.java` to:

~~~java
module demo.domain {
    // Do not open demo.domain.internal to demo.inspector.
}
~~~

Recompile and re-run both modules using the same commands as in Section 4.4. Now, the line:

~~~text
Open to caller: false
~~~

shows that the package is not opened to the caller. Upon reaching:

~~~java
if (!constructor.trySetAccessible()) {
    throw new IllegalStateException(
            "Constructor access denied by module rules");
}
~~~

`trySetAccessible()` returns `false`; the example intentionally throws `IllegalStateException` with a message so it does not proceed to call the private constructor.

If replaced with `constructor.setAccessible(true)`, when the module system denies relaxing access, the call can throw:

~~~text
java.lang.reflect.InaccessibleObjectException
~~~

This is the difference between the two ways to request access-check suppression:

| API | When Access Is Permitted | When the Module Denies It |
|---|---|---|
| `trySetAccessible()` | Returns `true` and sets the accessible flag when appropriate | Returns `false` if access cannot be relaxed |
| `setAccessible(true)` | Sets the accessible flag when permitted | Can throw `InaccessibleObjectException` |
| `canAccess(receiver)` | Checks current accessibility from the caller | Returns `false` if the caller does not yet have access to the matching member |

`canAccess` requires passing a suitable receiver when checking instance fields/methods; pass `null` for static members and constructors per the API contract. Do not call `trySetAccessible()` and ignore its return value to proceed as if permission had been granted.

Restore the `opens demo.domain.internal to demo.inspector;` directive after testing to return to the successful case.

## 6. How to Prove Restriction to the Exact Recipient

Suppose the application adds another named module `demo.audit` wanting to inspect `InternalConfig`. If the domain module only states:

~~~java
module demo.domain {
    opens demo.domain.internal to demo.inspector;
}
~~~

then deep reflection from `demo.audit` is not automatically permitted by the declaration intended for `demo.inspector`.

To allow both, the module owner must explicitly expand the declaration:

~~~java
module demo.domain {
    opens demo.domain.internal to demo.inspector, demo.audit;
}
~~~

This is an intentional permission change in the **module descriptor**. Both modules having `requires demo.domain` only expresses a dependency relationship, and does not grant both modules deep reflection on every domain package.

If you do not want to grant access to `demo.audit`, keep the original qualified opens. The owning module controls the set of opened modules, independent of framework startup order or classpath order.

### What Qualified opens Cannot Restrict

- **Cannot restrict to a single field or method.** Permission is granted at the package level; an authorized caller can deeply access members in that package via reflection.
- **Does not automatically open subpackages.** `demo.domain.internal.extra` remains a separate package.
- **Does not distinguish individual classes within the same recipient named module.** When a module is named, code in that module can use the permissions within the opened scope.
- **Does not create an absolute security sandbox.** Whoever controls how the JVM is launched or modifies the module graph may have other operational capabilities; `opens` is an encapsulation and access-coordination mechanism of the module system, not a sandbox for untrusted code.

To minimize the access surface, design dedicated packages for data/frameworks needing reflection instead of mixing critical classes and unrelated classes into an overly broad package.

## 7. Framework Integration: Identify the Module Name Before Configuring

Serialization, dependency injection, ORM, or testing frameworks sometimes need to access non-public constructors/fields. When the framework operates as a **named module**, you can open the exact package to the framework's module name.

For example, an application module has package `example.order.model` and the framework runs in named module `example.mapper`:

~~~java
module example.order {
    opens example.order.model to example.mapper;
}
~~~

This is an **illustrative module name**. When working with real libraries, verify the module name from the JAR's `module-info.class` or the library's official module configuration; do not substitute a Maven artifact name for `example.mapper` and assume it will work.

Cases to keep in mind:

| Context | Appropriate Action |
|---|---|
| Framework is a named module, model package is the only one needing deep reflection | `opens model.package to framework.module;` |
| Multiple named modules genuinely need access | List the required module names after `to` |
| Caller only uses public APIs, no need to read private state | Prefer `exports` of public APIs and normal calls |
| Framework needs to import public types at compile time and also needs deep reflection | Consider separate `exports` and `opens` according to each need |
| Framework currently runs on classpath/unnamed module | Qualified `opens ... to ...` cannot target an unnamed module by module name |
| Target module name changes after a library upgrade | Re-verify descriptors, packaging, and runtime module path |

### What If the Framework Is on the Classpath?

A JAR placed on a standard **classpath** belongs to an **unnamed module**. Because an unnamed module has no name to write in `opens ... to ...`, you cannot write a qualified directive in `module-info.java` using `ALL-UNNAMED` as though it were a normal named module.

If the deployment environment forces the framework onto the classpath while the domain module remains a named module, the supported Java launcher option can open the package to unnamed modules at runtime:

~~~shell
java --module-path out --add-opens demo.domain/demo.domain.internal=ALL-UNNAMED ...
~~~

The trailing `...` merely represents the actual application launch arguments; it is **not** the complete command to run the two-named-module example in Section 4. `ALL-UNNAMED` here is a special target of the `--add-opens` **launcher option**; it is not a named module name in `module-info.java`. Permission granted to all unnamed modules is broader than targeting one specific named module.

When you can actively structure the system, using named modules and qualified opens in descriptors makes access policies easier to audit. `--add-opens` is the official runtime mechanism when supplemental configuration is needed in deployment environments, yet it should be scoped to the exact module/package/target and documented in launch configs.

## 8. What Do `Module.isOpen` and Runtime Checks Tell Us?

The `java.lang.Module` API lets an application observe module state:

~~~java
Module owner = type.getModule();
Module caller = Main.class.getModule();

String pkg = type.getPackageName();
boolean allowed = owner.isOpen(pkg, caller);
System.out.println("Package open to caller: " + allowed);
~~~

In this example, both `type` and `Main` are the variable/type introduced in Section 4. `Module.isOpen(String, Module)` returns the result regarding **the package-opening relationship** for the specified module. Use this API to diagnose package/module configuration issues, yet do not treat it as a substitute for checking access on a specific member.

For example:

- `isOpen` can report that the package is open to the caller while the operation still fails due to a wrong constructor/method signature.
- `trySetAccessible` can succeed while `Method.invoke` still throws `IllegalArgumentException` due to an incorrect receiver or parameters.
- `InvocationTargetException` after `Method.invoke` indicates target code threw an exception; do not mistake it for a package-opening error.
- Finding a class/module does not mean members automatically have access checks relaxed.

When tracing in practice, log the **owning module**, **caller module**, **package**, **member signature**, and **exception/cause**, avoiding logging private field values or sensitive data.

## 9. Distinguishing Module Errors from Ordinary Reflection Errors

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `ClassNotFoundException` at `Class.forName` | Wrong binary name, module not resolved, or class loader cannot find class | Check package/class name, module graph, and `--module-path` invocation |
| `NoSuchMethodException` when looking up constructor/method | Wrong parameter types, member name, or public/declared mix-up | Use the right `getDeclaredConstructor`, `getDeclaredMethod`, and exact signature |
| `NoSuchFieldException` | Field not declared on the queried class, or wrong name | Check `getDeclaredField` against the declaring class |
| `trySetAccessible()` returns `false` | Package not appropriately opened to caller, or access cannot be relaxed | Check `Module.isOpen`, `module-info.java`, and actual module names |
| `InaccessibleObjectException` at `setAccessible(true)` | JPMS refuses to relax deep reflection permissions | Open the exact package to the exact module; avoid opening the entire module |
| `IllegalAccessException` at `newInstance`, `invoke`, `get` | Caller lacks actual access permission to the member | Check modifiers, modules, receiver, and whether access relaxation is needed |
| `IllegalArgumentException` at `invoke` | Wrong argument count/types or receiver | Check `getParameterTypes()`, static/instance, and conversion rules |
| `InvocationTargetException` | Code inside the target constructor or method threw an exception | Read `getCause()`, inspect business logic error |
| Works on classpath, fails when switched to module path | Named module encapsulation rules changed the context | Check whether caller is a named or unnamed module, `requires`, `exports`, and `opens` |
| Has `opens` yet wrong recipient granted access | Target module name does not match library's runtime name | Verify module name, module path setup, and dependencies |

### Do Not Choose Broadly Relaxing Permissions Before Finding the Root Cause

For example, a `NoSuchMethodException` caused by a constructor accepting `String` while looking it up with `Object.class` **cannot be fixed** by `opens`. Similarly, an `InvocationTargetException` from target code is no reason to open extra packages.

Effective diagnostic workflow:

1. Verify class name, class module, and caller module.
2. Verify member kind and **exact signature**.
3. Check whether the package is opened to the caller with `Module.isOpen`.
4. Call `trySetAccessible()` and inspect its result when deep reflection is genuinely needed.
5. Invoke/access the member; classify errors into access, argument types, or exceptions from target code.
6. Only adjust `opens` scope when the root cause is indeed **package access permission**.

## 10. Notes on Packaging, Upgrading, and Testing

### 10.1. Named Modules Are Required to Target by Name

A module name can come from a JAR's `module-info.class` descriptor or from how the JAR is treated as a module on the module path. Do not guess the target name from directory paths or packages. In the demo, the name `demo.inspector` is explicitly declared, giving qualified opens a clear target.

If the same library runs in both classpath and module path modes, verify each separately; module names and package-opening rules do not necessarily match.

### 10.2. Opening Permission Belongs to the Package, Not the Filename

Moving a class to another package can change the opening scope even if the simple class name stays unchanged. When refactoring packages or splitting modules, review `opens` and adjust for the new package.

If a deployment change alters the recipient module's name, update the qualifier. Do not widen to `opens package;` merely because the initial module name was wrong.

### 10.3. Avoid Instantiating or Reading Real Data Just to Verify Access

The example in Section 4 intentionally uses dummy data `"ap-southeast"` for illustration. In real systems, verify permissions using metadata and isolated test objects if possible; do not log secrets/private fields in production.

### 10.4. Distinguish Supported APIs from Implementation Details

JEP 416 (Java 18) reimplemented core reflection on top of method handles, yet did not replace JPMS `opens` rules. Do not rely on `sun.*`, `jdk.internal.*`, implicit access assumptions to JDK packages, or obsolete flags. Usability of `Method.invoke` and `trySetAccessible` must be evaluated under the running JDK's public API contract.

### 10.5. Verify in a Fresh JVM After Editing Module Descriptors

After changing `module-info.java`, you must recompile to produce a new `module-info.class` and restart the application. Module permissions of an already running JVM do not update automatically when you edit source files or replace JAR files on disk. To compare allowed and denied cases, test in separate JVM runs.

## 11. Checklist Before Shipping Qualified opens to Production

| Check | What to Confirm |
|---|---|
| Owning module | Exact named module containing the package needing deep reflection |
| Package name | Matches the **entire** package name, including nested subpackages |
| Recipient module | Actual runtime named module name of the caller/framework |
| Necessity | Caller genuinely needs deep reflection, not just public APIs |
| Scope | Only open needed packages; avoid unnecessary `open module` or `opens p;` |
| Source/descriptor | `opens p to m;` resides in the owning module's `module-info.java` |
| Module graph | Required modules are resolved at startup |
| Runtime check | `owner.isOpen(packageName, callerModule)` yields the expected result |
| Member | `trySetAccessible()` is checked; receiver and signature match |
| Denied-case testing | An unauthorized module cannot implicitly deep-reflect the package |
| Build/packaging | Updated `module-info.class` is packaged into the artifact when changing descriptors |
| Upgrades | Re-check framework module names and package scopes after changes |

## 12. Self-Check Questions and Exercises

1. Why can `getDeclaredField("region")` return metadata yet `Field.get` still fail if the module does not open the package?
2. With `opens demo.domain.internal to demo.inspector;`, does module `demo.audit` automatically gain deep reflection access? If you want to grant access to both modules, how must the declaration change?
3. Does `exports demo.domain.internal to demo.inspector;` substitute for qualified `opens` when calling a private constructor is needed? Explain.
4. Why do `opens demo.domain.internal` and `opens demo.domain.internal to demo.inspector` have different scopes?
5. If a class is moved from `demo.domain.internal` to `demo.domain.internal.extra`, does the old directive still grant permission for the new package?
6. Which module must contain the `opens ... to ...` directive: the module owning the class or the framework module calling reflection?
7. Why is `requires demo.domain` in the inspector module insufficient to invoke a private constructor belonging to the domain module?
8. What is the difference between `trySetAccessible()` returning `false` and `setAccessible(true)` throwing `InaccessibleObjectException`?
9. When a framework library runs on the classpath, why can `ALL-UNNAMED` not be written after `to` like a regular named module? Which modern launcher option can be used when runtime configuration for unnamed modules is required?
10. If `Method.invoke` throws `InvocationTargetException`, should you immediately add `opens`? State which check should be done first.
11. When granting qualified opens to a model package, can it be restricted to a single `private String region` field? What package-splitting change is needed if you want to narrow permissions?
12. Run the demo in Section 4, remove the `opens` line, and re-run to confirm `isOpen` and `trySetAccessible` change. Then restore the directive.

**Remember:** Qualified opens uses the syntax **`opens package.name to module.name;`** in the `module-info.java` of the **owning module**. It permits the specified named module to perform deep reflection on the package at runtime, while keeping public API control via `exports` independent. To verify accurately, confirm exact module/package names, use `Module.isOpen`, and check `trySetAccessible`; reading metadata does not replace access checks before dynamic invocation.

## Official References

- [Java Language Specification, `7.7.2 — Module Declarations: `exports` and `opens`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7.2).
- [Java SE 25: `Module` — `isOpen`, module relationships](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html).
- [Java SE 25: `AccessibleObject` — `canAccess`, `trySetAccessible`, `setAccessible`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Java SE 25: `InaccessibleObjectException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html).
- [Java SE 25: `java` launcher — `--add-opens`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [OpenJDK JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403).
