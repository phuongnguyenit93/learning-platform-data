# `JavaCompiler.CompilationTask` and Compilation Results in Java

## 1. What Can You Learn from a Compilation Task?

Java provides an API to compile programs directly inside a Java application, located in the `javax.tools` package of the standard `java.compiler` module. This API is useful when building code checkers, IDEs, code generators, test harnesses for user-supplied code, or custom build systems. It remains a **current API in Java 17+**.

Three steps must be clearly distinguished:

1. **Create the task** with `JavaCompiler.getTask(...)`: specifies the sources, options, file manager, and diagnostic receiver. The task has not executed compilation yet.
2. **Run the task** with `JavaCompiler.CompilationTask.call()`: actually runs the compiler and returns a `Boolean` indicating whether compilation had any errors.
3. **Read the detailed results** via `DiagnosticCollector` or `DiagnosticListener`, along with the output artifacts (`.class` files or artifacts depending on the file manager). The `Boolean` does not contain error messages, error locations, or the contents of the generated classes.

For example, `JavaCompiler` can accept source in memory via `JavaFileObject`, check it, return `false` if the source has a type error, and provide a diagnostic with `Kind.ERROR`. You do not have to spawn a `javac` process with `ProcessBuilder` to do this.

### Key Types to Remember

| API | Role |
| --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Obtains the compiler provided by the runtime; may return `null` when the runtime has no compiler |
| `JavaCompiler` | Factory that creates compilation tasks and file managers |
| `JavaCompiler.CompilationTask` | A compilation task **that runs only once** |
| `JavaFileObject` | Represents a Java source or compiler artifact |
| `StandardJavaFileManager` | Manages sources/outputs typically on the filesystem and locations such as classpath |
| `DiagnosticListener` | Receives error, warning, and note events from the compiler |
| `DiagnosticCollector` | A listener implementation that stores a list of `Diagnostic` objects |
| `Diagnostic` | Severity, source file, position, and error/warning message |

**Core point:** `CompilationTask` is a pending compilation job waiting to run, **not an object holding post-compilation results**. The return value of `call()` and the diagnostics are two distinct outputs with complementary roles.

## 2. Creating a `CompilationTask`: Exactly Six Parameters of `getTask`

API signature:

~~~java
JavaCompiler.CompilationTask getTask(
    Writer out,
    JavaFileManager fileManager,
    DiagnosticListener<? super JavaFileObject> diagnosticListener,
    Iterable<String> options,
    Iterable<String> classes,
    Iterable<? extends JavaFileObject> compilationUnits
);
~~~

This is an **illustrative method signature in the `JavaCompiler` interface**, not a standalone runnable program.

| Parameter | Meaning and usage |
| --- | --- |
| `out` | `Writer` receiving output not represented as diagnostics; if `null`, the compiler defaults to writing to `System.err` |
| `fileManager` | How the compiler locates sources, dependencies, and writes outputs. For typical applications, use `compiler.getStandardFileManager(...)` and close it when done |
| `diagnosticListener` | Receiver for structured errors/warnings; use `DiagnosticCollector<JavaFileObject>` if you want to read them after the run. If `null`, the compiler uses default error reporting |
| `options` | Options such as `--release`, `-d`, `--class-path`, `--module-path`, `-proc:none`; commonly `List.of(...)`; `null` means no options passed |
| `classes` | **Class names to submit for annotation processing**, not regular source code or a list of files to compile; for normal source compilation, pass `null` |
| `compilationUnits` | List of `JavaFileObject` of kind `SOURCE` representing the source units to compile |

Example of creating a task after preparing `compiler`, `fileManager`, `diagnostics`, `sourceFiles`, and `outputDir`:

~~~java
JavaCompiler.CompilationTask task = compiler.getTask(
    null,
    fileManager,
    diagnostics,
    List.of("--release", "17", "-proc:none", "-d", outputDir.toString()),
    null,
    sourceFiles
);
~~~

This is **context-dependent code**; the variables above must be declared beforehand. Meaning of each option:

- `--release 17`: compiles against the API set and language targeting Java 17; usable when running a JDK 17 or newer compiler that supports this release. Do not use `-source` alone while forgetting library API compatibility.
- `-d <dir>`: sets the directory for `.class` output. The directory must be prepared beforehand; the complete example creates a temporary directory itself.
- `-proc:none`: does not run annotation processors discovered during compilation. The example uses this to focus on regular Java checking. If the application actually needs to generate code via annotation processing, configure processing explicitly and intentionally.
- `--class-path`, `--module-path`, or `StandardJavaFileManager` configuration: needed when sources depend on unavailable libraries/modules. Do not assume `getTask` automatically downloads dependencies from the Internet.

`getTask(...)` only returns an unstarted task. Optional settings such as `task.setLocale(...)`, `task.setProcessors(...)`, and `task.addModules(...)` (when applicable) must be applied **before** `call()`; these settings are invalid once the task has started.

## 3. Running `call()` and Understanding `Boolean` Properly

~~~java
Boolean result = task.call();
boolean compiledWithoutErrors = Boolean.TRUE.equals(result);
~~~

This snippet is used once `task` exists. According to the `CompilationTask.call()` contract:

- Returns `true` **if and only if all compilation units compiled without errors**.
- Returns `false` when compilation reports errors, such as invalid syntax or a type-incompatible expression. Warnings may still appear when the result is `true`.
- **May only be called once per `CompilationTask`.** Calling `task.call()` a second time throws `IllegalStateException`, regardless of whether the first call succeeded or failed. To compile again, create a **new task** from `getTask(...)`.
- `call()` may throw `RuntimeException` on unrecoverable errors in application-supplied components (for example, a custom listener or file manager); this is not a normal source error encoded as `false`.
- `getTask(...)` may throw `IllegalArgumentException` for invalid options or `compilationUnits` that are not sources. That is an input configuration error, not a Java source diagnostic.

**`true` does not mean the program ran successfully.** It only says the compiler compiled the sources without error. A missing `main` method, flawed business logic, runtime errors, resource access failures, or missing runtime dependencies can still occur afterward.

**`false` does not guarantee the output directory is completely empty.** When compiling multiple units, the compiler may have already written some outputs before detecting an error in another unit; an existing output directory may also contain classes from a previous compilation. Treat `false` as a state in which **publishing or loading** that build's output set is disallowed. Use a dedicated directory per run or clean outputs with a reliable build strategy.

### How Does a `CompilationTask` Differ from Running `javac`?

| Form | Primary result | How diagnostics are obtained |
| --- | --- | --- |
| `CompilationTask.call()` | Task `Boolean` | `DiagnosticListener`/`DiagnosticCollector` |
| `JavaCompiler.run(...)` (Tool API) | `int` return code | The tool's streams |
| CLI `javac ...` | Process exit code | Terminal stdout/stderr or `javac` options |

Do not apply the `exitCode == 0` formula to `CompilationTask.call()`: this API returns `Boolean`, not `int`.

## 4. `DiagnosticCollector`: Getting Error Causes and Locations

Create a collector and pass it as `diagnosticListener`:

~~~java
DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();

try (StandardJavaFileManager fileManager =
        compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
    // Create the task with the same diagnostics and fileManager, then call task.call().
}
~~~

This is an **illustrative snippet inside a method that already has `compiler`**, requiring the imports shown in the complete program in section 5. `StandardJavaFileManager` implements `Closeable`, so use `try-with-resources`.

After `call()`, iterate through the list:

~~~java
for (Diagnostic<? extends JavaFileObject> diagnostic
        : diagnostics.getDiagnostics()) {
    String file = diagnostic.getSource() == null
            ? "<unknown>"
            : diagnostic.getSource().getName();

    System.out.printf("%s:%d:%d %s: %s%n",
            file,
            diagnostic.getLineNumber(),
            diagnostic.getColumnNumber(),
            diagnostic.getKind(),
            diagnostic.getMessage(Locale.ROOT));
}
~~~

This is a **snippet fitting into a `diagnostics` context**, not a standalone program.

A `Diagnostic` provides essential information:

- `getKind()`: diagnostic kind. `ERROR` is an error, `WARNING`/`MANDATORY_WARNING` are warnings, `NOTE` is a note; there is also `OTHER`.
- `getSource()`: the `JavaFileObject` associated with the error; **may be `null`** for diagnostics not tied to a file.
- `getLineNumber()` and `getColumnNumber()`: **1-based**, or `Diagnostic.NOPOS` when no position is available. Do not assume every diagnostic has a line/column.
- `getMessage(Locale)`: detailed description; wording may depend on **JDK/compiler and locale**, so do not snapshot this string in cross-version tests.
- `getCode()`: error code, **implementation-dependent** and possibly `null`; useful when debugging a specific compiler, not a portable error identifier across all compilers.

**Do not conflate `status` with diagnostic count:** `true` does not necessarily mean diagnostics are empty, because warnings/notes may exist. A single source error may generate multiple related `ERROR` messages; message counts and wording should not be hardcoded when testing across JDK versions. If you only need to know whether an error occurred, use `diagnostics.getDiagnostics().stream().anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR)`.

## 5. Complete Java 17+ Program: Compiling In-Memory Sources

The example below is a self-contained Java program creating **two different tasks**: a valid source and a source with a type error. It observes `call()`, diagnostics, and the rejection of calling a task a second time. The source code under test lives in memory via `SimpleJavaFileObject`; `.class` files are written to a temporary directory and cleaned up after the experiment.

Create the file **`CompilationTaskDemo.java`**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;

import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class CompilationTaskDemo {
    // A .java source created from a string, no .java file on disk required.
    private static final class StringSource extends SimpleJavaFileObject {
        private final String text;

        StringSource(String className, String text) {
            super(URI.create("string:///"
                    + className.replace('.', '/')
                    + Kind.SOURCE.extension), Kind.SOURCE);
            this.text = text;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }
    }

    private record Result(boolean success, long errors,
                          boolean secondCallRejected) {}

    private static Result compile(JavaCompiler compiler,
                                  Path outputDir,
                                  String className,
                                  String sourceText) throws IOException {
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager manager =
                compiler.getStandardFileManager(
                        diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

            JavaFileObject unit = new StringSource(className, sourceText);

            JavaCompiler.CompilationTask task = compiler.getTask(
                    null,
                    manager,
                    diagnostics,
                    List.of("--release", "17",
                            "-proc:none", "-d", outputDir.toString()),
                    null,
                    List.of(unit));

            Boolean success = task.call();

            // Task is one-shot: calling again must throw IllegalStateException.
            boolean secondCallRejected;
            try {
                task.call();
                secondCallRejected = false;
            } catch (IllegalStateException expected) {
                secondCallRejected = true;
            }

            long errorCount = diagnostics.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();

            return new Result(Boolean.TRUE.equals(success),
                              errorCount, secondCallRejected);
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "This runtime does not include the Java compiler");
        }

        Path outputDir = Files.createTempDirectory("task-demo-");
        try {
            String valid = "public class Good {"
                    + " public static int answer() { return 42; }"
                    + " }";
            Result good = compile(compiler, outputDir, "Good", valid);

            System.out.println("Good compiled: " + good.success());
            System.out.println("Good errors: " + good.errors());
            System.out.println("Good.class exists: "
                    + Files.isRegularFile(outputDir.resolve("Good.class")));
            System.out.println("Good task called twice: "
                    + good.secondCallRejected());

            String invalid = "public class Broken {"
                    + " public static int answer() { return \"wrong\"; }"
                    + " }";
            Result broken = compile(compiler, outputDir, "Broken", invalid);

            System.out.println("Broken compiled: " + broken.success());
            System.out.println("Broken has errors: " + (broken.errors() > 0));
            System.out.println("Broken task called twice: "
                    + broken.secondCallRejected());
        } finally {
            // Close the tree-walk stream before deleting for Windows compatibility.
            List<Path> paths;
            try (Stream<Path> walk = Files.walk(outputDir)) {
                paths = walk.sorted(Comparator.reverseOrder()).toList();
            }
            for (Path path : paths) {
                Files.deleteIfExists(path);
            }
        }
    }
}
~~~

Run in the directory containing the file using **JDK 17+ with the `jdk.compiler` module**:

~~~bash
javac CompilationTaskDemo.java
java CompilationTaskDemo
~~~

Program stdout on a standard JDK supporting Java 17:

~~~text
Good compiled: true
Good errors: 0
Good.class exists: true
Good task called twice: true
Broken compiled: false
Broken has errors: true
Broken task called twice: true
~~~

Here, the two lines `task called twice: true` mean the second call **was rejected per contract**, not that it compiled again. Detailed diagnostics for `Broken` are retained by the collector, but the program only prints **whether at least one error exists** to avoid depending on compiler/JDK-specific messages and error counts.

**Mechanism explanation:**

1. `StringSource` is a `JavaFileObject` with `Kind.SOURCE`, a `.java`-suffixed URI, and content returned from `getCharContent(...)`. This is the standard way to feed string-based source code to the compiler without creating `Good.java`/`Broken.java` files.
2. `compile(...)` creates **a separate collector and manager** for each run; therefore, diagnostics from the good run do not mix with the failing run.
3. `getTask(...)` creates an unstarted object. Only `call()` starts compilation and may produce output.
4. The `Good` source is valid and output is written to `Good.class` in the temporary directory. The `Broken` source attempts to return a `String` from a method declared as `int`, producing at least one `Kind.ERROR`; `call()` returns `false`.
5. In both cases, calling the same task again is rejected. To run a subsequent pass, the program creates a new `CompilationTask`.
6. `StandardJavaFileManager` is closed via `try-with-resources`; temporary `.class` files are deleted in `finally`. The example only **compiles**, without loading or running `Good.class`.

### If You Want to Log Actual Diagnostics

Instead of merely counting errors, wherever `diagnostics` is in scope you can log:

~~~java
for (Diagnostic<? extends JavaFileObject> d : diagnostics.getDiagnostics()) {
    if (d.getKind() == Diagnostic.Kind.ERROR) {
        String name = d.getSource() == null
                ? "<unknown>" : d.getSource().getName();
        System.err.printf("%s:%d:%d: %s%n",
                name, d.getLineNumber(), d.getColumnNumber(),
                d.getMessage(Locale.ROOT));
    }
}
~~~

This is an **illustrative snippet placed inside the `compile` method before exiting `try-with-resources`**; if added to the program above, `stderr` will contain the compiler error message while the `stdout` shown above remains unchanged. Do not hardcode exact diagnostic text across JDK versions.

## 6. When Running Multiple Tasks: Results, File Manager, Processors

### Create a New Task Each Run

Each `CompilationTask` is **one-shot**. To recompile a project after source changes, obtain a new task. `JavaCompiler` can be used to create multiple sequential tasks. `StandardJavaFileManager` can be reused across tasks (sometimes saving JAR re-reads), but reusing the file manager does not make an old task callable again. Close the file manager when the owner no longer needs it and control concurrency if sharing across threads.

### Manage Outputs as a Stateful Build

Do not use `call() == true` as the sole proof that all class files are in the right place or up to date. Inspect the output directory, maintain clean outputs per build, distinguish compiler errors from file-writing errors, and only publish artifacts when all required steps succeed.

For instance, with multiple sources, if one unit fails and another unit already produced class output, `call()` still returns `false` for the whole task. Do not treat classes remaining on disk as a sign of a "successful build".

### Diagnostics and Exceptions Are Different

- **Source errors** are normally reported as `ERROR` diagnostics and `call() == false`.
- **Invalid options/configuration** may cause `getTask(...)` to throw `IllegalArgumentException` before compiling.
- **Severe failures in application-supplied components** (custom file manager, listener, custom `JavaFileObject`) may throw `RuntimeException`.
- **Missing compiler**: `ToolProvider.getSystemJavaCompiler()` may return `null`, usually due to running on a runtime image without `jdk.compiler`. In that case, use a JDK/runtime with a compiler or provide an appropriate toolchain.

### Annotation Processing Can Change Results

Annotation processors can generate sources/classes, warnings, or errors within the same task. If you want to run application-managed processors, configure processors, paths, and options intentionally. `task.setProcessors(...)` must be called **before** `call()`; processors cannot be changed on a task that has already run. The example uses `-proc:none` so no processors run, helping demonstrate the core outcome.

Do not compile untrusted sources as if the compiler were a security sandbox: a pipeline with processors or integrated tools can execute code during the build phase. Isolating build/runtime execution requires separate isolation design, not relying on `CompilationTask` returning `Boolean`.

### Modules and Classpath

The example program runs on the **classpath** to make testing with `javac` and `java` straightforward. For application code running in a **named module**, declare `requires java.compiler;` to use `javax.tools`. Ensure the runtime image includes the compiler implementation module (`jdk.compiler`) if `getSystemJavaCompiler()` must be called. When compiling modular sources, consider `--module-path`, `--module-source-path`, `--module`, and corresponding file manager locations; set options according to the actual project structure and toolchain.

## 7. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`getTask` already compiled" | `getTask` creates the task; `call` executes it |
| "`call()` returns an exit code" | `CompilationTask.call()` returns `Boolean`; exit codes belong to CLI or `Tool.run` |
| "`true` means no warnings" | Warnings/notes may still exist when the compiler has no errors |
| "`false` means no output files" | Output may be partially generated or left over from a previous build |
| "Call `call` again to compile a second time" | A task runs only once; calling again throws `IllegalStateException` |
| "`classes` is the list of `.java` files" | `classes` is for class names processed by annotation processing; sources belong in `compilationUnits` |
| "Read error details from the `Boolean`" | Use `DiagnosticListener`/`DiagnosticCollector` |
| "Diagnostics always have file/line/column" | `getSource()` may be `null`; positions may be `NOPOS` |
| "Error messages are identical across all JDKs" | `getMessage` and `getCode` depend on the compiler/locale |
| "Close `CompilationTask`" | A task has no close lifecycle; close the **file manager** and application-owned resources |

## 8. Self-Check Questions

1. **After creating a task with `getTask` and not yet calling `call`, are there `.class` files?** You cannot assume any output from that task exists; the compiler has not run yet.
2. **`call` returns `false`, yet a few `.class` files appear—did the build succeed?** No; the task result reports that compilation had errors.
3. **How do you find which line had a source error?** Retrieve the `Diagnostic` objects from the collector and read `getLineNumber()` and `getColumnNumber()` if different from `NOPOS`.
4. **How do you recompile another source?** Create a new `CompilationTask`; do not re-invoke the old task.
5. **Why does `getSystemJavaCompiler()` return `null` on a custom runtime?** The compiler implementation, typically the `jdk.compiler` module, may not be included in the runtime image.
6. **Does `call() == true` test business logic?** No; successful compilation does not replace running unit tests and execution testing.
7. **How do you avoid language/JDK-dependent error logs when writing tests?** Check `Kind.ERROR`, the task result, and contract-guaranteed properties; avoid comparing `getMessage(Locale)` verbatim.

## 9. Official, Current References

- [Java SE 25 — `JavaCompiler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask` signature, file manager, parameters.
- [Java SE 25 — `JavaCompiler.CompilationTask`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.CompilationTask.html): `call()` returning `Boolean`, single-use execution, `setProcessors`, `setLocale`, `addModules`.
- [Java SE 25 — `Diagnostic`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/Diagnostic.html): diagnostic kind, positions, and messages.
- [Java SE 25 — `DiagnosticCollector`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/DiagnosticCollector.html): collecting diagnostics.
- [Java SE 25 — `ToolProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html): obtaining the system compiler and `null` return cases.

The right mental model for using the API: **`getTask` prepares → `call` executes exactly once → `Boolean` reports compilation status → `DiagnosticCollector` explains errors/warnings → file manager manages outputs.**