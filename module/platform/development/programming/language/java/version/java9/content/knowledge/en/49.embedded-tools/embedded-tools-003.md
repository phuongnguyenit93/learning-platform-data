# `JavaCompiler` and `StandardJavaFileManager` in Modular Projects (Java 9+)

## 1. Why Do Modular Projects Require Different Compiler Configuration?

Since Java 9, the **Java Platform Module System (JPMS)** allows declaring a *named module* using `module-info.java`. The compiler must know where each module's sources reside, which other modules it `requires`, and where to write `.class` files. When you need to perform this **directly inside a Java program** (code generators, IDEs, build plugins, code checkers, etc.), use the **Java Compiler API** in the `javax.tools` package.

Two primary roles:

- `JavaCompiler`: the tool that performs **Java compilation**. `ToolProvider.getSystemJavaCompiler()` retrieves the running JDK's compiler if available; `getTask(...)` creates a task; `CompilationTask.call()` executes compilation and returns success/failure.
- `StandardJavaFileManager`: manages the locations of source files, class files, modules, and libraries; converts `Path` instances into `JavaFileObject`; gives the compiler filesystem access across standard locations. The file manager **does not compile by itself**.
- `DiagnosticCollector<JavaFileObject>`: collects errors/warnings with line, column, source, and message details; convenient for IDEs/build tools to report feedback to users.

These APIs remain supported on modern JDKs. `JavaCompiler` has been available since Java 6; support for *module-oriented locations* and `setLocationForModule` arrived in Java 9; the `getJavaFileObjectsFromPaths(Collection<? extends Path>)` overload has been the recommended call since Java 13. This article uses **Java 17+** to avoid outdated examples while clarifying the modularization concepts introduced in Java 9.

**Distinction:** calling the compiler programmatically **is not the same** as launching `javac` in a new OS process. Here, the task runs from the current JVM. To isolate untrusted source code, you must design a separate execution environment; the compiler API does not provide a sandbox.

## 2. Standard Locations in a Modular Project

The Java compiler supports multiple `JavaFileManager.Location` instances, typically using constants from `StandardLocation`:

| Location | Contents and Purpose | Typical Equivalent in `javac` CLI |
| --- | --- | --- |
| `MODULE_SOURCE_PATH` | **Source directories of multiple named modules**; the compiler recognizes each module's `module-info.java` | `--module-source-path` |
| `CLASS_OUTPUT` | Output directory for `.class` and `module-info.class`; when compiling multiple modules, subdirectories are created per module name | `-d` |
| `MODULE_PATH` | Locates **compiled modules** (modular JARs or directories containing modules) when resolving `requires` | `--module-path` or `-p` |
| `CLASS_PATH` | Locates libraries/classes via the classpath mechanism, commonly used for **unnamed module** code or non-modular library compatibility | `--class-path` or `-cp` |
| `SOURCE_PATH` | Locates sources by package hierarchy; suitable when not compiling multiple modules at once | `--source-path` |
| `ANNOTATION_PROCESSOR_MODULE_PATH` | Locates annotation processors packaged as modules when annotation processing is needed | `--processor-module-path` |

Notes:

1. `MODULE_SOURCE_PATH` **differs from** `MODULE_PATH`: one holds **sources**, while the other holds **compiled modules**. Placing `.java` files on `MODULE_PATH` does not turn them into code to be compiled.
2. `MODULE_SOURCE_PATH` for multiple modules must match the **module directory structure**, for example `src/com.example.app/module-info.java`. The compiler reads JPMS configuration from those `module-info.java` files.
3. `CLASS_OUTPUT` is a target directory; with `StandardJavaFileManager.setLocationFromPaths` and an output location, create that directory beforehand and pass **exactly one root output path**.
4. `module-info.java` describes readability and package exposure at compile time; `exports` exposes a package externally, while `requires` declares a dependency. These are distinct keywords and typically both are needed in a library → app relationship.

## 3. Example: Two Interdependent Named Modules

Create a `modular-compiler-demo` directory with the following structure:

```text
modular-compiler-demo/
├── CompileModules.java              # Program using the Compiler API
└── src/
    ├── com.example.greetings/
    │   ├── module-info.java
    │   └── com/example/greetings/Greeting.java
    └── com.example.app/
        ├── module-info.java
        └── com/example/app/Main.java
```

Module names use dots (`com.example.greetings`), while packages are organized by directories (`com/example/greetings`); these two concepts are related but **not the same**.

### 3.1. Library Module: `com.example.greetings`

`src/com.example.greetings/module-info.java`:

```java
module com.example.greetings {
    exports com.example.greetings;
}
```

`src/com.example.greetings/com/example/greetings/Greeting.java`:

```java
package com.example.greetings;

public final class Greeting {
    public static String hello(String who) {
        return "Hello, " + who;
    }
}
```

`exports com.example.greetings` allows other modules to use `public` types in this package according to JPMS rules. Without `exports`, `Greeting` cannot be accessed from the app module, even though the class is declared `public`.

### 3.2. Application Module: `com.example.app`

`src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.greetings;
}
```

`src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.greetings.Greeting;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.hello("Java"));
    }
}
```

Now the app *reads* the `com.example.greetings` module because of `requires`, and *accesses* `Greeting` because the library `exports` the right package. This forms a simple **module graph**: `com.example.app` → `com.example.greetings`.

## 4. Program Using `JavaCompiler` + `StandardJavaFileManager`

Create **`CompileModules.java`** at the root of the demo directory. This program compiles both modules in a single API call.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;

public final class CompileModules {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Run with a JDK containing javac");
        }

        Path sourceRoot = Path.of("src").toAbsolutePath();
        Path outputRoot = Path.of("out").toAbsolutePath();
        Files.createDirectories(outputRoot);

        List<Path> sources = List.of(
                sourceRoot.resolve("com.example.greetings/module-info.java"),
                sourceRoot.resolve(
                        "com.example.greetings/com/example/greetings/Greeting.java"),
                sourceRoot.resolve("com.example.app/module-info.java"),
                sourceRoot.resolve("com.example.app/com/example/app/Main.java"));

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        boolean success;

        try (StandardJavaFileManager manager =
                compiler.getStandardFileManager(
                        diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

            manager.setLocationFromPaths(
                    StandardLocation.MODULE_SOURCE_PATH, List.of(sourceRoot));
            manager.setLocationFromPaths(
                    StandardLocation.CLASS_OUTPUT, List.of(outputRoot));

            Iterable<? extends JavaFileObject> units =
                    manager.getJavaFileObjectsFromPaths(sources);

            JavaCompiler.CompilationTask task = compiler.getTask(
                    null, manager, diagnostics,
                    List.of("--release", "17"), null, units);

            success = Boolean.TRUE.equals(task.call());
        }

        for (Diagnostic<? extends JavaFileObject> d
                : diagnostics.getDiagnostics()) {
            System.err.printf("%s:%d: %s%n", d.getKind(),
                    d.getLineNumber(), d.getMessage(Locale.ROOT));
        }

        System.out.println("compiled modules: " + success);
        if (!success) {
            System.exit(1);
        }
    }
}
```

### 4.1. Running from the Demo Root

Open a terminal in `modular-compiler-demo` with a JDK that includes `javac` and run:

```bash
javac -encoding UTF-8 CompileModules.java
java CompileModules
java --module-path out -m com.example.app/com.example.app.Main
```

Stdout from a successful run (tested on JDK 24; targeting Java 17):

```text
compiled modules: true
Hello, Java
```

The first line comes from `CompileModules`; the second comes from `com.example.app.Main`. After compilation, the `out` directory looks like this:

```text
out/
├── com.example.greetings/
│   ├── module-info.class
│   └── com/example/greetings/Greeting.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
```

Note that `javac -encoding UTF-8 CompileModules.java` only compiles the **program that embeds the compiler**. The `java CompileModules` command is what runs `JavaCompiler` to compile **the two modules in `src`**. Finally, `java --module-path out -m ...` **runs the app within the module graph**. All three steps serve distinct roles.

`-m com.example.app/com.example.app.Main` in the `java` command specifies **module name / fully qualified main class name**. The `--module-path out` option points to the compiled module hierarchy, not the source root `src`.

## 5. Step-by-Step Explanation of the API Flow

### 5.1. `ToolProvider` and the Compiler Runtime

```java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
```

`ToolProvider` belongs to the standard `java.compiler` module. The actual system compiler is supplied by a provider, typically `jdk.compiler` in the JDK. On a stripped-down runtime image lacking the compiler, the result may be `null`. Therefore, you must **check for null** or ensure the build tool runs on an appropriate JDK. Simply having a JVM to *run* applications does not mean a compiler is present to *compile* Java code.

### 5.2. File Manager Handles I/O and Module Discovery

```java
try (StandardJavaFileManager manager =
        compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
    manager.setLocationFromPaths(
            StandardLocation.MODULE_SOURCE_PATH, List.of(sourceRoot));
    manager.setLocationFromPaths(
            StandardLocation.CLASS_OUTPUT, List.of(outputRoot));
    // ... create compilation units and invoke the compiler
}
```

- `getStandardFileManager(...)` creates a standard file manager for ordinary files; the `charset` parameter controls how sources are decoded by the file manager. Using `StandardCharsets.UTF_8` avoids machine-dependent encoding defaults.
- `setLocationFromPaths(MODULE_SOURCE_PATH, List.of(sourceRoot))` declares the **root containing multiple modules**, not an individual path like `Greeting.java`. In this example, `sourceRoot` points to `.../src` and the modules are subdirectories.
- `setLocationFromPaths(CLASS_OUTPUT, List.of(outputRoot))` replaces passing `-d out` in `getTask`. When compiling multiple modules, the compiler creates subdirectories named after each module under `out`.
- `Files.createDirectories(outputRoot)` ensures the output root exists before binding it to the output location. Make sure the build tool has write permissions there.
- `try-with-resources` closes the manager after compilation, releasing file/ZIP/JAR handles. Do not close the manager before `task.call()` finishes.

The `setLocationFromPaths` and `setLocationForModule` overloads were introduced in Java 9. On the same location, **calling `setLocationFromPaths` again clears per-module associations** previously configured via `setLocationForModule`. If per-module overrides are needed, configure the shared root **first**, then set individual modules afterward.

### 5.3. Converting `Path` to `JavaFileObject`

```java
Iterable<? extends JavaFileObject> units =
        manager.getJavaFileObjectsFromPaths(sources);
```

- `sources` holds **paths to specific `.java` files**, including each module's `module-info.java`.
- `getJavaFileObjectsFromPaths(Collection<? extends Path>)` is the current overload to use on Java 17+. The overload taking `Iterable<? extends Path>` has been **deprecated since Java 13** because `Path` itself implements `Iterable<Path>`, making it easy to accidentally pass a single `Path` and have it interpreted as its path components.
- Do not pass a **directory** to `getJavaFileObjectsFromPaths`; the API expects source files. To collect sources automatically, walk `Files.walk(...)`, filter for `.java` files, build a `List<Path>` before calling, and close the stream when done. For this lesson, an explicit list keeps the output predictable.
- The file manager determines how sources are read from the filesystem/location; `JavaFileObject` is an abstraction for the compiler, not bytecode.

### 5.4. `getTask` and `call`

```java
JavaCompiler.CompilationTask task = compiler.getTask(
        null, manager, diagnostics,
        List.of("--release", "17"), null, units);
boolean success = Boolean.TRUE.equals(task.call());
```

The six parameters of `getTask`, in order:

| Parameter | Sample Value | Meaning |
| --- | --- | --- |
| `Writer out` | `null` | Stream for additional compiler output; `null` uses the default |
| `JavaFileManager fileManager` | `manager` | Responsible for reading sources, locating modules, and writing output |
| `DiagnosticListener` | `diagnostics` | Collects structured errors and warnings |
| `Iterable<String> options` | `List.of("--release", "17")` | Compiler options; here targeting Java 17 API/language level |
| `Iterable<String> classes` | `null` | List of class names for **annotation processing** if requested; **not a list of module names** |
| `Iterable<? extends JavaFileObject> compilationUnits` | `units` | The actual source files to compile; in this example, two `module-info.java` files and two classes |

`task.call()` is the **execution** step, returning `Boolean.TRUE` when compilation succeeds. Creating the task with `getTask` does not mean compilation has run. A `CompilationTask` is single-use; do not call `call()` multiple times on the same instance to recompile. To compile again, create a new task; you may reuse the **file manager sequentially**, provided it remains open and properly configured.

`--release 17` differs from `-source 17`: it compiles against the language, class-file format, and APIs of Java 17 (within what the compiler supports), preventing accidental linkage against Java APIs only available on the host JDK. When targeting Java 17, run the compiled program on a compatible 17+ runtime. The module system began in Java 9; `--release 8` **cannot** be used to compile applications containing `module-info.java`.

### 5.5. `DiagnosticCollector` and Error Reporting

`DiagnosticCollector<JavaFileObject>` gathers `Diagnostic` objects per compilation. Useful details:

- `getKind()`: message severity (`ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`, etc.).
- `getSource()`: associated source when available; may be `null` for general compiler errors.
- `getLineNumber()`, `getColumnNumber()`: line/column when available; may return a sentinel value if unknown.
- `getCode()`: compiler message key for programmatic handling.
- `getMessage(Locale)`: human-readable message, which can vary by JDK and locale.

Do not parse English text from `getMessage` to drive business logic. For IDE-friendly error reporting, extract the file, line, column, and severity; sanitize paths and limit exposed details when displaying externally.

In the demo, `System.err.printf` prints `kind`, line number, and description; since compilation succeeds, there are no diagnostics and only `compiled modules: true` is printed. If you intentionally delete `requires com.example.greetings;` from `com.example.app/module-info.java`, the program will report an error stating that the app module cannot read the package from the greetings module. **Exact diagnostic wording may vary across JDKs**, so do not assert fixed stdout text for error cases.

## 6. `MODULE_PATH`, Classpath, and Compiled Module Dependencies

In the demo, both modules are compiled **from source** in the same task, so the module graph is resolved through `MODULE_SOURCE_PATH`. Real-world projects often depend on modular JARs or prebuilt modules. In that case, configure `MODULE_PATH` before calling `getTask`:

```java
// Illustrative snippet inside try (StandardJavaFileManager manager = ...).
Path compiledDependencies = Path.of("modular-libs").toAbsolutePath();
manager.setLocationFromPaths(
        StandardLocation.MODULE_PATH, List.of(compiledDependencies));
```

Here `modular-libs` is an **existing** directory containing modular JARs or properly structured modules for `javac` to find; this snippet is **not part of the standalone demo above**, because that demo has no external dependencies. When depending on a single modular JAR, `MODULE_PATH` may also contain a direct path to the JAR as supported by the provider.

The app's `module-info.java` still needs `requires some.module;` for each module it reads; placing a JAR on the module path **does not automatically generate `requires`**. Furthermore:

- `MODULE_PATH` is where the compiler looks for compiled **module dependencies**.
- `CLASS_PATH` is for classpath-based code and does not express a named-module graph like `MODULE_PATH`.
- `MODULE_SOURCE_PATH` is for the sources of modules being compiled.
- `CLASS_OUTPUT` is for compiled output.
- At runtime, `java --module-path ... -m ...` must see both the application module and all required dependency modules. Compilation success does not guarantee the runtime module path is configured correctly.

**Note on automatic modules:** a JAR without `module-info.class` placed on the module path may be treated as an *automatic module* where applicable. Its module name may be derived from the manifest or filename, which can be unstable if uncontrolled. New projects should prefer explicit module names and dependencies; verify a JAR's module name before writing `requires`.

## 7. Path-Wide Configuration vs. Per-Module Configuration

`StandardJavaFileManager` also provides:

```java
manager.setLocationForModule(
        StandardLocation.MODULE_SOURCE_PATH,
        "com.example.app",
        List.of(Path.of("custom-app-source").toAbsolutePath()));
```

This is **illustrative code**, meant for projects whose source directory for `com.example.app` deviates from the general root pattern. `custom-app-source` must be the **root containing `module-info.java` and the app module's package tree**; it must exist and hold valid source files. `setLocationForModule` is only valid for module-oriented or output locations. Do not call `setLocationFromPaths(MODULE_SOURCE_PATH, ...)` afterward if you want to keep the override: setting a new root clears module-specific mappings on that location.

To query modules recognized by the file manager, methods inherited from `JavaFileManager` include:

- `getLocationForModule(location, moduleName)`: returns the package-oriented location corresponding to a module on a module-oriented location. May return `null` if the module cannot be found.
- `inferModuleName(moduleLocation)`: obtains the module name from a suitable module location.
- `listLocationsForModules(location)`: lists the locations representing modules discovered by the file manager.

These APIs help IDEs/build tools resolve module paths structurally, but they do not replace verifying the dependency graph, exports, `module-info`, and module readability. With the default compiler, organizing directories by module name as in the demo is usually the simplest approach.

## 8. Finding All `.java` Files Instead of Hardcoding a List

In larger tools, the `sources` list can be constructed using `Files.walk`, filtering by extension and sorting for deterministic builds and logs. Example **replacement snippet** for initializing `List<Path> sources` in `CompileModules.java` (requires importing `java.util.stream.Stream` if typed explicitly):

```java
List<Path> sources;
try (var stream = Files.walk(sourceRoot)) {
    sources = stream
            .filter(Files::isRegularFile)
            .filter(path -> path.getFileName().toString().endsWith(".java"))
            .sorted()
            .toList();
}
if (sources.isEmpty()) {
    throw new IllegalArgumentException("No Java source files found");
}
```

This code belongs **inside the `main` method of the example**, not as a standalone program. Walking an entire directory tree can be slow on large repositories; in real build systems, use the build system's source sets/file collections and restrict scanning to proper module roots. Do not traverse untrusted input directories arbitrarily.

`getJavaFileObjectsFromPaths(sources)` still expects a collection of **specific files**. Do not pass `sourceRoot` directly and expect the compiler to scan the entire directory; that is not how this API works.

## 9. Error Handling and Verifying Correct Module Output

Some typical errors:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `ToolProvider.getSystemJavaCompiler() == null` | Running JVM/runtime image lacks the compiler provider | Use a JDK containing `jdk.compiler` or run builds in a full JDK environment |
| `module not found: com.example.greetings` | Module missing from module-source-path/module-path, wrong directory name, or invalid `module-info.java` | Check source root, module name, `requires`, and source vs. compiled dependency separation |
| Package not visible even though class is `public` | Missing `requires` on the consumer, or missing `exports` on the provider | Fix the `module-info.java` of the appropriate module |
| Source files treated as unnamed module or wrong module | Incorrect `src/<module-name>/...` layout or using `SOURCE_PATH` for multiple modules | Use `MODULE_SOURCE_PATH` and check `module-info.java` |
| `IllegalArgumentException` when reading source paths | Passing a directory to `getJavaFileObjectsFromPaths` or invalid kinds/paths | Pass a `Collection<Path>` of specific `.java` files |
| Output cannot be created | `CLASS_OUTPUT` does not exist, lacks write permission, or wrong number of paths provided | Call `Files.createDirectories(out)` and supply one valid output root |
| Compiler succeeds, but running causes `ClassNotFoundException` or module launch error | Wrong module/main class name in `java -m` or runtime module path differs from output | Verify `out/<module>/module-info.class` and run `java --module-path out -m module/fully.qualified.Main` |
| Compiled classes use too-new Java APIs | Target release not set to match runtime | Use `--release` matching the target JDK and verify in CI |
| Error messages are hard to parse | Relying on string output instead of diagnostics | Use `DiagnosticCollector` and inspect kind/code/source/line/column |

### Deliberate Error-Triggering Exercises

1. Remove `requires com.example.greetings;` from the app module; recompile and observe `DiagnosticCollector` reporting a module readability error. Restore `requires`.
2. Remove `exports com.example.greetings;` from the library module; recompile and observe the package access error. Restore `exports`.
3. Change `Path.of("src")` to a directory that does not contain the modules and inspect the source paths: errors may occur before `task.call()` or inside diagnostics depending on the failure point.
4. Omit `Files.createDirectories(outputRoot)` when `out` does not exist yet to confirm that the output location requires a valid directory.
5. After compiling successfully, try running the app with an incorrect `--module-path`; distinguish between **compile-time** errors and **launch-time** errors.

For these error exercises, do not expect identical message text across all JDK versions; verifying the error category and actual meaning is what matters.

## 10. Applying This in Modern Build Systems and IDEs

**Reusing the file manager:** the `JavaCompiler` documentation permits reusing a single standard file manager across **multiple sequential compilations**, caching JAR metadata and reducing I/O. Create a **new task** for each compilation and close the manager once all work completes. Do not share a manager across concurrent tasks without explicit thread-safety guarantees from the provider.

**Distinguishing compilation from class loading:** after `task.call()`, the compiler has written `.class` files, but the running JVM **does not automatically load or reload** those classes. If you need to execute compiled plugins, design `ModuleLayer`/class-loading lifecycle management separately; `StandardJavaFileManager` does not act as an automatic application class loader.

**Annotation processing:** `classes` in `getTask` is a parameter for annotation processing, not the `-m` command-line flag. If a build requires annotation processors, explicitly configure `ANNOTATION_PROCESSOR_PATH` or `ANNOTATION_PROCESSOR_MODULE_PATH` and related options depending on the compiler/JDK. Active processors can execute code during the build; use only trusted processors and configure them explicitly in CI. If not needed, pass `-proc:none` in `options` to disable annotation processing.

**Separating build from execution:** compiler output is build artifacts. Testing or running a named module requires an appropriate `java --module-path ... -m ...` invocation or a properly configured test runner/module layer. Do not simply add `out` to `-cp` and expect the module graph, `requires`, and `exports` to behave like a named module.

**Reliable automation:** manage sources and destinations with `Path`, keep file ordering deterministic, isolate clean output directories per build, capture full diagnostics, and propagate failure status to CI. Avoid mixing stale bytecode from previous compilations into fresh results, as it can mask missing sources.

**Security:** the Compiler API is meant for source code the application chooses to compile; it is not a safe execution environment for untrusted code. A service accepting user-submitted code must restrict resources, filesystem/network access, annotation processors, and execution privileges within an appropriate sandboxed environment. Passing `-proc:none` reduces the risk of unwanted processors, but **does not turn compilation or execution into a sandbox**.

## 11. Knowledge Self-Check

1. How do the responsibilities of `JavaCompiler` and `StandardJavaFileManager` differ?
2. When compiling two named modules from source together, why must you use `MODULE_SOURCE_PATH` instead of `MODULE_PATH`?
3. Why is `getJavaFileObjectsFromPaths(List.of(sourceRoot))` the wrong choice when `sourceRoot` is a directory?
4. Where does `CLASS_OUTPUT` place `.class` files in the example? Why are there subdirectories named after each module?
5. Even when `Greeting` is `public`, why does the app still need `requires` and the library still need `exports`?
6. In `getTask`, is `classes` the list of module names to compile? If not, what does `compilationUnits` contain?
7. What problem does `--release 17` solve when running the compiler program on a newer JDK?
8. When `task.call()` returns `false`, why should you read `DiagnosticCollector` instead of checking only the `Boolean`?
9. What effect does calling `setLocationFromPaths(MODULE_SOURCE_PATH, ...)` after `setLocationForModule` have on per-module mappings?
10. Why does a successful compilation not automatically mean you can run `java Main` directly to launch a named module app?

**Key takeaway:** in a modular project, `JavaCompiler` is the **compiler**, `StandardJavaFileManager` is the **map of sources/modules/outputs**, and `module-info.java` is the **dependency/export contract**. Use `MODULE_SOURCE_PATH` for multi-module sources, `MODULE_PATH` for prebuilt dependencies, `CLASS_OUTPUT` for bytecode, `DiagnosticCollector` for errors, and `try-with-resources` to manage the file manager. This example runs on Java 17+ using APIs that remain supported today.

## Official Documentation

- [Java SE 25 — JavaCompiler API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, diagnostics, reusing file managers.
- [Java SE 25 — StandardJavaFileManager API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): `setLocationFromPaths`, `setLocationForModule`, `getJavaFileObjectsFromPaths(Collection)`.
- [Java SE 25 — StandardLocation API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/StandardLocation.html): `MODULE_SOURCE_PATH`, `MODULE_PATH`, `CLASS_OUTPUT`, and other locations.
- [Java SE 25 — JavaFileManager API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaFileManager.html): `getLocationForModule`, `inferModuleName`, `listLocationsForModules`.
- [Java SE 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--module-path`, `--release`, and modular compilation structure.