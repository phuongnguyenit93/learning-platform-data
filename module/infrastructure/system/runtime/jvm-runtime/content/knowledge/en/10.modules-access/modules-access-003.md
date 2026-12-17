# Readability, Exports, and Opens in Access Control

## Lesson Objectives

After this lesson, you will be able to:

- Explain readability in the Java Platform Module System (JPMS) and the roles of `requires`, `requires transitive`, and `requires static`.
- Distinguish between a module being able to read another module and being permitted to access a specific package.
- Use `exports` and qualified exports to publish package-level APIs.
- Distinguish `opens`, qualified opens, and `open module` from `exports`.
- Explain why reflection can access public APIs but cannot automatically open private members in an unopened module.
- Diagnose module errors such as package not visible, `IllegalAccessError`, `InaccessibleObjectException`, and module resolution failures.
- Use `jdeps`, `jar --describe-module`, `--show-module-resolution`, and the options `--add-reads`, `--add-exports`, and `--add-opens` for investigation.

## 1. How Does JPMS Control Access at the Module Level?

Before Java 9, the classpath mainly determined where the JVM looked for classes. Rules like `public`, `protected`, package-private, and `private` controlled member access, yet there was no standard platform-level module boundary to restrict which packages were exposed to other libraries.

The Java Platform Module System (JPMS), introduced in Java 9, adds a control layer at the module level. A module groups related packages and resources, declares dependencies, and specifies which packages are published or opened for reflection.

Three questions must be separated:

1. **Module readability:** can the current module read the module containing the type it wants to use?
2. **Package accessibility:** does the read module export the package containing that type to the current module?
3. **Java access control:** after passing the two module control layers, does the code satisfy Java's `public`, `protected`, package-private, or `private` rules?

Being able to read a module does not mean every package of that module is accessible. A module can be listed in `requires` while still keeping its internal packages inaccessible to other modules.

## 2. Module Descriptors and `module-info.java`

A named module typically has a `module-info.java` file at the root directory of the module's source tree. The compiler compiles this file into `module-info.class`, which contains the module descriptor used by the JVM and module tools.

Example project structure:

```text
src/
  com.acme.billing/
    module-info.java
    com/acme/billing/api/InvoiceService.java
    com/acme/billing/internal/TaxRules.java
  com.acme.app/
    module-info.java
    com/acme/app/Main.java
```

Module `com.acme.billing` can declare:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

The application module declares its dependency:

```java
module com.acme.app {
    requires com.acme.billing;
}
```

`com.acme.app` can use public APIs located in the `com.acme.billing.api` package. The `com.acme.billing.internal` package remains hidden at the module level because it is not exported.

Common directives in a descriptor:

| Directive | Role |
|---|---|
| `requires` | Declares a dependency and establishes readability to another module |
| `requires transitive` | Declares a dependency while propagating readability to modules that read the current module |
| `requires static` | Dependency needed at compile time that may be optional at runtime |
| `exports` | Publishes a package to modules that read this module |
| `opens` | Allows deep reflection into a package at runtime |
| `uses` | Declares that the module uses a service via `ServiceLoader` |
| `provides ... with ...` | Declares an implementation provided for a service |
| `open module` | Opens all packages of the module for deep reflection at runtime |
| `to` | Restricts an export or open directive to specified modules |

A module can have multiple directives of the same kind. Module names and package names belong to two separate namespaces: `requires` takes a module name, whereas `exports` and `opens` take a package name.

## 3. Readability: Which Module Can Read Which?

### 3.1. `requires` Establishes Direct Readability

When module A declares:

```java
module com.acme.app {
    requires com.acme.billing;
}
```

module `com.acme.app` reads module `com.acme.billing`. This allows the compiler and runtime to inspect public types exported by the billing module, provided other access rules are also satisfied.

`requires` does not mean the billing module will be bundled into the application. It declares a dependency in the module graph; locating and resolving the module still depends on the module path, module finder, and runtime configuration.

The `java.base` module is implicitly read by every module. Therefore, ordinary descriptors do not need to write `requires java.base;`.

### 3.2. Transitive Readability

Suppose:

```java
module com.acme.data {
    requires com.acme.model;
}

module com.acme.app {
    requires com.acme.data;
}
```

`com.acme.app` reads `com.acme.data`, but does not automatically read `com.acme.model` solely because data reads model. If the public API of `com.acme.data` exposes types from `com.acme.model`, clients may need to declare a direct dependency.

If the data module wants to propagate readability of model to modules that read data, it can declare:

```java
module com.acme.data {
    requires transitive com.acme.model;
}
```

Then, any module reading `com.acme.data` also reads `com.acme.model` transitively. This is the right choice when types from the model module appear in the data module's public API and API consumers need to access those types.

Do not use `requires transitive` for every dependency. It makes the dependency part of the API surface exposed by the current module to its consumers, making it harder to change that dependency later.

### 3.3. `requires static`

`requires static` represents a dependency required at compile time that does not necessarily have to be present at runtime:

```java
module com.acme.app {
    requires static com.acme.annotations;
}
```

This directive is useful for annotations or tools needed only during compilation. If the module is provided on the runtime module path, it can still be resolved. If absent, the runtime can continue as long as the application does not need to use types from that dependency along the actual execution path.

`requires static` is not a way to skip a mandatory runtime dependency. If code actually needs classes from the absent module, the application can still fail when loading or using the related classes.

You can combine `static` and `transitive` when both semantics are needed:

```java
module com.acme.api {
    requires static transitive com.acme.annotations;
}
```

Use this combination only when there is clear intent regarding both compile-time dependency and readability propagated to clients.

## 4. `exports`: Publishing Packages for Regular Java Code

### 4.1. Exporting a Package

`exports` publishes a package to modules that read the current module:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

Another module simultaneously needs to:

- Read module `com.acme.billing`, typically via `requires`.
- Access a type located inside the exported package.
- Satisfy Java access control rules for the class and its members.

Exporting does not make every member in the package public. A package-private class still cannot be used directly from another package; a `private` field remains private. `exports` only lifts the module-level encapsulation barrier for that package, after which normal Java rules continue to apply.

### 4.2. Unexported Packages Are Implementation Details

A module can export an API while keeping internal packages private:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

```java
package com.acme.billing.api;

public interface InvoiceService {
    Invoice createInvoice(String customerId);
}
```

```java
package com.acme.billing.internal;

public final class TaxRules {
    public static int calculate(int amount) {
        return amount / 10;
    }
}
```

A client module reading `com.acme.billing` still cannot import `com.acme.billing.internal.TaxRules`, because the internal package is not exported. The `public` modifier on `TaxRules` does not cross the module boundary.

This is a key point in API design: `public` describes access at the Java language level; `exports` determines whether a package is published across the module boundary.

### 4.3. Qualified Exports

If a package should only be published to specific modules, use qualified exports:

```java
module com.acme.billing {
    exports com.acme.billing.api;
    exports com.acme.billing.spi to com.acme.billing.adapter,
                                   com.acme.billing.tests;
}
```

In this example, any module reading billing can access `com.acme.billing.api`, whereas the `com.acme.billing.spi` package is exported only to the two listed modules.

Qualified exports are useful when a package is intended for adapters, plugins, or internal integrations. It remains a module-level API for those target modules, so consider the stability of the published contract.

### 4.4. Exporting Does Not Create Readability

If billing exports `com.acme.billing.api`, that does not automatically make the app module read billing. App still needs a readability relationship, typically:

```java
module com.acme.app {
    requires com.acme.billing;
}
```

Conversely, if app already has `requires com.acme.billing` but the package is not exported, app still cannot access that package using regular Java source code.

## 5. `opens`: Allowing Deep Reflection at Runtime

### 5.1. Why Is `opens` Needed?

Frameworks often need reflection to read annotations, instantiate objects, set private fields, invoke constructors, or inspect internal metadata. These deep reflection operations can reach non-public members.

In JPMS, a package in a named module is not open by default for deep reflection from other modules. `opens` allows target modules to use reflection for deep access to types and members of the package at runtime.

Example persistence module:

```java
module com.acme.persistence {
    exports com.acme.persistence.api;
    opens com.acme.persistence.model to com.acme.orm;
}
```

The ORM module can use reflection to deeply access the model package, such as reading or setting private fields for mapping needs. The API package remains exported separately for regular Java usage.

### 5.2. `opens` Differs from `exports`

| Characteristic | `exports` | `opens` |
|---|---|---|
| Purpose | Publishes package APIs for regular Java code | Allows deep reflection at runtime |
| Compile-time access | Yes, for types and members satisfying Java rules | Does not grant permission to import the package to use its API in source code |
| Public types/members | Accessible when the module reads the package | Accessible via reflection; direct usage still requires export |
| Private members | Does not make private members public | Can allow reflection to bypass access checks via `setAccessible` when module conditions are met |
| Scope | Exported package | Package opened to one or more modules at runtime |

A package can be both exported and opened if there is a need both to publish an API and to allow deep framework access. The two directives serve two different purposes.

### 5.3. Qualified Opens

You can open a package only to the framework that needs it:

```java
module com.acme.domain {
    exports com.acme.domain.api;
    opens com.acme.domain.entity to com.acme.orm;
}
```

Here, only module `com.acme.orm` is permitted deep reflection into `com.acme.domain.entity`. Other modules do not gain this permission merely because they read the domain module.

Qualified opens are a way to restrict deep reflection permissions according to the principle of least privilege. They are particularly useful for ORMs, JSON binding, dependency injection, serialization frameworks, and testing libraries.

### 5.4. `open module`

If a module needs to open all its packages for deep reflection, it can declare:

```java
open module com.acme.legacy.integration {
    requires com.acme.framework;
}
```

An open module opens all packages for deep reflection at runtime. It does not automatically export packages for regular Java code. Therefore, `open module` does not replace `exports` if clients need to import and call public APIs across the module boundary.

When `open module` is used, do not declare additional individual `opens` directives inside the same descriptor; the module has already opened all packages. If only a few packages need reflection, prefer qualified opens to limit scope.

## 6. Reflection and Access Control in Named Modules

### 6.1. Accessing Public APIs via Reflection

If a package is exported to the calling module, reflection can locate and use public types/members following normal access rules. Example:

```java
Class<?> type = Class.forName("com.acme.billing.api.InvoiceService");
Object instance = ...;
var method = type.getMethod("createInvoice", String.class);
Object invoice = method.invoke(instance, "C-100");
```

Finding classes and invoking methods still depend on class loaders, module readability, exports, and other reflection rules. Reflection does not bypass all JPMS restrictions.

### 6.2. Deep Reflection into Private Members

Suppose a framework needs to set a private field:

```java
Field field = entityClass.getDeclaredField("id");
field.setAccessible(true);
field.set(entity, "INV-100");
```

If the package containing `entityClass` has not been opened to the calling module, `setAccessible(true)` can fail with `InaccessibleObjectException`. When the target module declares `opens` on the right package for the framework module, deep reflection can be allowed under JPMS rules.

`trySetAccessible()` is a useful choice when an application wants to check whether opening is possible before proceeding:

```java
if (field.trySetAccessible()) {
    field.set(entity, "INV-100");
} else {
    // Report an error or fall back to a public API.
}
```

Do not call `setAccessible(true)` on every field by default. If a framework can use constructors, getters/setters, or public APIs, that approach generally depends less on internal details.

### 6.3. `IllegalAccessException` and `InaccessibleObjectException`

These two errors reflect two different situations:

- `IllegalAccessException` is a checked exception that can arise when reflection attempts to invoke or access a member without permission under current access rules.
- `InaccessibleObjectException` is a runtime exception thrown when the accessible state of a reflected object cannot be changed, typically because the package in a named module has not been opened to the calling module.

On normal bytecode call paths, access violations at linkage level can lead to `IllegalAccessError`. Always read the exact error type and identify whether the access path is a bytecode call or reflection.

## 7. Module Design Example for Application and Framework

Suppose there are three modules:

- `com.acme.domain`: contains entities and the public domain API.
- `com.acme.orm`: an ORM framework requiring reflection into entities.
- `com.acme.app`: an application using the domain API.

Domain descriptor:

```java
module com.acme.domain {
    exports com.acme.domain.api;
    opens com.acme.domain.entity to com.acme.orm;
}
```

ORM descriptor:

```java
module com.acme.orm {
    requires com.acme.domain;
}
```

Application descriptor:

```java
module com.acme.app {
    requires com.acme.domain;
    requires com.acme.orm;
}
```

Result:

- The application reads domain and accesses the `com.acme.domain.api` package because the package is exported.
- The application does not automatically access the `com.acme.domain.entity` package using ordinary Java code.
- The ORM reads domain and has deep reflection permission into the entity package because domain qualified-opened that package to `com.acme.orm`.
- A third module has no deep reflection permission into entities unless opened to it.

```mermaid
flowchart LR
    APP[com.acme.app] -->|requires| DOMAIN[com.acme.domain]
    APP -->|requires| ORM[com.acme.orm]
    ORM -->|requires| DOMAIN
    DOMAIN -->|exports api| API[com.acme.domain.api]
    DOMAIN -.->|opens entity to ORM| ENTITY[com.acme.domain.entity]
```

The diagram illustrates dependency relationships and package permissions. `requires` establishes readability; `exports` and `opens` determine how packages are accessed.

## 8. Automatic Modules and Unnamed Modules

### 8.1. JARs on the Module Path Without `module-info.class`

A JAR without an explicit module descriptor placed on the module path can become an automatic module. The module name can come from the manifest attribute `Automatic-Module-Name`; if absent, the name can be derived from the JAR filename according to module naming rules.

Automatic modules have several compatibility properties:

- They read other modules in the module graph configuration.
- Their packages are exported for other modules to use.
- They help legacy libraries participate in the module path without needing `module-info.java` added first.

This is a migration bridge, not a strict encapsulation design. When publishing libraries for long-term use on the module path, declare a stable module name and an explicit descriptor.

### 8.2. Unnamed Modules on the Classpath

Classes loaded from the classpath belong to the unnamed module of the corresponding class loader. Unnamed modules can read observable modules, and their packages are broadly exported/opened under JPMS rules. However, named modules do not declare `requires` to unnamed modules.

This explains why an application running on the classpath may work with extensive reflective access yet encounter encapsulation errors when moved to the module path. Migrating an application to JPMS means designing the module graph and package permissions more explicitly.

## 9. Module Path, Classpath, and Running Applications

Classpath and module path play different roles:

- `-cp` or `-classpath` places classes and JARs into unnamed modules.
- `--module-path` supplies modules for the JVM to resolve the module graph.
- `-m` or `--module` specifies the module and main class to run.

Example compiling multiple modules from a module source path:

```bash
javac --module-source-path src -d out -m com.acme.domain,com.acme.orm,com.acme.app
```

Run the application:

```bash
java --module-path out -m com.acme.app/com.acme.app.Main
```

If placing a JAR onto the module path, determine the module name that the JVM sees. Do not infer module names solely from package names inside the JAR.

## 10. Common Errors When Configuring Readability, Exports, and Opens

| Message or Error | Common Cause | Where to Check |
|---|---|---|
| `package ... is not visible` | Client module does not read the module containing the package or package is not exported | Check `requires`, module name, and `exports` |
| `module ... does not read ...` | Missing readability relationship | Add an appropriate `requires` or review `requires transitive` |
| `package ... is not exported` | Target module does not export the package to the client | Export the package or qualified-export to the right module |
| `IllegalAccessError` | Bytecode calls a member across a module/access boundary that is no longer valid | Check runtime module descriptors and class provenance |
| `InaccessibleObjectException` | Reflection attempts deep access to a member, but the package is not opened | Add qualified `opens` or adjust the framework/API |
| `IllegalAccessException` | Reflection is not permitted to invoke/access the member | Check member access modifiers and module/package openness |
| `FindException: Module ... not found` | Module is absent from the module path or module name is wrong | Check the module path and actual module name |
| `ResolutionException` | Module graph cannot be resolved, e.g., missing dependency or package conflict | Check `requires`, module versions, and split packages |
| `NoClassDefFoundError` | Required class cannot be loaded or linked | Check dependencies, module readability, and class loaders |

A compile-time access error and a runtime error can differ. The compiler may report a package as not visible before generating bytecode; if bytecode was compiled in another environment or generated by tools, the JVM may detect the issue during linking or reflection.

## 11. Command-Line Options for Temporary Permissions

During migration or investigation, the Java launcher supports several options to add module relationships without immediately modifying descriptors.

### 11.1. `--add-reads`

Adds readability from a source module to a target module:

```bash
java --add-reads com.acme.app=com.acme.legacy -m com.acme.app/com.acme.app.Main
```

This option enables module `com.acme.app` to read `com.acme.legacy`. It does not automatically export packages of the legacy module.

### 11.2. `--add-exports`

Exports a package to a target module:

```bash
java --add-exports com.acme.legacy/com.acme.legacy.internal=com.acme.app -m com.acme.app/com.acme.app.Main
```

It opens regular API access to the specified package for the target module. It does not permit deep reflection into private members like `opens` does.

### 11.3. `--add-opens`

Opens a package for deep reflection:

```bash
java --add-opens com.acme.domain/com.acme.domain.entity=com.acme.orm -m com.acme.app/com.acme.app.Main
```

`--add-opens` is commonly used when frameworks need access to non-public fields or constructors. It does not turn the package into an API importable at compile time.

### 11.4. `ALL-UNNAMED`

If a package needs to be opened to code on the classpath, `ALL-UNNAMED` can be specified:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-app.jar
```

This grants open permission to unnamed modules. It is frequently used as a transitional measure for legacy libraries, but packages and usage duration should be bounded. Do not add sweeping `--add-opens` flags to mask an unclear module design.

The `--add-reads`, `--add-exports`, and `--add-opens` options are useful operational tools, but treat them as intentional supplementary configuration. For stable applications, move needed relationships into module descriptors or redesign APIs to reduce reliance on internals.

## 12. Tools for Inspecting the Module Graph and Descriptors

### 12.1. Viewing a JAR's Descriptor

```bash
jar --describe-module --file billing.jar
```

This command displays the module name, packages, `requires`, `exports`, `opens`, and service information if present. If the JAR has no explicit descriptor, the output may indicate it is treated as an automatic module.

### 12.2. Viewing Module Resolution at Runtime

```bash
java --show-module-resolution --module-path mods -m com.acme.app/com.acme.app.Main
```

This option shows the JVM's module resolution process. It is useful when a module is not found, a version is wrong, or the dependency graph differs from expectations.

### 12.3. Analyzing Dependencies with `jdeps`

```bash
jdeps --module-path mods --check com.acme.app
```

`jdeps` can help analyze dependencies and warn about module descriptors or required dependencies. Output depends on JDK version and artifact layout; read the full output rather than relying solely on the exit code.

You can view dependencies at the package/class level using:

```bash
jdeps --module-path mods --recursive --summary application.jar
```

These commands help identify which modules the application actually depends on, allowing verification of whether `requires` and `requires transitive` are sensibly declared.

## 13. Designing Modules with the Principle of Least Privilege

When designing modules, apply these principles:

- Export necessary API packages; keep implementation packages encapsulated.
- Use qualified exports when only specific modules should be allowed to use a package.
- Open packages using qualified opens only for frameworks that genuinely require deep reflection.
- Avoid `open module` if only a few packages require reflection.
- Use `requires transitive` only when a dependency appears in APIs that clients must read.
- Use `requires static` only for dependencies that can be absent at runtime without breaking actual execution paths.
- Avoid split packages and inconsistent multiple versions of a library on the module path.
- Use stable module names when publishing libraries; consider `Automatic-Module-Name` during compatibility transitions for legacy JARs.
- Minimize `--add-opens` and `--add-exports` flags in production environments; document reasons and scope if required.
- Verify the module graph in CI to catch unintended dependencies.

Module-level encapsulation reduces coupling to implementation details. When internal packages are not exported, a library can modify private or package-private classes without forcing external clients to depend on them. When only the necessary packages are opened to frameworks, the application supports reflection while keeping the rest of the module closed.

## 14. Process for Diagnosing Module Access Errors

When an application encounters a package-not-visible error or blocked reflection, follow this sequence:

1. **Identify the access path:** did the error occur during compilation, when the JVM resolved a bytecode call, or when a framework used reflection?
2. **Identify caller and target modules:** check actual module names, class loaders, and the modules containing the classes.
3. **Check readability:** does the caller already have `requires` or an appropriate readability relationship?
4. **Check package directives:** is the target package exported (`exports`) or opened (`opens`) to the right target module?
5. **Check access modifiers:** do the class and member satisfy `public`, `protected`, package-private, or `private` rules?
6. **Inspect actual module descriptors:** use `jar --describe-module` and `java --show-module-resolution`.
7. **Identify missing dependencies and duplicate packages:** use `jdeps`, module paths, and JAR contents to locate missing or conflicting modules.
8. **Test narrowly scoped supplementary permissions:** use `--add-reads`, `--add-exports`, or `--add-opens` to confirm hypotheses in a test environment.
9. **Fix the long-term design:** update `module-info.java`, replace reflection APIs with public APIs if possible, or configure precise qualified opens.
10. **Re-run integration tests:** use the exact module path and launcher options of the deployment environment.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `requires` allows accessing every package of a module | `requires` only creates readability; packages still need to be exported |
| `exports` allows accessing private members | `exports` publishes normal APIs; private members remain restricted by Java access control |
| `opens` allows importing a package at compile time | `opens` serves deep reflection at runtime and does not replace `exports` |
| `open module` automatically exports every package | It opens every package for deep reflection, but does not export APIs for compile-time access |
| `requires transitive` is just shorthand for multiple requires | It propagates readability to modules that read the current module |
| `requires static` can be used for any optional dependency | Appropriate only when the dependency can be absent at runtime without execution paths needing it |
| Reflection always bypasses module boundaries | JPMS can block deep reflection with `InaccessibleObjectException` |
| `--add-opens` and `--add-exports` are identical | One opens deep reflection; the other exports for regular Java access |
| JARs on classpath and module path have identical semantics | Classpath uses unnamed modules; module path participates in module resolution |
| Adding `--add-reads` alone fixes reflection errors | Readability does not automatically open packages; `opens` may be required |

## 16. Post-Lesson Self-Check

1. A module already has `requires com.acme.billing` yet still cannot import `com.acme.billing.internal`. Which directive needs to be checked?
2. Why might `requires transitive` be necessary when module A's public API exposes types from module B?
3. Distinguish `exports com.acme.domain.entity` from `opens com.acme.domain.entity`.
4. When should qualified exports or qualified opens be used?
5. Why does `open module` not replace `exports`?
6. An ORM throws `InaccessibleObjectException` when setting a private field. Which module and which package should be inspected?
7. Distinguish `IllegalAccessError`, `IllegalAccessException`, and `InaccessibleObjectException`.
8. How does `requires static` differ from regular `requires` at runtime?
9. Use `jar --describe-module` and `java --show-module-resolution` to inspect an application's module graph.
10. When is `--add-opens` an appropriate transitional solution, and why should an entire module not be opened arbitrarily?

## Key Takeaways

JPMS applies multiple layers of control. `requires` establishes readability; `exports` publishes packages for regular Java code; `opens` allows deep reflection at runtime. A module must be able to read the target module and the accessed package must be exposed appropriately, after which Java's access modifier rules still apply. `requires transitive` propagates readability to clients, while `requires static` describes runtime-optional dependencies. When diagnosing issues, identify the caller, target module, package, and access type before applying `--add-reads`, `--add-exports`, or `--add-opens`; long-term designs should publish APIs and open reflection at the narrowest scope needed.
