# Named Modules, Unnamed Modules, and Automatic Modules

## 1. Why Distinguish Between the Three Module Types?

Since Java 9, the Java platform has included a module system (JPMS – Java Platform Module System). A module groups packages into a named unit, declares dependencies, and controls which packages other modules can access. When deploying a library or application, placing a JAR on the **classpath** versus the **module path** can change which module its classes belong to.

Three common concepts:

- **Named module:** a module with a defined name. It can be an explicit named module with `module-info.java`, or an automatic module inferred when a JAR without a descriptor is placed on the module path.
- **Unnamed module:** a special module containing classes loaded from the classpath by a class loader. It has no module name and no `module-info.class`.
- **Automatic module:** a named module implicitly created from a JAR that lacks `module-info.class` when placed on the module path. The module name is read from the manifest or derived from the JAR filename.

The easiest point to confuse is that **an automatic module is still a named module**. It differs from an unnamed module in name, how it is resolved, readability relationships, and how the library enters the module graph.

## 2. Named Module: A Module with an Explicit Descriptor

An explicit named module declares its name and rules in a `module-info.java` file. After compilation, the descriptor is packaged as `module-info.class` inside the module or modular JAR.

Example library module:

```java
// src/com.example.greetings/module-info.java
module com.example.greetings {
    exports com.example.greetings.api;
}
```

```java
// src/com.example.greetings/com/example/greetings/api/Greeter.java
package com.example.greetings.api;

public class Greeter {
    public String greet(String name) {
        return "Xin chao, " + name;
    }
}
```

Module `com.example.greetings` has a stable name and exports only the `com.example.greetings.api` package. Other packages in the module do not automatically become public APIs for other modules.

An application module can declare the dependency:

```java
// src/com.example.app/module-info.java
module com.example.app {
    requires com.example.greetings;
}
```

```java
// src/com.example.app/com/example/app/Main.java
package com.example.app;

import com.example.greetings.api.Greeter;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Greeter().greet("Lan"));
    }
}
```

Here, `requires` declares a module dependency relationship; `exports` allows other modules to read and access public types in the exported package. Having only `requires` without the package being exported still prevents the calling module from accessing public APIs in that package under JPMS rules.

### 2.1. Compiling and Running Modules

With the directory structure above, you can compile both modules using JDK 9 or later:

```bash
javac -d mods --module-source-path src -m com.example.greetings,com.example.app
```

Run the application module:

```bash
java --module-path mods -m com.example.app/com.example.app.Main
```

The `--module-path` option (abbreviated `-p`) specifies where to locate modules. The `-m` or `--module` option selects the module and main class. The module system resolves the application module along with the dependencies declared in its descriptor.

### 2.2. Characteristics of a Named Module

- Has a module name, such as `com.example.app`.
- Has a descriptor declaring `requires`, `exports`, `opens`, `uses`, or `provides`.
- Is included in the module graph when resolved within a module layer.
- Is subject to JPMS readability and package access rules.
- Can control public APIs and reflection permissions per package.

A named module can be defined by different class loaders across different module layers. The module name is a name within the module system; it does not replace the concept of a class's defining class loader.

## 3. Unnamed Module: Classes on the Classpath

When a class is loaded from the classpath, that class belongs to the unnamed module associated with the class loader that defines it, unless the class belongs to a named module defined according to the module system.

Example:

```bash
java -cp "app.jar;lib/*" com.example.Main
```

On Windows, the separator for classpath entries is a semicolon (`;`). On Linux and macOS, use a colon (`:`):

```bash
java -cp "app.jar:lib/*" com.example.Main
```

Classes found on the classpath belong to the unnamed module of the corresponding class loader. There is no `module-info.java` to declare a name or dependencies; code continues using the traditional classpath mechanism.

### 3.1. Each Class Loader Has Its Own Unnamed Module

The unnamed module is not a single global module for every class in the JVM. Each class loader has its own unnamed module. Any classes not belonging to a named module defined by that loader belong to that loader's unnamed module.

Consequences:

- Two classes on the classpath defined by the same application class loader typically belong to the same unnamed module.
- A class defined by a plugin class loader may belong to a different unnamed module than a class defined by the application class loader.
- Class identity rules still apply: class name plus defining loader determines type identity.
- `Class.getModule()` returns the corresponding unnamed module; `Module.getName()` on this module returns `null`.

You can check this from code:

```java
Module module = Main.class.getModule();

System.out.println("isNamed=" + module.isNamed());
System.out.println("name=" + module.getName());
System.out.println("descriptor=" + module.getDescriptor());
```

For a class in an unnamed module, the outputs are `false`, `null`, and `null` respectively. `Module.getDescriptor()` has no descriptor for an unnamed module.

### 3.2. Readability and Package Access of an Unnamed Module

An unnamed module can read named modules. Packages of an unnamed module are treated as exported and open, so code in this module does not need `module-info.java` to export packages or open packages for reflection.

That does not mean every class on the machine automatically sees every other class. Class loaders must still be able to find and load classes; class identity, Java access rules, and loader boundaries remain in effect.

An important point when integrating legacy code with new modules: **a named module does not automatically read unnamed modules**. Because an unnamed module has no stable name, a named module cannot write `requires` targeting it. During migration, readability can be added using the `--add-reads` option with the special target `ALL-UNNAMED`.

Example of running a named-module application that temporarily needs to read classes on the classpath:

```bash
java --module-path mods --class-path legacy-classes \
     --add-reads com.example.app=ALL-UNNAMED \
     -m com.example.app/com.example.app.Main
```

This command illustrates adding readability from `com.example.app` to unnamed modules. In practice, the referenced code must also be on the classpath and visible to the appropriate loader. `ALL-UNNAMED` is a special token for this option, not the name of a real module.

## 4. Automatic Module: Legacy JAR Placed on the Module Path

A JAR may lack `module-info.class` yet still be placed on the module path. In that case, the module system treats that JAR as an **automatic module**. It has a module name and participates in the module graph like a named module, even though its descriptor is synthesized implicitly rather than declared by the library author.

Example of a legacy library:

```text
lib/
  legacy-json-2.4.jar
```

Check how the JDK recognizes the JAR:

```bash
jar --describe-module --file lib/legacy-json-2.4.jar
```

If the manifest does not declare `Automatic-Module-Name`, the module name is derived from the filename. In the example above, the derived name is typically `legacy.json`: the `.jar` extension and version suffix are stripped, and remaining separators are converted to dots according to automatic module naming rules.

If an application module wants to use this library, it declares the derived module name:

```java
module com.example.app {
    requires legacy.json;
}
```

Place the JAR on the module path so the module system recognizes it:

```bash
java --module-path "mods;lib" \
     -m com.example.app/com.example.app.Main
```

On Linux and macOS, replace `;` with `:` in the module path value. If the module path contains multiple directories, those directories serve as sources for the module finder to locate explicit and automatic modules.

### 4.1. Automatic Module Name

The automatic module name is determined in this order:

1. If the manifest has the `Automatic-Module-Name` attribute, use that value.
2. Otherwise, derive the name from the JAR filename according to the module system's rules.

Manifest example:

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.vendor.legacyjson
```

A name declared in the manifest is more stable than one derived from the filename. If the JAR filename or version changes without `Automatic-Module-Name`, the derived module name may change and break `requires` directives in consuming modules.

For libraries undergoing migration, declare a consistent `Automatic-Module-Name` across releases. When the library can be modified, the better long-term option is to provide an explicit `module-info.java` with clearly designed dependencies and APIs.

### 4.2. Default Behavior of an Automatic Module

Automatic modules are designed as a bridge for libraries not yet migrated to JPMS:

- Has a module name and can be referenced via `requires` by other modules.
- Is treated as reading other modules, including unnamed modules.
- Its packages are broadly exported.
- Its packages are also open for deep reflection under automatic module behavior.
- Lacks an author-declared descriptor to precisely control `requires`, `exports`, or `opens`.

As a result, legacy libraries often work with fewer changes when moving from the classpath to the module path. In return, automatic modules do not provide strong encapsulation and clear API boundaries like explicit named modules.

## 5. Comparing the Three Module Types

| Criterion | Explicit Named Module | Unnamed Module | Automatic Module |
|---|---|---|---|
| Has a module name? | Yes, declared in `module-info.java` | No; `Module.getName()` returns `null` | Yes, from manifest or JAR name |
| `module-info.class` descriptor | Yes | No | No original descriptor; descriptor is synthesized implicitly |
| Typical location | Module path | Classpath | Module path |
| Dependency declaration | `requires` | No descriptor to declare | Cannot declare; reads other modules per automatic module rules |
| Package exports | Per `exports` | All packages exported | All packages exported |
| Package opens for reflection | Per `opens` | All packages open | All packages open |
| Encapsulation level | Explicitly controlled | Weak, legacy classpath compatible | Weaker than explicit module |
| Suitable use case | Applications/libraries designed for JPMS | Unmodularized applications or libraries | Bridge for legacy JARs when using the module path |

Remember that an automatic module is an implicitly created named module. An unnamed module is a special module associated with a class loader and has no name.

## 6. Classpath and Module Path Are Not Equivalent

The same JAR can be handled in two different ways depending on its placement:

```text
JAR on classpath   -> classes belong to the unnamed module of the appropriate loader
JAR on module path -> explicit module or automatic module
```

If a JAR contains `module-info.class`, placing it on the module path identifies it as an explicit named module. Without a descriptor, it can become an automatic module. When placed on the classpath, the module descriptor is not used to create a named module; classes normally belong to an unnamed module.

Example:

```bash
# Put the library on the classpath: code belongs to the unnamed module.
java -cp "app.jar;lib/legacy-json-2.4.jar" com.example.Main

# Put the library on the module path: JAR without module-info can become an automatic module.
java --module-path "mods;lib/legacy-json-2.4.jar" \
     -m com.example.app/com.example.app.Main
```

The two commands can lead to differences in readability, exports, reflection, and how modules are resolved. Do not move all JARs from the classpath to the module path without checking module names and the packages/APIs the application uses.

## 7. Readability, Exports, and Opens Are Three Distinct Conditions

JPMS controls access across multiple layers. For a module to use a public type in another module, it typically needs:

1. **Readability:** the calling module can read the providing module, typically via `requires`.
2. **Exports:** the package containing the public type is exported by the providing module to the calling module.
3. **Java access:** the type and member must also satisfy Java access rules such as `public`, `protected`, or appropriate package/member visibility.

Example:

```java
module com.example.data {
    exports com.example.data.api;
}

module com.example.app {
    requires com.example.data;
}
```

Module `com.example.app` reads `com.example.data` and can access public types in the `com.example.data.api` package. Other internal packages of `com.example.data` remain closed to the calling module.

### 7.1. `exports` and `opens`

- `exports package.name;` allows other modules to access public types in the package according to module rules. It does not automatically grant deep reflection permission to access private members.
- `opens package.name;` opens the package for deep reflection at runtime. It does not turn the package into a compile-time API that other modules can import the way `exports` does.
- `exports package.name to module.one;` and `opens package.name to module.one;` are qualified forms, granting permission only to the listed modules.

Example of a library needed by a framework that maps objects via reflection:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.json;
}
```

Module `com.example.json` can perform deep reflection in the `com.example.model.internal` package; other modules do not automatically receive that permission. Open only the specific packages and specific modules required rather than opening the entire module without reason.

## 8. Using `--add-reads`, `--add-exports`, and `--add-opens` During Migration

Launcher options can temporarily add permissions while migrating a legacy application to JPMS:

| Option | Effect |
|---|---|
| `--add-reads A=B` | Adds readability from module A to module B |
| `--add-reads A=ALL-UNNAMED` | Allows module A to read unnamed modules |
| `--add-exports A/p=B` | Exports package `p` of module A to module B |
| `--add-opens A/p=B` | Opens package `p` of module A for deep reflection from module B |

Example:

```bash
java --module-path mods \
     --add-reads com.example.app=ALL-UNNAMED \
     --add-opens java.base/java.lang=com.example.json \
     -m com.example.app/com.example.app.Main
```

These options are useful for diagnosing or maintaining compatibility during migration. They do not replace proper module descriptor design. If the application needs long-term access, consider `requires`, `exports`, or `opens` in modules you own; for third-party modules, prefer public APIs over depending on JDK internal packages.

## 9. Automatic Modules and Service Providers

Legacy libraries often declare service providers using files in `META-INF/services`. Automatic modules support this legacy service configuration mechanism so modularized applications can continue using providers.

Explicit named modules can declare services explicitly:

```java
module com.example.payment.api {
    exports com.example.payment;
    uses com.example.payment.PaymentProvider;
}
```

```java
module com.example.payment.card {
    requires com.example.payment.api;
    provides com.example.payment.PaymentProvider
        with com.example.payment.card.CardPaymentProvider;
}
```

`uses` declares the module consuming the service; `provides ... with ...` declares the module supplying the implementation. Explicit declarations allow the module system to identify service relationships in the module graph.

When moving a library from the classpath to an automatic module, verify service descriptors, module names, and how providers are discovered. When migrating onward to an explicit module, declare appropriate `uses`/`provides` directives and re-test service discovery.

## 10. Risks of Using Automatic Modules Long-Term

Automatic modules are convenient for a transition phase, but they have several limitations:

- A module name derived from the JAR filename can change when the file is renamed or its version changes.
- All packages are exported and open, so there are no granular encapsulation boundaries.
- Module dependencies cannot be explicitly declared via `requires` inside the library's own descriptor.
- Multiple legacy libraries may contain overlapping packages, causing split-package issues when placed on the module path.
- Dependencies may inadvertently be read more broadly than needed, making the module graph hard to reason about.

To reduce risks:

1. Use a stable `Automatic-Module-Name` if a module descriptor cannot be provided yet.
2. Avoid packaging the same package across multiple JARs on the module path.
3. Audit the packages actually used by the library and its runtime dependencies.
4. Track library versions and test whenever renaming JARs or upgrading.
5. Plan to migrate to explicit named modules once the library can be updated or replaced.

## 11. Inspecting Modules with JDK Tools

The following commands are useful when inspecting an application or library:

```bash
# List modules in the current runtime image.
java --list-modules

# View the descriptor or automatic module name of a JAR.
jar --describe-module --file lib/legacy-json-2.4.jar

# Analyze module dependencies of a JAR.
jdeps --print-module-deps app.jar

# Show the module resolution process at runtime.
java --show-module-resolution --module-path mods \
     -m com.example.app/com.example.app.Main
```

`jdeps` analyzes static dependencies from class files; classes loaded via reflection, dynamically constructed class names, service configurations, or plugins may not be fully detected. Therefore, its output is a starting point for building a module path or runtime image, not proof that every execution path is covered.

Inside the application, you can inspect a class's module:

```java
Module module = SomeType.class.getModule();
Module javaBase = Object.class.getModule();

System.out.println("name=" + module.getName());
System.out.println("named=" + module.isNamed());
System.out.println("reads java.base=" + module.canRead(javaBase));
System.out.println("packages=" + module.getPackages());
```

The APIs `Module.isNamed()`, `getName()`, `canRead()`, `isExported()`, and `isOpen()` help diagnose readability and package access. Results must be interpreted in the context of the specific module layer and module instance.

## 12. Common Errors When Mixing the Three Module Types

| Symptom | Common Cause | Where to Check |
|---|---|---|
| `Module ... not found` | Required module is absent from the module path or name in `requires` does not match | Use `jar --describe-module`, check the module path and module names |
| `Package ... is not visible` | Calling module does not read the providing module or package is not exported | Check `requires`, `exports`, and the module graph |
| `IllegalAccessError` | Runtime access rules not satisfied due to module/package or class loader | Check readability, exports, and defining loader |
| `InaccessibleObjectException` | Deep reflection blocked by an unopened module | Check `opens`, qualified opens, or alternative APIs |
| `FindException` or `ResolutionException` | Module path has missing modules, duplicate names, split packages, or unresolvable dependencies | Read resolution errors and inspect the module graph |
| `ClassNotFoundException` when running a modular app | Class is not in resolved modules or loader cannot see the class source | Check module path, classpath, and loaders |
| Named module cannot see classes on classpath | Named module does not automatically read unnamed modules | Consider converting the dependency to a named/automatic module or temporarily using `--add-reads` |
| Failure after upgrading an automatic JAR | Derived module name changed with filename or packages/dependencies changed | Check `Automatic-Module-Name`, `jar --describe-module`, and `requires` |

## 13. Process for Selecting Module Types During Deployment

1. Determine whether the JAR contains `module-info.class`.
2. If it has a descriptor, read the module name and its `requires`, `exports`, `opens`, `uses`, and `provides` directives.
3. If it lacks a descriptor and resides on the module path, determine the automatic module name using `jar --describe-module`.
4. If the JAR resides on the classpath, note that its classes belong to the unnamed module of the corresponding class loader.
5. Verify that the consuming module can read the providing module and that required packages are exported.
6. If a framework needs deep reflection, check `opens` rather than checking only `exports`.
7. If you must bridge a named module to the legacy classpath, use `--add-reads ...=ALL-UNNAMED` as a transitional measure and plan to modularize the dependency.
8. Run tests with the exact deployment command, module path, classpath, and JDK version of the target environment.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Automatic modules and unnamed modules are the same | An automatic module has a name and sits in the module graph; an unnamed module has no name and is tied to a class loader |
| Every JAR is a named module | JARs on the classpath normally belong to an unnamed module; only JARs without a descriptor on the module path become automatic modules |
| `module-info.java` is only for naming | It also declares dependencies, package exports/opens, and service usage/provision |
| A named module only needs `requires` to use any package | The providing module must also export the package to be accessed |
| `exports` allows reflection into private members | `exports` serves API access; deep reflection requires appropriate `opens` |
| Every named module can read unnamed modules | Named modules do not automatically read unnamed modules; readability can be added with `--add-reads` during transition |
| Automatic modules encapsulate as strictly as explicit modules | Automatic modules broadly export and open packages, lacking a descriptor for granular control |
| Renaming a JAR does not affect modules | Without `Automatic-Module-Name`, the derived name can change and break `requires` |
| `jdeps` always finds every dependency | Reflection and dynamic class loading may not be fully detected by static analysis |

## 15. Knowledge Self-Check

1. How does a named module differ from an unnamed module in naming and declaration?
2. Why is an automatic module still considered a named module?
3. Which unnamed module do classes on the classpath belong to when an application uses multiple class loaders?
4. If a JAR without `module-info.class` is placed on the module path, how do the JVM and module system handle it?
5. From what sources is an automatic module's name determined? Why should `Automatic-Module-Name` be declared?
6. Compare the readability of unnamed modules, automatic modules, and explicit named modules.
7. Why cannot a named module write `requires` targeting an unnamed module?
8. Distinguish `exports` and `opens` using an example of a framework that uses reflection.
9. When is `--add-reads A=ALL-UNNAMED` useful, and why should it only be considered a transitional solution?
10. What issues do `jar --describe-module`, `jdeps`, and `--show-module-resolution` help investigate?

## 16. Key Takeaways

Explicit named modules have descriptors and control dependencies, exports, and opens; unnamed modules hold classes on the classpath and are bound to individual class loaders; automatic modules are named modules implicitly created from descriptor-less JARs when placed on the module path. The exact same JAR can belong to an unnamed module on the classpath yet become an automatic module on the module path. During migration, identify module names, readability, package exports/opens, and actual dependencies before changing packaging.
