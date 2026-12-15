# Dependency Graphs at Compile Time, Link Time, and Runtime

## Objectives

In the Java Platform Module System (JPMS), an application is split into named modules with explicit dependency descriptions. The dependency graph shows which module needs to read which module in order to use its APIs. The graph is resolved at compile time and at runtime; when packaging a custom runtime is needed, the `jlink` tool also resolves the graph to select the modules to include in the runtime image.

After this lesson, you can:

- Read dependency relationships from `module-info.java` and interpret edge directions in the graph.
- Distinguish the graphs at compile time, link time, and runtime.
- Explain the roles of `requires`, `requires transitive`, `requires static`, `exports`, `opens`, and service binding.
- Compile, run, and create a custom runtime image for a multi-module application.
- Diagnose common errors when a module graph is invalid or missing a module.

Examples use current JPMS syntax and can be compiled with JDK 17 or later.

## 1. What Is the Dependency Graph in JPMS?

Each module is a vertex of a directed graph. If module A declares `requires B`, then A depends on B and is considered to read B. We represent that relationship with an edge:

~~~text
A ──requires──> B
~~~

The edge direction goes from the dependent module to the depended-upon module. When A reads B, code in A can use `public` types belonging to packages that B exports to A. A readability edge alone is not sufficient: the package must still be exported and the used type must have appropriate access rights.

The module descriptor is written in `module-info.java` and compiled into `module-info.class` at the root of the module. `requires` declarations create dependencies between modules; the module system uses them to build the readability graph. This graph is directed and asymmetric: if A reads B, that does not automatically mean B reads A.

Every named module, except `java.base` itself, has an implicit dependency on `java.base`. Therefore, `module-info.java` normally does not need to write `requires java.base`.

Example of a two-module application:

~~~text
com.example.app ──requires──> com.example.greeting
       │                                  │
       └──── implicit requires ───────────┤
                                          │
com.example.greeting ── implicit requires ──> java.base
~~~

In the diagram, both application modules need `java.base`; `app` also reads `greeting` because it declares `requires com.example.greeting`.

## 2. Three Phases and Three Ways the Graph Forms

### 2.1. Compile Time

The `javac` tool needs to know which modules the module being compiled depends on in order to verify module names, data types, readability, and package accessibility.

Common module sources:

- Module source path: where source code for multiple modules resides, specified with `--module-source-path`.
- Module path: where compiled modules reside, usually modular JARs or exploded module directories, specified with `--module-path`.
- System modules: modules belonging to the JDK in use.

The root module set at compile time is typically the modules requested to be compiled. From these roots, `javac` resolves the dependencies needed to check the source code. The compile-time graph can be only the minimal portion sufficient for that compilation; do not assume it is always identical to the runtime graph.

Important checks:

- Modules specified in `requires` must be found on the appropriate module paths.
- The module being compiled must be able to read the module providing the types it uses.
- Used packages must be exported by the owning module to the reading module.
- `requires static` still requires the corresponding module to be present at compile time.
- `requires transitive` causes modules reading the current module to also read the propagated dependency.

The output of this step is class files and compiled module descriptors. `javac` does not produce a standalone executable by bundling all dependencies into one file.

### 2.2. Link Time

In Java, link time is usually mentioned when using `jlink` to create a custom runtime image. This is an optional step; a Java application can still run on a full JDK or runtime image without building a dedicated image.

`jlink` takes:

- A module path containing modules the tool can locate, such as modular JARs, JMODs, or exploded modules.
- A set of root modules specified with `--add-modules`.
- Dependencies resolved from those roots.

`jlink` places the root modules along with required dependencies into the runtime image. The `--bind-services` option instructs the tool to additionally link service-provider modules and their dependencies. Consequently, the image can be smaller than a full JDK if the application only needs a limited set of modules.

Points to remember:

- `jlink`'s root set is explicitly specified with `--add-modules`.
- Normal `requires` modules are included according to dependency closure.
- `requires static` denotes a runtime-optional dependency; this declaration alone does not force the optional module to be resolved.
- Service providers can be included when service binding is used.
- `jlink` creates a runtime image containing the modules and needed runtime; it does not turn Java bytecode into a standalone native executable.

### 2.3. Runtime

When launching a named-module application, the `java` launcher takes the main module as a root, for example via `--module` or `-m`. The module system searches system modules and the module path, then resolves required `requires` clauses to form the runtime module configuration.

High-level steps:

1. Identify the application's root module and any additional roots if present.
2. Locate the module descriptor of each module among observable modules.
3. Traverse required `requires` edges to determine relevant modules.
4. Compute the readability graph and check for conflicts.
5. Create the module configuration/layer so the JVM can load classes when the application needs them.

Module resolution happens before the application's `main` starts. Class loading still happens as classes are used; it does not mean the JVM must load every class in every module immediately at startup.

At runtime, `--add-modules` can add root modules. `--limit-modules` restricts the set of observable modules. The module path and launch options can therefore cause the runtime graph to differ from the compile-time graph.

### 2.4. Quick Comparison

| Phase | Typical Roots | Tools and Inputs | Output |
|---|---|---|---|
| Compile time | Modules being compiled | `javac`, module source path, module path, system modules | Class files and module descriptors; graph sufficient for compile checks |
| Link time | Modules listed in `--add-modules` | `jlink` and module path | Custom runtime image containing selected roots and dependencies |
| Runtime | Main module run via `-m`/`--module` | `java` launcher, system modules, and module path | Module configuration/layer for the JVM to execute the application |

The phases use the same module descriptors but have different root sets, paths, and goals. Therefore, do not use a `javac` result to conclude that a runtime image necessarily already contains every optional module the application might need.

## 3. Declarations That Affect the Graph

### `requires`

~~~java
module com.example.app {
    requires com.example.greeting;
}
~~~

`com.example.app` reads `com.example.greeting`. This is a standard direct dependency; the required module must be present when resolving the application at runtime.

### `requires transitive`

~~~java
module com.example.api {
    requires transitive com.example.types;
    exports com.example.api;
}
~~~

Use `requires transitive` when the current module's public API uses types from the dependency module, such as when that type appears in parameters, return values, or a superclass of the API. Another module that only declares `requires com.example.api` can still read `com.example.types` via the propagated relationship.

Do not use `transitive` for every dependency. If a dependency is used only internally in the implementation, a regular `requires` expresses the API boundary more clearly.

### `requires static`

~~~java
module com.example.app {
    requires static com.example.optional.annotations;
}
~~~

This dependency is required at compile time but may be absent at runtime. It suits certain annotation libraries or optional integrations. If the module is absent at runtime, execution code must not assume that classes from that module can always be loaded. Code paths needing the dependency must check for its presence or be designed not to trigger the dependent part when the module is missing.

`static` and `transitive` can be combined when a dependency is both optional at runtime and needs its readability propagated to modules reading the current module.

### `exports` and `opens`

These two directives control package access and do not create dependency edges:

- `exports package`: allows other modules that read this module to access `public` types in the exported package.
- `exports package to moduleA, moduleB`: exports the package only to the named modules.
- `opens package`: allows reflective access at runtime to the package.
- `opens package to moduleA`: restricts reflective access to the specified module.
- `open module`: opens all packages of the module for reflective access at runtime.

If a package is not exported, other modules cannot use `public` APIs in that package simply by adding an `import`. For reflection, `opens` handles runtime access permissions; it does not replace `requires`.

### `uses`, `provides`, and Service Binding

A module can declare `uses` to consume a service and `provides ... with ...` to supply an implementation. This is a service relationship, distinct from a direct `requires`. When creating a runtime image, `--bind-services` allows `jlink` to find provider modules and include providers along with their dependencies in the image. At runtime, `ServiceLoader` locates providers in the appropriate module layer.

## 4. Runnable Example with Two Modules

Create the directory structure:

~~~text
module-demo/
└── src/
    ├── com.example.greeting/
    │   ├── module-info.java
    │   └── com/example/greeting/Greeting.java
    └── com.example.app/
        ├── module-info.java
        └── com/example/app/Main.java
~~~

Module providing the greeting, file `src/com.example.greeting/module-info.java`:

~~~java
module com.example.greeting {
    exports com.example.greeting;
}
~~~

File `src/com.example.greeting/com/example/greeting/Greeting.java`:

~~~java
package com.example.greeting;

public class Greeting {
    public static String message() {
        return "Hello from JPMS";
    }
}
~~~

Application module declaring the dependency, file `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.greeting;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.greeting.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

### Compiling

Run from the `module-demo` directory:

~~~bash
javac -d out --module-source-path src -m com.example.greeting,com.example.app
~~~

`--module-source-path` tells `javac` where to find source code laid out in module structure. `-m` specifies the two modules to compile. Output is placed in `out/com.example.greeting` and `out/com.example.app`; each module has `module-info.class`.

### Running Directly from Exploded Modules

~~~bash
java --module-path out --module com.example.app/com.example.app.Main
~~~

Stdout output:

~~~text
Hello from JPMS
~~~

Graph of the example:

~~~text
com.example.app ──requires──> com.example.greeting
       │                                  │
       └──── implicit requires ──> java.base
                                          ▲
                                          │
                     implicit requires ──┘
                     from com.example.greeting
~~~

`com.example.app` needs `com.example.greeting` to call `Greeting.message()`. Both modules have an implicit dependency on `java.base`.

## 5. Creating a Runtime Image with `jlink`

This is an optional linking step after compilation. Package each module into a modular JAR:

~~~bash
mkdir mods
jar --create --file mods/com.example.greeting.jar -C out/com.example.greeting .
jar --create --file mods/com.example.app.jar -C out/com.example.app .
~~~

Create the runtime image with the application as the root:

~~~bash
jlink --module-path mods --add-modules com.example.app --output runtime-image
~~~

`jlink` finds `com.example.app`, reads the module descriptor, and follows `requires com.example.greeting` and their dependencies. `java.base` is included because of the implicit dependency of named modules. If the application uses service providers and you want to link providers into the image, you can add `--bind-services`.

Run using the launcher inside the image:

~~~bash
runtime-image/bin/java --module com.example.app/com.example.app.Main
~~~

On Windows PowerShell:

~~~powershell
.\runtime-image\bin\java.exe --module com.example.app/com.example.app.Main
~~~

Stdout output remains:

~~~text
Hello from JPMS
~~~

You can list the modules in the image with:

~~~bash
runtime-image/bin/java --list-modules
~~~

The exact list depends on the JDK and actual dependencies. For the minimal example, the image needs the two application modules plus `java.base`.

A runtime image is built for the corresponding operating system platform and architecture. The development team is responsible for rebuilding and updating the image when the JDK or application dependencies change.

## 6. Common Errors and Identifying Root Causes

### Module Not Found

A typical message is `java.lang.module.FindException: Module ... not found`. Common causes are a missing module on `--module-path`, a misspelled module name in `requires`, or a path pointing to a directory that does not contain a valid module.

How to check: verify the module name with `jar --describe-module` and re-check the module path for both compile and run commands.

### Unreadable Module or Unexported Package

`javac` may report a package is not visible when the current module does not `requires` the module providing the package, or when the dependency module does not `exports` that package. Adding an `import` neither creates a readability edge nor opens a package.

How to fix: edit `module-info.java` in the right module owning the dependency or export the package that should be public. Export only packages belonging to the API the module intends to provide.

### Conflicting Graph

Resolution can fail when there is a `requires` dependency cycle, when a module reads multiple modules with the same name, or when two modules both export the same package to a module reading both. Module names must be unique in a configuration and packages must have clear module boundaries.

### Compiles Fine but Missing Optional Dependency at Runtime

`requires static` allows a dependency to be absent at runtime. If an execution path still tries to load or call classes of the absent dependency, the application may encounter class-loading errors. Check the activation conditions of the optional integration and confirm whether the required module is included in the runtime image.

### Confusing Classpath and Module Path

Classes on the classpath belong to the unnamed module; they do not automatically become named modules merely because a JAR contains packages. When intending to run a JPMS application, place modular JARs or exploded modules on `--module-path` and specify the root with `--module`/`-m`.

## 7. Tools to Observe and Inspect the Graph

The following commands help inspect module descriptors and configurations:

~~~bash
# Inspect the descriptor of a modular JAR
jar --describe-module --file mods/com.example.app.jar

# Display modules resolved at startup
java --show-module-resolution --module-path out --module com.example.app/com.example.app.Main

# Validate conflicts across modules on the module path
java --validate-modules --module-path out

# Analyze module dependencies required by a JAR
jdeps --print-module-deps app.jar

# List observable modules in the current runtime
java --list-modules
~~~

`--show-module-resolution` is useful when you need to see which modules are selected and which `requires` relationships were resolved. `--validate-modules` helps detect conflicts before running the application. `jdeps` assists in analyzing dependencies from bytecode; results should be cross-checked against module descriptors and actual configurations.

## 8. Practical Design Guidelines

- Declare direct dependencies that a module actually uses with `requires`.
- Use `requires transitive` only when a dependency's type is part of the public API that consumers need to read.
- Use `requires static` for dependencies genuinely optional at runtime and ensure code handles the absent-dependency case.
- Export packages deliberately; do not export internal packages merely to silence access errors.
- Distinguish regular package access from reflective access: `exports` is for APIs, `opens` is for reflection.
- With `ServiceLoader`, declare `uses`/`provides` clearly and check whether service providers are included in the runtime image.
- Verify the module path separately for compile, runtime, and `jlink`. The three commands may use different sets of modules.
- Test with the exact JDK and runtime image intended for release; a successful compilation does not prove the final image contains every required module.

## Summary

The JPMS dependency graph is formed from module descriptors and the root set of each phase. Compile time lets `javac` verify sources and readability; link time with `jlink` selects modules to package into a custom runtime image; runtime resolves the main module and its dependencies before executing `main`. `requires` creates dependency edges, `requires transitive` propagates readability, `requires static` makes a dependency optional at runtime, and `exports`/`opens` control package access. Understanding these differences helps design clear module boundaries and avoid errors that appear only during packaging or deployment.

## Official References

- [Java Platform Module System — java.lang.module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/package-summary.html)
- [Java Language Specification, Chapter 7: Packages and Modules](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html)
- [The javac Command — JDK 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
- [The java Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [The jlink Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [Optional Dependencies with requires static — Dev.java](https://dev.java/learn/organizing/modules/optional-dependencies/)
