# Embedded Tools in Java 9+: Distinguishing `java.util.spi.ToolProvider` from `javax.tools.ToolProvider`

## 1. The Problem: Two APIs with the Same Name but Different Roles

When you need to use JDK tools **directly inside a Java application**, instead of forcing users to open a terminal and run `javac`, `jar`, or `javadoc`, you can call public APIs to locate and execute those tools. In Java, there are **two different `ToolProvider` types**:

- **`java.util.spi.ToolProvider`** is an **interface** in the **`java.base`** module, added in **Java 9**. It defines how to locate **a tool by name** and invoke it in a **command-line style**: pass `String... args`, receive normal/error output, and get an `int` exit code. Typical names are `"javac"`, `"jar"`, `"jlink"`, and `"javadoc"` if the runtime contains the corresponding provider.
- **`javax.tools.ToolProvider`** is a **class** in the **`java.compiler`** module, existing before Java 9 and **still supported today**. It provides **static** methods to obtain the system **`JavaCompiler`** or **`DocumentationTool`**, from which you use specialized compilation/documentation APIs such as `getTask(...)`, `JavaFileManager`, `JavaFileObject`, and `DiagnosticListener`.

**Key takeaway:** whenever you see `ToolProvider`, **always check the full package**. Having the same class/interface name does not mean sharing a type or interchangeable methods.

~~~java
// Java 9+ API for tools registered by name:
java.util.spi.ToolProvider.findFirst("javac");

// Java Compiler API for the system compiler:
javax.tools.ToolProvider.getSystemJavaCompiler();
~~~

Both calls above can lead to Java compilation capabilities provided by the `jdk.compiler` module, but **the returned object, level of control, and result handling are different**.

## 2. Core Comparison Table

| Criterion | `java.util.spi.ToolProvider` | `javax.tools.ToolProvider` |
|---|---|---|
| Declaration kind | **Interface**; providers implement `name()` and `run(...)`. | Utility **class** with static factory methods. |
| Available since | **Java 9**; still supported. | **Java 6**; still supported. |
| Module/package | `java.base` / `java.util.spi`. | `java.compiler` / `javax.tools`. |
| Goal | Invoke **tools registered by name**, usually equivalent to terminal commands. | Obtain specialized APIs for the **compiler** and **documentation tool**. |
| Locating tool | `ToolProvider.findFirst("javac")` returns `Optional<ToolProvider>`; provider may not exist. | `ToolProvider.getSystemJavaCompiler()` returns `JavaCompiler` or `null` if unavailable. |
| Identification | `provider.name()`; can also query `description()` on JDK 19+. | Obtain an object of type `JavaCompiler` or `DocumentationTool` and use that interface's methods. |
| Command-line invocation | `provider.run(PrintWriter out, PrintWriter err, String... args)` or `PrintStream` overload; returns `int`. | `JavaCompiler` also implements `javax.tools.Tool.run(InputStream, OutputStream, OutputStream, String... args)`; additionally offers higher-level APIs. |
| Specialized source API | Does not directly expose `getTask`, `JavaFileObject`, or structured diagnostics. | `compiler.getTask(...)`, `getStandardFileManager(...)`, `DiagnosticCollector`, and in-memory source support. |
| Failure reporting | `Optional.empty()` when no provider exists; `run` returns non-zero error codes defined by the tool. | `null` when no system compiler exists; `CompilationTask.call()` returns `Boolean` for success/failure; diagnostics and exceptions as appropriate. |
| Best suited for | General tools, script-like invocation, running `jar`, `jlink`, `javac` with CLI arguments. | Java analysis/build systems, IDEs, dynamic compilation, compiler unit tests, file/line/column error handling. |

**Subtle point:** do not say that `javax.tools.ToolProvider` “can run the compiler while `java.util.spi.ToolProvider` cannot” — both can use `javac` if the JDK supplies the required modules. The difference lies in **the abstraction layer and control API**.

## 3. `java.util.spi.ToolProvider`: SPI for Named Tools

### 3.1. Finding a Provider by Name

~~~java
import java.util.Optional;
import java.util.spi.ToolProvider;

// Illustrative snippet: place inside a Java method.
Optional<ToolProvider> found = ToolProvider.findFirst("javac");

if (found.isPresent()) {
    System.out.println(found.get().name());
} else {
    System.out.println("javac provider unavailable");
}
~~~

- `findFirst(name)` uses the service provider mechanism (`ServiceLoader`, system class loader) to retrieve the **first provider with a matching `name()`**. If none is found, the result is `Optional.empty()`.
- `"javac"`, `"javadoc"`, `"jar"`, and `"jlink"` are **tool names**, not fully qualified Java class names. The presence of each provider depends on the modules actually included in the JDK/runtime image.
- If multiple providers share the same name, `findFirst` selects only the **first provider** discovered. Do not rely on arbitrary ordering among multiple providers for tasks requiring a specific vendor.
- `findFirst(null)` throws `NullPointerException`. Passing a nonexistent name returns `Optional.empty()`, **not** `null`.
- Since Java 19, `description()` returns `Optional<String>` to help display tool listings; code targeting Java 17 should not call this newer method.

### 3.2. Running as a Command-Line Tool

~~~java
import java.io.PrintWriter;
import java.util.spi.ToolProvider;

// Illustrative snippet: place inside a Java method.
ToolProvider javac = ToolProvider.findFirst("javac")
        .orElseThrow(() -> new IllegalStateException(
                "The javac ToolProvider is not available"));

int exitCode = javac.run(
        new PrintWriter(System.out, true),
        new PrintWriter(System.err, true),
        "-version"
);

if (exitCode != 0) {
    throw new IllegalStateException("javac failed: " + exitCode);
}
~~~

`run(...)` accepts **tool arguments** such as `"-version"`, `"-d"`, and source file names; **do not prepend the program name `"javac"` to the argument array**. The exact semantics of each parameter are defined by **each individual tool**.

By contract, `0` indicates success; any non-zero value is a tool-defined error. The two `PrintWriter`/`PrintStream` arguments separate normal output from error messages. You can use `StringWriter` to capture logs.

**The API does not require launching a new JVM**: `ToolProvider` is intended to allow invoking tools directly from Java. However, do not assume every provider uses the same internal mechanism or isolates resources; `ToolProvider` is also not a sandbox for untrusted source code.

### 3.3. Extensibility by Other Providers

`ToolProvider` is an **SPI**: library authors can create a provider implementing `name()` and `run(PrintWriter, PrintWriter, String...)`, register it via the service provider mechanism, and let consuming applications discover it via `findFirst` or `ServiceLoader`.

Tools supplied by the JDK are typically registered through modules such as:

| Tool | Common Implementation Module | Function |
|---|---|---|
| `javac` | `jdk.compiler` | Compiles Java sources. |
| `javadoc` | `jdk.javadoc` | Generates API documentation. |
| `jar` | `jdk.jartool` | Creates/inspects/extracts JARs. |
| `jlink` | `jdk.jlink` | Packages a runtime image from modules. |

A runtime image minimized with `jlink` may **omit** one or more of the modules above. In that case, `findFirst("javac")` may return nothing even though the `java.util.spi.ToolProvider` interface always exists in `java.base`.

## 4. `javax.tools.ToolProvider`: Entry Point to the Compiler API

`javax.tools.ToolProvider` serves to obtain specialized Java tools, primarily:

~~~java
// Illustrative snippet, not a standalone program.
javax.tools.JavaCompiler compiler =
        javax.tools.ToolProvider.getSystemJavaCompiler();

javax.tools.DocumentationTool documentation =
        javax.tools.ToolProvider.getSystemDocumentationTool();
~~~

**Runtime meaning:**

- `getSystemJavaCompiler()` returns the system `JavaCompiler` if available; in a standard JDK, the implementation resides in the `jdk.compiler` module. If the module/compiler is absent, the method returns **`null`**.
- `getSystemDocumentationTool()` returns `DocumentationTool` (typically provided by the `jdk.javadoc` module), or **`null`** if unavailable.
- Although the package name is `javax.tools`, **it is not Java EE technology or a removed API**: it is the **actively maintained Java Compiler API** in the `java.compiler` module.

The strength of `JavaCompiler` is its ability to work with structured objects rather than just command strings:

| API | Benefit When Embedding the Compiler |
|---|---|
| `getStandardFileManager(...)` | Creates a file/source/class manager for compilation tasks; returns a `StandardJavaFileManager` that can be closed in try-with-resources. |
| `getTask(out, fileManager, diagnostics, options, classes, units)` | Creates a `CompilationTask`; `call()` executes compilation and returns success/failure. |
| `JavaFileObject` | Represents a source file or compilation output; can supply code from memory (without writing `.java` files to disk). |
| `DiagnosticCollector<JavaFileObject>` | Collects structured errors/warnings such as error kind, source, line, and column. |
| `JavaFileManager` | Controls where the compiler reads sources/libraries and writes classes; supports in-memory/virtual filesystems through a suitable custom implementation. |
| `DocumentationTool.getTask(...)` | Creates a documentation generation task with structured components/arguments. |

### 4.1. Compiling Code with the Structured API

~~~java
// Illustrative snippet: sourcePath and outputDir are existing Path instances.
JavaCompiler compiler = javax.tools.ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException("System compiler unavailable");
}

DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();

try (StandardJavaFileManager fileManager =
             compiler.getStandardFileManager(
                     diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

    Iterable<? extends JavaFileObject> units =
            fileManager.getJavaFileObjectsFromPaths(
                    java.util.List.of(sourcePath));

    Boolean success = compiler.getTask(
            null,
            fileManager,
            diagnostics,
            java.util.List.of("-d", outputDir.toString()),
            null,
            units
    ).call();

    if (!Boolean.TRUE.equals(success)) {
        for (Diagnostic<? extends JavaFileObject> d :
                diagnostics.getDiagnostics()) {
            System.err.println(d.getKind() + ": line "
                    + d.getLineNumber() + ": " + d.getMessage(Locale.ROOT));
        }
    }
}
~~~

This snippet requires the corresponding imports (`javax.tools.*`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets`, `java.util.Locale`) and two initialized `Path` variables; **it is not a standalone runnable program**. `getJavaFileObjectsFromPaths(List.of(path))` selects the overload accepting `Collection<? extends Path>`, which is the currently supported usage.

This approach is well suited when an application needs to display precise compile errors to users, store diagnostics, integrate with an IDE, or invoke the compiler repeatedly. `java.util.spi.ToolProvider.run` can capture text logs, but does not directly provide `Diagnostic` objects.

## 5. Compiling the Same File with Both APIs: Complete Java 17+ Program

The following example **has no external library dependencies** and only requires a JDK with `jdk.compiler`. The program creates a temporary directory, writes `Tiny.java`, and compiles it twice: once via the **command-line SPI**, and once via the **structured Compiler API**. Each run uses a separate output directory for easy comparison, and all temporary files are cleaned up after execution.

Create **`ToolProviderContrast.java`**:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;

public class ToolProviderContrast {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("jdk-tool-provider-");
        try {
            Path source = root.resolve("Tiny.java");
            Path spiOutput = Files.createDirectory(root.resolve("spi"));
            Path apiOutput = Files.createDirectory(root.resolve("api"));

            Files.writeString(source,
                    "public class Tiny {"
                    + " public static int answer() { return 42; }"
                    + " }",
                    StandardCharsets.UTF_8);

            // A. java.util.spi.ToolProvider: find the tool by name and
            // pass arguments just like invoking javac in a terminal.
            java.util.spi.ToolProvider tool =
                    java.util.spi.ToolProvider.findFirst("javac")
                            .orElseThrow(() -> new IllegalStateException(
                                    "javac tool provider unavailable"));

            StringWriter toolLog = new StringWriter();
            int exitCode = tool.run(
                    new PrintWriter(toolLog, true),
                    new PrintWriter(toolLog, true),
                    "-encoding", "UTF-8",
                    "-d", spiOutput.toString(),
                    source.toString());

            if (exitCode != 0) {
                throw new IllegalStateException(
                        "SPI javac failed: " + toolLog);
            }

            // B. javax.tools.ToolProvider: obtain JavaCompiler to create a task
            // with JavaFileObject and StandardJavaFileManager.
            JavaCompiler compiler =
                    javax.tools.ToolProvider.getSystemJavaCompiler();
            if (compiler == null) {
                throw new IllegalStateException(
                        "System JavaCompiler unavailable");
            }

            boolean success;
            try (StandardJavaFileManager fileManager =
                         compiler.getStandardFileManager(
                                 null, Locale.ROOT, StandardCharsets.UTF_8)) {

                Iterable<? extends JavaFileObject> units =
                        fileManager.getJavaFileObjectsFromPaths(
                                List.of(source));

                success = Boolean.TRUE.equals(
                        compiler.getTask(
                                null,
                                fileManager,
                                null,
                                List.of("-encoding", "UTF-8",
                                        "-d", apiOutput.toString()),
                                null,
                                units
                        ).call());
            }

            System.out.println("SPI tool name: " + tool.name());
            System.out.println("SPI exit code: " + exitCode);
            System.out.println("SPI class exists: "
                    + Files.isRegularFile(
                            spiOutput.resolve("Tiny.class")));
            System.out.println("Compiler API success: " + success);
            System.out.println("API class exists: "
                    + Files.isRegularFile(
                            apiOutput.resolve("Tiny.class")));

        } finally {
            // Delete only files inside the newly created temporary directory.
            try (var walk = Files.walk(root)) {
                for (Path path : walk
                        .sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

Compile and run on **Java 17+** from the directory containing the file:

~~~bash
javac ToolProviderContrast.java
java ToolProviderContrast
~~~

**Stdout verified with OpenJDK 24 (full JDK):**

~~~text
SPI tool name: javac
SPI exit code: 0
SPI class exists: true
Compiler API success: true
API class exists: true
~~~

**Exact step-by-step explanation:**

1. `findFirst("javac")` retrieves a **provider** with `name() == "javac"`. `run(...)` receives `-encoding`, `-d`, and the file path, just like invoking `javac` from the command line. A value of `0` is the exit code indicating success.
2. `getSystemJavaCompiler()` returns a **`JavaCompiler`**, then `getTask(...)` accepts `JavaFileObject` and `StandardJavaFileManager`, and `call()` indicates whether the compilation task succeeded.
3. Both produce `Tiny.class` in **two different directories**. Both solve the compilation problem, but with different interfaces and configuration levels. `ToolProviderContrast` only demonstrates compiling a small file in the test JDK; it does not prove that every provider named `"javac"` on every runtime has the same implementation.
4. The example uses `try-with-resources` to close the file manager and `Files.walk` to delete the temporary directory from child files up to the parent. It does not create source files in the current repository.
5. If run on a runtime image **without `jdk.compiler`**, `findFirst("javac")` may return no provider or `getSystemJavaCompiler()` may return `null`; the application must handle missing module/runtime requirements.

**Important note about output:** the program does not print the contents of `Tiny.java` or bytecode; the two `class exists: true` lines check for the actual output files. When the compiler reports errors, the SPI uses an exit code and log; the Compiler API can attach a `DiagnosticCollector` to surface structured errors.

## 6. Why Is `javax.tools.ToolProvider` Still Needed Alongside the New SPI?

Both APIs remain useful and **do not completely replace each other**:

**When you need a tool command:** a build/packaging application may want to create a JAR or runtime image. `java.util.spi.ToolProvider.findFirst("jar")` or `findFirst("jlink")` lets you invoke the provider by name with command-line options. `javax.tools.ToolProvider` does not offer factories named `getSystemJarTool()` or `getSystemJlinkTool()`.

~~~java
// Illustrative code: requires a "jar" provider in the runtime.
java.util.spi.ToolProvider jarTool =
        java.util.spi.ToolProvider.findFirst("jar")
                .orElseThrow(() -> new IllegalStateException(
                        "jar tool unavailable"));

// Actual jar arguments depend on the task.
// int exit = jarTool.run(outWriter, errWriter, "--create", "--file", ...);
~~~

**When you need deep compiler integration:** an IDE, build service, online editor, or framework needs to compile sources in memory, capture errors by line/column, and configure annotation processing, file managers, class output, classpath, and compiler options. `JavaCompiler.getTask(...)` and `javax.tools.DiagnosticCollector` are better suited than a text log from the `javac` command.

**When you just want to compile files like the command line:** both `ToolProvider.findFirst("javac")` and `JavaCompiler.run(...)` can do the job. Choose based on the level of control and output/error format the application needs, rather than claiming only one of them can run the compiler.

## 7. Java Modules, Provider Discovery, and JDK Versions

The relevant APIs live in different modules:

~~~text
java.base
  java.util.spi.ToolProvider       // API to invoke tools by name, Java 9+

java.compiler
  javax.tools.ToolProvider         // getSystemJavaCompiler() factory
  javax.tools.JavaCompiler         // CompilationTask, diagnostics
  javax.tools.JavaFileObject
  javax.tools.JavaFileManager

jdk.compiler
  system javac implementation      // must be present in the JDK/runtime image

jdk.javadoc
  system javadoc implementation

jdk.jartool
  jar provider

jdk.jlink
  jlink provider
~~~

For a **Java module** application using `JavaCompiler`, the minimal API dependency declaration is:

~~~java
// module-info.java, illustrative snippet:
module com.example.build {
    requires java.compiler;
}
~~~

`java.base` is always an implicit dependency. However, `requires java.compiler` **only guarantees access to the Compiler API interfaces**; it **does not guarantee that the runtime image contains the `jdk.compiler` implementation**. If the application module strictly requires the JDK compiler, it must be packaged/run in a runtime that includes `jdk.compiler`; in tightly controlled module environments you can add `requires jdk.compiler;` to express the JDK implementation dependency (at the cost of portability to runtimes lacking that module).

When using `jlink` to create a minimal runtime image, **check which modules are present**; if an application needs `javac` and the image omits `jdk.compiler`, neither provider lookup nor obtaining the system compiler will be available. New code should handle absence explicitly via `Optional.empty()` or `null`, rather than immediately calling `get()` or `getTask()`.

The fact that these APIs exist in JDK 17, 21, 24, 26... does not mean every CLI tool is registered in a custom runtime. `ToolProvider` is the common API, while individual providers depend on installed modules.

## 8. Differences in Error Reporting and Resources

### 8.1. Text Output vs. Structured Diagnostics

When calling `java.util.spi.ToolProvider.run(...)`, the returned output consists of two text streams (`out`, `err`) and an `int` status code. To display a compile error, an application can store the log, but it should not assume messages across all compiler versions share the exact same text format.

With `JavaCompiler`, use `DiagnosticCollector<JavaFileObject>`. A `Diagnostic` provides `getKind()`, `getSource()`, `getLineNumber()`, `getColumnNumber()`, and `getMessage(locale)` — convenient for IDEs to highlight error locations. The result of compiling via `getTask(...).call()` is a `Boolean`; check `Boolean.TRUE.equals(...)` for safe handling.

### 8.2. Classpath, File Manager, and In-Memory Compilation

`ToolProvider.run(...)` usually takes options like `-classpath` or `--class-path` as **strings**, matching command-line syntax. In contrast, `JavaCompiler` lets you work directly with `JavaFileObject` and file managers — convenient for dynamically generated sources, virtual environments, or in-memory compilation.

Note: certain shell/launcher features **must not be assumed** to work in embedded calls. For example:

- Do not pass VM options `-J...` to `javac` as if invoking the binary launcher; when embedded in the same JVM, JVM options must apply to the **JVM running the application**.
- Do not assume the shell will expand globs such as `lib/*` inside an argument string; specify the classpath explicitly or handle it with `JavaFileManager`.
- Use `--release` when compiling against the API of a specific Java version instead of setting only `-source`/`-target` without controlling boot/platform libraries.
- Close `StandardJavaFileManager` when finished and properly manage memory, source code, annotation processors, output paths, and file permissions according to application requirements.

### 8.3. Security and Execution Management

Embedding a tool does not make the processed source code safe. The compiler can execute **annotation processors**, read files/classpaths, and consume CPU/RAM; plugins, compiler extensions, or third-party providers can run code inside the JVM. If accepting untrusted source code from users, consider process/environment isolation, resource limits, and strict control over dependencies/processors. `ToolProvider` and `JavaCompiler` **are not sandboxes**.

There is no need to spawn a new Java process for every task just to use these APIs, but if strong isolation or an out-of-JVM timeout is required, an application may opt for a separate worker process architecture. That is an operational choice and does not alter the nature of the two APIs.

## 9. Common Mistakes to Avoid

**Mistake 1 — Importing the wrong class:**

~~~java
import javax.tools.ToolProvider;

// Wrong because this class does NOT have findFirst:
// ToolProvider.findFirst("javac");

// Correct for the imported type:
javax.tools.JavaCompiler compiler =
        ToolProvider.getSystemJavaCompiler();
~~~

Conversely, importing `java.util.spi.ToolProvider` and calling `getSystemJavaCompiler()` will fail to compile. When both are needed in the same file, the clearest approach is to **use fully qualified names**, as shown in `ToolProviderContrast.java`.

**Mistake 2 — Assuming `findFirst("javac")` always succeeds.** When an image lacks `jdk.compiler` or no matching provider exists, the result may be `Optional.empty()`. Check the result before calling `run`.

**Mistake 3 — Assuming `getSystemJavaCompiler()` is never `null`.** The method can return `null` when no system compiler is present; this commonly happens in a runtime image without the compiler module.

**Mistake 4 — Equating SPI `0` with task `true`.** `run` returns an `int` error code; `CompilationTask.call()` returns `Boolean`. Do not convert `int` to boolean using “nonzero is true” logic as in some other languages.

**Mistake 5 — Thinking `javax.tools.ToolProvider` cannot run the compiler like a CLI tool.** `JavaCompiler` extends `javax.tools.Tool`, which provides `run(...)` for command-line-style execution. The main advantage of `javax.tools` is its **more detailed API** such as `getTask`, not having only a single way to run.

**Mistake 6 — Using `ToolProvider.run` and trying to call `getTask()` on the provider.** `java.util.spi.ToolProvider` does not define `getTask()`. Obtain `JavaCompiler` via `javax.tools.ToolProvider` if you need tasks and diagnostics.

**Mistake 7 — Concatenating a long command string and passing it as one argument.** `run(..., String... args)` takes **each argument as a separate element**, such as `"-d", outDir, sourceFile`; do not pass `"javac -d out Tiny.java"` as a single string expecting the API to split it like a shell.

**Mistake 8 — Judging success solely from an empty log.** With `ToolProvider.run`, check the exit code; with `JavaCompiler`, check `call()` and inspect diagnostics. An empty log does not prove compilation produced valid output.

**Mistake 9 — Assuming both APIs guarantee no side effects.** Compilation and packaging can write files, read classpaths, and run plugin/annotation processor code. Choose explicit output directories, control inputs, and clean up resources.

**Mistake 10 — Writing new code against internal compiler paths.** For stable integration across modern JDKs, prefer **`java.util.spi.ToolProvider`**, **`javax.tools.JavaCompiler`**, and public interfaces; do not depend on internal implementation classes that are not part of the public API contract.

## 10. Self-Check Questions

**Question 1.** Do these two calls return the same type?

~~~java
var x = java.util.spi.ToolProvider.findFirst("javac");
var y = javax.tools.ToolProvider.getSystemJavaCompiler();
~~~

**Answer:** No. `x` has type `Optional<java.util.spi.ToolProvider>`, while `y` has type `javax.tools.JavaCompiler` (or `null` when no compiler is available).

**Question 2.** You need to invoke `jlink` with terminal-style arguments. Which API should you start with?

**Answer:** `java.util.spi.ToolProvider.findFirst("jlink")` if the runtime provides the `jlink` provider. `javax.tools.ToolProvider` has no `getSystemJlinkTool()`.

**Question 3.** You need to highlight the exact line and column of syntax errors in an IDE. Which API should you use?

**Answer:** `javax.tools.JavaCompiler.getTask(...)` with `DiagnosticCollector<JavaFileObject>` and `StandardJavaFileManager` or a custom file manager.

**Question 4.** `ToolProvider.run(...)` returns `1`, yet the log contains no word “error”. Did the task succeed?

**Answer:** No. By interface contract: **code `0` indicates success, and any non-zero code indicates an error** reported by the tool.

**Question 5.** You are on JDK 21 and `ToolProvider.findFirst("javac")` returns empty. Did Java 21 remove `ToolProvider`?

**Answer:** No. The interface has existed since Java 9 onward. Most likely the runtime image does not include `jdk.compiler` or the provider is not visible in the lookup environment.

**Question 6.** Is `javax.tools.ToolProvider` a “legacy” API that should be removed from new code because the Java 9 SPI exists?

**Answer:** No. `javax.tools.ToolProvider` and `JavaCompiler` remain public APIs suited for structured compilation and documentation generation. The similarly named SPI helps invoke tools using command-line arguments.

## Still-Applicable Reference Documentation

- [Java SE 26 — `java.util.spi.ToolProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ToolProvider.html): interface, `findFirst`, `name`, `run`, and return types.
- [Java SE 26 — `javax.tools.ToolProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ToolProvider.html): `getSystemJavaCompiler`, `getSystemDocumentationTool`, and conditions under which `null` may be returned.
- [Java SE 26 — `javax.tools.JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, `getStandardFileManager`, and diagnostics.
- [Java SE 26 — `javax.tools.StandardJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): working with `Path` and managing source/class files.
- [Java SE 26 — module `jdk.compiler`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/module-summary.html): provides `javac` via the ToolProvider SPI and `JavaCompiler`.
- [Java SE 26 — module `jdk.javadoc`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/module-summary.html): provides `javadoc` and `DocumentationTool`.
- [Java SE 26 — `javax.tools.Tool`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/Tool.html): `run(InputStream, OutputStream, OutputStream, String...)`.
- [Java SE 26 — `java.util.ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): mechanism for discovering service providers.
- [Java SE 26 — javac Tool Guide](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): command-line options, `--release`, and limitations when invoking embedded tools.

**Remember:** when you need to **locate a tool by name and run it with CLI arguments**, use `java.util.spi.ToolProvider`; when you need to **control a compiler/documentation task, file manager, and diagnostics via a Java API**, use `javax.tools.ToolProvider` to obtain `JavaCompiler` or `DocumentationTool`. Both paths are current APIs and must properly handle cases where a module or provider is unavailable.