# DiagnosticCollector and Error and Warning Information in the Java Compiler API

`javax.tools.DiagnosticCollector<S>` is a standard class of the Java Compiler API for **collecting errors, warnings, and diagnostic messages as structured data**. This API was introduced in Java 6 and remains supported and used on Java 17+.

When an application invokes the compiler via `JavaCompiler`, the result is not merely a terminal log string. Each `Diagnostic` can provide the message kind (`ERROR`, `WARNING`...), line/column location, source, diagnostic code, and message. This forms the foundation for building IDEs, online judges, Java source checkers, and CI reports.

**Core point:** `DiagnosticCollector` collects messages, whereas `CompilationTask.call()` determines the success or failure of the compilation run. Having warnings does not necessarily mean compilation failed; compilation failure can also relate to configuration or output issues not fully represented by a diagnostic on a source line.

## 1. Objectives

After this lesson, you should be able to:

1. Attach `DiagnosticCollector<JavaFileObject>` to `JavaCompiler.getTask(...)` and invoke `call()`.
2. Read `Diagnostic.Kind`, line/column, and message without assuming every diagnostic has a source location.
3. Distinguish `ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`, and `OTHER`.
4. Use `-Xlint` and `-Werror` intentionally; explain why the compilation outcome can differ from the error count.
5. Safely transform diagnostics into data for UI or CI without depending on exact message wording.
6. Use Java sources on disk or in memory, and manage `StandardJavaFileManager` and the compiler runtime.

## 2. Participating Components

```text
JavaFileObject (source file or in-memory source)
            |
            v
JavaCompiler -> CompilationTask.call() -> Boolean success
            |
            | report(Diagnostic)
            v
DiagnosticCollector<JavaFileObject>
            |
            v
getDiagnostics() -> List<Diagnostic<? extends JavaFileObject>>
            |
            +-- kind, code, message
            +-- source, line, column, start/end/position
            |
            v
Log / UI / Online Judge / CI Report
```

| Component | Role |
| --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Obtains the Java runtime's compiler. May return `null` if the runtime does not provide `jdk.compiler`. |
| `JavaCompiler` | API to compile sources from a Java program. |
| `JavaCompiler.CompilationTask` | Represents a compilation task; `call()` runs the task and returns a `Boolean` result. |
| `JavaFileObject` | Represents a source/class file, either a real file or an object holding in-memory source code. |
| `StandardJavaFileManager` | Reads sources, locates dependencies, and manages outputs; should be closed via `try-with-resources`. |
| `DiagnosticListener<S>` | Interface receiving notifications when the compiler calls `report(Diagnostic<? extends S>)`. |
| `DiagnosticCollector<S>` | Built-in listener that captures diagnostics into a list for later reading. |
| `Diagnostic<S>` | A structured error/warning notification. |

The Compiler API interfaces belong to the standard `java.compiler` module. The system compiler is provided via the `jdk.compiler` module in common JDK distributions. When using a minimal runtime image, check `getSystemJavaCompiler() != null` before calling other methods.

### Basic Invocation Flow

```java
// Illustrative API snippet, not a standalone program:
// compiler and compilationUnits must be initialized/checked beforehand.
DiagnosticCollector<JavaFileObject> collector = new DiagnosticCollector<>();

try (StandardJavaFileManager manager =
             compiler.getStandardFileManager(collector, null, null)) {
    JavaCompiler.CompilationTask task = compiler.getTask(
            null,              // Writer for other output (if any)
            manager,           // JavaFileManager
            collector,         // listener receiving diagnostics
            null,              // list of compiler options
            null,              // class names for annotation processing
            compilationUnits); // JavaFileObjects to compile

    Boolean success = task.call();
    for (Diagnostic<? extends JavaFileObject> d
            : collector.getDiagnostics()) {
        // Convert d into a report.
    }
}
```

The same collector can be passed to both `getStandardFileManager` and `getTask`. Some file manager and compiler messages will be routed to the listener. **There is no guarantee that every issue produces a `Diagnostic`:** some messages may still be written to the `Writer` or default output, and severe failures can raise exceptions.

## 3. `Diagnostic.Kind`: Errors, Warnings, and Notes

| Kind | Meaning |
| --- | --- |
| `ERROR` | Error preventing the compiler from completing normally, such as assigning a string to an `int` variable. |
| `WARNING` | Warning that does not necessarily prevent compilation from succeeding. |
| `MANDATORY_WARNING` | Warning that the tool is required to report in cases mandated by the specification. |
| `NOTE` | Supplementary notice, typically to explain or provide context. |
| `OTHER` | Diagnostic not belonging to the categories above. |

Both warning categories should be handled when collecting statistics:

```java
// Illustrative expression snippet; variable d has type Diagnostic<?>.
boolean isWarning = d.getKind() == Diagnostic.Kind.WARNING
        || d.getKind() == Diagnostic.Kind.MANDATORY_WARNING;
```

An ordinary `WARNING` allows the compilation task to finish, so `success=true` can still occur alongside warnings. However, the `javac` `-Werror` option can cause warnings to fail compilation. Therefore, do not replace `task.call()` with `errorCount == 0`.

## 4. Extracting Information from Each `Diagnostic`

| API | Meaning and limitations |
| --- | --- |
| `getKind()` | Classifies the diagnostic, used to determine severity. |
| `getSource()` | Source object; may be `null` if the message is not tied to a file. |
| `getLineNumber()` | **1-based** line number, or `Diagnostic.NOPOS` when no position is available. |
| `getColumnNumber()` | **1-based** column number, or `Diagnostic.NOPOS`. |
| `getPosition()` | Character offset from the start of the source, **0-based**; may be `NOPOS`. |
| `getStartPosition()` | Start offset of the region related to the error; may be `NOPOS`. |
| `getEndPosition()` | End offset of the region related to the error; may be `NOPOS`. |
| `getCode()` | Implementation-dependent diagnostic code; may be `null` and should not be treated as a universal identifier. |
| `getMessage(Locale)` | Message in the requested locale; wording depends on compiler/version/locale. |

`Diagnostic.NOPOS` represents an unknown position (typically `-1`). Do not check `line == 0` to detect "no line": in this API, valid line/column numbers start at **1**. Do not treat source character offsets as UTF-8 byte offsets or apply positions to source text modified since compilation.

### Safe Location Helper

This is an **illustrative method** that can be placed in a class after importing `javax.tools.Diagnostic` and `javax.tools.JavaFileObject`:

```java
static String location(Diagnostic<? extends JavaFileObject> d) {
    String sourceName = (d.getSource() == null)
            ? "<no-source>"
            : d.getSource().getName();

    if (d.getLineNumber() == Diagnostic.NOPOS) {
        return sourceName;
    }
    if (d.getColumnNumber() == Diagnostic.NOPOS) {
        return sourceName + ":" + d.getLineNumber();
    }
    return sourceName + ":" + d.getLineNumber()
            + ":" + d.getColumnNumber();
}
```

Do not call `d.getSource().toUri()` before checking `getSource()!=null`. For compiler configuration errors or warnings not tied to a file, display a global message and omit position info rather than fabricating a dummy line number.

## 5. Complete Example: Collecting `ERROR`s from In-Memory Source

The Java 17+ example below compiles a `Broken` class that *intentionally contains a data-type error*. The `CollectDiagnosticsDemo` program itself is valid and runs normally; only the source processed by the compiler inside the program has the error.

Create the file **`CollectDiagnosticsDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;
import javax.tools.*;

public final class CollectDiagnosticsDemo {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler unavailable");
        }

        String source = "class Broken {\n"
                + "    int count = \"wrong\";\n"
                + "}\n";

        JavaFileObject unit = new SimpleJavaFileObject(
                URI.create("string:///Broken.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignoreEncodingErrors) {
                return source;
            }
        };

        DiagnosticCollector<JavaFileObject> collector =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager files =
                     compiler.getStandardFileManager(
                             collector, Locale.ENGLISH,
                             StandardCharsets.UTF_8)) {

            Boolean success = compiler.getTask(
                    null,
                    files,
                    collector,
                    List.of("-proc:none"),
                    null,
                    List.of(unit)).call();

            System.out.println("compiled=" + success);

            long errors = collector.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();
            System.out.println("errors=" + errors);

            for (Diagnostic<? extends JavaFileObject> d
                    : collector.getDiagnostics()) {
                System.out.println(d.getKind()
                        + " line=" + d.getLineNumber());
            }
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 CollectDiagnosticsDemo.java
java CollectDiagnosticsDemo
```

**Stdout verified on JDK 24:**

```text
compiled=false
errors=1
ERROR line=2
```

**Step-by-step explanation:**

1. `SimpleJavaFileObject` describes the source under URI `string:///Broken.java` with `Kind.SOURCE`. `getCharContent` returns the source string to check.
2. `String source` has three lines, with line 2 assigning `"wrong"` to `int count`; the compiler detects the type mismatch.
3. `DiagnosticCollector<JavaFileObject>` receives the error via `DiagnosticListener`.
4. `-proc:none` disables annotation processing during this test compilation.
5. `call()` returns `false` and the collector holds one `ERROR` diagnostic at line 2.
6. The program prints kind/line instead of verbatim `getMessage()` because detailed message wording is not guaranteed to be identical across JDK versions.

The example does not produce `Broken.class` because the compilation task for `Broken` failed. The earlier `javac` command only compiled the valid demo program.

## 6. Complete Example: Collecting `WARNING`s Even When Compilation Succeeds

The following code intentionally uses a raw generic type so the compiler emits a warning when `-Xlint:rawtypes` is enabled. This is a **scenario for detecting usage that needs improvement**, not a recommendation to write raw generic code.

Create the file **`WarningDiagnosticsDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import javax.tools.*;

public final class WarningDiagnosticsDemo {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler unavailable");
        }

        String source = "import java.util.*;\n"
                + "public class RawExample {\n"
                + "    List names = new ArrayList<String>();\n"
                + "}\n";

        JavaFileObject unit = new SimpleJavaFileObject(
                URI.create("string:///RawExample.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignoreEncodingErrors) {
                return source;
            }
        };

        Path output = Files.createTempDirectory("diag-class-output-");
        try {
            DiagnosticCollector<JavaFileObject> collector =
                    new DiagnosticCollector<>();

            try (StandardJavaFileManager files =
                         compiler.getStandardFileManager(
                                 collector, Locale.ENGLISH,
                                 StandardCharsets.UTF_8)) {

                Boolean success = compiler.getTask(
                        null,
                        files,
                        collector,
                        List.of("-proc:none", "-Xlint:rawtypes",
                                "-d", output.toString()),
                        null,
                        List.of(unit)).call();

                boolean hasWarning = collector.getDiagnostics().stream()
                        .anyMatch(d ->
                                d.getKind() == Diagnostic.Kind.WARNING
                                || d.getKind() == Diagnostic.Kind.MANDATORY_WARNING);

                System.out.println("compiled=" + success);
                System.out.println("hasWarning=" + hasWarning);
            }
        } finally {
            try (var paths = Files.walk(output)) {
                for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(p);
                }
            }
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 WarningDiagnosticsDemo.java
java WarningDiagnosticsDemo
```

**Stdout verified on JDK 24:**

```text
compiled=true
hasWarning=true
```

Reason: `RawExample` is valid source so `call()` returns `true`, yet `List names` uses a raw type so the collector receives a warning when `-Xlint:rawtypes` is enabled. Class output is generated in a temporary directory and deleted in `finally`. The example deliberately does not assert exact warning counts or messages, as wording and counts can vary across compilers.

## 7. Current Options Affecting Errors and Warnings

| `javac` Option | Meaning |
| --- | --- |
| `-Xlint:rawtypes` | Warns on raw type usage. |
| `-Xlint:unchecked` | Warns on unchecked generic operations. |
| `-Xlint:deprecation` | Warns on access to APIs marked deprecated. |
| `-Xlint:all` | Enables lint categories per compiler implementation. |
| `-Werror` | Instructs the compiler to treat warnings as failure reasons. |
| `-Xdiags:verbose` | Requests more detailed diagnostic information from `javac`. |
| `--release 17` | Compiles against a supported Java release level and the public APIs of that target release. |
| `-proc:none` | Disables annotation processing in the compilation task. |
| `-d <path>` | Specifies the directory for output class files. |

When passed to `JavaCompiler.getTask`, options are an `Iterable<String>`, for example:

```java
// Illustrative snippet in a program that already has outputDirectory:
List<String> options = List.of(
        "--release", "17",
        "-Xlint:unchecked",
        "-Xlint:deprecation",
        "-d", outputDirectory.toString());
```

If `-Werror` is enabled, the compilation task can return `false` due to warnings even when the code contains no syntax or type errors. Therefore, build verification logic must inspect the result of `call()` and analyze diagnostics separately. Pinning the JDK toolchain in CI can prevent warning fluctuations when upgrading compilers.

Do not attempt to parse stdout/stderr text to count `ERROR`/`WARNING`. Message text varies by compiler/locale; `Kind` is provided by the API specifically for that classification.

## 8. Using the Diagnostics List Safely

`DiagnosticCollector.getDiagnostics()` returns a **list view** of the collected diagnostics. To take a snapshot after the compiler finishes:

```java
// Integration snippet, assuming compiler/fileManager/options/units exist.
DiagnosticCollector<JavaFileObject> collector = new DiagnosticCollector<>();
Boolean success = compiler.getTask(
        null, fileManager, collector, options, null, units).call();

List<Diagnostic<? extends JavaFileObject>> snapshot =
        List.copyOf(collector.getDiagnostics());
```

This is not a standalone program; it illustrates capturing a snapshot of the list. Do not reuse the same collector indefinitely across multiple compilation tasks unless you want old messages mixed with new ones. The easy-to-manage pattern is **one collector per task**.

If you only want to process each message as soon as it is reported without storing a list, implement `DiagnosticListener<JavaFileObject>` directly:

```java
// Illustrative snippet, requires importing javax.tools.* and java.util.Locale.
DiagnosticListener<JavaFileObject> listener = diagnostic -> {
    if (diagnostic.getKind() == Diagnostic.Kind.ERROR) {
        System.err.println(diagnostic.getMessage(Locale.ENGLISH));
    }
};
```

`DiagnosticCollector` is itself an implementation of this listener interface. Choose based on your needs: a collector is convenient for reporting after the task completes; a custom listener is convenient for forwarding events directly into logging or another pipeline.

### Do Not Treat Messages as a Stable API

`getMessage(Locale.ENGLISH)` returns a human-readable message, but the wording can change between JDK releases. `getCode()` is also implementation-dependent and may be `null`. For UIs or JSON APIs, store separate fields such as:

```json
{
  "kind": "ERROR",
  "source": "Broken.java",
  "line": 2,
  "column": null,
  "code": null,
  "message": "Human-readable compiler explanation"
}
```

This is a **payload model**, not verified actual output: column/code/message are shown in illustrative form. When returning a real payload, use `getColumnNumber()` if a position exists; replace `Diagnostic.NOPOS` with `null` or a representation of missing position consistent with your API.

### Sources Are Not Always Files on Disk

A `JavaFileObject` can be a real file, an archive entry, or in-memory data. `getSource().toUri()` may therefore have a scheme other than `file`. For paths displayed in a UI, normalize URIs in a controlled way and avoid assuming every source is a path on the user's machine.

## 9. Compiling Java Sources on Disk

For applications working with real source files, `StandardJavaFileManager` provides a way to create units from `Path`. The following is a **code fragment to place inside a program that has `manager`**, not a standalone example:

```java
Iterable<? extends JavaFileObject> units =
        manager.getJavaFileObjectsFromPaths(
                List.of(Path.of("src", "Example.java")));
```

Pass `units` into `getTask(...)`. Configure the classpath/module path, output directory, encoding, and `--release` according to the project. For modular applications, the compiler may need `--module-path` or `--module-source-path`. Do not assume the tool automatically understands your build system's dependencies.

When building an IDE or build tool, use `Diagnostic` to locate issues and `JavaCompiler` to run tasks; `JavaFileManager` can be customized via forwarding wrappers if sources/outputs need to be read/written in another environment. For standard tasks, `StandardJavaFileManager` is a suitable and maintainable choice.

## 10. Distinguishing Diagnostics, Exceptions, and Safety

- **Compilation failure**: `call()` may return `false`. Inspect `ERROR`s and additional messages, but do not assume every cause is represented as a diagnostic with a source line.
- **Invalid options**: `JavaCompiler.getTask` may throw `IllegalArgumentException`. This is an API configuration error that should be caught and reported separately, not replaced by counting diagnostics.
- **File manager or plugin failure**: may raise exceptions. Inspect the stack trace/cause, close resources, and never swallow errors silently.
- **Untrusted source code**: the Compiler API does not provide a sandbox on its own. `-proc:none` disables annotation processing, yet an untrusted compilation environment still needs appropriate isolation and resource limits.
- **Reusability**: each `CompilationTask` represents a single compilation; to run again, create a new task. A file manager can be reused for sequential compilations with a managed lifecycle, but each task should have its own collector to separate reports.
- **Unicode data**: a diagnostic's character offset is not a byte offset; modifying source text also invalidates earlier positions. Use the exact source version that the compiler checked.

## 11. Common Pitfalls

| Issue | Cause and fix |
| --- | --- |
| `getSystemJavaCompiler()` returns `null` | The runtime lacks a system compiler. Use a JDK or runtime image containing `jdk.compiler` and check for `null` before using. |
| No errors appear in collector | Forgot to pass the listener to `getTask`, reading the wrong collector, or the issue appeared through `Writer`/exception. |
| Calling `getSource().toUri()` throws NPE | Diagnostic is not tied to a source; check `getSource()!=null` before retrieving its name or URI. |
| Line/column has value `-1` | That is `Diagnostic.NOPOS`; present it as an unknown location. |
| Warnings do not appear | Appropriate `-Xlint` group not enabled, or source produces no warnings; check compiler options. |
| Warnings exist yet `success=true` | Warnings normally do not prevent task completion. Use `-Werror` if your team wants warnings to fail the build. |
| `success=false` yet no matching `ERROR` counted | Check options like `-Werror`, `Writer`, exceptions, and environment errors; do not infer success from error count alone. |
| Tests fail after JDK upgrade | Asserting verbatim `getMessage()` or a fixed warning count; switch to checking kind, position, and outcomes in a controlled environment. |
| Diagnostics from previous run mix into the next | Collector was reused; create a fresh one per task. |
| Compiler writes files to unexpected directory | `-d` not configured; pick an explicit output directory and clean artifacts after tests. |
| UI points to wrong position | Using byte offsets or source newer than what was compiled; keep the matching source version and check `NOPOS`. |

## 12. Checklist When Integrating the Compiler API

1. **Environment:** verify compiler availability and appropriate JDK version.
2. **Sources:** prepare `JavaFileObject`s with correct content, URI, and encoding.
3. **Listener:** supply `DiagnosticCollector<JavaFileObject>` to the task and to the file manager where appropriate.
4. **Options:** set `-Xlint`, `--release`, `-d`, and classpath/module path matching your target.
5. **Execution:** invoke `CompilationTask.call()` once per task.
6. **Reporting:** retrieve diagnostics; count `ERROR`s and both `WARNING` kinds while tracking `success` separately.
7. **Positions:** check `getSource()==null` and `Diagnostic.NOPOS` before linking back to source code.
8. **Messages:** use `getMessage(Locale)` for human readers; avoid depending on exact text/code.
9. **Lifecycle:** close the file manager, isolate collectors across compilations, and clean up temporary outputs.
10. **QA:** test valid source, source with errors, source with warnings, and a compiler-less runtime if the product must support it.

## 13. Knowledge Self-Check

**Question 1.** Does `DiagnosticCollector` run the compiler itself?

**Answer:** No. It implements `DiagnosticListener` to record messages. The application must create a `JavaCompiler.CompilationTask` and call `call()`.

**Question 2.** Why can `compiled=true` occur alongside warnings?

**Answer:** `WARNING` and `MANDATORY_WARNING` normally do not cause a compilation task to fail. Compiler policies such as `-Werror` can change the outcome.

**Question 3.** What must you check before reading the file name and line number?

**Answer:** `getSource()` may be `null`; `getLineNumber()` and `getColumnNumber()` may equal `Diagnostic.NOPOS`. Do not fabricate a fake position when data is missing.

**Question 4.** Why shouldn't `getMessage(Locale)` strings be used as fixed assertions in tests?

**Answer:** Messages depend on compiler, JDK, and locale. `Diagnostic.Kind` and the result of `call()` are more suitable structured inputs.

**Question 5.** When should you write a custom `DiagnosticListener`?

**Answer:** When you need to process each diagnostic in real time, such as sending it to a logging pipeline; if you need a list to inspect after compilation, `DiagnosticCollector` is more convenient.

## Current Official Sources

- [DiagnosticCollector — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DiagnosticCollector.html)
- [Diagnostic — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/Diagnostic.html)
- [JavaCompiler — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html)
- [ToolProvider — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html)
- [javac Command — Java SE 25 Tool Reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)

**Key takeaway:** `DiagnosticCollector` gathers compilation notifications into structured data; `CompilationTask.call()` provides the task result. For accurate reporting, handle `Kind`, source, line/column, and `NOPOS`, while avoiding dependence on diagnostic wording that varies across compilers.
