# Error Diagnostics by Filename, Line, and Column During In-Memory Java Compilation

When an application generates or receives Java source code as a `String`, it can still compile it and return errors in the form **source file → line → column**, just like developer tooling or an automated grading system. The Java Compiler API (`javax.tools`) provides this capability through `JavaFileObject`, `JavaCompiler`, `DiagnosticCollector`, and `Diagnostic`. The core APIs have existed since Java 6 and **remain current in Java 17+ and modern JDKs**.

The most important detail: **an in-memory source still needs an accurate logical filename/URI**. If you create a `JavaFileObject` with a proper URI, each `Diagnostic` can pinpoint the virtual file, line, and column of an error, even when there is no `.java` file on disk at all.

## 1. Objectives

After this lesson, you will be able to:

1. Create `JavaFileObject` instances from a `String` and attach `string:///...` URIs representing valid Java filenames.
2. Run `JavaCompiler.CompilationTask` and capture errors via `DiagnosticCollector<JavaFileObject>`.
3. Safely extract `getSource()`, `getLineNumber()`, `getColumnNumber()`, `getKind()`, `getCode()`, and `getMessage(Locale)`.
4. Distinguish **1-based line/column** coordinates from **0-based character offsets**, and handle `Diagnostic.NOPOS`.
5. Produce deterministic reports across multiple in-memory sources, attribute each error to the right filename, and convert positions to suitable UI coordinates.
6. Understand the boundary of "in-memory compilation": **in-memory source does not automatically mean in-memory bytecode output**.

## 2. Flow from Virtual Source to Positional Errors

```text
Editor / API request / Java source String
          |
          v
JavaFileObject(URI="string:///demo/Alpha.java", Kind.SOURCE)
          |
          +---- JavaFileObject("string:///demo/Beta.java")
          |
          v
JavaCompiler.getTask(..., DiagnosticCollector, ..., compilationUnits)
          |
          v
CompilationTask.call()    ---> true / false (compilation status)
          |
          v
DiagnosticCollector.getDiagnostics()
          |
          +-- ERROR  demo/Alpha.java : 3 : 17
          +-- ERROR  demo/Beta.java  : 3 : 19
          |
          v
CLI / IDE / JSON API / grader / CI
```

Table of APIs to understand:

| API | Role |
| --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Obtains the system compiler; may return `null` if the runtime image lacks a compiler. |
| `JavaCompiler` | Standard API for creating compilation tasks inside a Java program. |
| `JavaCompiler.CompilationTask.call()` | Executes compilation and returns a `Boolean` for success/failure. |
| `JavaFileObject` | Represents a Java source or class output without requiring a physical file. |
| `SimpleJavaFileObject` | Simple base class for representing source from a URI and string content. |
| `DiagnosticCollector<JavaFileObject>` | Built-in `DiagnosticListener`; stores emitted diagnostics for later processing. |
| `Diagnostic<? extends JavaFileObject>` | A single error/warning containing message kind, source, position, and message text. |
| `StandardJavaFileManager` | Manages files/dependencies/outputs for the compiler; its lifecycle must be managed and closed when done. |

There are two separate outputs: `task.call()` gives **the task result**, while the collector gives **the list of diagnostic records**. For instance, warnings can appear even when `call()` returns `true`. Never replace the compilation status check with `errorCount == 0`.

## 3. Assigning the Right Virtual Filename to In-Memory Source

A public class `demo.Alpha` is normally compiled with filename `Alpha.java` and `package demo;`. When there is no file on disk, we still need a URI representing that logical path.

```java
static final class Source extends SimpleJavaFileObject {
    private final String content;

    Source(String binaryName, String content) {
        super(URI.create("string:///" + binaryName.replace('.', '/')
                + Kind.SOURCE.extension), Kind.SOURCE);
        this.content = content;
    }

    @Override
    public CharSequence getCharContent(boolean ignoreEncodingErrors) {
        return content;
    }
}
```

This is a **component class snippet**, used in full in the Section 5 example. The constructor takes a binary name such as `demo.Alpha` and builds the URI `string:///demo/Alpha.java`. `Kind.SOURCE.extension` is the `.java` suffix, avoiding hard-coding the extension.

**Why do URIs matter?**

- `JavaFileObject.toUri()` serves as the logical identity for the source; `Diagnostic.getSource()` points back to this exact object.
- With `string:///demo/Alpha.java`, we can map back to the filename `demo/Alpha.java` in the UI.
- The virtual file path must match the **package and public class name** so the compiler does not emit unexpected filename/class-name errors.
- Use URIs that are **stable and unique per source** within a task; creating multiple sources with the same name can cause collisions or confuse diagnostic attribution.
- The `string` scheme is an example convention marking virtual data; it does not represent a real file or a path that must exist on the filesystem.
- When accepting class names/filenames from users, **validate** inputs and construct URIs in a controlled way; avoid passing arbitrary strings directly that could cause fake paths, traversal, invalid URI characters, or collisions with other sources.

`SimpleJavaFileObject` does not supply string source content by default, so a subclass must override `getCharContent(...)`. These standard APIs continue to be used on Java 17+. On JDK 23+, `SimpleJavaFileObject.forSource(URI, String)` can also create a source object directly, removing the need for a subclass if the application targets only that JDK or newer. To keep the example runnable on Java 17+, we use the subclass approach.

### A Diagnostic Name Is Not Automatically a Physical File Path

If `source.toUri()` is `string:///demo/Alpha.java`, the value of `source.getName()` or the path derived from the URI is **the logical name of a virtual source**. Do not attempt to read `demo/Alpha.java` from disk merely because a diagnostic reports that name.

If a product uses custom display names (such as a `Main.java` editor tab or uploaded filename), maintain a mapping from **source URI** to the **validated client name** for the duration of the task. Avoid exposing internal URIs or unintended system paths.

## 4. Key Fields of `Diagnostic`

| Method | Result and convention |
| --- | --- |
| `getKind()` | `ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`, `OTHER`. |
| `getSource()` | Returns the source object attached to the diagnostic, or `null` if not associated with a file. |
| `getLineNumber()` | **1-based** line number; `Diagnostic.NOPOS` if unknown. |
| `getColumnNumber()` | **1-based** column number; `Diagnostic.NOPOS` if unknown. |
| `getPosition()` | **0-based** character offset of the error position; `Diagnostic.NOPOS` if unavailable. |
| `getStartPosition()` | Start offset of the relevant span; may be `NOPOS`. |
| `getEndPosition()` | End offset of the relevant span; may be `NOPOS`. |
| `getCode()` | Compiler-supplied diagnostic code; may be `null` and is implementation-dependent. |
| `getMessage(Locale)` | Human-readable message; depends on compiler/JDK/locale. |

Line and column numbers are **1-based**, whereas source character offsets are **0-based**. `Diagnostic.NOPOS` indicates no position is available, typically having the value `-1`. `Diagnostic.getSource()` **can be `null`** for configuration errors, option errors, or issues not tied to a specific source unit.

In the `Diagnostic` interface, if `getPosition() == NOPOS`, the line, column, start, and end methods also return `NOPOS`. Never assume line 1/column 1 when no position is reported.

### Filename, Line, and Column: Safe Processing Order

1. Read `Diagnostic.getSource()`. If `null`, place it under "messages without a file" and do not dereference the source.
2. If a source is present, retrieve `toUri()` or `getName()`. Convert the URI to a display name only according to product rules.
3. Check `getLineNumber() == Diagnostic.NOPOS`; if a line number exists, check the column number as well.
4. When serializing to JSON, use `null` or omit the field for missing positions; do not emit `-1` as a valid line number.
5. Use `getKind()` to classify severity and `getMessage(locale)` to explain the issue to users.

## 5. Complete Program: Two In-Memory Source Files, Two Located Errors

The example below intentionally creates independent errors in two classes, `demo.Alpha` and `demo.Beta`. Neither **exists on disk**. The program holds both sources, invokes the compiler, and prints the **virtual filename, line, and column** of each `ERROR`.

Create file **`InMemoryLocationDemo.java`** (Java 17+):

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import javax.tools.*;

public final class InMemoryLocationDemo {
    private static final class Source extends SimpleJavaFileObject {
        private final String content;

        Source(String binaryName, String content) {
            super(URI.create("string:///" + binaryName.replace('.', '/')
                    + Kind.SOURCE.extension), Kind.SOURCE);
            this.content = content;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return content;
        }
    }

    private static String fileLabel(Diagnostic<? extends JavaFileObject> d) {
        if (d.getSource() == null) {
            return "<no-source>";
        }
        URI uri = d.getSource().toUri();
        String path = uri.getPath();
        if (path == null) {
            return d.getSource().getName();
        }
        return path.startsWith("/") ? path.substring(1) : path;
    }

    private static String locationNumber(long number) {
        return number == Diagnostic.NOPOS ? "?" : Long.toString(number);
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("A JDK compiler is required");
        }

        JavaFileObject alpha = new Source("demo.Alpha",
                "package demo;\n"
                + "public class Alpha {\n"
                + "    int count = \"wrong\";\n"
                + "}\n");
        JavaFileObject beta = new Source("demo.Beta",
                "package demo;\n"
                + "public class Beta {\n"
                + "    void test() { missing(); }\n"
                + "}\n");

        DiagnosticCollector<JavaFileObject> collector =
                new DiagnosticCollector<>();
        try (StandardJavaFileManager manager =
                     compiler.getStandardFileManager(
                             collector, Locale.ENGLISH, StandardCharsets.UTF_8)) {
            Boolean success = compiler.getTask(
                    null, manager, collector, List.of("-proc:none"),
                    null, List.of(alpha, beta)).call();

            var errors = collector.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .sorted(Comparator
                            .comparing((Diagnostic<? extends JavaFileObject> d)
                                    -> fileLabel(d))
                            .thenComparingLong(Diagnostic::getLineNumber)
                            .thenComparingLong(Diagnostic::getColumnNumber))
                    .toList();

            System.out.println("compiled=" + success);
            System.out.println("errors=" + errors.size());
            for (var d : errors) {
                System.out.println(d.getKind()
                        + " " + fileLabel(d)
                        + ":" + locationNumber(d.getLineNumber())
                        + ":" + locationNumber(d.getColumnNumber()));
            }
        }
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 InMemoryLocationDemo.java
java InMemoryLocationDemo
```

**Stdout run and verified on OpenJDK 24:**

```text
compiled=false
errors=2
ERROR demo/Alpha.java:3:17
ERROR demo/Beta.java:3:19
```

Explanation:

- Both sources have `package demo;` on line 1, the class definition on line 2, and the error on line 3.
- `Alpha.java` assigns a `String` to an `int`; `Beta.java` calls a nonexistent `missing()` method.
- `getSource().toUri().getPath()` returns the logical path from `string:///demo/...`; the code strips the leading `/` to display `demo/Alpha.java`.
- `getLineNumber()` and `getColumnNumber()` return the positions indicated by the compiler. In this verification, the positions were `3:17` and `3:19` respectively. Exact positions can vary across compilers/JDKs or source formatting, so do not treat these numbers as a strict cross-environment protocol.
- `Comparator` sorts results by **filename then line/column** so output is predictable across multiple compilation units. The API does not guarantee a fixed reporting order across all diagnostic sources.
- `-proc:none` disables annotation processing for the example, preventing unintended processors from altering results or emitting extra diagnostics.
- `compiled=false` is the result of compiling the invalid virtual sources. The demo program itself compiled and ran cleanly via the shell `javac` command.

**"In-memory" scope:** `alpha` and `beta` are fed to the compiler as `JavaFileObject`s from `String`s, with no `Alpha.java`/`Beta.java` files on disk. That **does not automatically ensure compiled class files also stay in memory**; capturing bytecode output into `byte[]` requires building an appropriate `JavaFileManager`. In this example compilation fails, so no valid class files are emitted for the two sources.

## 6. Generating Error Reports for Users or APIs

In a real product, you can separate text formatting from data. A sensible payload:

```json
{
  "compiled": false,
  "diagnostics": [
    {
      "kind": "ERROR",
      "filename": "demo/Alpha.java",
      "line": 3,
      "column": 17,
      "message": "Message generated by compiler"
    },
    {
      "kind": "ERROR",
      "filename": "demo/Beta.java",
      "line": 3,
      "column": 19,
      "message": "Message generated by compiler"
    }
  ]
}
```

This is an **illustrative payload schema**. In a real application, `message` must come from `d.getMessage(locale)`; do not hardcode the sample JSON phrasing as actual compiler output. When position is missing, set `line`/`column` to `null` or omit the fields per your API contract.

### Converting `Diagnostic` to a Structured Object

The code below is a **component to place inside a program that already has `Diagnostic`**, not a standalone program:

```java
record Problem(
        String kind,
        String filename,
        Long line,
        Long column,
        String message) {}

static Problem toProblem(Diagnostic<? extends JavaFileObject> d) {
    String filename = (d.getSource() == null)
            ? null
            : d.getSource().toUri().toString();

    Long line = (d.getLineNumber() == Diagnostic.NOPOS)
            ? null : d.getLineNumber();
    Long column = (d.getColumnNumber() == Diagnostic.NOPOS)
            ? null : d.getColumnNumber();

    return new Problem(
            d.getKind().name(),
            filename,
            line,
            column,
            d.getMessage(Locale.ENGLISH));
}
```

Note: `filename` in this snippet is a **URI**, such as `string:///demo/Alpha.java`, not yet a display label. Application code must map/normalize filenames appropriately before exposing them to a UI or public API. If sources are real files, avoid leaking internal absolute paths.

## 7. Converting 1-Based Positions to 0-Based Editor Coordinates

Many editor APIs, including several editor protocols, use **0-based line/column** positions. `Diagnostic` uses 1-based positions. When source representation and column units match:

```java
// Illustrative snippet; d has type Diagnostic<?>.
long line0 = d.getLineNumber() - 1;
long column0 = d.getColumnNumber() - 1;
```

**Perform this only when both coordinates differ from `Diagnostic.NOPOS`**. Never subtract 1 when no position is present. If outputting for the Language Server Protocol (LSP), you must also conform to the **position encoding** negotiated between client and server; many implementations default to UTF-16 code units. Reported line/column numbers may need further mapping when sources contain supplementary Unicode characters, tabs, or varying newline conventions.

Common pitfalls:

- **CRLF vs LF:** keep the exact source that the compiler read; if you normalize line endings before compiling, mapping back to the original editor text can drift.
- **Tabs:** compiler-reported columns do not translate directly to visual editor pixels; tab display width is configurable.
- **Characters outside the Basic Multilingual Plane:** one character can occupy two UTF-16 code units. Do not assume tools and UIs use identical counting units.
- **Source edited during compilation:** returned positions reflect the source snapshot processed by the compiler, not necessarily the current buffer in the editor.
- **Error span positions:** for accurate range highlighting, inspect `getStartPosition()`/`getEndPosition()` and offset mapping; line/column alone places the cursor at a point and may not cover the whole underline span.

At the application level, associate diagnostics with a specific **source version** or request ID; avoid using stale positions to highlight a newer document revision.

## 8. Errors, Warnings, and Issues Without File Positions

`Diagnostic.Kind` includes these common kinds:

| Kind | When it appears |
| --- | --- |
| `ERROR` | Syntax violations, type mismatches, missing symbols, etc., usually causing compilation to fail. |
| `WARNING` | Issues worth attention that typically still allow compilation to succeed. |
| `MANDATORY_WARNING` | Warnings required by the specification to be reported by the tool in defined cases. |
| `NOTE` | Supplemental information, not necessarily indicating failure. |
| `OTHER` | Other tool-defined diagnostic kinds. |

For example, `javac` emits warnings when `-Xlint:unchecked`, `-Xlint:rawtypes`, or `-Xlint:deprecation` is enabled. Having warnings does not mean compilation failed; enabling `-Werror` can cause compilation to fail due to warnings alone.

A diagnostic may have no associated source, especially for issues involving options, module path, annotation processing, or environment setup. In that case:

```text
kind=ERROR
filename=<no-source>
line=?
column=?
```

This is a **sample display format for a missing-source situation**; do not claim the compiler always emits that exact text. In the Section 5 example, helpers `fileLabel` and `locationNumber` already handle `getSource()==null` and `Diagnostic.NOPOS`, avoiding a `NullPointerException` when printing missing coordinates.

If `Diagnostic.getCode()` is non-null, you can log it for **compiler-specific** debugging. Do not treat diagnostic codes or `getMessage(Locale)` as stable business keys across all JDK versions.

## 9. Multi-File Diagnostics in a Single Compilation

A single compilation task can process multiple `JavaFileObject` instances. When classes reference one another, this lets the compiler resolve all classes in one pass while preserving each diagnostic's reference to its source where possible.

Rules to reduce mapping errors:

1. **Name matches source:** `public class Demo` in `package com.example` should have URI `.../com/example/Demo.java`.
2. **No accidental URI duplicates:** two editor tabs with the same name must map to distinct fully qualified names or be handled separately to avoid mixing results.
3. **Keep source immutable:** do not mutate the content string after constructing the `JavaFileObject` and before processing diagnostics.
4. **Do not use list indices in place of filenames:** diagnostics may be emitted in a different order than sources were supplied.
5. **Do not assume every error has a source:** collections should support fileless global diagnostics.
6. **Remember dependencies:** code may fail with `cannot find symbol` because of missing classpath/module path entries, not necessarily a typo in the source.
7. **Separate metadata:** use URIs or internal IDs to correlate files; display names, timestamps, and source revisions belong to the application layer.

`getDiagnostics()` returns the list of diagnostics collected. For accurate per-compilation reporting, create a **fresh collector per task**. Do not reuse an old collector and mistake earlier diagnostics for errors in the current source.

## 10. Compiling Virtual Source vs Storing Bytecode: Two Separate Problems

Code like:

```java
JavaFileObject unit = new Source(
        "demo.Success",
        "package demo; public class Success {}");
```

only indicates that the **source** is supplied from memory. If the task succeeds without a custom file manager, the compiler may still write **output to the filesystem** according to the configured file manager and options. To capture `Success.class` as `byte[]` without physical files, you must use a custom `JavaFileManager` (typically extending `ForwardingJavaFileManager`, overriding `getJavaFileForOutput`, and returning a `JavaFileObject` whose `OutputStream` writes into a `ByteArrayOutputStream`).

If the task is solely to **validate code and return errors/warnings**, you can compile failing sources as in Section 5, or assign a dedicated temporary output directory and clean it up if valid code succeeds. If a tool accepts untrusted source, consider process isolation, resource limits, and annotation processing. `-proc:none` disables only one compile-time code execution path; **it does not turn `JavaCompiler` into a sandbox**.

## 11. Diagnostic Testing Strategy

Include concrete test cases:

| Test case | What to verify |
| --- | --- |
| Valid source | `call()==true`, zero `ERROR` diagnostics, source results map to the right file. |
| Type mismatch | `call()==false`, `getKind()==ERROR`, filename/line/column point to the bad line. |
| Two files both with errors | Distinguish `Alpha.java` and `Beta.java` without cross-assigning diagnostics. |
| Warnings with `-Xlint` | Emits `WARNING`/`MANDATORY_WARNING` while `call()==true` may hold. |
| Running with `-Werror` | Compilation result reflects failure policy due to warnings. |
| Global diagnostic | Formatter throws no error when `getSource()==null` or `NOPOS`. |
| CRLF/Unicode source | Editor positions map accurately for the actual source version/format. |
| Missing compiler | Code handles `getSystemJavaCompiler()==null` cleanly. |
| Missing classpath | Reports missing dependencies rather than misattributing everything to source syntax. |

For tests portable across JDK versions, assert **error kind, target file, line, and position availability**, rather than verbatim `javac` message wording. Column or offset numbers can depend on the compiler and reported token; assert exact column numbers only when the compiler, source, and test fixture are pinned.

### Checklist Before Sending to Frontend

- [ ] System compiler availability, options, and classpath/module path are verified.
- [ ] Every in-memory source has a valid, unique logical URI.
- [ ] `DiagnosticCollector` is passed to the right parameter of `getTask`.
- [ ] Each compilation task has an independent report and its file manager is closed.
- [ ] `getSource()` is checked for null; `line/column` are checked against `NOPOS`.
- [ ] `Kind` and `call()` status are recorded separately; success is not derived solely from `ERROR` count.
- [ ] Filenames/URIs are mapped safely to client-visible names.
- [ ] Line/column/offset coordinates are converted to the UI API's base and encoding.
- [ ] Source version is tracked alongside diagnostics to avoid drift after editor changes.
- [ ] Messages are escaped when rendered as HTML; logic does not depend on exact text across JDKs.

## 12. Common Mistakes

**Mistake 1 — Having only a source `String` with no filename.** The compiler may lack a sensible URI to attach to diagnostics or hit class/filename errors. **Fix:** construct a `JavaFileObject` with a binary name and matching `.java` URI.

**Mistake 2 — Parsing line/column from stderr.** Text output format changes across locales and JDKs. **Fix:** use `Diagnostic.getLineNumber()` and `getColumnNumber()`.

**Mistake 3 — Blindly calling `d.getSource().getName()`.** Some diagnostics have no source and will throw an NPE. **Fix:** check `getSource()==null` and use a global diagnostic label.

**Mistake 4 — Treating line/column as 0-based.** Java `Diagnostic` defines them as 1-based. **Fix:** subtract 1 only at the boundary of a 0-based UI API and after checking for `NOPOS`.

**Mistake 5 — Confusing character offset with byte offset.** `getPosition()` is not a UTF-8 byte index. **Fix:** keep the exact source version and convert according to the editor's position unit.

**Mistake 6 — Duplicate virtual filenames.** Reports can misattribute errors across multiple files. **Fix:** assign unique URIs and maintain a URI → editor file ID mapping.

**Mistake 7 — Seeing `compiled=false`, counting `ERROR==0`, and concluding the compiler is broken.** Errors do not always attach to a source, and `-Werror` can fail due to warnings. **Fix:** inspect the task result, diagnostics, writer output, and exceptions separately.

**Mistake 8 — Assuming "in-memory source" means "in-memory class output."** With the standard file manager, outputs may still be written to disk. **Fix:** use a custom file manager when in-memory bytecode is genuinely needed, or a temporary output directory if only checking code.

**Mistake 9 — Exposing raw internal paths or client-supplied URIs.** Can leak environment details or create dangerous links. **Fix:** validate inputs, normalize filenames, and escape data on display.

## 13. Self-Check Questions

**Question 1.** A source `String` contains `package demo; public class Alpha`. Why create URI `string:///demo/Alpha.java`?

**Answer:** because it is the logical filename matching the package and public class, helping the compiler identify the compilation unit and allowing diagnostics to attach to the right virtual file.

**Question 2.** What do `d.getLineNumber()==3` and `d.getColumnNumber()==17` mean?

**Answer:** the error is reported at line 3, column 17, 1-based. If a UI uses 0-based coordinates with the same encoding unit, the corresponding coordinates are line 2 / column 16.

**Question 3.** What if `d.getSource()==null` or `getLineNumber()==Diagnostic.NOPOS`?

**Answer:** display a message without a file path or full coordinates; do not fill in dummy file/line/column numbers and do not dereference a null source.

**Question 4.** Why does `task.call()==true` not necessarily mean `collector.getDiagnostics().isEmpty()`?

**Answer:** the compiler can emit warnings or notes during a successful compilation.

**Question 5.** Does passing in-memory source to the compiler automatically return bytecode as `byte[]`?

**Answer:** no. To capture class output in memory, you must implement an appropriate output `JavaFileManager`/`JavaFileObject`; `SimpleJavaFileObject` used as input does not solve output capture.

## Current Java Documentation

- [Diagnostic — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/Diagnostic.html) — contracts for `getSource()`, `NOPOS`, line/column, and character offsets.
- [DiagnosticCollector — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/DiagnosticCollector.html) — listener storing diagnostics and returning the list.
- [SimpleJavaFileObject — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html) — creating virtual sources and the `forSource` helper from JDK 23.
- [JavaCompiler — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html) — creating `CompilationTask` and file managers.
- [JavaFileObject — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaFileObject.html) — source and output abstraction.
- [ToolProvider — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html) — locating the system compiler.

**Key takeaway:** for accurate diagnostics by **filename, line, and column** when compiling in-memory source, assign the right logical URI to each `JavaFileObject`, pass `DiagnosticCollector` to the compiler, read `Diagnostic` fields according to the 1-based/`NOPOS` contract, and maintain a mapping from source URIs to user-visible filenames and versions.
