# `--add-reads`, `--add-exports`, `--add-opens`, and Their Usage Scope

The Java Platform Module System (JPMS) controls which modules can read which other modules, which packages are accessible via ordinary access, and which packages are opened for deep reflection. When integrating legacy libraries, reflection-based frameworks, or JDK internal APIs, an application sometimes needs to relax part of these boundaries.

The three options `--add-reads`, `--add-exports`, and `--add-opens` allow adjusting the module graph at runtime. They commonly appear as compatibility workarounds when an application cannot yet modify `module-info.java` or relies on an un-updated library. However, each option alters a different permission: **readability**, **ordinary access via exports**, and **deep reflection via opens**. Using the wrong option can fail to resolve the error while widening the module configuration more than necessary.

## 1. Three Layers of Access Control in JPMS

Before using widening flags, distinguish three questions:

1. Does the calling module **read** the module containing the needed type?
2. Does the module containing the type **export** that package to the calling module?
3. If a framework needs to access non-public members via reflection, is the package **open** to the framework's module?

These three conditions are independent. A module can read another module without being allowed to access unexported packages. An exported package can allow code to use public types and members without permitting deep reflection into private fields. Opening a package for reflection does not turn the package into an API that can be imported in source code.

| Permission | Option | Primary Effect | Example Need |
|---|---|---|---|
| Readability | `--add-reads` | Adds a readability edge from a source module to a target module. | Module `app.core` needs to read module `java.logging` or a resolved plugin module. |
| Ordinary access | `--add-exports` | Exports a package from a source module to a target module. | An application needs to reference a public type in an otherwise unexported package. |
| Deep reflection | `--add-opens` | Opens a package of a source module to a target module at runtime. | A framework needs `setAccessible` to read/write private fields or invoke private methods. |

```mermaid
flowchart TD
    A[Module A wants to use a type in Module B] --> B{Does A read B?}
    B -- No --> C[Add requires or --add-reads]
    B -- Yes --> D{Is the package exported to A?}
    C --> D
    D -- No --> E[Add exports or --add-exports]
    D -- Yes --> F{Only public API access needed?}
    E --> F
    F -- Yes --> G[Ordinary access]
    F -- No, deep reflection needed --> H{Is the package open to A?}
    H -- No --> I[Add opens or --add-opens]
    H -- Yes --> J[Deep reflection permitted per access rules]
```

This diagram is a diagnostic classification. Normal Java access rules such as `public`, `protected`, package-private, and `private` still apply after the module graph allows crossing the module boundary.

## 2. Syntax and How to Read Module/Package Names

The three options have the general form:

```text
--add-reads <source-module>=<target-module>(,<target-module>)*
--add-exports <source-module>/<package>=<target-module>(,<target-module>)*
--add-opens <source-module>/<package>=<target-module>(,<target-module>)*
```

Where:

- `source-module` is the module whose permission is adjusted. For `--add-reads`, this is the module receiving read permission. For the other two options, this is the module containing the exported or opened package.
- `package` is the full package name, case-sensitive, and without a `.*` suffix.
- `target-module` is the module receiving read permission, access to the exported package, or deep reflection permission.
- Multiple target modules can be comma-separated.

Examples:

```bash
--add-reads com.acme.app=java.logging
--add-exports java.base/sun.nio.ch=com.acme.app
--add-opens java.base/java.lang=com.acme.framework
```

In the second example, `java.base` is the source module, `sun.nio.ch` is the package being exported, and `com.acme.app` is the module receiving permission. Do not swap module and package: the syntax is `module/package=target`.

### 2.1 `ALL-UNNAMED`

`ALL-UNNAMED` is a special target representing all unnamed modules. An unnamed module is typically tied to a class loader when classes are loaded from the classpath rather than a named module.

Example:

```bash
--add-opens java.base/java.lang=ALL-UNNAMED
```

This command opens the `java.lang` package of `java.base` to all unnamed modules in the process. It is commonly used when a framework on the classpath requires deep reflection into that package.

`ALL-UNNAMED` does not mean all named modules, and it is not a real module name to place on the source side. If only one framework inside a named module requires permission, specify that module's name rather than opening to all unnamed modules.

### 2.2 A Package Does Not Include Subpackages

Exporting or opening a package does not automatically apply to subpackages. For example:

```text
--add-opens java.base/java.util=ALL-UNNAMED
```

opens `java.util`, but does not automatically open `java.util.concurrent` or `java.util.concurrent.atomic`. If an error arises in another package, identify the exact package from the class name or stack trace.

## 3. `--add-reads`: Adding Readability Relationships

### 3.1 What Is Readability?

One module reads another module when the module graph has a readability edge from the source module to the target module. For explicitly declared modules, this edge is normally created by a `requires` directive in `module-info.java`.

Example:

```java
module com.acme.app {
    requires java.logging;
}
```

If the descriptor cannot be edited or runtime compatibility testing is needed, an edge can be added with:

```bash
java --add-reads com.acme.app=java.logging \
     -m com.acme.app/com.acme.Main
```

After this adjustment, `com.acme.app` is treated as reading `java.logging` within that process's module graph.

### 3.2 Readability Is Not Equivalent to Exporting

Suppose `com.acme.app` reads `com.acme.lib`, yet `com.acme.lib` does not export the `com.acme.lib.internal` package. The application module still cannot use ordinary access to reference public types in the unexported package.

Similarly, `--add-reads` does not open private fields for reflection. If a framework needs deep reflection, `opens` must be handled separately.

### 3.3 The Target Module Must Be Resolved

`--add-reads` adds a readability edge; it does not replace the mechanism that selects and resolves modules into the module graph. If the target module has not yet been resolved into the graph, check the module path configuration and you may need `--add-modules` to bring that module into the set of resolved modules.

Example:

```bash
java --add-modules com.acme.extension \
     --add-reads com.acme.app=com.acme.extension \
     -m com.acme.app/com.acme.Main
```

Use `--add-modules` only when the module genuinely needs to be resolved and is not already in the graph under the current launch setup. Do not add this option mechanically.

## 4. `--add-exports`: Allowing Ordinary Access to a Package

### 4.1 What Does Exporting a Package Mean?

A module can export a package so modules reading it can access public types and public members in that package. In `module-info.java`, an unqualified export is written as:

```java
module com.acme.api {
    exports com.acme.api;
}
```

A qualified export restricting the target:

```java
module com.acme.api {
    exports com.acme.api.spi to com.acme.host;
}
```

If the descriptor cannot be changed, a runtime option can add the export:

```bash
java --add-exports com.acme.api/com.acme.api.spi=com.acme.host \
     -m com.acme.host/com.acme.Main
```

The `com.acme.api.spi` package of module `com.acme.api` is exported to `com.acme.host` in this process.

### 4.2 Exporting Does Not Bypass Access Modifiers

`--add-exports` allows the target module to access types and members permitted under standard Java rules, primarily public APIs. It does not turn private fields or private methods into public ones, does not bypass member access checks, and does not automatically grant deep reflection permissions.

For instance, if a package is exported yet a framework calls `setAccessible(true)` on a private field, that operation can still fail because the package is not open. In that case, determine whether the framework genuinely needs deep reflection or can use a public API.

### 4.3 Exports at Compile Time and Runtime

`--add-exports` can be used on both the compiler and the launcher, but it must be applied at the appropriate stages:

```bash
# Compile: allow compiling code to reference public types in the package
javac --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
      -d out src/LegacyAdapter.java

# Runtime: add the export to the process's module graph
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     -cp out LegacyAdapter
```

Adding the flag only at compile time does not automatically carry the change into the runtime process's module graph. Adding the flag only at runtime still allows the compiler to reject source code referencing an unexported package. Configure both places when both stages enforce module checks.

Package `sun.nio.ch` is an example of a JDK internal API, not a stable API for applications to depend on long-term. Prefer standard APIs; the example above merely illustrates the compatibility mechanism.

## 5. `--add-opens`: Allowing Deep Reflection

### 5.1 Opening a Package Differs from Exporting a Package

`opens` permits deep reflection into types in a source module's package from a target module. This mechanism serves frameworks that need access to non-public members, such as:

- Dependency injection needing to read or assign private fields.
- Serialization frameworks needing to access non-public fields.
- ORMs needing to read entity state via reflection.
- Proxy frameworks or testing tools needing to access internal members.

In `module-info.java`, you can declare:

```java
module com.acme.model {
    opens com.acme.model.entity to com.acme.orm;
}
```

Or open all packages in a module for reflection using `open module`:

```java
open module com.acme.model {
    requires com.acme.api;
}
```

An `open module` opens all packages of the module for deep reflection at runtime. It is not equivalent to exporting every package so other code can import and invoke regular APIs.

If the descriptor cannot be altered, you can use:

```bash
java --add-opens com.acme.model/com.acme.model.entity=com.acme.orm \
     -m com.acme.app/com.acme.Main
```

### 5.2 `--add-opens` Applies Only at Runtime

`--add-opens` is a runtime option. It does not help `javac` compile an import from an unexported package, because the compiler requires ordinary access and checks exports. If the compiler reports a package as not visible, check `exports`/`--add-exports`; if runtime reports blocked reflection, check `opens`/`--add-opens`.

Common reflection error example:

```text
java.lang.reflect.InaccessibleObjectException:
Unable to make field ... accessible:
module java.base does not "opens java.lang" to unnamed module ...
```

A temporary workaround in a compatibility environment is:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED \
     -jar legacy-application.jar
```

This opens the package to unnamed modules in the current process. It does not change access permissions of other Java processes and cannot fix another module missing `requires` or an export.

### 5.3 Opening Does Not Guarantee Every Reflection Operation Succeeds

`--add-opens` removes the module encapsulation barrier for the specified package/target. Other conditions remain in effect: the object must have a compatible type, the member must exist, access modifier rules and specific reflection constraints still apply. Opening a package also does not guarantee an internal API remains unchanged across JDK releases.

## 6. Comparing the Three Options on the Same Example

Suppose `com.acme.app` needs to use a class in the `com.acme.internal` package of module `com.acme.lib`.

| Scenario | Configuration to Consider | What Is Not Granted |
|---|---|---|
| App does not yet read `com.acme.lib` | `--add-reads com.acme.app=com.acme.lib` | Does not export packages and does not open private members. |
| App reads the module, but the package is not exported | `--add-exports com.acme.lib/com.acme.internal=com.acme.app` | Does not permit deep reflection into private members. |
| Framework needs deep reflection into the package | `--add-opens com.acme.lib/com.acme.internal=com.acme.framework` | Does not make the package importable in source code. |

A configuration may require more than one permission if the application genuinely performs multiple access types. However, identify the specific failure before adding multiple flags at once. Adding all three options just to "see if the error goes away" obscures which boundary is violated and widens the module graph unnecessarily.

## 7. Example Running an Application with All Three Options

Suppose a named-module application `com.acme.app` needs to read the logging module, access a public API in an internal package, and a framework library on the classpath needs deep reflection into `java.lang`.

```bash
java \
  --add-reads com.acme.app=java.logging \
  --add-exports java.base/sun.nio.ch=com.acme.app \
  --add-opens java.base/java.lang=ALL-UNNAMED \
  -m com.acme.app/com.acme.Main
```

These options are placed before `-m`. They alter the module graph of the launched process. When running via an executable JAR, place them before `-jar`:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED \
     --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     -jar legacy-application.jar
```

In the second command, the target is `ALL-UNNAMED` because the application is loaded from the executable JAR's classpath and needs permissions in the unnamed module. If the code lives in a named module, specify the recipient module's name instead of `ALL-UNNAMED`.

## 8. Scope of Effect and Where to Place Configuration

The `--add-*` options do not modify `module-info.class` files and do not change the installed JDK. They adjust the module graph or access permissions of **a single JVM process** when that process starts.

| Placement | Scope and Caveats |
|---|---|
| `java` command | Most explicit for a single run; place before `-jar`, `-m`, or main class name. |
| Startup/service script | Applies to the process spawned by the script; inspect the actual service script. |
| `JDK_JAVA_OPTIONS` | The launcher can prepend options to commands; useful per environment, yet easy to hide configuration if undocumented. |
| Build tool test fork config | JVM arguments must be set per forked test process; flags on the Gradle/Maven JVM do not automatically apply to forked JVMs. |
| Container entrypoint | Flags must be passed to the actual Java process inside the container; changes in an outer shell do not automatically affect running processes. |

If an application spawns multiple child processes, each process needs its own configuration. Likewise, when a test framework forks a new JVM, pass flags to that forked JVM rather than only configuring the build orchestrator process.

### 8.1 Argument Ordering

Launcher flags must appear in the options section of the `java` command, before the entry point:

```bash
# Correct
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar

# Wrong placement: the flag may be treated as an application argument
java -jar app.jar --add-opens java.base/java.lang=ALL-UNNAMED
```

In the misplaced case, the launcher has already selected the JAR as the entry point; tokens after `app.jar` are passed to the application instead of being processed as VM options.

## 9. Compile-Time and Runtime Scope

| Option | `javac` | `java` runtime | Purpose |
|---|---|---|---|
| `--add-reads` | Can be used to adjust readability when compiling modules. | Yes | Adds a read relationship. |
| `--add-exports` | Yes | Yes | Exports a package to a target module. |
| `--add-opens` | Not a compiler package-opening option. | Yes | Permits deep reflection at runtime. |

If `javac` reports `package ... is not visible`, check module readability and package exports. If the program compiles yet fails at runtime, inspect the runtime module graph. If errors occur only when a framework invokes `setAccessible`, inspect package openness.

Runtime overrides are not written back into artifacts. When you want a module to have stable relationships across builds and runs, declare `requires`, `exports`, or `opens` in `module-info.java` when you own that module.

## 10. Strong Encapsulation and JDK Internal APIs

JPMS strengthens encapsulation of internal platform packages. Packages such as `sun.*` or certain packages in `com.sun.*` are not stable Java SE APIs merely because they exist in the JDK.

In early JDK releases with JPMS, the `--illegal-access` option provided a compatibility mode for certain legacy reflective accesses. Starting from JDK 17, this option is no longer an effective way to broadly relax encapsulation as before; do not rely on it to fix errors. If genuinely required, open the exact package to the exact target with `--add-opens`.

`--add-exports` or `--add-opens` targeting internal packages can keep legacy applications running temporarily, yet still creates coupling to JDK implementation details. A JDK update may alter or remove internal classes/methods, causing the application to keep failing even with module permissions opened.

You can use `jdeps` to find some internal API dependencies:

```bash
jdeps --jdk-internals --recursive application.jar
```

The output helps identify internal packages in use and suggests alternative APIs in some cases. Once dependencies are replaced with standard APIs, remove no-longer-needed `--add-exports`/`--add-opens` flags.

## 11. Diagnosing by Error Message

| Symptom | What to Check | Potentially Suitable Remediation |
|---|---|---|
| `module A does not read module B` | Does the module graph have a readability edge? Was module B resolved? | Add `requires` in the descriptor or `--add-reads`; consider `--add-modules` if B is unresolved. |
| `package p is not visible` or compiler reports package not exported | Which module owns the package? Does the source module export it to the compiling module? | Fix `exports` or use `javac --add-exports` for build compatibility. |
| `IllegalAccessError` during linking/running | Does the module read the type's module and is the package exported to the caller? | Check `requires`/`--add-reads` alongside `exports`/`--add-exports`. |
| `InaccessibleObjectException` on `setAccessible` | Is the declaring class's package open to the caller's module? | Use `opens` or `--add-opens` for the exact package and target. |
| `ClassNotFoundException` | Is the class on the classpath/module path and is the module resolved? | Fix paths, dependencies, or module resolution; `--add-opens` does not load missing classes. |
| `NoSuchMethodError` after adding an export | Is the runtime loading the right library version? | Check dependencies/classpath/module path; exports do not supply missing methods. |

### 11.1 Identifying the Caller's Module

When a framework reports a package is not open, the target is usually the module containing the code performing reflection, not necessarily the application module calling the framework. You can inspect the caller class's module:

```java
Module callerModule = FrameworkEntryPoint.class.getModule();
Module targetModule = SomeModel.class.getModule();

System.out.println("caller module = " + callerModule.getName());
System.out.println("target module = " + targetModule.getName());
System.out.println("target package open = " +
        targetModule.isOpen("com.acme.model", callerModule));
System.out.println("target package exported = " +
        targetModule.isExported("com.acme.model", callerModule));
```

`Module.isOpen(package, otherModule)` and `Module.isExported(package, otherModule)` help verify status for a specific module. If `getName()` returns `null`, that module is an unnamed module; when configuring the launcher, the corresponding target is usually represented by `ALL-UNNAMED`.

## 12. Choosing a Narrow, Maintainable Configuration

When module permissions must be widened, follow this sequence:

1. **Identify the failing class:** obtain the class name, package, and containing module.
2. **Identify the caller:** locate the module performing the access or reflection, rather than guessing from the main class's module.
3. **Classify the operation:** does it need module readability, public API invocation, or reflective access to private members?
4. **Choose the narrowest permission:** `--add-reads` for readability, `--add-exports` for ordinary access, `--add-opens` for deep reflection.
5. **Restrict the target:** prefer specific module names; use `ALL-UNNAMED` only when genuinely needed for classpath components.
6. **Restrict the package:** open the exact failing package; do not assume subpackages are included.
7. **Place flags on the right JVM process:** inspect service scripts, forked tests, container entrypoints, and environment variables.
8. **Document and retire:** note the reason, the library version requiring the flag, and a plan to remove the flag after upgrading the dependency.

If you own the source module, declaring `exports` or `opens` in `module-info.java` is usually clearer and easier to track in source control than asking end users to add runtime flags. When integrating external libraries only, launcher flags can serve as a temporary compatibility measure while waiting for library updates.

## 13. Key Points to Remember

- `--add-reads` adds readability; it does not export packages or open private members.
- `--add-exports` allows the target module to access ordinary public APIs in a package; it does not grant deep reflection permissions.
- `--add-opens` opens a package for deep reflection at runtime; it does not make the package importable at compile time.
- `ALL-UNNAMED` targets all unnamed modules, not all named modules.
- Exports/opens apply to the specified package and do not automatically cascade to subpackages.
- `--add-reads` and `--add-exports` can be used at compile time and/or runtime depending on the tool; `--add-opens` is a runtime option.
- Flags affect only the module graph of the launched JVM process; forked tests, child processes, and container entrypoints need separate configuration.
- `--add-modules` brings modules into the set of resolved modules; this differs from adding a readability edge via `--add-reads`.
- `--illegal-access` is no longer a suitable way to relax encapsulation on JDK 17 and later.
- Prefer public APIs and explicit module descriptors; if compatibility flags are unavoidable, scope them to the exact module, package, target, and duration needed.
