# Roles of Named Modules, Unnamed Modules, and `ALL-UNNAMED`

The Java Platform Module System (JPMS) divides Java code into modules to describe dependencies, restrict accessible packages, and control reflection permissions. When running an application, a class can belong to a named module or an unnamed module depending on how it is loaded. The term `ALL-UNNAMED` frequently appears in JVM command-line options to grant an access permission to all unnamed modules.

These three concepts are closely related but not synonymous:

- **Named module** has a name and a module descriptor, typically described in `module-info.java`.
- **Unnamed module** contains classes loaded from the classpath by a class loader; it has no module name or explicit descriptor.
- **`ALL-UNNAMED`** is a special token in certain module options of `javac` and `java`, representing all unnamed modules. It is not the name of an actual module.

Understanding these three concepts properly helps resolve `module does not read`, `package is not visible`, or `InaccessibleObjectException` errors when applications and libraries are migrating from the classpath to the module path, especially after the JDK strengthened encapsulation of internal APIs.

## 1. What is a named module?

A named module is a module with a defined name and a module descriptor. For an explicit module, the descriptor is declared in a `module-info.java` file at the root of the module's source:

```java
module com.example.orders {
    requires java.logging;
    requires com.example.json;

    exports com.example.orders.api;
    opens com.example.orders.model to com.example.json;
}
```

In this example:

- `com.example.orders` is the module name.
- `requires java.logging` declares a module dependency.
- `exports com.example.orders.api` allows other modules to access public types in the API package.
- `opens com.example.orders.model to com.example.json` allows the JSON module to perform deep reflection on the model package at runtime.

An explicit module can also declare `uses`, `provides ... with ...`, `requires transitive`, `requires static`, qualified exports, and qualified opens. The descriptor forms a module contract so the compiler and runtime can verify dependencies and access boundaries.

Named modules are usually placed on the **module path** using `--module-path` or `-p`, then launched by module name:

```powershell
java --module-path mods -m com.example.orders/com.example.orders.Main
```

`mods` is a directory containing compiled modules or modular JARs. The `-m module/class` syntax specifies the main module and main class.

An explicit named module implicitly reads the `java.base` module and the modules declared via `requires` (along with validly added readability edges). It does not automatically read every module in the runtime image. With `requires transitive`, other modules reading the current module also read the dependency marked transitive; `requires static` represents a dependency needed at compile time that may not be needed at runtime.

## 2. Automatic modules are also named modules

A JAR without `module-info.class` placed on the module path can be treated as an *automatic module*. Its module name is taken from the `Automatic-Module-Name` attribute in the manifest if present; otherwise, the runtime derives it from the JAR filename.

Automatic modules act as a bridge to help migrate libraries from the classpath to the module path:

- It has a module name and participates in module resolution as a named module.
- It reads other modules in the configuration according to automatic module rules.
- Its packages are exported to support compatibility with libraries that do not yet have an explicit descriptor.
- It does not yet express strict dependency and package boundaries like a well-designed module with `module-info.java`.

Example of a library placed on the module path:

```text
mods/
  com.example.orders/
  jackson-databind-2.x.jar
```

If a library JAR lacks a descriptor, it may be resolved as an automatic module with a name taken from the manifest or filename. Check the module name published by the library before writing `requires`; do not guess the module name from the Maven artifact name.

An automatic module is still a **named module**. Therefore, `ALL-UNNAMED` does not represent automatic modules, even if that JAR was previously used on the classpath in older deployment setups.

## 3. What is an unnamed module?

When running an application using the classpath (`-cp` or `--class-path`), classes loaded from the classpath belong to the unnamed module of the corresponding class loader. An unnamed module has no name and no `module-info.java`.

Example:

```powershell
java --class-path "app.jar;lib/*" com.example.Main
```

On Windows, the classpath separator is `;`; on Linux and macOS it is typically `:`. The command above puts `app.jar` and the JARs in `lib` on the classpath, so those classes belong to the unnamed module of the class loader that loads them.

Key characteristics:

- Each class loader has its own unnamed module for classes not belonging to named modules.
- An unnamed module has no name to write in `requires`.
- An unnamed module reads all named modules in the module configuration.
- Packages of an unnamed module are considered exported and open, helping classpath code interact with public APIs of named modules and supporting reflection.
- A package being exported does not eliminate ordinary Java access rules such as `public`, `protected`, package-private, and `private`.

This explains why applications running on the classpath can usually use public APIs of many JDK modules without declaring `requires` in `module-info.java`. However, when converting an application into a named module, dependencies and access permissions must be declared more explicitly.

## 4. What is `ALL-UNNAMED`?

`ALL-UNNAMED` is a special target supported by module options such as `--add-reads`, `--add-exports`, and `--add-opens`. It means **all unnamed modules**, including unnamed modules created after the JVM starts.

Example:

```powershell
java --add-opens java.base/java.lang=ALL-UNNAMED --class-path app.jar com.example.Main
```

This command opens the `java.lang` package of module `java.base` for deep reflection from all unnamed modules in the process. It is commonly used as a temporary compatibility measure when a legacy library running on the classpath needs deep reflection into the JDK or a named module.

`ALL-UNNAMED` is not:

- A module that can be declared in `module-info.java`.
- A value that can be used on the left-hand side of `--add-reads`.
- The name of all named modules.
- The module name of an automatic module JAR.
- A mechanism that automatically exports every package of all named modules.

It only represents unnamed modules in the target position permitted by the corresponding option. Named modules and automatic modules do not belong to this group.

## 5. Distinguishing readability, exports, and opens

For a class in module A to access a public type in a package of module B, two conditions must typically be met:

1. Module A **reads** module B (readability).
2. Module B **exports** the package containing that type to module A (accessibility across module boundaries).

Deep reflection into non-public members additionally requires `opens` permission for the package at runtime.

| Mechanism | What permission does it grant? | What does it NOT automatically grant? |
| --- | --- | --- |
| `requires` / `--add-reads` | Source module can read target module. | Does not automatically export packages or open deep reflection. |
| `exports` / `--add-exports` | Allows accessing public types and members in the exported package. | Does not open private members for deep reflection. |
| `opens` / `--add-opens` | Allows deep reflection into the package at runtime. | Does not make the package a public API for source code to import arbitrarily. |

The access flow can be pictured as follows:

```text
Module A wants to use a public type in a package of Module B
        |
        +-- Does A have readability to B?
        |       +-- No: declare requires or add an appropriate read edge
        |
        +-- Does B export the package to A?
                +-- No: design exports or add a narrowly scoped export

Does a framework need to access private members via reflection?
        +-- B must open the package to the framework's module at runtime
```

Do not use `--add-opens` to fix every `module does not read` or package-not-visible error. Determine accurately whether the error layer is readability, exports, or deep reflection.

## 6. `exports` and `opens` in module-info.java

`exports` exposes a package as part of an API that other modules are allowed to use:

```java
module com.example.catalog {
    exports com.example.catalog.api;
    exports com.example.catalog.spi to com.example.plugin;
}
```

The first directive exports the API package to every module that reads `com.example.catalog`. The second is a *qualified export*: only module `com.example.plugin` can access the SPI package.

`opens` allows frameworks to perform deep reflection into a package:

```java
module com.example.catalog {
    requires com.example.json;

    exports com.example.catalog.api;
    opens com.example.catalog.model to com.example.json;
}
```

Here the model package does not become a public API for external source code. The JSON module is allowed reflective access to members in the package under Java reflection mechanisms.

You can declare an `open module` to open all packages for deep reflection, but its scope is much wider. `open module` does not automatically export packages for source code to access public APIs; exports still need to be declared separately. In modern applications, prefer qualified `opens package to framework.module` to grant permission only to the exact framework needed.

## 7. Role of `--add-reads`

`--add-reads` adds a readability edge in the module graph at runtime (with a corresponding option in the compiler). For example, a named module temporarily needing to read classes still on the classpath:

```powershell
java --add-reads com.example.app=ALL-UNNAMED --module-path mods --class-path legacy-lib.jar -m com.example.app/com.example.app.Main
```

Meaning:

- `com.example.app` is the source named module.
- `ALL-UNNAMED` is the target consisting of unnamed modules containing classpath code.
- This permission only adds readability; packages and types to be used must still satisfy export/accessibility conditions.

In `module-info.java`, you cannot write `requires ALL-UNNAMED`. `ALL-UNNAMED` is not a module name. Once a dependency has a stable module name, the long-term approach is to place the library on the module path and declare `requires <library.module>`.

`--add-reads` is suitable as a bridge during migration or special integration. If an application needs this permission long-term, review how dependencies are packaged and module boundaries are structured.

## 8. Role of `--add-exports`

`--add-exports` exports a package of a named module to a target module outside the module descriptor. It is useful during migration or when compatibility with an unexported package is required.

General example with an internal package of a library:

```powershell
java --module-path mods --add-modules com.example.library --add-exports com.example.library/com.example.library.internal=ALL-UNNAMED --class-path app.jar com.example.Main
```

In this example, module `com.example.library` is on the module path while application `app.jar` is on the classpath. The command lets code in unnamed modules access public types in the `com.example.library.internal` package of named module `com.example.library`. It does not permit deep reflection into private members of that package.

When using JDK internal packages such as `sun.*` or `com.sun.*`, `--add-exports` may temporarily allow legacy code to run, but internal APIs have no compatibility commitment like Java SE APIs. Prefer replacing them with supported public APIs; do not turn an internal export into a long-term dependency.

## 9. Role of `--add-opens` and `ALL-UNNAMED`

Frameworks such as serializers, dependency injection containers, or ORMs sometimes need to access non-public fields/constructors via reflection. If the application or framework is in an unnamed module, you can temporarily open a package of a named module to `ALL-UNNAMED`:

```powershell
java --add-opens com.example.app/com.example.app.model=ALL-UNNAMED --module-path mods -m com.example.app/com.example.app.Main
```

This command opens the `com.example.app.model` package of module `com.example.app` to all unnamed modules. If the framework is already a named module, open it only to that specific module:

```powershell
java --add-opens com.example.app/com.example.app.model=com.example.json --module-path mods -m com.example.app/com.example.app.Main
```

Or declare it in the module descriptor:

```java
module com.example.app {
    requires com.example.json;
    opens com.example.app.model to com.example.json;
}
```

Use `ALL-UNNAMED` only when the consumer truly resides on the classpath and cannot be moved to a named module. Because it opens the package to every unnamed module, its scope is broader than opening to one specific module.

`--add-opens` is a runtime option. It does not replace `exports` for source code to import public types at compile time. If errors occur at compile time, check `requires` and `exports` first.

## 10. Comparing the three command-line options

| Option | Example | Used to |
| --- | --- | --- |
| `--add-reads` | `--add-reads com.example.app=ALL-UNNAMED` | Allow a named module to read unnamed modules. |
| `--add-exports` | `--add-exports com.example.lib/com.example.lib.internal=ALL-UNNAMED` | Allow a target module to access public types in an unexported package. |
| `--add-opens` | `--add-opens com.example.app/com.example.app.model=ALL-UNNAMED` | Allow unnamed modules deep reflection into a package at runtime. |

The general syntax of the two export/opens options is:

```text
--add-exports <source-module>/<package>=<target-module>
--add-opens   <source-module>/<package>=<target-module>
```

`ALL-UNNAMED` appears in the target position. For `--add-reads`, the named module is the source and `ALL-UNNAMED` can be the target. These options do not modify `module-info.java`: `--add-reads` and `--add-exports` can be used in the compiler/runtime accordingly, while `--add-opens` is a runtime package-opening permission.

## 11. How to read common module errors

| Message or Symptom | Possible Issue | Resolution |
| --- | --- | --- |
| `module X does not read module Y` | Missing readability. | Declare `requires Y`; use `--add-reads` only as a controlled bridge. |
| `package ... is not visible` | Package is not exported or module is not read. | Check both `requires` and `exports`. |
| `IllegalAccessError` | Access blocked at runtime due to module access or binary linkage. | Check descriptors, exports, and runtime module configuration. |
| `InaccessibleObjectException` | Deep reflection into an unopened package. | Use narrowly scoped `opens` or temporary `--add-opens`. |
| Classpath app runs, but named module fails | Classpath previously used unnamed modules with broader permissions. | Move dependencies to module path, declare module descriptors, and open exact packages to frameworks. |
| Library works on classpath, but module name fails to resolve | JAR on module path has a different automatic module name than expected or module resolution issues. | Check `Automatic-Module-Name`, module descriptor, and actual module name. |

Do not handle every error by adding multiple `--add-opens ...=ALL-UNNAMED` flags. A readability error is not solved by opens; a deep reflection error is also not solved solely by exports.

## 12. JDK encapsulation and strong encapsulation in modern Java

JPMS enables the JDK to encapsulate platform modules and restrict access to unexposed packages. Java 16 marked a major shift when strong encapsulation of JDK internal APIs became the default (JEP 396). From Java 17 onward, JEP 403 continued strengthening encapsulation of JDK internal elements.

This affects legacy libraries that previously used reflection or directly imported internal classes like `sun.*`. The fact that old code ran on an earlier JDK does not guarantee it will keep running when upgrading the JDK.

The `--illegal-access` option used to be a compatibility mechanism during the early module transition phase. Starting in Java 17, this option no longer reopens internal packages as before; do not use it as a solution for modern applications. Upgrade libraries and switch to supported Java SE APIs. If a compatibility bridge is genuinely required, use a specific, narrowly scoped `--add-exports` or `--add-opens` with documentation and a removal plan.

Do not confuse a module having a name with its packages being exported. The JDK can contain a package in the `java.base` module while still not exporting that package to applications. Likewise, having a public class does not mean every module is allowed to access that class across module boundaries.

## 13. Workflow for migrating an application from classpath to named module

A practical roadmap can be divided into these steps:

1. **Inventory dependencies:** identify JARs running on the classpath, their versions, and the features used.
2. **Check module names:** prefer official descriptors; if absent, check `Automatic-Module-Name` or derived automatic module names.
3. **Migrate supported dependencies:** place suitable JARs on the module path and verify module resolution.
4. **Create `module-info.java`:** declare `requires` for direct dependencies, `exports` only API packages, and `opens` only packages needing reflection.
5. **Handle libraries remaining on classpath:** if a named module must read them during transition, use `--add-reads module=ALL-UNNAMED` deliberately.
6. **Handle reflection:** prefer qualified `opens` in the descriptor; use `--add-opens ...=ALL-UNNAMED` only if the framework remains on the classpath.
7. **Eliminate internal APIs:** replace JDK internals accesses with Java SE APIs or vendor-supported APIs.
8. **Test on the target JDK:** run compile, unit tests, integration tests, and packaging in the exact production module path setup.
9. **Narrow workarounds:** once libraries are upgraded or converted to named modules, remove `ALL-UNNAMED` permissions that are no longer needed.

You do not need to convert the entire application into named modules all at once. Dependencies can be migrated incrementally, but you must know clearly which JARs are on the classpath, which are on the module path, and which modules are granted supplemental permissions.

## 14. Example configuration with both named modules and classpath libraries

Suppose the application is already a named module, yet a legacy library still sits on the classpath and needs reflection into the model. A temporary configuration might include:

```java
module com.example.app {
    requires java.logging;
    exports com.example.app.api;
}
```

Launch command:

```powershell
java --add-reads com.example.app=ALL-UNNAMED --add-opens com.example.app/com.example.app.model=ALL-UNNAMED --module-path mods --class-path legacy-json.jar -m com.example.app/com.example.app.Main
```

Two permissions solve two different problems:

- `--add-reads` lets `com.example.app` read classes belonging to unnamed modules.
- `--add-opens` lets code in unnamed modules perform deep reflection into the application's model package.

When the JSON library moves to a named module, declare `requires com.example.json` and prefer `opens ... to com.example.json` in `module-info.java`. Once the dependency is no longer on the classpath, remove `--add-reads ...=ALL-UNNAMED`; if extra permissions outside the descriptor are still needed, the target should be a specific module name.

## 15. Key points to remember

- Named modules have a name and descriptor; explicit modules are declared via `module-info.java`.
- Automatic modules are still named modules, even though the JAR lacks an explicit descriptor.
- Classpath code belongs to the class loader's unnamed module; unnamed modules read all named modules and have exported/open packages.
- `ALL-UNNAMED` is a special target representing all unnamed modules, not a real module, and does not include automatic modules.
- `requires`/`--add-reads` control readability; `exports`/`--add-exports` control public type access; `opens`/`--add-opens` allow deep reflection at runtime.
- `--add-opens` does not replace `--add-exports` or `--add-reads`.
- Prefer module descriptors and narrowly scoped package-opening permissions; use `ALL-UNNAMED` only as a bridge when consumers remain on the classpath.
- Java 16 and modern JDKs enforce strong encapsulation; do not rely on `--illegal-access` or JDK internal APIs for new designs.

Treat named modules as the explicit way to declare dependencies and APIs, unnamed modules as the compatibility environment for classpath code, and `ALL-UNNAMED` as a broadly scoped permission tool for that classpath group. As an application progresses toward full modularization, replace `ALL-UNNAMED` permissions with specific named dependencies and `opens`/`exports` to keep module boundaries manageable.

## References

- [JEP 261: Module System](https://openjdk.org/jeps/261)
- [JEP 396: Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396)
- [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [The Java Module System – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [java launcher options – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Module – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html)
