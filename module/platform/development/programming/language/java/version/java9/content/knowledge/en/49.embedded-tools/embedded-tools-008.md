# Collecting Diagnostics and Closing Resources in Java 9+ Embedded Tools

## 1. Why Does Invoking Tools Inside the JVM Require Diagnostic and Resource Management?

A Java application may need to **compile Java sources, generate Javadoc documentation, or run a JDK tool programmatically**. For instance, an automated code generator checks sources before publishing; an internal portal builds API documentation from modules; an IDE/CI pipeline needs compile errors with source positions to display to users.

Java provides standard APIs for these needs:

- `javax.tools.JavaCompiler` to **compile** Java sources in-process.
- `javax.tools.DocumentationTool` to **run the Javadoc tool** in-process.
- `javax.tools.DiagnosticListener` / `DiagnosticCollector` to **collect errors, warnings, and notes** as structured data.
- `javax.tools.StandardJavaFileManager` / `JavaFileManager` to read sources, classpaths, and module paths and write outputs; associated streams, files, and resources must be properly managed.
- `java.util.spi.ToolProvider` (introduced in Java 9) for CLI-style tool invocation from code, capturing two text streams and an exit code.

A single compilation call may open source files, JAR files, read modules/classpaths, write `.class` files, and emit diagnostics. If you only check `true/false` and ignore diagnostics, users have no idea why compilation failed. If you fail to close the file manager or streams you created, long-running applications can hold onto file handles, caches, or temporary files longer than necessary.

```text
Java Application
  │
  ├─ prepare sources + classpath + output
  │
  ├─ JavaCompiler / DocumentationTool
  │     ├─ CompilationTask / DocumentationTask → true/false result
  │     ├─ DiagnosticListener              → ERROR / WARNING / NOTE / source position
  │     └─ JavaFileManager                  → open files, jars, modules, class output
  │
  ├─ inspect diagnostics, produce clear report
  └─ close file manager + streams, handle exceptions, and clean up temporary files
```

**Version scope:** the `javax.tools` Java Compiler API existed prior to Java 9; from Java 9 onward, it resides in the `java.compiler` module and integrates with the JDK module system. The `java.util.spi.ToolProvider` interface for invoking tools by name was added in Java 9. These APIs remain the supported approach in modern JDKs; this guide does not rely on deprecated tool class loaders or internal JDK APIs.

## 2. Distinguishing the Two Standard Tool Invocation Mechanisms

| Aspect | Structured Task API | Command-Style `ToolProvider` |
| --- | --- | --- |
| Entry point | `JavaCompiler.getTask(...)`, `DocumentationTool.getTask(...)` | `java.util.spi.ToolProvider.findFirst("javac"/"javadoc")` then `run(...)` |
| Inputs | `JavaFileObject`, `JavaFileManager`, options | CLI-like argument strings |
| Diagnostics | `DiagnosticListener` / `DiagnosticCollector`, location metadata | `PrintWriter`/`PrintStream` for text stdout and stderr |
| Result | `CompilationTask.call()` or `DocumentationTask.call()` returns `Boolean` | `run(...)` returns `int`, with `0` meaning success |
| File management | Application can own `StandardJavaFileManager` and close it with `try-with-resources` | Tool manages its internal run state; application manages streams and files it creates |
| Best suited for | IDEs, CI needing structured diagnostics, source/output management, documentation integration | Quickly running JDK tools by name while preserving CLI parity |

Two types share the name `ToolProvider`, with **different packages and meanings**:

- `javax.tools.ToolProvider`: static factory `getSystemJavaCompiler()`, `getSystemDocumentationTool()`.
- `java.util.spi.ToolProvider`: SPI interface with `findFirst(name)` and `run(...)`.

Do not import both by short name or mix up their calls. In the CLI section below, we use the **fully qualified name `java.util.spi.ToolProvider`**.

## 3. Diagnostic Types and What Can Be Read

A `Diagnostic<S extends JavaFileObject>` describes a message from a tool. Useful information:

| Field/API | Meaning |
| --- | --- |
| `getKind()` | Severity: `ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`, `OTHER`. |
| `getSource()` | Associated source object, **may be `null`**. |
| `getLineNumber()`, `getColumnNumber()` | Line/column as determined by the tool, **position may be unknown**. |
| `getStartPosition()`, `getEndPosition()`, `getPosition()` | Character offsets reported by the tool when available. |
| `getCode()` | Diagnostic key; **tool/implementation-dependent**, should not be hardcoded across all JDKs. |
| `getMessage(Locale)` | Human-readable message for a locale; treat as display text, not a stable test key. |

When a tool has no position, the API returns the constant `Diagnostic.NOPOS` (typically `-1`). **Never assume every diagnostic always has a line, column, and source**.

Source objects like `JavaFileObject` expose `toUri()` for displaying paths, though `getSource() == null` is valid for errors not tied to a source file. When presenting paths in web/UI contexts, consider masking absolute directories, account names, or internal directory structures.

For example, a UI layer can format safely:

```java
Diagnostic<? extends JavaFileObject> d = ...;  // Diagnostic obtained
String sourceName = d.getSource() == null
        ? "(no source)"
        : d.getSource().getName();
String line = d.getLineNumber() == Diagnostic.NOPOS
        ? "?"
        : Long.toString(d.getLineNumber());
String message = d.getMessage(Locale.ROOT);
```

This is an **illustrative code snippet**, not a standalone runnable class; it requires `import javax.tools.Diagnostic;`, `JavaFileObject`, and `java.util.Locale`. When displaying to users, separate warnings from errors and escape text when rendering HTML/JSON.

## 4. How Do `DiagnosticListener` and `DiagnosticCollector` Differ?

`DiagnosticListener<S>` is a single-method interface:

```java
void report(Diagnostic<? extends S> diagnostic);
```

The tool calls `report` to deliver messages to the listener. You can pass a lambda to process diagnostics immediately, such as forwarding events to a logger or error panel. Avoid letting `report` throw unexpected exceptions or perform slow/blocking work when thousands of errors occur.

`DiagnosticCollector<S>` is a built-in implementation of `DiagnosticListener`. It stores diagnostics in a list for later inspection:

```java
DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();
// Pass diagnostics to getTask(...) and (when appropriate) getStandardFileManager(...).
// After the task runs:
for (Diagnostic<? extends JavaFileObject> d : diagnostics.getDiagnostics()) {
    System.out.println(d.getKind() + ": " + d.getMessage(Locale.ROOT));
}
```

This is also an **illustrative excerpt**, requiring `javax.tools.*` and `java.util.Locale`; it is not a complete program.

**Usage rules:**

1. Create a **fresh collector for each independent task** so error reports from different runs do not mix.
2. Pass the collector to both `getTask` and `getStandardFileManager` when you want diagnostics from both the tool and the file manager.
3. Typically iterate `getDiagnostics()` **after `call()` completes**; do not mistake a collector for an automatic console logging stream.
4. Count `Diagnostic.Kind.ERROR` separately; warnings and notes are distinct categories.
5. `DiagnosticCollector` retains objects in memory; on large systems, consider capping collected entries or streaming directly via `DiagnosticListener` to avoid unbounded retention.
6. Do not assume every error/exception turns into a `Diagnostic`. `IOException`, `IllegalArgumentException`, or component errors may be thrown directly; other messages may still be written to the `Writer` stream.

If no listener is specified, the tool uses a default mechanism to format diagnostics. When structured data is needed, pass a listener explicitly.

## 5. Resource Management: Who Is Responsible for Closing?

`StandardJavaFileManager` extends `JavaFileManager` and `Closeable` / `AutoCloseable`; it is the most important resource to manage when embedding the compiler or Javadoc.

**Ownership rule:** whichever component **creates/obtains and manages a file manager** must close it when finished; if an API receives a caller-supplied manager, it should not close the caller's resource prematurely while the caller still needs it.

Simple pattern:

```java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException("JDK compiler not available");
}

DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();

try (StandardJavaFileManager manager =
             compiler.getStandardFileManager(
                     diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
    // Select source files, class output, options; call getTask(...).call().
}
// StandardJavaFileManager.close() is called whether the task succeeds or throws.
```

This is a **pattern snippet**, requiring `javax.tools.*`, `java.util.Locale`, and `java.nio.charset.StandardCharsets`; source and task variables are constructed inside `try` as needed.

Key distinctions to remember:

- **`JavaCompiler` / `DocumentationTool`** are tool objects, **not `AutoCloseable`**. Never call `compiler.close()`.
- `CompilationTask` / `DocumentationTask` are not closeable streams. Call `call()` to execute; each task is single-use.
- `StandardJavaFileManager.close()` releases resources it opened directly or indirectly, including associated file/archive handles. `flush()` only flushes buffered output and **is not equivalent to close**.
- `try-with-resources` ensures `close()` runs even on failure; an exception from `close()` becomes a suppressed exception if an earlier exception occurred in the block.
- `DiagnosticCollector` merely holds recorded data and has no `close()` method; keeping collectors in caches or static collections extends the lifetime of diagnostics and source references.
- If the **application itself opens** an `InputStream`, `OutputStream`, `Reader`, or `Writer` over a file/zip, the application itself must close them. Do not assume closing the file manager automatically closes **externally opened** streams.
- A standard `FileManager` supports reopening in certain scenarios per the API contract, but for cleanly scoped tasks, the easiest-to-reason-about pattern remains **scoping the manager inside a `try` block**, finishing the task, and closing it.
- Output `.class` files or Javadoc directories are **not deleted** by `close()`; a separate cleanup step is needed if they are temporary artifacts.

Server systems often also need **memory/disk limits** to avoid compiling hundreds of huge sources concurrently, execution timeouts at the orchestration layer, and strict control over temporary disk files.

## 6. Complete Java 17+ Example: Failing Compile, Collecting Diagnostics, Generating Javadoc, and Closing Resources

The program below demonstrates the full **embedded tools** lifecycle:

1. Obtain the compiler and Javadoc tool from the JDK.
2. Create Java source **with a syntax error**; compile and collect one error via `DiagnosticCollector`.
3. Fix the source; compile again with a new collector.
4. Generate HTML Javadoc from the valid source using `DocumentationTool` and its own file manager.
5. Use `try-with-resources` to close each `StandardJavaFileManager`, then delete the temporary working directory even if errors occur.

No database, network, external libraries, or user-supplied files are needed. JDK 17+ with the tool modules is sufficient.

Save as **`EmbeddedToolsDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.DocumentationTool;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;

public class EmbeddedToolsDemo {
    private static final String INVALID = """
            /** Example type. */
            public class Example {
                /** Returns an answer. @return answer */
                public int answer() { return ; }
            }
            """;
    private static final String VALID = INVALID.replace(
            "return ;", "return 42;");

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        DocumentationTool docs = ToolProvider.getSystemDocumentationTool();
        if (compiler == null || docs == null) {
            throw new IllegalStateException("Full JDK tools are required");
        }

        Path root = Files.createTempDirectory("embedded-tools-");
        try {
            Path source = root.resolve("Example.java");
            Path classes = Files.createDirectory(root.resolve("classes"));
            Path site = root.resolve("docs");

            Files.writeString(source, INVALID, StandardCharsets.UTF_8);
            compile(compiler, source, classes, "invalid");

            Files.writeString(source, VALID, StandardCharsets.UTF_8);
            compile(compiler, source, classes, "valid");

            DiagnosticCollector<JavaFileObject> docDiagnostics =
                    new DiagnosticCollector<>();
            try (StandardJavaFileManager manager =
                         docs.getStandardFileManager(
                                 docDiagnostics, Locale.ROOT,
                                 StandardCharsets.UTF_8)) {
                var sources = manager.getJavaFileObjectsFromPaths(
                        List.of(source));
                boolean ok = docs.getTask(
                        null, manager, docDiagnostics, null,
                        List.of("-quiet", "-d", site.toString()),
                        sources).call();
                System.out.println("javadoc successful: " + ok);
                System.out.println("javadoc index exists: " +
                        Files.exists(site.resolve("index.html")));
            }
        } finally {
            try (Stream<Path> paths = Files.walk(root)) {
                for (Path path : paths.sorted(Comparator.reverseOrder())
                                      .toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }

    private static void compile(
            JavaCompiler compiler, Path source, Path classes, String label)
            throws IOException {
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        try (StandardJavaFileManager manager =
                     compiler.getStandardFileManager(
                             diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            manager.setLocationFromPaths(
                    StandardLocation.CLASS_OUTPUT, List.of(classes));
            var sources = manager.getJavaFileObjectsFromPaths(
                    List.of(source));
            boolean ok = Boolean.TRUE.equals(
                    compiler.getTask(null, manager, diagnostics,
                            List.of("--release", "17"), null, sources).call());
            long errors = diagnostics.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();
            System.out.println(label + " successful: " + ok);
            System.out.println(label + " errors: " + errors);
        }
    }
}
```

In an empty directory containing the Java file:

```bash
javac --release 17 -encoding UTF-8 EmbeddedToolsDemo.java
java EmbeddedToolsDemo
```

**Exact stdout verified on OpenJDK 24**:

```text
invalid successful: false
invalid errors: 1
valid successful: true
valid errors: 0
javadoc successful: true
javadoc index exists: true
```

Output on other compiler versions may vary in the number or wording of certain diagnostics; the example is crafted to produce one clear error on the test JDK. In real applications, assert on `Kind`, positions, and task results rather than exact compiler error strings.

### Why Does This Example Run Without a Build Tool?

- `getSystemJavaCompiler()` and `getSystemDocumentationTool()` obtain tools from the JDK modules present. On a stripped runtime lacking `jdk.compiler` or `jdk.javadoc`, they may return `null`. The code checks before using them.
- `Files.writeString` creates a new source file in the temporary directory. There are two versions: `INVALID` has `return ;` in an `int`-returning method so compilation fails; `VALID` replaces it with `return 42;`.
- Each call to the `compile` helper uses a **fresh collector and fresh file manager**, so errors from the first run never leak into the second.
- `manager.getJavaFileObjectsFromPaths(...)` converts `Path` into `JavaFileObject` for `getTask`.
- `manager.setLocationFromPaths(StandardLocation.CLASS_OUTPUT, ...)` directs `.class` output independently of the working directory.
- `--release 17` compiles against Java 17 APIs and language rules on tools supporting that level. **Only set `--release` to versions supported by the running JDK tool.**
- `DocumentationTool.getTask(out, fileManager, diagnosticListener, docletClass, options, compilationUnits)` is called with `docletClass=null`, selecting the Standard Doclet. `-quiet` suppresses informational output and `-d` specifies the HTML documentation directory.
- `Files.exists(site.resolve("index.html"))` is only a minimal output check. In CI, verify page counts, links, and expected content if complete documentation output must be guaranteed.
- The `finally` block uses `Files.walk` and deletes from **child paths up to parent**. Collecting `paths.sorted(...).toList()` first avoids mutating directory contents while reading the stream; `try-with-resources` closes the traversal stream.

**Why not print all diagnostics?** Detailed text output varies by JDK/compiler and locale. The lesson illustrates **more stable, structured values**: `true/false` and the count of `Diagnostic.Kind.ERROR`. Real applications can use the collector to render line/column/path details as required.

## 7. Parsing Diagnostics to Build Useful Error Reports

A diagnostic can be modeled as:

```text
kind:   ERROR
source: Example.java
line:   4
column: compiler-dependent
code:   compiler-specific code
text:   message in the requested Locale
```

This is an **illustrative data representation**, not the fixed stdout of the program above. To turn it into formatted report lines:

```java
for (Diagnostic<? extends JavaFileObject> d : diagnostics.getDiagnostics()) {
    if (d.getKind() != Diagnostic.Kind.ERROR) {
        continue;
    }
    String file = d.getSource() == null
            ? "(no source)" : d.getSource().getName();
    String position = d.getLineNumber() == Diagnostic.NOPOS
            ? "unknown" : Long.toString(d.getLineNumber());
    System.out.printf("%s:%s: %s%n",
            file, position, d.getMessage(Locale.ROOT));
}
```

This snippet must be placed in a scope with a `diagnostics` variable and appropriate imports; it is **not standalone**. When handling untrusted inputs, paths and diagnostic text must be escaped or have internal paths stripped before displaying in a UI. Absolute paths can leak server/CI directory layouts.

When **real-time diagnostics** are needed instead of buffering a list:

```java
DiagnosticListener<JavaFileObject> listener = diagnostic -> {
    if (diagnostic.getKind() == Diagnostic.Kind.ERROR) {
        // Forward event to an appropriate logging/reporting layer.
        System.err.println(diagnostic.getMessage(Locale.ROOT));
    }
};
```

This snippet is not standalone and requires importing `DiagnosticListener` and `Locale`. In servers/IDEs, avoid blocking the compiler thread with slow I/O or throwing unchecked exceptions from a listener; if forwarding to a queue, enforce bounds and preserve task scope/ordering.

## 8. Distinguishing `call()` Failure from Tool Exceptions

In the API:

- `CompilationTask.call()` and `DocumentationTask.call()` are the main execution entry points. When compilation or doc generation fails normally, they can return `false` alongside diagnostics.
- However, invalid task options, broken file managers, exceptions thrown by custom components (annotation processors/doclets), or I/O failures can **throw exceptions**, rather than merely returning `false`.
- Therefore, **never equate “no `Diagnostic.Kind.ERROR`” with “guaranteed success”**. Inspect **the task return value, diagnostics, and any thrown exceptions**.
- `Boolean.TRUE.equals(task.call())` helps handle the return value safely without hiding exceptions. In the `compile` example, the method propagates `IOException` from file configuration/management as needed, while `main` declares `throws Exception` to keep the lesson concise.

Production error-handling structure:

```text
try (StandardJavaFileManager manager = ...) {
    create source units + configure output
    create task + invoke call()
    inspect Boolean result and DiagnosticCollector
} catch (IOException e) {
    report file access / manager close error
} catch (IllegalArgumentException e) {
    report invalid options / arguments
} catch (RuntimeException e) {
    identify component/provider failure, log safely, and handle
} finally {
    clean up temporary files created by the application
}
```

This is **workflow pseudocode**, not compilable Java code. Do not collapse all exceptions into a generic `"compilation failed"` string that discards stack traces needed by operations; at the same time, never expose raw internal paths or confidential source content to unauthorized users.

## 9. `flush`, `close`, and Reusing the File Manager

| Action | Meaning | When to Use |
| --- | --- | --- |
| `manager.flush()` | Flushes pending output buffers; **does not release all file handles**. | When you specifically need output visible while keeping the manager open for another task. |
| `manager.close()` | Releases resources opened directly/indirectly by the manager; may throw `IOException`. | When the usage scope ends, via `try-with-resources`. |
| `InputStream.close()`, `OutputStream.close()` | Closes streams opened by the application or a file object. | When reading/writing finishes; usually in a separate `try-with-resources`. |
| Deleting temp directories / output files | Reclaims persisted data on disk once no longer needed. | Controlled by the application; closing the manager does not delete artifacts. |
| `DiagnosticCollector.getDiagnostics()` | Reads collected messages; opens/closes no files. | After task execution, or per your reporting workflow. |

The API allows **reusing a `StandardJavaFileManager` across multiple tasks** to cache JAR/classpath metadata where appropriate. However, the manager holds state (locations, caches, output settings), so manage its lifetime carefully and avoid sharing it blindly across concurrent tasks.

How to choose:

- **Simple apps or strict per-run isolation:** create a manager per task as shown in the example and close it when the task ends. This easily avoids resource leaks and configuration bleed.
- **Build services handling repeated runs with stable classpaths:** consider reusing a manager to reduce JAR-reading overhead; maintain clear ownership, consistent configuration, measure the benefit, and close at scope end.
- **Tools/frameworks supplying their own manager:** check the ownership contract before closing; never close a manager that the framework continues using.

If `close()` throws while `call()` already threw an exception, Java's `try-with-resources` preserves the primary exception and attaches the close exception via `getSuppressed()`; remember to inspect suppressed exceptions when investigating elusive failures.

## 10. Embedding Javadoc: Capturing Diagnostics and Closing `StandardJavaFileManager`

`DocumentationTool` follows a similar pattern to the compiler, but doc generation adds **doclets** and its own options:

```java
DocumentationTool javadoc = ToolProvider.getSystemDocumentationTool();
if (javadoc == null) {
    throw new IllegalStateException("jdk.javadoc unavailable");
}
DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();

try (StandardJavaFileManager manager =
             javadoc.getStandardFileManager(
                     diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
    var sources = manager.getJavaFileObjectsFromPaths(
            List.of(Path.of("src/Example.java")));
    boolean ok = javadoc.getTask(
            null, manager, diagnostics, null,
            List.of("-d", "build/api-docs"), sources).call();
    // Use ok + diagnostics to evaluate the result.
}
```

This is an **illustrative excerpt**, requiring an existing `src/Example.java`, valid output directory/path, and imports. Passing `null` for `docletClass` selects the **Standard Doclet**; if a custom doclet class is supplied, it runs as Java code inside the documentation process.

Javadoc diagnostics can come from Java analysis, `doclint`, HTML generation, and custom doclets. `DiagnosticCollector` is the standard channel for collecting them, though you must still check `call()` and exceptions. When writing a **custom doclet** in `jdk.javadoc.doclet`, the tool provides `Reporter` for doclet code to emit notes/warnings/errors; that is the **doclet author's** role, whereas `DocumentationTool` is the **tool caller's** API.

Separate **closing the Javadoc API's file manager** from **reading/writing doclet outputs**: `index.html` and other files remain on disk after the manager closes; cleaning up temp files or publishing documentation is the application's responsibility.

## 11. When to Use `java.util.spi.ToolProvider.findFirst`?

If you only want to run a tool command like the CLI and capture its exit code and text output, the SPI API is more convenient:

```java
var tool = java.util.spi.ToolProvider.findFirst("javac")
        .orElseThrow(() ->
                new IllegalStateException("javac not available"));

var stdout = new java.io.StringWriter();
var stderr = new java.io.StringWriter();
var out = new java.io.PrintWriter(stdout);
var err = new java.io.PrintWriter(stderr);

int exit = tool.run(out, err,
        "--release", "17", "-d", "build/classes", "src/Example.java");
out.flush();
err.flush();

System.out.println("exit: " + exit);
System.out.println("stderr chars: " + stderr.getBuffer().length());
```

**This is an illustrative excerpt, not standalone**: it requires `src/Example.java`, a prepared `build/classes` path, and the JDK's `javac` provider. `StringWriter` buffers data in memory; for large outputs, direct output through an appropriate writer or cap buffer sizes, and close writers owned by the application when finished.

`run(...)` returns an **`int`**, where `0` means success and non-zero means a tool-specific error. However, **stdout/stderr are plain text strings** and do not automatically provide `Diagnostic.getLineNumber()` or `Diagnostic.getSource()`. If your application needs to map compiler errors to source locations for IDE highlighting, `JavaCompiler.getTask` with a collector is usually a better fit.

In modular JDKs:

- `javax.tools.ToolProvider.getSystemJavaCompiler()` finds the compiler from `jdk.compiler` if that module is present.
- `javax.tools.ToolProvider.getSystemDocumentationTool()` finds Javadoc from `jdk.javadoc` if that module is present.
- `java.util.spi.ToolProvider.findFirst("javac")` or `findFirst("javadoc")` discovers service providers by tool name.
- A custom runtime built with `jlink` may omit those tool modules; **never assume having a JVM implies having the compiler or Javadoc**.

Do not use `javax.tools.ToolProvider.getSystemToolClassLoader()`: that method has been **deprecated since Java 9**, and modern JDKs do not provide the legacy tool class loader that way.

## 12. Java 9+ Module and Deployment Notes

An application with `module-info.java` using compiler/documentation APIs must declare the API module:

```java
module my.embedded.tools {
    requires java.compiler;
}
```

`java.compiler` contains the `javax.tools` APIs. System implementations also require the **implementation providers** `jdk.compiler` for compilation and `jdk.javadoc` for Javadoc. Runtime images can be assembled with `jlink`; requiring `java.compiler` alone does not guarantee either tool is present at runtime.

For Java applications running on the classpath (as in the example), no `module-info.java` is needed. The example requires a **full JDK**, because a stripped runtime may lack the compiler or documentation tool. Check `ToolProvider.getSystemJavaCompiler()` and `getSystemDocumentationTool()` up front when starting the task, and report a clear error if either returns `null`.

When compiling for a different target version, `--release 17` restricts platform APIs and language features to Java 17 on supporting tools. Do not use `-source`/`-target` and assume the program uses only the target platform's APIs; `--release` is the right choice for verifying compatibility with a target Java runtime.

## 13. Safety, Performance, and Limits of Embedded Tools

**Good diagnostics and closing the file manager only address the I/O lifecycle.** Embedded tools can still consume CPU/RAM, run plugins, and process untrusted code. Current concerns:

1. **Control input sources.** The compiler parses code according to the Java language, yet annotation processors and build plugins can **execute Java code** during compilation. Javadoc can execute custom doclets. Never treat running the compiler or Javadoc in the same JVM as a safe sandbox for malicious sources or plugins.
2. **Restrict privileges and set limits.** For externally submitted code, consider an isolated service or process with restricted filesystem/network access, execution timeouts, CPU/memory caps, and concurrency limits. The `javax.tools` APIs **do not create a sandbox**.
3. **Disable annotation processing when unneeded.** On supporting compilers, pass `-proc:none` when you want to avoid running processors; note that other plugins and classpath/modulepath entries must still be controlled.
4. **Do not buffer unbounded diagnostics.** A compiler can emit huge numbers of diagnostics; `DiagnosticCollector` keeps all of them in RAM. Consider capping reported diagnostics, truncating logs, and limiting input size.
5. **Manage paths safely.** Do not let users arbitrarily set `-d` to sensitive directories; sanitize filenames/paths, use isolated temporary directories, and guard against path traversal and symlink races in multi-tenant environments.
6. **Prevent source leakage.** Diagnostics can reveal filenames, source fragments, and system paths. Enforce authorization checks, redact sensitive details, and avoid dumping raw compiler output to public logs.
7. **Ensure cleanup.** Close file managers and streams; remove temporary files appropriately; when persisting artifacts, move them to storage with clear retention policies.
8. **JDK versions and reproducibility.** Compiler/Javadoc versions may alter diagnostics, `doclint`, and HTML output; pin toolchains in CI and test key behaviors via `kind`, exit codes, and output files rather than character-by-character message text.

When multiple server requests invoke the compiler/Javadoc concurrently, **giving each request its own collector and manager** cleanly isolates state. Only reuse/cache managers when you thoroughly understand the provider's thread-safety and ownership contracts.

## 14. Common Errors and Troubleshooting

| Symptom / Misconception | Cause and Resolution |
| --- | --- |
| `ToolProvider.getSystemJavaCompiler() == null` | Runtime lacks `jdk.compiler` or a provider; run on a full JDK or include the module when building the runtime image. |
| `getSystemDocumentationTool() == null` | Missing `jdk.javadoc`; check the JDK/jlink image. |
| `false` returned with no visible errors | Forgot to pass a collector/listener to `getTask`, diagnostics went to another writer, or failure occurred via exception. |
| Second run's collector contains errors from the first run | Reused collector; create a fresh collector per independent task. |
| `getSource() == null` or line `-1` | Diagnostic has no associated source/position; display a safe placeholder instead of dereferencing blindly. |
| Cryptic path/classpath failures | Misconfigured file manager/locations, missing module path, or nonexistent input files; log non-sensitive configuration details. |
| `IOException` when closing file manager | I/O resource error; inspect suppressed exceptions and handle/log rather than ignoring. |
| JAR file cannot be deleted/moved while app is running | File manager/stream may still hold an open handle; verify `try-with-resources` and cache scopes. |
| Calling `flush()` and assuming all handles are released | `flush` is not `close`. |
| Task returns `true` but reports wrong source | Verify output files, artifact counts, class output location, and whether the right source version was compiled. |
| `DocumentationTool` succeeds but no HTML appears at expected path | Wrong `-d`, custom doclet does not emit HTML, or checking the wrong output directory. |
| `java.util.spi.ToolProvider.run(...)` produces no `Diagnostic` objects | CLI SPI returns an exit code and text; use `JavaCompiler`/`DocumentationTool` task APIs for structured diagnostics. |
| Compiler runs very slowly or uses excessive RAM | Too many sources/diagnostics, annotation processors, huge classpath, or excessive concurrency; limit inputs and profile. |
| Build passes on one JDK but fails on another | Unsupported `--release` or tool/provider changes; standardize the JDK and target release. |

### Operational Checklist

Before each embedded tool invocation, verify:

- Did you obtain a valid non-null provider (`getSystemJavaCompiler()` or `getSystemDocumentationTool()`)?
- Are source and output paths permitted? Are charset and `--release` specified explicitly?
- Is a fresh collector/listener passed to **both the task and the file manager** when needed?
- Did you invoke `call()` and check the result together with diagnostics and exceptions?
- Are `StandardJavaFileManager` and your own streams closed via `try-with-resources`?
- Are output/temp files handled under clear retention/deletion policies without leaking sensitive data?
- Are CPU/memory/disk/diagnostic limits enforced if the tool is triggered from a server API?

## 15. Self-Check Questions

**Scenario A.** A compile run returns `false` and the listener records an `ERROR` on line 4. What should the application display? **The failure status along with the error kind, source name if present, line/column if available, and UI-escaped message.** Never treat `-1` as a valid line number.

**Scenario B.** Is calling `compiler.getTask(null, null, ...)` without closing anything valid? **It can work**, though you do not explicitly own a manager to control its lifecycle. For proper resource management and multi-task workflows, create a scoped `StandardJavaFileManager` and close it with `try-with-resources`.

**Scenario C.** After `fileManager.flush()`, can we conclude the JAR file handle has been released? **No.** `close()` is the method that releases the manager's resources.

**Scenario D.** A custom Javadoc doclet throws an exception and the collector is empty. Did documentation generation succeed? **No.** Always check the `call()` result, exceptions, and output files; diagnostics do not cover every failure mode.

**Scenario E.** To run `javadoc` like a CLI command and capture only its exit code and stdout/stderr, must you write full `DocumentationTool` boilerplate? **Not necessarily.** You can use `java.util.spi.ToolProvider.findFirst("javadoc")` and `run` when the JDK provides the provider.

## Still-Valid Official Documentation

- Java SE 26 — [`javax.tools.JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, listeners, file managers, diagnostic collection examples.
- Java SE 26 — [`javax.tools.DocumentationTool`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DocumentationTool.html): embedding Javadoc, `getTask`, diagnostics, and file managers.
- Java SE 25/26 — [`StandardJavaFileManager`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html) and [`JavaFileManager`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaFileManager.html): resource management, `close`, and `flush`.
- Java SE 26 — [`Diagnostic`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/Diagnostic.html), [`DiagnosticCollector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DiagnosticCollector.html), [`DiagnosticListener`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DiagnosticListener.html).
- Java SE 25 — [`javax.tools.ToolProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html): compiler/Javadoc providers, deprecation of `getSystemToolClassLoader`.
- Java SE 25 — [`java.util.spi.ToolProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/ToolProvider.html): named tool SPI, `findFirst`, and `run`.
- Java SE 25 — [Module `jdk.javadoc`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.javadoc/module-summary.html): provider for the `javadoc` tool and doclet API.

**Remember:** when embedding JDK tools in an application, keep **task results, diagnostics, and resource lifecycles** clearly separated. Use `DiagnosticCollector` when structured errors are needed; use `try-with-resources` to close `StandardJavaFileManager`; check both `call()` and exceptions; clean up temporary files; and run only trusted, properly constrained sources, processors, and doclets. These principles remain applicable across modern JDKs.