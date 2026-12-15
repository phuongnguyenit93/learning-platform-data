# Distinguishing Public APIs, Exported Packages, and JDK Internals

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** JDK Encapsulation. The Java module system controls which packages can be used by other modules and which packages are only open for reflection at runtime. Therefore, a class with the `public` modifier is not necessarily an API that other applications can access; a package that is `exports`ed is also not necessarily a standard Java SE API or guaranteed to have long-term compatibility. This lesson distinguishes documented public APIs, module-exported packages, packages opened for deep reflection, and JDK internal APIs; it also guides dependency inspection and access error handling in modern Java.

## Objectives

After this lesson, you will be able to:

- Distinguish Java access modifiers from access boundaries between modules.
- Explain exported packages in `module-info.java`.
- Distinguish `exports` from `opens` and deep reflection.
- Recognize JDK internal APIs and understand why you should not depend on them.
- Understand the strong encapsulation shift from Java 16 to Java 17 and later.
- Use `jdeps --jdk-internals` to detect static references to JDK internals.
- Read and resolve `IllegalAccessError` or `InaccessibleObjectException` errors.
- Use `--add-exports` and `--add-opens` as narrowly scoped transitional solutions when truly necessary.

## 1. Three concepts to separate

When saying an API is "public", there are three distinct questions:

1. **Java access control:** does the class, method, or field have the `public`, `protected`, package-private, or `private` modifier?
2. **Module access:** is the package containing that type exported by its module to the calling module?
3. **API support contract:** is the API documented and committed to compatibility support for applications, or is it merely an internal implementation detail?

A `public` declaration only answers the first question. For a named module, the package must also be exported for other modules to access public types in the package according to module system rules. Even when a package is exported, that does not automatically make every type in the package a Java SE API with compatibility commitments like specified APIs.

### 1.1. Public in Java does not mean public across modules

Example application module:

```java
module com.example.billing {
    exports com.example.billing.api;
}
```

A public class in an exported package:

```java
package com.example.billing.api;

public record InvoiceView(String invoiceNumber, long totalCents) {}
```

A class that also has the `public` modifier, but resides in a non-exported package:

```java
package com.example.billing.internal;

public final class InvoiceEngine {
    public void recalculate() {
        // Implementation detail.
    }
}
```

Other modules can use `InvoiceView` through the `com.example.billing.api` package, but cannot import `InvoiceEngine` from named module `com.example.billing` simply because the class is `public`. The `com.example.billing.internal` package is not exported, so it is hidden behind the module boundary.

This is the core point of module encapsulation: Java modifiers control access at the class/member level; the module descriptor decides which packages are exposed outside the module.

### 1.2. A consumer module must read the API-providing module

A consumer module typically declares its dependency using `requires`:

```java
module com.example.web {
    requires com.example.billing;
}
```

Then the consumer can import types in the exported package:

```java
package com.example.web;

import com.example.billing.api.InvoiceView;

public final class InvoiceController {
    public InvoiceView view() {
        return new InvoiceView("INV-100", 125_000);
    }
}
```

For access to succeed, the module must be resolved in the module graph, the consumer must read the API-providing module, and the package must be exported to the consumer. `requires` does not automatically export the required module's packages; `exports` and `requires` serve two opposite directions.

## 2. A public API is a supported contract

A public API intended for applications typically has these characteristics:

- Has official API documentation or library documentation.
- Is designed for external developers to use.
- Has published compatibility rules and change policies.
- Does not require access to implementation details or private runtime structures.
- Can be used across published dependencies and package boundaries.

For the Java platform, Java SE APIs are defined in the Java specification and corresponding API documentation. The JDK also includes some documented APIs that belong to JDK extension modules, not all of which are part of the Java SE specification. Therefore, when choosing dependencies, understand the support scope and portability of the API.

For example, `java.time`, `java.nio`, `java.util`, and `java.lang.invoke` are documented public API packages. Applications can use them through their corresponding modules without accessing `jdk.internal.*`.

### 2.1. An exported package is not automatically a Java SE API

Suppose a library module has:

```java
module com.example.analytics {
    exports com.example.analytics.api;
}
```

The `com.example.analytics.api` package is exported, so consumer modules can access public types in that package with an appropriate dependency. However, this is an API of the `com.example.analytics` library, not a Java SE API. Its compatibility level is defined by that library.

Similarly, an exported JDK package may be a documented JDK-specific API, not necessarily part of Java SE. Do not equate "exported" with "standardized in Java SE".

### 2.2. Public types in a non-exported package are still blocked by the module boundary

| Java declaration | Package exported? | Direct access from another named module? |
|---|---:|---|
| `public class ApiType` | Yes | Yes, if the module graph allows |
| `public class InternalType` | No | No |
| package-private class | Yes | Not directly accessible from another package |
| `private` member | Yes | Not directly accessible in Java source |
| `public` member in a non-exported package | No | Not across normal module boundaries |

`exports` does not make every member public. It only allows other modules to access types and members already permitted by Java access control.

## 3. Exports: exposing packages to other modules

In `module-info.java`, the `exports` directive exposes a package:

```java
module com.example.orders {
    exports com.example.orders.api;
}
```

The `com.example.orders.api` package becomes an unconditionally exported package. Modules that read `com.example.orders` can access public types and permitted members in that package.

A module can export multiple packages:

```java
module com.example.orders {
    exports com.example.orders.api;
    exports com.example.orders.events;
}
```

Export only packages that are genuinely part of the external usage contract. Keeping implementation packages such as `internal`, `bootstrap`, or `persistence` unexported reduces the API surface and allows implementation changes with less impact on consumers.

### 3.1. Qualified exports

If a package only needs to be exposed to specific modules, use a qualified export:

```java
module com.example.orders {
    exports com.example.orders.api;
    exports com.example.orders.spi to com.example.integration;
}
```

In this example:

- Any module that reads `com.example.orders` can use the `com.example.orders.api` package.
- Only module `com.example.integration` is allowed to access public types in `com.example.orders.spi`.
- Other modules cannot access `spi` across the module boundary.

Qualified exports are useful for SPIs or internal integration packages among a group of modules. They help avoid exposing a package to the entire module graph.

### 3.2. Export is not deep reflection

`exports` allows access to public types and members permitted by Java access control. It does not open all private members for frameworks to use reflection.

For example, if a framework needs to read private fields or invoke non-public constructors, the package may need to be `opens`ed to the framework module. Simply adding `exports` usually does not resolve deep reflection errors.

## 4. Opens: permitting reflection at runtime

The `opens` directive allows other modules deep reflective access to types and members in a package at runtime. It is commonly used when a framework needs to:

- Read private fields to map objects.
- Invoke non-public constructors.
- Access members via `setAccessible` or `trySetAccessible`.
- Perform reflection-based serialization/deserialization.
- Create proxies or inject dependencies using reflection.

Example:

```java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.persistence to com.example.mapper;
}
```

Module `com.example.mapper` can use deep reflection into the `com.example.orders.persistence` package at runtime. This package still does not become directly importable from Java source in other modules.

### 4.1. Distinguishing exports and opens

| Directive | Source/compile-time access | Public member reflection | Deep reflection of private members |
|---|---:|---:|---:|
| `exports p` | Yes, per Java access control | Yes | Not by default |
| `opens p` | No | Yes at runtime | Yes at runtime |
| `exports p to m` | Yes for module `m` | Yes for `m` | Not by default |
| `opens p to m` | No | Yes at runtime for `m` | Yes at runtime for `m` |

`opens` does not replace `exports`. If consumers need to import public types in a package, the package must still be exported. If only a framework needs reflection, you can open the package to that exact framework module without exposing it as a source-level API.

### 4.2. Qualified opens

Limit opening permissions to the exact framework module:

```java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.persistence to com.example.orm;
    opens com.example.orders.serialization to com.example.json;
}
```

This is better than opening every package to every module. Target module names must match the actual module names of the frameworks running on the module path.

### 4.3. Open module

You can declare:

```java
open module com.example.legacyintegration {
    requires com.example.framework;
}
```

An open module opens all of its packages for deep reflection at runtime. That does not mean all packages are exported for other modules to import at compile time. An `open module` also cannot declare individual `opens` directives; if only a few packages need reflection, qualified `opens` usually expresses narrower permissions.

## 5. Checking deep reflection with trySetAccessible

Example module with a persistence package opened to the mapper module:

```java
module com.example.orders {
    opens com.example.orders.persistence to com.example.mapper;
}
```

A class in module `com.example.mapper` can attempt to enable reflective access:

```java
import java.lang.reflect.Field;

Field field = OrderEntity.class.getDeclaredField("status");

if (!field.trySetAccessible()) {
    throw new IllegalStateException(
            "Package is not open to this module");
}

Object value = field.get(entity);
```

`trySetAccessible()` returns `false` if access cannot be enabled according to module/access control rules. `setAccessible(true)` can throw `InaccessibleObjectException` when access cannot be opened.

Do not use reflection to bypass encapsulation if a public API or business method can fulfill the need. Deep reflection adds coupling to internal structure and is easily affected when a library changes its implementation.

## 6. What is a JDK internal API?

JDK internal APIs are classes, packages, or members that serve the JDK's internal implementation and are not designed as a stable contract for external applications. Packages named like `jdk.internal.*` or many `sun.*` packages are usually signs to check carefully.

Examples of dependencies that should not be introduced into new applications:

- Using `jdk.internal.*` to call internal JDK implementations.
- Using classes in `sun.*` instead of documented Java APIs.
- Using reflection to access private fields of classes in `java.base`.
- Relying on internal JDK layouts, fields, or methods for optimization.
- Using internal classloader or compiler implementation details without a support contract.

You cannot conclude solely from a package prefix. Some packages starting with `com.sun.*` are documented, exported JDK APIs; some such APIs remain JDK-specific rather than part of Java SE. Conversely, certain special internal APIs remain exported for compatibility reasons but do not thereby become stably supported APIs. Check the API documentation and module descriptor instead of looking only at package names.

A notable example is `sun.misc.Unsafe`. This API is still kept and exported in module `jdk.unsupported` for compatibility with certain libraries, but that does not turn it into a Java SE API or a default choice for new applications. If the need is atomic operations on fields, look at `VarHandle`; if byte manipulation is needed, look at `ByteBuffer`. Replacement APIs are only appropriate when their semantics match the exact requirements; not every low-level operation has a one-to-one replacement.

### 6.1. Why is depending on JDK internals dangerous?

The JDK can change or remove implementation details between versions. Applications that depend on internal APIs may:

- Fail to compile when upgrading the JDK.
- Throw `IllegalAccessError` when a module does not export the package.
- Throw `InaccessibleObjectException` when deep reflection is blocked.
- Behave differently across JDK vendors or updates.
- Be affected by internal field/method structure changes even when public API behavior does not change.

An internal API may exist for years, but that does not create a compatibility commitment. Existing in the runtime does not mean it is supported for applications.

## 7. Strong encapsulation from Java 16 to modern Java

The Java Platform Module System was introduced in Java 9. The initial transition included a compatibility period so legacy libraries had time to migrate away from JDK internals.

Java 16 applied strong encapsulation by default for most JDK internal APIs. Java 17 completed this process via JEP 403: legacy broad-access mechanisms are no longer a solution for opening all JDK internals. A few special internal APIs may still remain exported for compatibility reasons, but they still should not be treated as stable APIs.

With modern Java:

- Do not design new applications around JDK internal packages.
- Do not rely on historical broad-access modes to run legacy libraries.
- Update libraries and replace internal APIs with documented APIs.
- Only use `--add-exports` or `--add-opens` when there is a specific reason, with the exact target package and module.
- Track and remove transitional overrides once dependencies have been fixed.

The historical `--illegal-access` option no longer opens broad access as in the initial transition period. Do not use it as a migration guide or deployment configuration.

## 8. Using jdeps to find JDK internal dependencies

The JDK provides the `jdeps` tool to analyze dependencies in class files and JARs. The `--jdk-internals` option reports static references to JDK internal APIs that the tool can identify.

Example:

```text
jdeps --jdk-internals application.jar
```

Dependencies can be analyzed recursively:

```text
jdeps --jdk-internals --recursive application.jar
```

The output can indicate which class depends on which internal API and suggest replacement APIs when available. Read the report and trace dependencies back to determine whether references come from application code or third-party libraries.

### 8.1. Limitations of jdeps

`jdeps` analyzes dependencies visible in bytecode. It cannot fully detect all dynamically constructed accesses, such as:

- `Class.forName()` receiving a class name from a configuration file.
- Reflection using package/class names assembled at runtime.
- Bytecode generated at runtime.
- Native code accessing runtime internals.

Therefore, `jdeps` is a useful verification step rather than absolute proof that an application has no internal dependencies. Combine it with integration tests on the target JDK, runtime logs, and dependency/framework inspection.

### 8.2. Viewing exported packages in a JDK module

You can ask the launcher to describe a JDK module:

```text
java --describe-module java.base
```

The output displays the module name, exported packages, and related directives. This is a way to inspect the module descriptor of the runtime in use; output may vary across JDK versions. Do not infer that an exported package is a Java SE API: you still need to check the documentation and API support scope.

## 9. Handling module access errors

Two common error categories:

| Error | Common Meaning | Direction to Check |
|---|---|---|
| `IllegalAccessError` | Bytecode referenced a type/member, but the module disallows access at runtime | Check package exports, module graph, and dependencies |
| `InaccessibleObjectException` | Reflection tried to deeply open a member, but the package is not appropriately open | Check `opens`, target module, and framework reflection behavior |

Before adding JVM flags, identify the package, source module, target module, and which operation actually needs permission. Source-level access to public types and deep reflection are two different problems.

### 9.1. --add-exports: exposing a package for public type access

General syntax:

```text
--add-exports source.module/package=target.module
```

Syntax example with an internal package of an application module:

```text
--add-exports com.example.orders/com.example.orders.internal=com.example.migration
```

This flag extends a package export to the target module, allowing access to public types/members blocked by the module boundary. It does not open private fields for deep reflection.

It can be used at compile time with `javac` and runtime with `java`, but configuration must be consistent. For applications running on the classpath, the target can be `ALL-UNNAMED`:

```text
--add-exports source.module/package=ALL-UNNAMED
```

### 9.2. --add-opens: allowing deep reflection at runtime

General syntax:

```text
--add-opens source.module/package=target.module
```

Example:

```text
--add-opens java.base/java.lang=ALL-UNNAMED
```

This flag opens a package for deep reflection by the target module at runtime. It does not allow importing types in that package when compiling Java source.

`--add-opens` is typically a transitional configuration for legacy frameworks or libraries. Open only the necessary packages, only to the exact target module, and plan to remove it once dependencies are upgraded. Avoid opening entire modules to `ALL-UNNAMED` when unnecessary.

### 9.3. Do not confuse the two flags

| Need | Mechanism |
|---|---|
| Another module needs to import public types in an unexported package | `exports` or `--add-exports` |
| A specific module needs to import a package | Qualified `exports ... to ...` |
| A framework needs deep reflection into private members | `opens` or `--add-opens` |
| Only need to call a supported public API | Use that API; add no flags |
| Code uses a JDK internal API | Find a replacement API and upgrade dependencies |

Flags do not turn JDK internal APIs into supported APIs. They only alter access permissions for a specific run/compilation; they make no guarantee that the internal API will still exist in the next JDK.

## 10. Workflow for migrating off JDK internals

When upgrading an application to a new JDK and hitting encapsulation errors, follow this sequence:

1. **Identify the caller:** does the error come from application code or a third-party dependency?
2. **Identify module/package:** read the error message to determine the source module, package, and target module.
3. **Check replacement APIs:** look for a suitable Java SE API or documented JDK API.
4. **Upgrade dependencies:** use library versions that already support strong encapsulation.
5. **Adjust module descriptors:** export the application's own API packages or narrowly open packages to frameworks if genuinely needed.
6. **Use limited transitional flags:** only when a dependency cannot be fixed immediately and the required permission is understood.
7. **Run `jdeps --jdk-internals`:** recheck static references.
8. **Test on the target JDK:** run unit, integration, and packaging tests in the same deployment environment.
9. **Remove transitional flags:** verify the application still works after removing `--add-exports`/`--add-opens` that are no longer needed.

Do not solve every error by granting broad global permissions. That obscures un-updated dependencies and defeats module boundaries.

## 11. Complete module example

A module with a public API, an SPI solely for an integration module, and a persistence package opened only to a mapper:

```java
module com.example.orders {
    exports com.example.orders.api;
    exports com.example.orders.spi to com.example.integration;

    opens com.example.orders.persistence to com.example.mapper;
}
```

Package structure:

```text
com.example.orders
  +-- api
  |     +-- OrderView.java
  |     +-- OrderService.java
  |
  +-- spi
  |     +-- OrderPlugin.java
  |
  +-- persistence
  |     +-- OrderEntity.java
  |
  +-- internal
        +-- OrderEngine.java
```

| Package | Permission | Purpose |
|---|---|---|
| `api` | Unconditional export | Consumer contract |
| `spi` | Qualified export | Used only by the integration module |
| `persistence` | Open to mapper | Deep reflection at runtime |
| `internal` | Not exported, not open | Implementation detail |

This design minimizes the public API surface and grants reflection access only where needed. If the framework does not need reflection into the persistence package, remove `opens` to keep encapsulation tighter.

## 12. Common misconceptions

| Misconception | Reality | Correct Understanding |
|---|---|---|
| If a class is `public`, other modules can always access it | The package may not be exported | Check both access modifiers and module descriptor |
| An exported package is a Java SE API | Export only governs module visibility | Check documentation and API commitments |
| `exports` lets frameworks read private fields | Export does not grant deep reflection | Use `opens` if the framework truly needs it |
| `opens` lets you import packages at compile time | Opens only grants reflective access at runtime | Use exports for source-level access |
| Every `com.sun.*` package is internal | Some JDK-specific packages are documented | Check each API/module individually |
| An internal API still works, meaning it is supported | Some internal APIs remain present for compatibility | Avoid depending on them and replace with documented APIs |
| `--add-opens` makes an API more stable | The flag only opens reflection access at runtime | Treat it as a transitional exception |
| `--add-exports` and `--add-opens` are the same | One exposes public types; the other opens deep reflection | Choose based on the operation required |
| `jdeps` finds all reflection | Dynamic accesses may not appear in the bytecode dependency graph | Combine with runtime checks and integration tests |
| `--illegal-access` is a modern solution | The historical broad-access mechanism no longer works as before | Use replacement APIs or narrow permissions when needed |

## 13. Checklist before publishing a module API

Before releasing a library module:

1. Which packages are consumer-facing APIs?
2. Which packages are purely implementation details?
3. Do public types have clear documentation and compatibility commitments?
4. Are qualified exports needed for SPIs?
5. Does the framework genuinely need deep reflection?
6. Can constructors/accessors or public APIs be used instead of reflection?
7. Are any packages opened too broadly?
8. Does `jdeps --jdk-internals` report any internal dependencies?
9. Have both third-party dependencies and custom code been checked?
10. Has it been tested on the target JDK without relying on historical access mechanisms?
11. Is there a plan to remove transitional `--add-exports` or `--add-opens` flags?

## 14. Practice exercises

**Exercise 1 — Export:** Create module `com.example.billing` with packages `api` and `internal`. Export the `api` package, create public classes in both packages, and try importing from a consumer module. Explain why only one class is accessible.

**Exercise 2 — Qualified export:** Export the `spi` package only to module `com.example.integration`. Try importing from a third module and observe the module access error.

**Exercise 3 — Opens:** Create a private field in an entity and try `trySetAccessible()` from the mapper module. Add a qualified `opens` and compare the results. Verify that `opens` does not make the package importable at compile time.

**Exercise 4 — Analyzing JDK internals:** Run `jdeps --jdk-internals` on a JAR with legacy dependencies. Identify the referenced classes and internal packages; find replacement APIs or fixed library versions.

**Exercise 5 — Migration:** Create a test configuration using `--add-opens` for a package needing reflection. Then upgrade the dependency or change the access approach to remove the flag and verify integration tests still pass.

---

## References

- [JEP 261 — Module System](https://openjdk.org/jeps/261): module graph, exports, opens, and access boundaries.
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396): default strong encapsulation change in Java 16.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): strong encapsulation in Java 17 and modern Java releases.
- [Java Language Specification — Module Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html): syntax and semantics of `exports`, `opens`, `requires`.
- [Module — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): module API and operations to check exports/opens.
- [jdeps — Java Dependency Analysis Tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html): dependency analysis and detecting JDK internal API references.
- [java launcher — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `--add-exports` and `--add-opens` options.

---

**Key takeaway:** `public` is Java-level access; `exports` exposes a package to other modules; `opens` grants deep reflection at runtime; supported APIs also require documentation and compatibility commitments. JDK internal APIs are implementation details, even when some packages remain accessible. Prefer documented APIs, use `jdeps` to find references, and open only narrow permissions when needed.
