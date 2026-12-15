# Listing Application Module Dependencies with `jdeps`

When a Java application is split into multiple modules, you need to know which modules it reads in order to compile, run, and package it properly. The `jdeps` tool included with the JDK analyzes bytecode and module descriptors to list dependencies. It helps inspect the module path, find missing dependencies, view the reduced dependency graph, and prepare the module list for `jlink`.

`jdeps` performs static analysis: it reads class files and module metadata without running the application. Therefore, the results are very useful for build and packaging checks, but runtime testing is still required for dynamic class loading paths, reflection, or plugins.

## 1. What Does `jdeps` Read?

`jdeps` can analyze a single `.class` file, a directory containing compiled classes, or a JAR. For modular applications, it reads `module-info.class` to inspect `requires` directives while also analyzing type references in bytecode to find the modules/packages that the code uses.

Common relationship types:

- **Declared dependencies:** the module descriptor contains `requires other.module;`.
- **Bytecode dependencies:** a class references a type belonging to another module, such as `java.sql.DriverManager`.
- **Transitive dependencies:** a module can read another module through a dependency's `requires transitive`.
- **Platform dependency:** every ordinary named module reads `java.base`; the descriptor displays it with the `mandated` modifier even without writing `requires java.base`.

Distinguish module dependencies from package/class dependencies. `jdeps --list-deps` displays module names; `-verbose:package` and `-verbose:class` modes show the specific packages or classes creating those relationships.

## 2. Modular Application Example

This example creates an application `com.example.billing` using three JDK modules: `java.sql`, `java.net.http`, and `java.logging`. The goal is to demonstrate analysis; the program only references the APIs to print module names without connecting to a database or making network calls.

Source structure:

```text
src/
└── com.example.billing/
    ├── module-info.java
    └── com/example/billing/
        └── Main.java
```

**`src/com.example.billing/module-info.java`**

```java
module com.example.billing {
    requires java.sql;
    requires java.net.http;
    requires java.logging;
}
```

**`src/com.example.billing/com/example/billing/Main.java`**

```java
package com.example.billing;

import java.net.http.HttpClient;
import java.sql.DriverManager;
import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        System.out.println(DriverManager.class.getModule().getName());
        System.out.println(HttpClient.class.getModule().getName());
        System.out.println(Logger.class.getModule().getName());
    }
}
```

Compile from the directory containing `src`:

```powershell
javac --release 17 --module-source-path src -d out -m com.example.billing
```

Run the application from the directory containing `out`:

```powershell
java --module-path out -m com.example.billing/com.example.billing.Main
```

STDOUT:

```text
java.sql
java.net.http
java.logging
```

Package the module into a JAR so the analysis commands use a single explicit artifact:

```powershell
New-Item -ItemType Directory -Force build | Out-Null
jar --create --file build/com.example.billing.jar -C out/com.example.billing .
```

## 3. Listing Dependent Modules

Place the application JAR and required modular libraries on the module path, then specify the root module to analyze:

```powershell
jdeps --module-path build --module com.example.billing --list-deps
```

You can use the short form `-m` instead of `--module`:

```powershell
jdeps --module-path build -m com.example.billing --list-deps
```

For the example above, the output on JDK 24 is:

```text
   java.base
   java.logging
   java.net.http
   java.sql
```

Meaning:

- `java.base` is the mandatory foundational module, included implicitly.
- `java.net.http` provides `HttpClient`.
- `java.sql` provides `DriverManager`.
- `java.logging` provides `Logger`.

`--list-deps` also analyzes libraries on the class path and module path when they are referenced. When analyzing a JAR without a module descriptor, you can still pass the JAR path directly to `jdeps`; the module name is derived or taken from `Automatic-Module-Name` when applicable.

## 4. Distinguishing the Full List from the Reduced Graph

`--list-reduced-deps` omits readability edges already implied by `requires transitive` relationships in the module graph:

```powershell
jdeps --module-path build --module com.example.billing --list-reduced-deps
```

Output:

```text
   java.base
   java.net.http
   java.sql
```

In the current JDK, `java.sql` declares `requires transitive java.logging`. Therefore, the application can read `java.logging` through `java.sql`; the reduced graph does not need to list this implied edge. `jdeps --list-deps` still lists `java.logging` in the full list.

This does not mean the application does not use `Logger`. Nor does it automatically recommend removing `requires java.logging` from the module descriptor. If source code directly uses a module's API, keep the direct dependency explicit in the application's contract; the reduced graph merely shows the required edges after accounting for transitive relationships.

## 5. Printing a CSV Module List for `jlink`

`--print-module-deps` produces a comma-separated list of dependent modules. This output is convenient to pass into runtime image creation configurations:

```powershell
jdeps --module-path build --module com.example.billing --print-module-deps
```

STDOUT:

```text
java.base,java.net.http,java.sql
```

For a modular application, add the application's root module to `--add-modules`; the printed list contains the dependencies, not the application module name itself. PowerShell example:

```powershell
$deps = jdeps --module-path build --module com.example.billing --print-module-deps
$javaHome = Split-Path (Split-Path (Get-Command java).Source -Parent) -Parent
jlink --module-path "$javaHome\jmods;build" --add-modules "com.example.billing,$deps" --output billing-runtime
```

Run the application using the newly created runtime image:

```powershell
.\billing-runtime\bin\java.exe -m com.example.billing/com.example.billing.Main
```

`jlink` resolves transitive dependencies of the root modules when building the image. The list from `jdeps` helps verify and identify required platform modules; test running the application with the generated image before release.

## 6. Viewing a Summary and Checking the Module Descriptor

To view dependency relationships per module, use `-s` or `-summary`:

```powershell
jdeps -s --module-path build --module com.example.billing
```

Output:

```text
com.example.billing -> java.base
com.example.billing -> java.logging
com.example.billing -> java.net.http
com.example.billing -> java.sql
```

`--check` inspects the module descriptor, displaying the current descriptor, the suggested descriptor, and the transitive reduced graph:

```powershell
jdeps --module-path build --check com.example.billing
```

The `Module descriptor` section shows the existing `requires` lines. The `Suggested module descriptor` section presents declarations proposed from the analysis. The `Transitive reduced graph` section shows the remaining required readability edges after removing implied edges. This command can also detect unused qualified exports.

Do not rely solely on the reduced graph to remove direct dependencies. Consider the APIs used by the source code, design intent, and compilation results after any descriptor change.

## 7. Finding Missing Dependencies

`--missing-deps` finds dependency references that `jdeps` cannot resolve. Provide the complete module path or class path to avoid incomplete results caused by an under-configured analysis:

```powershell
jdeps --module-path build --missing-deps build/com.example.billing.jar
```

If no lines are printed, `jdeps` detected no missing dependencies within that analysis scope. This is not proof that every runtime branch works; combine it with compilation, tests, and checks of dynamic class-loading configurations.

Do not use `--ignore-missing-deps` to hide an unresolved dependency during acceptance verification. Only ignore it when you have clearly confirmed it is an optional reference with separate verification.

## 8. Useful Options When Analyzing Large Applications

| Option | Purpose |
| --- | --- |
| `--module-path` | Specifies where to find named modules and modular JARs. On Windows, multiple directories are separated by `;`. |
| `--class-path` | Specifies libraries or classes not treated as named modules. Wildcards such as `lib/*` can be used. |
| `--add-modules` | Adds modules to the root set when analyzing the module graph. |
| `--no-recursive` | Analyzes only direct dependencies without traversing further through other dependencies. |
| `-R` or `--recursive` | Recursively traverses runtime dependencies; this option also disables default archive filtering. |
| `-verbose:package` | Displays dependency relationships at the package level. |
| `-verbose:class` | Displays dependency relationships at the class level. |
| `--api-only` | Considers only dependencies appearing in the public/protected API of public classes. |
| `--jdk-internals` | Finds references to JDK internal APIs that need to be replaced with supported APIs. |
| `--multi-release 17` | Analyzes the appropriate class entries of a multi-release JAR for the specified version. |
| `--dot-output deps-dot` | Exports DOT files to visualize the dependency graph. |

Example with a non-modularized application that has external libraries:

```powershell
jdeps --class-path "lib/*" --list-deps build/legacy-app.jar
```

Example viewing only dependencies on the `java.sql` module:

```powershell
jdeps --module-path build --module com.example.billing --require java.sql
```

Example checking JDK internal APIs:

```powershell
jdeps --jdk-internals build/com.example.billing.jar
```

When using `--multi-release`, choose the exact Java version the application will run on. For a multi-release JAR, different bytecode per version can produce different dependency sets.

## 9. Interpreting Results Correctly and Limitations

Because `jdeps` is a static analysis tool, understand the scope of its results:

1. **Not every dependency is executed.** A class may reference a module in a code branch that does not run currently; `jdeps` can still list that dependency.
2. **Reflection can hide references.** Class names built from strings, plugin configurations, or dynamically loaded classes do not necessarily appear as direct class references in bytecode.
3. **Services and providers must also be checked via descriptors.** Inspect `uses` on the consumer, `provides ... with ...` on the provider, and ensure providers are on the module path/layer at runtime.
4. **Classpath and module path behave differently.** A JAR on the classpath belongs to the unnamed module; the same JAR on the module path may be treated as an automatic module. Analysis must use the actual deployment configuration.
5. **A module list does not replace testing.** `jdeps` does not check database connectivity, permissions, network endpoints, environment configuration, or business results.

When unexpected modules appear in the output, inspect `-verbose:package` or `-verbose:class` to trace back the package/class creating the dependency. Then determine whether the dependency is required, transitive, optional, or pulled in by a dependent library.

## 10. Pre-Release Verification Workflow

1. Compile the application and package the exact artifacts to be released.
2. Provide the complete module path and class path matching the deployment configuration.
3. Run `jdeps --list-deps` to view the full module set.
4. Use `--list-reduced-deps` and `--print-module-deps` to understand the transitive graph and prepare the runtime image.
5. Run `--check` to inspect the descriptor and readability relationships.
6. Run `--missing-deps` and resolve any unresolved dependencies.
7. Run `--jdk-internals` if you need to ensure the application does not depend on internal APIs.
8. Compile, test, and run the application inside the runtime image or final deployment environment.

`jdeps` helps answer which modules an application references, which dependencies are propagated transitively, and which platform modules are needed for a runtime image. Combining these results with module descriptors, deployment configuration, and runtime tests provides clear dependency control before release.