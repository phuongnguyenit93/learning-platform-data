# StandardJavaFileManager and JavaFileObject in the Java Compiler API

## 1. Lesson Objectives

When compiling Java directly from a Java application (instead of launching a `javac` process), `JavaCompiler` needs two things: **the source code units to compile** and **a mechanism to locate, read, and write files**. In the Java Compiler API (`javax.tools`):

- `JavaFileObject` represents a compilation source or product at an abstract level (`.java` source code, `.class` bytecode, etc.).
- `JavaFileManager` defines the contract for locating, reading, and writing file objects.
- `StandardJavaFileManager` is the standard file manager for interacting conveniently with **files and paths on the filesystem**, the classpath/module path, and output directories.
- `SimpleJavaFileObject` is a base class for building custom `JavaFileObject` implementations, especially useful when source code resides in a `String` rather than a physical file.

These remain the official APIs in modern Java, especially useful for code generation tools, running the compiler inside build tools, IDEs, dynamic source validation, and testing code generators. Examples run on **JDK 17+**; notes on modules and newer APIs are called out by version.

After this lesson, you will be able to create a `StandardJavaFileManager`, convert `Path` instances into `JavaFileObject`s, configure where `.class` files are output, compile a mix of on-disk and in-memory sources, read diagnostics, manage resources properly, and avoid overloads marked deprecated.

## 2. Component Map and Data Flow

```text
Application-provided sources
├─ Path to Demo.java                  (physical file)
│   └─ StandardJavaFileManager
│       └─ JavaFileObject.Kind.SOURCE
└─ String containing Java code        (no source file)
    └─ Custom SimpleJavaFileObject
        └─ JavaFileObject.Kind.SOURCE
                     │
                     ▼
            JavaCompiler.getTask(...)
               + options
               + DiagnosticListener
               + JavaFileManager
                     │
              CompilationTask.call()
                     │
          ┌──────────┴──────────┐
          ▼                     ▼
  Diagnostic<JavaFileObject>   JavaFileManager
  errors/warnings/positions     writes outputs
                                      │
                                      ▼
                            JavaFileObject.Kind.CLASS
                            CLASS_OUTPUT directory
```

Distinguish **compilation units** from the **file manager**. `JavaFileObject` is the object representing *a single file*; `StandardJavaFileManager` is the component managing *how multiple files are located, read, and emitted*. The compiler decides how to parse and analyze source code, while the file manager handles storage operations.

Example of creating a compiler and manager:

```java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException("A JDK with the jdk.compiler module is required");
}

DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();

try (StandardJavaFileManager manager =
        compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
    // Configure locations, create compilation units, invoke compiler.getTask(...).
}
```

The snippet above is **illustrative and not standalone**; section 6 provides a complete program. A JDK providing a compiler implementation is required: `getSystemJavaCompiler()` can return `null` in runtimes packaged without a compiler. `StandardJavaFileManager` extends `Closeable`, so use `try-with-resources` to ensure resources are released.

## 3. `FileObject`, `JavaFileObject`, and `Kind`

### 3.1. `FileObject`: Abstract File Interface

`javax.tools.FileObject` describes how to access the data of a file-like object, with key operations:

| Method | Meaning |
| --- | --- |
| `toUri()` | URI identifying the file object; need not be a disk-file URI. |
| `getName()` | User-friendly name; does not necessarily match a physical path. |
| `getCharContent(boolean)` | Returns content as characters when supported by the implementation. |
| `openReader(boolean)` / `openInputStream()` | Reads content via a stream; opened streams must be closed. |
| `openWriter()` / `openOutputStream()` | Writes content when permitted by the implementation. |
| `getLastModified()`, `delete()` | Modification/deletion operations if supported by the file object type. |

`FileObject` is an abstraction, **not automatically a `java.io.File` or `Path`**. If an object has a URI like `string:///demo/Memory.java`, you cannot treat it as a file on disk and arbitrarily call `Path.of(uri)`.

### 3.2. `JavaFileObject`: Adding Java Language Semantics

`javax.tools.JavaFileObject` extends `FileObject` to provide:

- `getKind()`: file kind.
- `isNameCompatible(simpleName, kind)`: checks whether a simple name is compatible with the file kind.
- `getNestingKind()`, `getAccessLevel()`: hints about nesting kind and access level, which may return `null` if unknown.

`JavaFileObject.Kind` has four values:

| Kind | Example | When used |
| --- | --- | --- |
| `SOURCE` | `Example.java` | Input unit for the compiler to parse and compile. |
| `CLASS` | `Example.class` | Output bytecode or class file searched to resolve dependencies. |
| `HTML` | `Example.html` | HTML document kind in the file object interface. |
| `OTHER` | Other files | Data not belonging to the categories above. |

You cannot merely rename a `.txt` file to `.java` and automatically have a valid `JavaFileObject`: when creating custom objects, ensure **`Kind`, URI, content, and class/package names** are consistent with the compiler contract.

`JavaCompiler.getTask(...)` accepts `Iterable<? extends JavaFileObject>` as compilation units; **units supplied for compiling source code must have `Kind.SOURCE`**. `.class` files are normally located or written by the compiler via `JavaFileManager`, not passed in the source compilation units list.

## 4. `StandardJavaFileManager`: Sources, Classpath, and Outputs

### 4.1. Obtaining File Objects from `Path`

Once you have a `StandardJavaFileManager manager`, you can turn one or more real `.java` files into compilation units:

```java
Path source = Path.of("src/main/java/demo/Hello.java");

Iterable<? extends JavaFileObject> units =
        manager.getJavaFileObjectsFromPaths(List.of(source));
```

`getJavaFileObjectsFromPaths(Collection<? extends Path>)` is the preferred overload in modern Java (**since Java 13**). Passing `List.of(source)` selects the `Collection` overload; the overload of the same name taking `Iterable<? extends Path>` is **deprecated**. This is an important distinction when choosing APIs to avoid deprecation.

If you only have a few `Path`s, you can use the varargs overload:

```java
Iterable<? extends JavaFileObject> units =
        manager.getJavaFileObjects(
                Path.of("src/main/java/demo/Hello.java"));
```

Both examples above assume the path points to an **existing source file** and `manager` is still open. Do not pass a directory to a method that creates `JavaFileObject`s for files; to compile an entire directory tree, have the application discover the required `.java` files first (e.g., using a properly closed `Files.walk`).

`getJavaFileObjectsFromFiles(...)` or `getJavaFileObjectsFromStrings(...)` still exist and work, but if the application already uses `java.nio.file.Path`, the `Path`-based methods are more convenient.

### 4.2. Configuring `StandardLocation`

A location describes the role of paths during compilation. Common locations:

| `StandardLocation` | Role |
| --- | --- |
| `CLASS_OUTPUT` | Where the compiler writes `.class` files. |
| `SOURCE_OUTPUT` | Where generated source code is written, e.g., from annotation processors. |
| `CLASS_PATH` | Directories/JARs searched for dependent classes under the classpath mechanism. |
| `SOURCE_PATH` | Where the compiler can look for additional sources. |
| `MODULE_PATH` | Path searched for modules in JPMS projects. |
| `MODULE_SOURCE_PATH` | Source path layout for modules. |

Configuring output:

```java
Path output = Files.createDirectories(Path.of("build/generated-classes"));

manager.setLocationFromPaths(
        StandardLocation.CLASS_OUTPUT, List.of(output));
```

`CLASS_OUTPUT` is an output location, so here **a single existing directory path** is supplied. If multiple paths are supplied for an output location or the directory is invalid, the manager may throw an exception; always create the directory beforehand.

Setting the classpath according to the program's actual needs:

```java
manager.setLocationFromPaths(
        StandardLocation.CLASS_PATH,
        List.of(Path.of("libs/dependency.jar"), Path.of("build/classes")));
```

The snippet above is **illustrative** when those paths exist and are appropriate; it is not mandatory for every compilation. `setLocationFromPaths` replaces the corresponding location, so if you manually set `CLASS_PATH`, you must list the required dependencies yourself. Do not apply this pattern directly to the module path without considering `module-info.java` and `--module-path`.

You can read back configured locations with:

```java
Iterable<? extends Path> outputLocations =
        manager.getLocationAsPaths(StandardLocation.CLASS_OUTPUT);
```

The result may be `null` if the location has not been set or has no associated paths; do not assume a value is always present.

### 4.3. Looking Up Input and Output Files

`StandardJavaFileManager` implements `JavaFileManager`, which includes methods such as:

```java
JavaFileObject compiled = manager.getJavaFileForInput(
        StandardLocation.CLASS_OUTPUT,
        "demo.Hello",
        JavaFileObject.Kind.CLASS);
```

This method requests the file object corresponding to binary name `demo.Hello` in the output location, if present. It may return `null` if no file is found. The name `demo.Hello` is a **binary class name**, not the path `demo/Hello.class`.

During compilation, the compiler usually calls the file manager's `getJavaFileForOutput(...)` to request where to write a class file. With `StandardJavaFileManager`, results are normally saved on disk at `CLASS_OUTPUT`. If you want to intercept output to store bytecode in memory, that is a job for a **custom file manager**; a common pattern is wrapping the standard manager in `ForwardingJavaFileManager` and customizing `getJavaFileForOutput(...)`.

## 5. In-Memory Data: `SimpleJavaFileObject`

`SimpleJavaFileObject` is a utility class for building custom `JavaFileObject` implementations. To compile a string of Java code, create an object of kind `SOURCE` with an appropriate URI and override `getCharContent(...)`.

Minimal class example usable from Java 17:

```java
import java.net.URI;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;

final class StringSource extends SimpleJavaFileObject {
    private final String code;

    StringSource(String binaryName, String code) {
        super(URI.create("string:///"
                        + binaryName.replace('.', '/')
                        + JavaFileObject.Kind.SOURCE.extension),
                JavaFileObject.Kind.SOURCE);
        this.code = code;
    }

    @Override
    public CharSequence getCharContent(boolean ignoreEncodingErrors) {
        return code;
    }
}
```

If `binaryName = "demo.Hello"`, the URI will be `string:///demo/Hello.java`, matching the package/class name of source `package demo; public class Hello {...}`.

Important points:

- `getCharContent(...)` is how the in-memory source object's characters are read; the compiler does not require you to save the string to a physical `.java` file.
- The URI must have a valid form and a path matching the class name; for a `public class`, the source unit name must be consistent.
- Do not assume all read/write methods work. The default implementation of `SimpleJavaFileObject` throws `UnsupportedOperationException` for operations that have not been overridden.
- `JavaFileObject.Kind.CLASS` is used for bytecode; if you want to keep bytecode in RAM, you must implement an output object providing `openOutputStream()` and wire it into an appropriate file manager.

You do not need to subclass `SimpleJavaFileObject` yourself if you already have a `Path` pointing to a file: `StandardJavaFileManager` already creates appropriate file objects. Only use custom objects when you need a data source outside the default filesystem or need to control I/O behavior.

## 6. Standalone Program: Compiling Sources on Disk and in RAM

The example below uses **one `.java` file on disk** and **one `String` containing Java code** as two compilation units. The compiler will write **two `.class` files** into the output directory managed by `StandardJavaFileManager`; the in-memory source does not need to be written out as `Memory.java`.

### 6.1. File `FMTest.java`

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import javax.tools.*;

public class FMTest {
    static class MemorySource extends SimpleJavaFileObject {
        String code;

        MemorySource(String name, String code) {
            super(URI.create("string:///"
                            + name.replace('.', '/')
                            + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return code;
        }
    }

    public static void main(String[] args) throws Exception {
        Path folder = Files.createTempDirectory("fm-run-");
        Path output = Files.createDirectories(folder.resolve("out"));
        Path file = folder.resolve("Disk.java");
        Files.writeString(
                file, "public class Disk {}", StandardCharsets.UTF_8);

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "A JDK with jdk.compiler is required");
        }

        DiagnosticCollector<JavaFileObject> issues =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager manager =
                     compiler.getStandardFileManager(
                             issues, Locale.ROOT, StandardCharsets.UTF_8)) {

            manager.setLocationFromPaths(
                    StandardLocation.CLASS_OUTPUT, List.of(output));

            List<JavaFileObject> units = new ArrayList<>();
            for (JavaFileObject source :
                    manager.getJavaFileObjectsFromPaths(List.of(file))) {
                units.add(source);
            }
            units.add(new MemorySource(
                    "Memory", "public class Memory {}"));

            System.out.println("units=" + units.size());
            System.out.println("kinds="
                    + units.get(0).getKind()
                    + "," + units.get(1).getKind());

            boolean ok = Boolean.TRUE.equals(
                    compiler.getTask(
                            null, manager, issues,
                            List.of("-proc:none"), null, units)
                            .call());

            System.out.println("compiled=" + ok);
            System.out.println(
                    "disk=" + Files.exists(output.resolve("Disk.class")));
            System.out.println(
                    "memory=" + Files.exists(output.resolve("Memory.class")));
            System.out.println("errors="
                    + issues.getDiagnostics().stream()
                            .filter(d -> d.getKind()
                                    == Diagnostic.Kind.ERROR)
                            .count());

            JavaFileObject result = manager.getJavaFileForInput(
                    StandardLocation.CLASS_OUTPUT,
                    "Disk", JavaFileObject.Kind.CLASS);
            System.out.println("outputKind=" + result.getKind());
        }

        try (var paths = Files.walk(folder)) {
            for (Path p : paths.sorted(
                    Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(p);
            }
        }
    }
}
```

The program uses `Files.createTempDirectory` so you do not have to set up a source directory tree beforehand. After compilation succeeds, it deletes the test files bottom-up. In a real program, temporary directory deletion should be placed in `finally` to clean up even if an intermediate error occurs; the example keeps the main flow brief so the coordination of APIs is easy to see.

### 6.2. Compiling and Running

Save the code as `FMTest.java` and run from the directory containing the file. Requires JDK 17 or newer:

```bash
javac --release 17 FMTest.java
java FMTest
```

**Program stdout:**

```text
units=2
kinds=SOURCE,SOURCE
compiled=true
disk=true
memory=true
errors=0
outputKind=CLASS
```

Interpreting each result:

1. `units=2`: one `JavaFileObject` created by the manager from a `Path` and one custom `MemorySource`.
2. `kinds=SOURCE,SOURCE`: both are source code; the inputs to `getTask(...)` are not `.class` bytecode.
3. `compiled=true`, `errors=0`: `CompilationTask.call()` succeeded and the collector received no `ERROR`-level diagnostics.
4. `disk=true`, `memory=true`: **even though one source lives in memory**, compilation outputs for both are written by the manager into `CLASS_OUTPUT`.
5. `outputKind=CLASS`: querying back `Disk.class` via `getJavaFileForInput` returns an object of kind `CLASS`.

`javac --release 17 FMTest.java` here instructs the external compiler to build the demo program itself to be Java 17-compatible. If the application compiles client code with `compiler.getTask` and also needs Java 17 bytecode, pass `"--release", "17"` to the **inner task** as well. The two compilations are separate tasks and do not inherit each other's `--release` setting.

Explaining the `List.of("-proc:none")` option: skips annotation processing in the demo, avoiding dependence on processors present on the classpath. When annotation processors are genuinely needed, proactively configure the processor path/module path and an appropriate execution policy.

## 7. Proper Error Diagnostics

`DiagnosticCollector<JavaFileObject>` is an implementation of `DiagnosticListener` that captures errors, warnings, and source locations. When compilation fails, `CompilationTask.call()` typically returns `false`; normal Java syntax errors should not be checked by catching only `IOException`.

Example **snippet added to a program that already has `issues`**:

```java
boolean success = Boolean.TRUE.equals(task.call());

for (Diagnostic<? extends JavaFileObject> d :
        issues.getDiagnostics()) {
    System.out.printf(
            "%s line=%d col=%d: %s%n",
            d.getKind(),
            d.getLineNumber(),
            d.getColumnNumber(),
            d.getMessage(Locale.ROOT));
}

if (!success) {
    throw new IllegalStateException("Compilation failed");
}
```

This snippet illustrates usage with a declared `task` variable of type `JavaCompiler.CompilationTask`; **it is not a standalone program**. Common `Diagnostic.Kind` values: `ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`, `OTHER`. Line/column positions may be undefined in some diagnostics, so do not rely on them always being positive numbers.

A common error-diagnostic configuration pattern:

```java
DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();

JavaCompiler.CompilationTask task = compiler.getTask(
        null, manager, diagnostics,
        List.of("-proc:none", "-encoding", "UTF-8"),
        null, sourceUnits);
```

`getTask` takes six parameters in order: `out` (nullable `Writer`), `fileManager`, `diagnosticListener`, `options`, `classes`, and `compilationUnits`. Pass `null` for `classes` when compiling a simple set of sources. `getTask` only *creates the task*; `task.call()` *executes the task*. Each `CompilationTask` should only be called once.

Do not hardcode exact diagnostic message text as expected output in cross-platform tests: wording can depend on locale, JDK version, and error kind. For testing, typically compare the task `boolean`, `Diagnostic.Kind`, source or position where applicable, and the existence of output files.

## 8. File Manager Lifecycle: `close()`, `flush()`, and Reuse

A `StandardJavaFileManager` can be **reused across multiple compilation tasks** and may cache JAR/filesystem metadata to save I/O across consecutive compilations. Appropriate reuse of the manager within a build job can improve performance.

```java
try (StandardJavaFileManager manager =
        compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

    // Run 1: create a new compilation task, call task1.call().
    // Run 2: create another compilation task, call task2.call().
    // Each run must supply the right units, options, and locations.
}
```

Notes:

- `flush()` requests flushing written content to storage but **does not close the manager**.
- `close()` releases resources opened by the manager, such as file handles. `try-with-resources` calls `close()` even when exceptions occur.
- Do not use file objects obtained from the manager after closing the manager unless the object's implementation/contract explicitly allows it; under typical designs, treat them as resources tied to the manager's lifecycle.
- Do not assume a single manager can run multiple compilation tasks concurrently across threads. If parallel compilation is needed, consider one manager per task or explicit resource synchronization.
- Location configuration can be changed between compilation tasks if needed; understand the impact on caches/outputs. Do not close the manager and then attempt to rely on its previous state.

The file manager's internal cache (resources and file metadata) is not a general "compilation result cache". Reusing a manager does not replace an incremental compilation tool or automatically determine which sources need recompiling.

## 9. Classpath, Module Path, and Relationship to the Compiler

### 9.1. Traditional Classpath Remains Supported

For source code not using Java modules, the file manager can locate libraries on `CLASS_PATH` and write classes to `CLASS_OUTPUT`. If dependent libraries reside elsewhere, configure `CLASS_PATH` or pass equivalent compiler options intentionally; do not assume the task automatically finds every JAR in the project.

**Illustrative** example with existing directories/JARs:

```java
manager.setLocationFromPaths(
        StandardLocation.CLASS_PATH,
        List.of(Path.of("libs/util.jar"),
                Path.of("build/dependency-classes")));
```

Setting a new location replaces the old value. Do not accidentally drop default dependencies if the application needs them. You can read them back with `getLocationAsPaths(CLASS_PATH)`.

### 9.2. Projects Using JPMS

Since Java 9, the module system uses dedicated locations and options such as `MODULE_PATH`, `MODULE_SOURCE_PATH`, and `--module-path`. For projects with `module-info.java`, examine the module graph, source layout, and module-based outputs explicitly; do not take a classpath example and treat it as a complete configuration for a modular compilation task.

`JavaFileManager` and `StandardJavaFileManager` provide methods like `getLocationForModule(...)`, `listLocationsForModules(...)`, and `setLocationForModule(...)`. They help tools handle per-module locations when supported by the implementation. Calling `setLocationFromPaths` on module-oriented or output locations can replace previous module-specific mappings; avoid mixing the two configuration styles without verifying.

When your program lives in a **named module** and uses the Java Compiler API, declare readability of the `java.compiler` API module. Obtaining the default compiler on a JDK requires an appropriate implementation to be available; slimmed-down runtimes may not include `jdk.compiler`.

## 10. Distinguishing Disk Input, RAM Input, and RAM Output

| Goal | Suitable approach | What to check |
| --- | --- | --- |
| Compile real `.java` files | `StandardJavaFileManager.getJavaFileObjectsFromPaths(...)` | `Path` points to valid file; charset; locations. |
| Compile Java code stored in a `String` | `SimpleJavaFileObject` with `Kind.SOURCE` and `getCharContent(...)` | URI/package and public class name; compiler can read content. |
| Write `.class` files to a directory | `StandardJavaFileManager` + `CLASS_OUTPUT` | Directory exists; output artifacts actually created. |
| Capture bytecode in RAM | `ForwardingJavaFileManager` + `Kind.CLASS` object with `openOutputStream()` | Manage class names, byte arrays, streams, and ownership. |
| Read diagnostics for RAM sources | `DiagnosticCollector`, using the `JavaFileObject` source in diagnostics | Location/URI may be `string:///...`; do not assume a physical path exists. |
| Load newly generated class into JVM | Dedicated class loader, after compilation succeeds | Compiler does not auto-load classes into the application; class loader, dependencies, and lifecycle are managed by the application. |

If you want to capture output in RAM, an architectural pattern (not standalone code) is: use `ForwardingJavaFileManager<StandardJavaFileManager>`, override `getJavaFileForOutput(...)` to return a `SimpleJavaFileObject` of `Kind.CLASS`, implement `openOutputStream()` to write to a `ByteArrayOutputStream`, and then pass the bytecode to an appropriate class loader. There is no reason to replace all file-reading behavior of the standard manager when you only need to customize output.

## 11. Testing and Handling Error Cases

A valuable test suite should verify **public API behavior**, without depending on JDK-internal classes:

| Test case | Setup | Assertion |
| --- | --- | --- |
| Physical source | Create `Disk.java` file, pass through manager | Object has `Kind.SOURCE`, compilation produces `Disk.class`. |
| In-memory source | `MemorySource` with URI `string:///Memory.java` | No `Memory.java` file on disk, yet compilation produces `Memory.class`. |
| Syntax error | A source with invalid Java syntax | `task.call()` returns `false`, collector has an `ERROR`-level diagnostic. |
| Output directory | Create temporary folder, bind `CLASS_OUTPUT` | `.class` with matching name/package resides in the specified folder. |
| Charset | Source with valid Unicode characters | `getStandardFileManager(..., UTF_8)` reads accurately; use `-encoding UTF-8` if configuring options. |
| Filename mismatch | `public class Wrong` in `Right.java` | Compilation fails with diagnostics; do not rely on exact error text. |
| Missing compiler | Environment provides no system Java compiler | Handle `getSystemJavaCompiler() == null` with a clear message stating JDK requirement. |
| Resource closing | Manager/streams in `try-with-resources` | No resource leaks; clean up temporary directory after test finishes. |

JUnit Jupiter unit test example **depending on project-defined helper structure**; these are suggested assertions, not a standalone class:

```java
assertTrue(Boolean.TRUE.equals(task.call()));
assertEquals(0, diagnostics.getDiagnostics().stream()
        .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
        .count());
assertTrue(Files.isRegularFile(outputDir.resolve("demo/Hello.class")));
```

Do not use `assertSame` to compare two `JavaFileObject` instances returned from different manager calls. The API does not require identical object identity; compare semantics such as `Kind`, matching URI, location, and compilation result.

### Common Pitfalls

**1. `ToolProvider.getSystemJavaCompiler()` returns `null`.** Usually because the runtime has no compiler implementation. Use a suitable JDK or package the compiler module if the application needs it; do not assume every Java execution environment includes `javac`.

**2. Passing a directory to a method that creates source file objects.** `getJavaFileObjectsFromPaths(Collection)` operates on the listed file paths and does not scan directory trees automatically. List the `.java` files first.

**3. Selecting the deprecated overload by mistake.** In modern Java, use `getJavaFileObjectsFromPaths(List.of(path))` to select the `Collection` overload; do not declare the argument as `Iterable<Path>` and accidentally call the deprecated overload.

**4. Forgetting to create `CLASS_OUTPUT` before setting it.** Output locations must be valid; call `Files.createDirectories(...)` before setting.

**5. Confusing binary class name with path.** `getJavaFileForInput(CLASS_OUTPUT, "demo.Hello", CLASS)` requires the name `demo.Hello`; do not pass `"demo/Hello.class"` as the class name.

**6. Setting the wrong `Kind` or URI on `SimpleJavaFileObject`.** Sources need `Kind.SOURCE`; the URI path should correspond to package/class. `JavaFileObject.Kind.CLASS` is for bytecode, not source text.

**7. Calling `getTask(...)` and expecting output to already exist.** `task.call()` is required to compile. Each task can only be called once; create a new task for a new compilation.

**8. Using the default charset for Unicode sources.** Pass `StandardCharsets.UTF_8` to the manager and keep file/compiler option encodings consistent. Avoid output that depends on locale or shell settings.

**9. Mixing `-d`, `CLASS_OUTPUT`, and class emission location.** You can set output via location or `-d`; do not set two conflicting targets. A clear approach when using `StandardJavaFileManager` is to manage `CLASS_OUTPUT` directly.

**10. Failing to close the file manager or streams.** The compiler may retain file handles and internal caches. Close the manager with `try-with-resources`; also close `Files.walk` or any I/O streams you open.

**11. Thinking a compiled class runs automatically.** `task.call()` only compiles, never auto-executes a class. If execution is needed, define a class loading/execution mechanism and separate privileges clearly.

**12. Compiling untrusted code inside the application process as if harmless.** Annotation processors or compiler plugins can execute Java code, which is why the example uses `-proc:none`. For untrusted input, apply resource limits and isolate compilation with an appropriate architecture; disabling processors alone does not turn arbitrary input processing into an absolute sandbox.

## 12. Implementation Checklist

Before invoking the compiler in an application:

1. Confirm the JDK has `JavaCompiler`; decide whether sources are compiled from the filesystem or RAM.
2. Specify encoding, create the output directory, and choose the right classpath/module path.
3. Create `StandardJavaFileManager` via `getStandardFileManager(...)` inside `try-with-resources`.
4. Convert `Path`s to `JavaFileObject.Kind.SOURCE` using the `Collection<Path>` overload, or provide `SimpleJavaFileObject` from strings.
5. Create a `DiagnosticCollector` to record errors; configure options intentionally (`--release`, `-proc:none`, `-encoding`, etc., as required).
6. Create a new `CompilationTask`, invoke `call()` exactly once, and check `true/false`.
7. Read diagnostics on failure; verify output artifacts via the file manager or `Files.isRegularFile`.
8. Close resources and clean up temporary sources/outputs; only load/execute compiled code when the application explicitly needs to.

### Self-Check

**Question 1.** Can two input sources, one from a `Path` and one from a `String`, be placed in the same `compilationUnits` list? **Yes**, if both are appropriate `JavaFileObject.Kind.SOURCE` instances.

**Question 2.** Does `SimpleJavaFileObject` automatically know how to read code from a `String` field? **No** in a custom subclass; you must supply the content via `getCharContent(...)` or an appropriate reading mechanism.

**Question 3.** After creating `StandardJavaFileManager`, do you need to invoke `javac` as an external process? **No**; `JavaCompiler.getTask(...).call()` compiles in-process when an implementation is present.

**Question 4.** Does adding `manager.setLocationFromPaths(CLASS_OUTPUT, List.of(output))` make the compiler create a non-existent output directory automatically? **Do not assume so**; create a valid directory beforehand.

**Question 5.** Is `getJavaFileObjectsFromPaths(Iterable<Path>)` still the preferred overload? **No**; the `Iterable` overload is deprecated, so choose the `Collection<Path>` or varargs `Path...` overload.

**Question 6.** Does `task.call()` succeeding mean the class is automatically loaded and executed? **No**; it only creates compilation output, while class loading/execution is a separate step.

## Official API Documentation

- [Java SE 26 — `JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html) — `getStandardFileManager`, `getTask`, compiler tasks.
- [Java SE 26 — `StandardJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html) — `Path` overloads, locations, charsets, and filesystem file semantics.
- [Java SE 26 — `JavaFileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileObject.html) and [`JavaFileObject.Kind`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileObject.Kind.html) — source/class file contracts.
- [Java SE 26 — `FileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/FileObject.html) — read/write interface and URIs of file objects.
- [Java SE 26 — `SimpleJavaFileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html) — foundation for sources in RAM.
- [Java SE 26 — `JavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileManager.html) — locations contract, finding inputs, creating outputs, and lifecycle management.
- [Java SE 26 — `DiagnosticCollector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DiagnosticCollector.html) — collecting errors/warnings for reporting and testing.

The APIs used in the main program remain relevant in current Java. The examples avoid deprecated overloads, run on Java 17, and do not depend on internal behavior of a specific compiler implementation.
