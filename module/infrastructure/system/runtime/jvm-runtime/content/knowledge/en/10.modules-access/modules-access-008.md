# Package Conflicts, Missing Modules, and Incompatible Libraries

When a Java application runs on the classpath or module path, the JVM must determine which classes are loaded, which modules enter the module graph, which packages are permitted to be accessed, and which library versions are actually used. A program can compile cleanly yet fail at runtime because the runtime environment is missing a module, has a split package, selects the wrong library version, or fails Java Platform Module System (JPMS) access rules.

These errors frequently appear after adding dependencies, upgrading the JDK, migrating an application from the classpath to the module path, merging multiple JARs, or deploying plugins. Some errors are caught immediately when the JVM builds the module graph; others surface only when a particular class or method is used for the first time.

This lesson focuses on identifying package conflicts, missing modules, and library incompatibilities; distinguishing classpath errors from JPMS errors; using JDK tools and build tools to pinpoint offending dependencies; and choosing an appropriate fix without introducing new conflicts.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish classpath, module path, unnamed modules, automatic modules, and named modules.
2. Explain duplicate classes and split packages in a classpath environment.
3. Identify split packages and module conflicts in JPMS.
4. Analyze missing-module, missing-class, missing-method, and incompatible class file version errors.
5. Distinguish readability, exports, and opens in module descriptors.
6. Use `jar`, `jdeps`, Java unified logging, and dependency trees to investigate runtime behavior.
7. Evaluate the impact of automatic modules, shading, relocation, and `--add-exports`/`--add-opens` options.
8. Establish a workflow for resolving dependency conflicts and verifying after fixes.

## 1. Package, Class, Artifact, and Module Are Distinct Concepts

Before investigating conflicts, distinguish the units used by Java and build tools.

| Concept | Example | Meaning |
|---|---|---|
| Package | `com.example.payment` | Namespace grouping Java types. |
| Class | `com.example.payment.Invoice` | A type with a defined binary name. |
| JAR artifact | `payment-client-2.4.jar` | Archive containing classes, resources, and metadata. |
| Maven/Gradle coordinate | `com.example:payment-client:2.4` | Artifact identifier in dependency management systems. |
| Module name | `com.example.payment` | Module name declared in `module-info` or derived for an automatic module. |
| Module version | `2.4` | Module version metadata if declared; not a mechanism that automatically resolves all version conflicts. |

A package name is not a module name. One module can contain multiple packages; one package can also appear across multiple JARs on the classpath.

Artifact names and module names also do not have to match. For example, artifact `payment-client-2.4.jar` may declare module name `com.example.payment-api`. When using the module path, inspect the actual module name with JDK tools instead of guessing from filenames.

### 1.1. Identity of a Class

In the JVM, runtime type identity is fundamentally tied to the binary name of the class and its defining class loader. Two classes with the same name defined by two different loaders are two distinct types.

This matters in plugin systems, application servers, and applications using multiple library versions. A dependency may exist in multiple places, yet which specific class is chosen depends on loaders and runtime configuration.

Modules add organization, readability, and access control rules. A module name does not replace the defining class loader in a class's runtime identity.

### 1.2. Three Common Types of Incompatibility

- **Duplicate classes or packages:** multiple JARs contain the same class name or same package, making class selection and access permissions ambiguous or incorrect.
- **Missing components:** required modules or classes are absent from the runtime image, module path, or classpath.
- **Version incompatibility:** code was compiled against a different API or bytecode version than the library or JDK actually present at runtime.

An application can experience several forms simultaneously. For example, upgrading a library may introduce a new module name while changing method signatures and creating a split package with an older JAR.

## 2. Classpath and Module Path Handle Packages Differently

### 2.1. Classpath: JARs Belong to Unnamed Modules

When running an application on the traditional classpath, classes on the classpath are loaded into the unnamed module attached to the corresponding class loader. The classpath has no explicit module descriptor declaring `requires`, `exports`, or `opens`.

Example:

~~~bash
java -cp "app.jar;lib/*" com.example.Main
~~~

On Windows, semicolons normally separate classpath entries; on Linux/macOS, colons are normally used.

If multiple JARs contain the same class, the outcome depends on the class loader and search order. With typical system class loaders, the first class found can be loaded; remaining copies are not automatically merged.

Example:

~~~text
lib/
  payment-api-1.8.jar
  payment-api-2.4.jar
  payment-adapter.jar
~~~

Both versions of `payment-api` may contain `com.example.payment.Client`. If runtime loads `Client` from version 1.8 while adapter was compiled against API 2.4, an error may appear only when invoking a new method.

### 2.2. Duplicate Classes on the Classpath

Duplicate classes occur when multiple JARs contain the same binary name, e.g., `com.example.util.Strings`. The class loader chooses one definition according to its search rules; the JVM does not verify that both copies share identical contents or compatibility.

Consequences can include:

- Behavior varying by classpath order.
- `NoSuchMethodError` or `NoSuchFieldError` when caller and callee were compiled against different APIs.
- `ClassCastException` if the same class name is defined by different loaders.
- Resources or service descriptors selected inconsistently or not in expected order.
- Hard-to-reproduce bugs when JAR order differs between developer machines and production.

The proper fix is identifying which artifact is genuinely needed and removing unused duplicates. Changing classpath order may mask the error short-term but rarely addresses the root cause.

### 2.3. Split Packages on the Classpath

A split package means classes of the same package are spread across multiple JARs. On the traditional classpath, this packaging pattern can occur and does not necessarily cause the JVM to reject the program.

Example:

~~~text
legacy-core.jar
  com/example/legacy/Parser.class

legacy-extra.jar
  com/example/legacy/Formatter.class
~~~

Both JARs contribute to the `com.example.legacy` package. If the class loader sees both, the classes can be used as a single runtime package under loader rules.

However, split packages on the classpath still carry risks:

- Hard to determine which artifact owns the package.
- Risk of duplicate class names across JARs.
- Classpath changes can alter which classes are chosen.
- When migrating to named modules, this layout may no longer be valid.
- Package-private access depends on runtime package definition, where the defining loader also matters.

### 2.4. Module Path: Module Graph and Package Boundaries

When running on the module path, the JVM discovers modules and constructs a module graph from root modules and `requires` relationships. Named modules have module descriptors defining names, dependencies, package exports/opens, and services.

~~~bash
java --module-path "mods;lib" --module com.example.app/com.example.app.Main
~~~

In JPMS, a package is owned by a module. Two named modules in the same configuration/layer cannot arbitrarily co-define the same package the way multiple JARs can contribute to a package on the classpath. Split packages across named modules are normally rejected during resolution or when creating a module layer.

Exact error messages depend on where the conflict is detected and the runtime version. You may encounter `ResolutionException` or `LayerInstantiationException` indicating a package is exported or present from multiple modules.

Key takeaway: a package layout that ran on the classpath may not translate directly to the module path.

### 2.5. Split Package Example Between Two Named Modules

Suppose there are two modules:

~~~text
module com.example.billing.core
  package com.example.billing

module com.example.billing.extension
  package com.example.billing
~~~

Both declare the `com.example.billing` package. Placing them in the same module configuration/layer can cause the module system to reject them because the package is split across modules.

Cleaner ways to organize this are:

- Place classes of the same package in a single module.
- Separate API and implementation into distinct packages.
- Use subpackages like `com.example.billing.api` and `com.example.billing.extension` if design boundaries fit.
- When consolidating legacy libraries, consider repackaging into a single module or using controlled patching during migration.

Do not rename packages mechanically if package-private access, serialization names, reflection, or public APIs depend on the old names. Assess binary compatibility impacts.

## 3. Named Modules, Automatic Modules, and Unnamed Modules

### 3.1. Named Module

A named module has a module descriptor, typically compiled from `module-info.java`:

~~~java
module com.example.billing {
    requires java.sql;
    exports com.example.billing.api;
}
~~~

- `requires` declares modules the current module must read.
- `exports` publishes packages to other modules under JPMS rules.
- `opens` enables deep reflective access to packages within declared scopes.
- `uses` and `provides` declare service consumers/providers.

Named modules establish clearer boundaries for dependencies and APIs. An unexported package does not automatically become a public API for other modules.

### 3.2. Automatic Module

A JAR lacking `module-info` placed on the module path can become an automatic module.

The module name can come from the `Automatic-Module-Name` manifest entry if declared; otherwise, it can be derived from the JAR filename. Derived names can change when filenames or artifact versions change.

Automatic modules have broad compatibility behavior:

- Read other modules per automatic module rules.
- Export all of their packages.
- Can serve as an intermediate step when moving libraries from classpath to JPMS.

For example, a JAR can declare:

~~~text
Automatic-Module-Name: com.example.legacy
~~~

Declaring a stable name avoids dependence on filenames. Even so, automatic modules lack the strict package/access boundaries of explicit named modules and can expose more packages than intended.

### 3.3. Unnamed Module

Classes loaded from the classpath belong to the unnamed module associated with their class loader. Unnamed modules are primarily used to maintain compatibility for unmodularized applications.

Key points:

- There is no `module-info.java` for an unnamed module.
- Code in an unnamed module has broad access under the classpath compatibility model, but named modules do not automatically read unnamed modules.
- When needed, readability can be added via `--add-reads` during transition.
- Do not treat an unnamed module as a named module with a special name; rules and encapsulation capabilities differ.

### 3.4. Comparing the Three Module Forms

| Characteristic | Named Module | Automatic Module | Unnamed Module |
|---|---|---|---|
| Source | `module-info.java` | JAR on module path without descriptor | Classpath |
| Name | Declared in descriptor | Manifest or derived from JAR name | No explicit module name |
| Readability | Per `requires` and JPMS rules | Broad readability | Broad readability per unnamed module rules |
| Package exports | Only declared exported packages | All packages | No `exports` descriptor |
| Control level | High | Intermediate | Classpath compatible |
| Typical role | Modularized module | Bridge for legacy libraries | Unmodularized application/library |

## 4. Missing Modules and Missing Classes

A dependency may be declared in source code or module descriptors yet be absent at runtime. Determine whether a module is missing while building the module graph or a class is missing when an instruction executes.

### 4.1. Missing Module on the Module Path

Example `module-info.java`:

~~~java
module com.example.app {
    requires com.example.payment;
}
~~~

If module `com.example.payment` is missing from the module path or runtime image, the JVM cannot resolve the dependency.

An error like this may occur:

~~~text
java.lang.module.FindException:
Module com.example.payment not found, required by com.example.app
~~~

This is a module lookup error during module discovery/resolution. Check the module path, actual module names, and runtime packaging.

The module name in `requires` must match the module name, not necessarily the Maven/Gradle artifact name or JAR filename.

### 4.2. Missing Class on the Classpath or Inside a Module

If the module graph builds cleanly yet a required class cannot be found when runtime uses it, `NoClassDefFoundError` can occur.

If a program explicitly looks up a class by name using reflection APIs and the loader fails to find it, `ClassNotFoundException` may be thrown.

| Error | Typical Context |
|---|---|
| `FindException` | Required module not found during module discovery/resolution. |
| `ResolutionException` | Module graph cannot be resolved due to dependencies or module constraints. |
| `ClassNotFoundException` | Class-lookup-by-name API failed to find the class. |
| `NoClassDefFoundError` | The JVM needed a class definition during linking/execution and could not provide it. |

`NoClassDefFoundError` can also result from an earlier initialization failure. Therefore, read the message and cause chain rather than assuming every case is a missing JAR.

### 4.3. `requires static` and Optional Dependencies

JPMS supports `requires static` to indicate a dependency required at compile time that may be absent from the runtime module graph.

Example:

~~~java
module com.example.app {
    requires static com.example.metrics;
}
~~~

This is useful for optional integrations such as metrics adapters or annotation processor APIs. However, if runtime code actually uses classes from the optional module when that module is absent, the application can still fail when executing that code path.

`requires static` does not make every reference to a module safe when the dependency is missing. Isolate optional integrations and check availability before invoking them.

### 4.4. Missing Modules Due to Minimal Runtime Images

Applications running on custom runtime images built with `jlink` can lack modules included in a full JDK.

For example, an application uses a JDBC driver or logging module, yet the image includes only a minimal module set. At runtime, the JVM may report missing modules or classes.

Check the list of modules in the image:

~~~bash
java --list-modules
~~~

For a specific runtime image, run the `java` binary belonging to that image rather than another JDK on the development machine.

When building an image, identify module dependencies with tools like `jdeps` and configure `jlink` accurately for the required module graph.

## 5. Readability, Exports, and Opens: Three Different Access Conditions

A module may exist while code is still disallowed from using a package or accessing members. Distinguish these three concepts.

### 5.1. Readability: Does One Module Read Another?

If module A uses types from module B, module A must read module B. This relationship is normally declared via `requires`:

~~~java
module com.example.app {
    requires com.example.payment;
}
~~~

`requires transitive` additionally allows downstream dependent modules to continue reading that dependency when the current module's public API exposes types from the dependency:

~~~java
module com.example.payment.client {
    requires transitive com.example.payment.api;
    exports com.example.payment.client;
}
~~~

If a module does not read the module containing a needed type, the compiler may report that the package is not exported or that the module does not read that module. At runtime, invalid access can trigger linking or access errors depending on the situation.

### 5.2. Exports: Is the Package Exposed as an API?

A module can export a package:

~~~java
module com.example.payment {
    exports com.example.payment.api;
}
~~~

A qualified export permits only specific modules to access the package:

~~~java
module com.example.payment {
    exports com.example.payment.internal to com.example.payment.adapter;
}
~~~

Exports control access to public/protected types and members under Java access control rules across modules. They do not imply that private members can all be accessed via reflection.

If module B has a package yet does not export it to module A, A cannot treat that package as a public API merely because B sits on the module path.

### 5.3. Opens: Permitting Deep Reflection

Some frameworks need access to private fields, constructors, or methods via reflection. JPMS provides the `opens` mechanism:

~~~java
module com.example.domain {
    opens com.example.domain.model;
}
~~~

Qualified opens restrict which modules are granted reflective access:

~~~java
module com.example.domain {
    opens com.example.domain.model to com.example.orm;
}
~~~

Exports primarily serve language-level access to public types and members; opens serve deep reflection into non-public members in a package.

An `InaccessibleObjectException` when a framework attempts `setAccessible(true)` typically points to a package not properly opened. Opening the package via `opens` or `--add-opens` solves it short-term; long-term, design APIs or configure frameworks using supported mechanisms.

### 5.4. Comparison Table

| Question | Mechanism | Declaration |
|---|---|---|
| Does module A read module B? | Readability | `requires` / `requires transitive` |
| Does module B expose the package to A? | Export | `exports` / `exports ... to` |
| Can the framework perform deep reflection on the package? | Open | `opens` / `opens ... to` |

A module can read another module yet still fail to access an unexported package. A package can be exported yet disallow deep reflection into private members if unopened. Diagnose the exact missing condition.

## 6. Incompatible Libraries: Source, Binary, and Behavioral

Not every dependency conflict is a module error. A library can be found and loaded cleanly yet remain incompatible with the code calling it.

### 6.1. Source Compatibility

Source compatibility concerns whether existing source code can be recompiled against a new library version.

For example, a library removes a public method that the application calls. After upgrading, source compilation may fail with `cannot find symbol`.

Source compatibility is typically checked at build time.

### 6.2. Binary Compatibility

Binary compatibility concerns whether previously compiled bytecode continues running against a new library version.

If an application was compiled against `calculate(int)` yet the runtime library no longer contains that method, the JVM can throw `NoSuchMethodError` when the invoke instruction is resolved/executed.

Changes that can break binary compatibility:

- Removing or renaming a method/field.
- Changing a method descriptor, including parameter types or return type.
- Changing an instance method to static or vice versa.
- Reducing member visibility.
- Changing class/interface hierarchies incompatibly.
- Changing abstract/concrete methods in ways that break older implementations.

### 6.3. Behavioral Compatibility

A library may still compile and run while changing its behavior:

- Default values change.
- Processing order changes.
- Timeout or retry policies change.
- Stricter validation.
- Exceptions thrown in scenarios that previously succeeded.
- Serialization formats or network protocols change.

This is behavioral incompatibility. The JVM cannot automatically detect every case because class and method signatures remain valid.

### 6.4. Module Versions Do Not Automatically Resolve Dependency Version Conflicts

JPMS can store module version metadata, yet `requires` in module descriptors references module names rather than version range expressions as dependency managers do.

The module system does not automatically select library versions via semantic versioning. Artifact version selection is normally determined by Maven, Gradle, packaging systems, or runtime images.

Therefore, a valid module graph can still contain a library version whose behavior is incompatible with the application.

## 7. Common Compatibility Errors

| Error | Typical Meaning | Data to Inspect |
|---|---|---|
| `UnsupportedClassVersionError` | Class file was compiled for a newer Java version than runtime supports | Compile JDK, runtime JDK, class file major version |
| `NoSuchMethodError` | Bytecode invokes a method absent from the runtime class | Method descriptor and actual JAR |
| `NoSuchFieldError` | Bytecode references a field absent from the runtime class | Field name/type and actual JAR |
| `AbstractMethodError` | Runtime object lacks a matching implementation for the invoked method | Interface version, implementation, and dependencies |
| `IncompatibleClassChangeError` | Class/interface structure or member kind changed incompatibly | Compile-time and runtime APIs |
| `IllegalAccessError` | Illegal member/type access at runtime | Modifiers, packages, and module exports |
| `ClassCastException` | Object is not of the runtime type expected by the caller | Defining loaders of both types |
| `InaccessibleObjectException` | Reflection blocked by module access | `opens`, `--add-opens`, and target module |
| `NoClassDefFoundError` | Required class cannot be supplied when runtime uses it | Classpath/module path, loaders, and cause chain |

### 7.1. `UnsupportedClassVersionError`

Each class file carries a major version matching the Java target used by the compiler. If the runtime is too old to understand the class file, the JVM can throw `UnsupportedClassVersionError`.

You can inspect a class file using:

~~~bash
javap -verbose path/to/SomeClass.class
~~~

Look for the major version line. Then compare with the actual runtime JDK:

~~~bash
java -version
javac -version
~~~

Note that `java` and `javac` can point to two different JDKs on `PATH`. Inside containers or services, check the exact binary executed by the process.

The fix is usually upgrading the runtime to an appropriate version or compiling dependencies with a compatible target. Changing only the application's target does not help if a dependency still contains class files newer than the runtime.

### 7.2. `NoSuchMethodError` and Dependency Mediation

Example:

~~~java
// Application compiled against a newer library version:
client.send(request, timeout);
~~~

Runtime instead loads an older version that only has:

~~~java
client.send(request);
~~~

The application can compile cleanly on a developer machine yet throw `NoSuchMethodError` in production if the runtime classpath picks the older version.

Inspect the dependency graph to identify what pulled in the older version, then align versions or exclude unwanted dependencies. Do not merely copy a new JAR into the `lib` directory, as that can create duplicate classes.

### 7.3. `AbstractMethodError`

An implementation may have been compiled before an interface added an abstract method. When runtime pairs the new interface with the old implementation, calling the new method can trigger `AbstractMethodError`.

Synchronize API and implementation versions, or provide compatible default methods/implementations per library design.

### 7.4. `InaccessibleObjectException`

Reflection-based frameworks may have accessed private members in older JDKs yet get blocked when running under a stricter module system.

For instance, a framework tries to open private members of `java.base/java.lang`. It may require the option:

~~~bash
--add-opens java.base/java.lang=ALL-UNNAMED
~~~

This option opens the package for deep reflection from unnamed modules. It is a broad compatibility measure; if the framework has been upgraded to use public APIs or proper module descriptors, prefer that solution.

## 8. Automatic Modules and Migration from Classpath

### 8.1. Moving Legacy Libraries onto the Module Path

An older JAR without `module-info` can be used as an automatic module on the module path. This lets applications modularize incrementally without immediately modifying every dependency.

However, automatic modules:

- Export all packages.
- Have broad readability.
- Can create split packages with other modules.
- Derive module names from JAR filenames, which can be unstable.
- Cannot express precise API boundaries like explicit modules.

For long-term maintained libraries, publishers should provide `module-info` or a stable `Automatic-Module-Name`.

### 8.2. Determining the Actual Module Name

Run:

~~~bash
jar --describe-module --file payment-client-2.4.jar
~~~

This command reports the module name, packages, and module metadata provided by the JAR. For descriptor-less JARs, the tool can show the derived automatic module name.

Do not write `requires` based on filenames or artifact coordinates before checking the actual module name.

### 8.3. Avoid Mixing Classpath and Module Path Arbitrarily

An application can use both classpath and module path, yet you must understand which components belong to unnamed modules and which belong to named modules.

Legacy libraries on the classpath may not see named modules as expected. Named modules also do not automatically read unnamed modules. During migration, `--add-reads` or a planned move of dependencies onto the module path may be necessary.

Do not dump all libraries onto the module path just to make a classpath error disappear. Determine package ownership, module names, and the dependency graph first.

## 9. Tools for Investigating Modules and Dependencies

### 9.1. `jar --describe-module`

Used to inspect descriptors and module names:

~~~bash
jar --describe-module --file lib/payment-client.jar
~~~

Questions to answer:

- Does the JAR have `module-info`?
- What is the module name?
- If it is an automatic module, what is the derived name?
- Which packages does the module contain?
- Are any `uses`/`provides` or `requires` declared?

### 9.2. `java --show-module-resolution`

When launching a modular application:

~~~bash
java --show-module-resolution --module-path mods --module com.example.app/com.example.app.Main
~~~

This option prints module resolution info, showing which modules are discovered and added to the graph.

If a module is missing, check:

- Does the module path point to the right directory?
- Does the module name match `requires`?
- Does the JAR actually contain that module?
- Are there multiple JARs with duplicate module names?
- Is the module present in the running runtime image?

### 9.3. `java --validate-modules`

You can run module validation mode:

~~~bash
java --module-path mods --validate-modules
~~~

Depending on the JDK version and module path layout, the tool can report issues such as invalid modules, package conflicts, or unresolvable modules.

This is an early check prior to running workloads. It does not replace inspecting the build tool's dependency graph or testing the actual application.

### 9.4. `jdeps`

`jdeps` analyzes dependencies at the class/package/module level. Examples:

~~~bash
jdeps --summary app.jar
jdeps --print-module-deps app.jar
jdeps --check com.example.app
~~~

- `--summary` summarizes dependencies.
- `--print-module-deps` estimates the list of JDK modules required by the application.
- `--check` validates dependencies of the specified module in the appropriate context.

`jdeps` output is supporting data. Reflection, service loading, JNI, and dynamically generated class names may not be fully detected via static analysis.

### 9.5. JVM Class Loading Logs

When suspecting runtime selected the wrong JAR or class, enable unified logging:

~~~bash
java -Xlog:class+load=info -cp "app.jar;lib/*" com.example.Main
~~~

Class loading logs show loaded classes and their corresponding sources. Filter by the failing class name to identify the actual JAR or module.

On older JDKs, `-verbose:class` can be used. Exact syntax and verbosity depend on version; run `java -Xlog:help` to see available tags.

### 9.6. Maven and Gradle Dependency Trees

For Maven:

~~~bash
mvn dependency:tree -Dverbose
~~~

This command shows direct dependencies, transitive dependencies, and selected/omitted versions.

For Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency payment-client --configuration runtimeClasspath
~~~

On Windows, `gradlew.bat` can be used instead of `./gradlew`.

The dependency tree answers which artifact pulled in which version. Then compare against class loading logs to confirm whether the artifact packaged and loaded at runtime matches what the build tool selected.

## 10. JPMS Compatibility Options

Several launcher options help legacy applications run under the module system. They are useful during migration, yet should be documented and kept narrow in scope.

### 10.1. `--add-reads`

Adds a readability relationship:

~~~bash
--add-reads com.example.app=ALL-UNNAMED
~~~

This example allows named module `com.example.app` to read unnamed modules. It does not automatically export packages or open private members.

### 10.2. `--add-exports`

Exports a package to a target module:

~~~bash
--add-exports java.base/sun.nio.ch=ALL-UNNAMED
~~~

This option can allow code to access internal packages or packages not exported by their descriptors. Using JDK internal packages carries compatibility risks because APIs can change across Java versions.

### 10.3. `--add-opens`

Opens a package for deep reflection:

~~~bash
--add-opens java.base/java.lang=ALL-UNNAMED
~~~

Used when frameworks need reflective access to private members. It does not replace readability or exports for regular type access.

### 10.4. `--add-modules`

Adds modules as roots during resolution:

~~~bash
--add-modules java.sql,java.management
~~~

This option is useful when a module is not pulled in from current root modules yet the application needs it in the runtime graph.

### 10.5. `--patch-module`

Injects additional classes/resources into a specific module:

~~~bash
--patch-module com.example.app=patches/com.example.app
~~~

This is a special tool for patching modules in certain testing, migration, or deployment scenarios. Do not use it to mask improper package ownership or create an uncontrolled long-term library distribution mechanism.

### 10.6. When to Use and When to Remove?

| Option | Resolves | Does Not Resolve |
|---|---|---|
| `--add-reads` | Missing readability | Does not supply missing classes/modules |
| `--add-exports` | Package unexported to target module | Does not open private members for deep reflection |
| `--add-opens` | Blocked deep reflection | Does not fix binary API incompatibility |
| `--add-modules` | Needed module not yet brought into graph | Does not automatically supply missing JARs/modules |
| `--patch-module` | Adding or overriding classes in a module | Does not solve overall version conflicts |

Each option should have an issue or technical note documenting the module/package, the framework needing it, applicable versions, and the plan to remove it once dependencies are upgraded.

## 11. Shading, Relocation, and Library Packaging

### 11.1. What Is Shading?

Shading merges contents of multiple JARs into one artifact, sometimes renaming a dependency's packages to avoid name collisions.

Example:

~~~text
org.vendor.json
    |
    | relocate
    v
com.example.internal.vendor.json
~~~

Relocation can be useful when an application needs to keep a private dependency version without colliding with a version supplied by the environment.

### 11.2. Risks When Relocating

Renaming packages is more than rewriting class file names. Check:

- Class names stored in strings for reflection.
- `META-INF/services` provider descriptors.
- `ServiceLoader` metadata and `module-info`.
- Serialization names or schemas containing class names.
- Package-based resource paths.
- JNI symbols or native libraries.
- Framework configurations and annotation scanning.
- Signatures or generic metadata read by other libraries.

If a shade plugin fails to update service descriptors or module metadata properly, the application may start yet fail to find providers.

### 11.3. Do Not Shade Shared APIs Arbitrarily

If a framework and plugin exchange objects via an interface, that interface must have a single unified definition in a shared namespace. Relocating or bundling two copies of an API can produce two distinct runtime types and lead to `ClassCastException`.

Typically, relocate only internal dependencies whose APIs are not exposed across module or plugin boundaries.

## 12. Process for Resolving Dependency Conflicts

When an application throws errors after adding or upgrading a library, proceed in order:

### Step 1: Capture the Actual Environment

Collect:

- `java -version` output.
- Compiler version and target bytecode level.
- Full launch command.
- Actual classpath or module path.
- Runtime image/module list if using `jlink`.
- Dependency lockfile or dependency report.
- Full stack trace and cause chain.

Do not substitute development machine configurations for data from the production process.

### Step 2: Classify the Error

Determine which category the error falls into:

- Module not found.
- Package/module conflict.
- Insufficient readability/exports/opens.
- Class not found.
- Class file incompatible with JDK.
- Method/field binary incompatibility.
- Type loaded by multiple class loaders.
- Library behavioral change.

Accurate classification helps choose the right tool and prevents random classpath tweaks.

### Step 3: Identify Actual Artifacts and Modules

Use dependency trees to see which artifacts the build tool selected. Use `jar --describe-module` to inspect module names. Use class loading logs to confirm which JAR or module runtime loaded.

If filename, module name, and artifact coordinate differ, record all three to avoid confusion.

### Step 4: Locate Package/Class Conflicts

Check:

- Do multiple JARs contain the same class?
- Is a package split across named modules?
- Are APIs duplicated inside plugins?
- Are there same-named resources/service descriptors requiring merging?

On the classpath, determine loader order and class provenance. On the module path, determine package ownership and the module graph.

### Step 5: Choose an Intentional Fix

Prefer:

1. Using a single compatible dependency version across the entire application.
2. Aligning dependencies via BOMs or version catalogs.
3. Excluding unwanted transitive dependencies.
4. Upgrading frameworks or adapters to support the new API.
5. Reorganizing modules/packages to eliminate split packages.
6. Isolating plugins via separate loaders and shared APIs.
7. Using `--add-reads`/`--add-exports`/`--add-opens` only as controlled migration measures.
8. Using shading/relocation when a dependency genuinely needs isolation and accompanying metadata can be handled.

### Step 6: Verify Runtime After Fixing

- Re-run the dependency tree.
- Inspect the module graph.
- Inspect class loading logs.
- Run the application with the exact JDK and production command.
- Exercise the code paths that previously failed, not just startup.
- Verify `ServiceLoader`, reflection, and resource lookups if applicable.
- Test optional features and plugins that may only be used lazily.

An application starting up cleanly does not prove all lazy dependencies are compatible.

## 13. Combined Diagnostic Examples

### 13.1. Modular Application Missing a Module

`module-info.java`:

~~~java
module com.example.report {
    requires com.example.pdf;
    exports com.example.report.api;
}
~~~

Runtime command:

~~~bash
java --module-path mods --module com.example.report/com.example.report.Main
~~~

Error:

~~~text
FindException: Module com.example.pdf not found, required by com.example.report
~~~

How to investigate:

1. Run `jar --describe-module` to identify the module name of the PDF JAR.
2. Verify whether the JAR is present in the `mods` directory.
3. Verify whether the module path points to the right directory.
4. Confirm whether the actual module name is `com.example.pdf` or another name.
5. Check the runtime image if the application runs from a custom image.

If the JAR declares the name `com.vendor.pdfengine`, update `requires` to the actual module name or adjust module packaging; do not guess from the artifact name.

### 13.2. `NoSuchMethodError` After an Upgrade

Symptom:

~~~text
java.lang.NoSuchMethodError:
  com.example.payment.Client.send(Request, Duration)
~~~

The application compiled against a newer version, yet runtime selected an older version.

How to investigate:

1. Run `mvn dependency:tree` or Gradle `dependencyInsight`.
2. Identify which transitive dependency pulled in the older version.
3. Enable `class+load` logging to see which JAR loaded `Client`.
4. Run `javap -classpath path/to/client.jar -p com.example.payment.Client` to inspect actual methods.
5. Align versions and remove duplicate JARs.
6. Re-run integration tests against the exact runtime artifacts.

### 13.3. `InaccessibleObjectException` in a Framework

Symptom:

~~~text
InaccessibleObjectException:
Unable to make ... accessible
~~~

How to investigate:

1. Identify the module owning the class/field being reflected upon.
2. Identify the framework module invoking reflection.
3. Check whether the package has `opens` for the calling module.
4. If a temporary workaround is needed, use `--add-opens` with the exact module/package and target module.
5. Upgrade the framework or add `opens` in the module descriptor if possible.
6. Document the compatibility option and plan for removal.

Do not use `--add-exports` in place of `--add-opens` when the issue is deep reflection into private members.

### 13.4. Split Package When Moving to the Module Path

An application that runs fine on the classpath has two JARs both containing package `com.example.codec`. When moving both onto the module path, module resolution or layer creation rejects them.

How to handle:

1. Run `jar --describe-module` on both JARs.
2. List packages owned by each module.
3. Determine which packages can be consolidated into one module.
4. If they are two independent libraries, split packages or replace the dependency with a properly modularized release.
5. If only migrating temporarily, evaluate `--patch-module` or keeping the dependency in the unnamed module with a clear understanding of limitations.
6. Run `java --validate-modules` and test the actual module graph.

## 14. Misconceptions to Avoid

1. **Assuming packages and modules are the same.** A module can contain multiple packages; a package can appear across multiple JARs on the classpath.
2. **Assuming split packages always fail on the classpath.** The classpath can contain packages split across multiple JARs, even though that layout introduces risks.
3. **Assuming a classpath structure translates directly to the module path.** Named modules enforce stricter package ownership and access rules.
4. **Assuming the JAR filename is the module name.** Module names must come from module descriptors, `Automatic-Module-Name`, or derivation rules.
5. **Assuming JPMS automatically selects compatible library versions.** Build tools or packaging systems normally select artifact versions; module names are not version ranges.
6. **Assuming `FindException` and `NoClassDefFoundError` are the same.** One is a module lookup failure during graph resolution; the other occurs when the JVM needs a class and cannot supply it.
7. **Assuming `requires` is enough to access every package.** Modules still need packages to be exported; deep reflection requires `opens`.
8. **Assuming `--add-opens` fixes `NoSuchMethodError`.** It only handles reflective access permissions, not binary incompatibilities.
9. **Assuming raising classpath priority is a sustainable fix for duplicate classes.** It merely changes which class gets picked and can mask defects.
10. **Assuming automatic modules have boundaries like explicit modules.** Automatic modules export all packages and have broad readability.
11. **Assuming packaging a fat JAR automatically removes all dependency conflicts.** Shading can retain or introduce conflicts if packages, resources, and service metadata are mishandled.
12. **Assuming an application that starts up has compatible dependencies everywhere.** Resolution and class loading can happen lazily along execution paths.
13. **Assuming `NoSuchMethodException` and `NoSuchMethodError` are the same.** One typically arises in Reflection API calls; the other is a linkage error when bytecode references a nonexistent method.
14. **Assuming bumping the JDK version automatically fixes all module errors.** A newer JDK may support newer class files, yet will not automatically fix split packages, removed APIs, or dependency conflicts.

## Conclusion

Package conflicts, missing modules, and incompatible libraries can occur across multiple runtime layers. The classpath allows multiple JARs to contribute to a package yet is prone to duplicate classes and wrong version selection. The module path introduces the module graph, readability, exports, and opens; in return, split packages across named modules and invalid dependencies can be rejected immediately at resolution or layer creation.

When investigating, classify the error first: `FindException` points to the module path or module name; `NoClassDefFoundError` points to runtime classes or initialization; `NoSuchMethodError` and `AbstractMethodError` point to binary compatibility; `InaccessibleObjectException` points to `opens`; and split packages require inspecting package ownership on the module path. Combine dependency trees, `jar --describe-module`, `jdeps`, `java --show-module-resolution`, and class loading logs to identify actual artifacts and modules. After fixing, verify both the module graph and lazily invoked code paths, since clean startup alone does not prove every dependency is compatible.
