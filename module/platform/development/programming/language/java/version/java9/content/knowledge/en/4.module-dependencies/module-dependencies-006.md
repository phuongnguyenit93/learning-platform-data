# Detecting Missing or Cyclic Module Dependencies

## Objectives

In the Java Platform Module System (JPMS), each module declares the modules it needs using the `requires` directive in `module-info.java`. The collection of dependency relationships forms a directed graph: an edge `A → B` means module A needs module B. This graph must be successfully resolved before a modular program can compile or launch.

Detecting missing dependencies finds modules that are declared yet absent from the compilation sources or the module path. Detecting cyclic dependencies finds groups of modules that depend on each other in a loop, preventing the graph from forming a valid dependency order. Both errors typically surface at compile time or when the JVM resolves the module configuration at startup.

## 1. How Does JPMS Build the Dependency Graph?

A module has a name and a descriptor. The descriptor typically resides in `module-info.java`; when compiled, it becomes `module-info.class` inside the module directory or modular JAR.

```java
module com.example.service {
    requires com.example.model;
    exports com.example.service;
}
```

The `requires` directive creates a mandatory dependency relationship. The declaring module must be able to read the requested module, and the requested module must be locatable in the module sources or on the module path.

Important variants:

- `requires B;`: normal dependency. B must be found to resolve module A.
- `requires transitive B;`: A depends on B and propagates readability of B to modules reading A. Used when A's public API exposes types belonging to B. This directive does not make B optional and does not resolve cycles.
- `requires static B;`: B is required at compile time but may be absent in the runtime configuration. Use only for dependencies that are genuinely optional at runtime; if the actual execution path still needs classes from B, missing classes can cause linkage or class-loading errors.
- `requires static transitive B;`: combines propagated readability with the runtime optionality of `static`.

`java.base` is implicitly depended upon by every normal module; you do not need to write `requires java.base;`. Module names are case-sensitive and must match the exact name in the descriptor.

## 2. Where Are Missing Dependencies Detected?

### At Compile Time

`javac` must locate the required modules to perform type checking and compilation. If a module descriptor declares a module not found on the module source path or module path, the compiler reports an error such as:

```text
error: module not found: com.example.model
```

For example: `com.example.service` declares `requires com.example.model;`, yet the source directory or modular JAR of `com.example.model` is not provided. The error occurs before a complete output set can be generated.

### At Runtime

The Java launcher resolves the requested root module along with its mandatory dependencies before invoking `main`. If a module is missing from the runtime configuration, the JVM stops during boot layer initialization and may report:

```text
Error occurred during initialization of boot layer
java.lang.module.FindException: Module com.example.model not found, required by com.example.service
```

This is a module-finding error, not a class-not-found error inside an already-resolved module. When encountering `FindException`, check the module path and module name before investigating application code.

## 3. Common Causes and How to Handle Them

1. **Forgetting to put a modular JAR on the module path.** Add the right version of the JAR to `--module-path` for both compile and run commands.
2. **Accidentally placing the JAR on the class path.** A named module declared in `requires` must be located via the module path. Adding the JAR to `--class-path` does not turn it into a module with that name.
3. **Mismatched module name.** Compare the name in `requires` against the name in `module-info.java` or the output of `jar --describe-module --file path/to/library.jar`.
4. **Improperly structured source path.** With `--module-source-path src`, each source module must reside in a subdirectory named after the module, such as `src/com.example.model/module-info.java`.
5. **Passing the wrong directory to the module path.** The module path can contain compiled module directories (exploded modules) or modular JARs. Ensure the path points to the right location.
6. **Library JAR lacking a module descriptor.** A regular JAR can still be used as an automatic module when placed on the module path; its name can come from `Automatic-Module-Name` in the manifest or be derived from the filename. This is a useful transition mechanism, though for new modules you should prefer explicit descriptors and stable names.
7. **Multiple versions with the same module name.** Remove duplicates or fix packaging so the module path provides only one module with that name.

### Distinguishing from Readability Errors

Not every dependency-related error is `module not found`. If the module exists, yet the calling module cannot read the module containing a type it uses, the compiler may report that the package is not visible or that the module does not read the other module. Check `requires` and `requires transitive` along API boundaries. Do not add `transitive` just to make an error you do not yet understand disappear.

## 4. What Is a Cyclic Dependency?

A cycle occurs when you can follow `requires` edges from a module and return to that same module. Example:

```text
com.example.a → com.example.b
com.example.b → com.example.a
```

In the two descriptors below, A needs B and B in turn needs A:

**`cycle-src/com.example.a/module-info.java`**

```java
module com.example.a {
    requires com.example.b;
    exports com.example.a;
}
```

**`cycle-src/com.example.b/module-info.java`**

```java
module com.example.b {
    requires com.example.a;
    exports com.example.b;
}
```

When compiling both modules on the same module source path, `javac` reports errors on the `requires` directives, for example:

```text
error: cyclic dependence involving com.example.b
error: cyclic dependence involving com.example.a
2 errors
```

The JVM also validates configuration consistency during module resolution. Do not rely on splitting run commands, reordering arguments, or adding `requires transitive` to mask cycles in descriptors.

## 5. Redesigning to Eliminate Cycles

The goal is to make the dependency graph a directed acyclic graph (DAG). Find the shared responsibility causing two modules to need direct knowledge of each other, then extract that contract into a third module.

Before:

```text
com.example.order ↔ com.example.inventory
```

After extracting the shared API:

```text
com.example.order     → com.example.contracts
com.example.inventory → com.example.contracts
```

The `contracts` module contains stable interfaces, data types, or events that both sides need. Implementation modules can depend on the contracts; a higher-level orchestration module wires the implementations together. Another approach is inverting dependencies via interfaces or SPI: the calling module defines an interface, while the implementation registers a service and is loaded via `ServiceLoader` when appropriate.

Refactoring workflow:

1. List the modules and every `requires` edge; mark which edges form a cycle.
2. Identify the shared types or responsibilities causing modules to depend back on one another.
3. Move the stable contract into a small API module with minimal dependencies.
4. Update descriptors so both modules depend on the contract; avoid letting the contract depend back on implementations.
5. Recompile all involved modules from a clean module source path and re-run integration tests.

Do not merge all modules just to dodge the error. Merge only when module boundaries no longer provide architectural value; otherwise, fix the dependency direction.

## 6. Runnable Example: Application with an Acyclic Graph

The example has three modules: `com.example.app` depends on `com.example.service`, and service depends on `com.example.model`. The graph is app → service → model.

```text
src/
├── com.example.app/
│   ├── module-info.java
│   └── com/example/app/Main.java
├── com.example.service/
│   ├── module-info.java
│   └── com/example/service/Service.java
└── com.example.model/
    ├── module-info.java
    └── com/example/model/Model.java
```

**Model module — `src/com.example.model/module-info.java`**

```java
module com.example.model {
    exports com.example.model;
}
```

**`src/com.example.model/com/example/model/Model.java`**

```java
package com.example.model;

public final class Model {
    private Model() {}

    public static String version() {
        return "1.0";
    }
}
```

**Service module — `src/com.example.service/module-info.java`**

```java
module com.example.service {
    requires com.example.model;
    exports com.example.service;
}
```

**`src/com.example.service/com/example/service/Service.java`**

```java
package com.example.service;

public final class Service {
    private Service() {}

    public static String message() {
        return "Application ready with model "
                + com.example.model.Model.version();
    }
}
```

**App module — `src/com.example.app/module-info.java`**

```java
module com.example.app {
    requires com.example.service;
}
```

**`src/com.example.app/com/example/app/Main.java`**

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println(com.example.service.Service.message());
    }
}
```

Create the output directory before compiling:

```powershell
New-Item -ItemType Directory -Force out
javac --module-source-path src -d out -m com.example.app,com.example.service,com.example.model
java --module-path out -m com.example.app/com.example.app.Main
```

On POSIX shells, the corresponding directory creation command is `mkdir -p out`; the `javac` and `java` commands remain the same.

Stdout:

```text
Application ready with model 1.0
```

### Reproducing a Missing Dependency at Runtime

Keep the compiled output, but put only the app and service modules on the module path. On Windows PowerShell:

```powershell
java --module-path "out\com.example.app;out\com.example.service" -m com.example.app/com.example.app.Main
```

On Linux/macOS, the separator between module path entries is `:`:

```bash
java --module-path "out/com.example.app:out/com.example.service" -m com.example.app/com.example.app.Main
```

Because `com.example.model` is omitted from the module path, the launcher reports `java.lang.module.FindException: Module com.example.model not found, required by com.example.service` and does not invoke `main`.

### Reproducing a Missing Dependency at Compile Time

Create a copy of the `src` tree containing only `com.example.app` and `com.example.service`, omitting the `com.example.model` directory, then compile the remaining two modules:

```powershell
New-Item -ItemType Directory -Force out-missing
javac --module-source-path src-missing -d out-missing -m com.example.app,com.example.service
```

The compiler reports `error: module not found: com.example.model`. Check the omitted source directory or the unprovided dependency module path.

## 7. Reproducing a Cyclic Dependency

Create two modules `com.example.a` and `com.example.b` following the two descriptors in section 4. Each module needs a Java class in its exported package, such as `A.java` and `B.java` containing `package com.example.a; public class A {}` and `package com.example.b; public class B {}`, respectively.

Create an empty output directory and compile:

```powershell
New-Item -ItemType Directory -Force cycle-out
javac --module-source-path cycle-src -d cycle-out -m com.example.a,com.example.b
```

On Linux/macOS, run `mkdir -p cycle-out` before the `javac` command. The result is `cyclic dependence involving` errors at both `requires` edges. Fix the descriptors so one module does not depend back on the other, then recompile.

## 8. Practical Diagnostic Workflow

1. **Read the module name cited in the error.** For `module not found`, note the exact module name; do not guess from JAR filenames.
2. **Inspect the descriptor.** Open `module-info.java` or run `jar --describe-module --file path/to/dependency.jar` to confirm the module name and its `requires`.
3. **Verify the two distinct paths.** Ensure the module is placed on `--module-path`; ensure `--module-source-path` contains the proper module directory when compiling from source.
4. **Compare build and runtime environments.** A module may be present in the compile configuration yet missing from the runtime module path.
5. **For cycle errors, draw the graph of `requires` edges.** Follow each edge until you see a path returning to the starting module; fix the architecture instead of trying extra flags.
6. **Recompile from clean output.** Delete temporary build outputs in your test workspace, create a fresh directory, and compile the entire module group to avoid picking up stale classes.
7. **Run integration tests.** Launch the root module with the exact module path of the deployment environment; verify that missing-dependency cases are caught early.

To see which modules the JVM resolves on a successful launch, you can add `--show-module-resolution` to the `java` command. This option is useful for cross-checking the root module and loaded dependencies.

## 9. Common Confusions to Avoid

- **Confusing the module path with the class path:** a JAR on the class path belongs to the unnamed module; it does not automatically satisfy a named `requires`.
- **Confusing a missing module with a missing package export:** the module may exist, yet the required package is not exported or the calling module cannot read the module containing that type.
- **Using `requires transitive` to fix a missing dependency:** `transitive` only propagates readability to modules reading the current module; it does not install or supply the module.
- **Using `requires static` for a dependency mandatory at runtime:** `static` allows the module to be absent at runtime. If the application actually needs it, declare a regular dependency.
- **Assuming the order of `requires` dictates compilation order:** JPMS resolves the module graph; reordering lines does not break a cycle.
- **Using automatic modules as a way to bypass architectural errors:** automatic modules help transition non-modular libraries, but do not replace explicit dependency declarations for new designs.

## References

1. [Java Language Specification, Java SE 25 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7), rules for module declarations and `requires` directives.
2. [Java Platform Module System — Module Resolution](https://docs.oracle.com/javase/9/docs/api/java/lang/module/package-summary.html), model for finding and resolving modules in JPMS.
3. [Java SE 25 API — ModuleFinder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleFinder.html), finding modules from the module path or module sources.
4. [Java SE 25 API — FindException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/FindException.html) and [ResolutionException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ResolutionException.html), module-finding errors and configuration resolution errors.
5. [The javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html), the `--module-source-path`, `--module-path`, and `-m` options.