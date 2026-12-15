# Locating Positions and Diagnostics with the Supported Compiler Tree API (Java 14+)

> **Objective:** use public Java interfaces still supported in modern JDKs to determine **which line and column a compilation error occurs at**, retrieve **character offset spans of nodes in the Java syntax tree (AST)**, and attach source-analysis tool messages back to source code. The focus is on `javax.tools.JavaCompiler`, `DiagnosticCollector`, `Diagnostic`, `com.sun.source.util.JavacTask`, `Trees`, `SourcePositions`, and `LineMap`. The example is complete Java 17+ code, compiled and run on OpenJDK 24. Although this lesson sits in the Java 14 module, the foundational interfaces existed earlier and continue to apply; **do not** use internal implementation classes `com.sun.tools.javac.*`, unsupported tools, or reflection hacks to bypass JPMS.

## 1. Why Access Errors and Positions from the Compiler?

An IDE, rule checker, grading system, or build tool typically needs two distinct kinds of output:

1. **Compiler diagnostics:** where is the source invalid, is the severity an error or warning, and what message should be displayed? For instance, an expression `MISSING` referencing an undeclared name.
2. **Syntax node locations:** which source span does a variable, method, class, expression, or statement occupy for highlighting, range selection, code-style checking, or attaching custom warnings?

Java provides APIs for both tasks:

| Layer | Public API | Purpose |
|---|---|---|
| Java Compiler API / JSR 199 | `javax.tools.JavaCompiler`, `ToolProvider` | Obtain the compiler and create a compilation/analysis run |
| Collecting errors and warnings | `DiagnosticListener`, `DiagnosticCollector`, `Diagnostic` | Receive and process structured diagnostics |
| Sources and file manager | `JavaFileObject`, `SimpleJavaFileObject`, `StandardJavaFileManager` | Read source from files or from memory |
| Compiler Tree API | `JavacTask`, `CompilationUnitTree`, `TreePathScanner` | Parse source into an AST and traverse its structure |
| Relating nodes to source | `Trees`, `SourcePositions`, `LineMap` | Determine offsets, lines/columns, and start/end positions |

`javax.tools.*` resides in the **`java.compiler` module**. The `com.sun.source.*` interfaces reside in the **`jdk.compiler` module** and are documented by the official module summary as the Compiler Tree API. **Do not confuse `com.sun.source.*` with `com.sun.tools.javac.*`** — the latter consists of implementation details that are not stable application APIs.

**Distinguishing from runtime errors:** `Diagnostic.Kind.ERROR` is not a `Throwable` or a Java exception thrown while a program is running; it is a **compile-time** report. When a built application throws a `NullPointerException`, stack traces use a different line-number mechanism and do not directly provide a `CompilationUnitTree` or `Diagnostic.getEndPosition()`.

## 2. Obtaining the Official Compiler: `ToolProvider.getSystemJavaCompiler()`

```java
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException("No system Java compiler");
}
```

This is a **snippet** inside a method. `ToolProvider.getSystemJavaCompiler()` returns the system compiler if provided by the runtime; it can return `null` when running inside a minimal Java runtime image that omits the compiler. Do not assume that because a Java application runs, `javac` is available in that runtime.

You need a **JDK 17+ containing the compiler** to run the example. If an application packages a runtime via `jlink`, ensure the `jdk.compiler` module and its required dependencies are present when performing dynamic source analysis.

For a Java module with `module-info.java`, sample configuration:

```java
module example.analyzer {
    requires java.compiler;
    requires jdk.compiler;
}
```

This is an illustrative descriptor showing how to use both API modules in a modular application, **not** a file you need to add when running the Section 7 classpath demo. For programs running on the classpath on a full JDK, `--add-exports` and `--add-opens` are normally unnecessary because the Compiler Tree API packages are publicly exported.

## 3. `DiagnosticCollector`: Capturing Diagnostics as Structured Data

Instead of parsing error text printed to stderr by `javac`, an application can supply a `DiagnosticListener` when creating a task. A convenient standard implementation is `DiagnosticCollector<JavaFileObject>`:

```java
DiagnosticCollector<JavaFileObject> collector =
    new DiagnosticCollector<>();

try (StandardJavaFileManager files =
        compiler.getStandardFileManager(
            collector, Locale.ROOT, StandardCharsets.UTF_8)) {
    JavaCompiler.CompilationTask task =
        compiler.getTask(null, files, collector,
            List.of("-proc:none"), null, sources);
    boolean success = task.call();
    // collector.getDiagnostics(): errors/warnings/notes reported by the compiler.
}
```

This is a **snippet**: `compiler` and `Iterable<? extends JavaFileObject> sources` must be declared in the calling context; for standalone code see Section 7. `StandardJavaFileManager` must be closed; the example uses `try-with-resources`.

`DiagnosticCollector` implements `DiagnosticListener`, receives notifications via `report(...)`, and returns the list via `getDiagnostics()`. Each diagnostic carries a `Diagnostic.Kind` and, when applicable, source/offset/line/column info.

**Choosing the right task phase for your goal:**

- `CompilationTask.call()` is appropriate when you want the compiler to perform a compilation run and return a boolean success/failure.
- `JavacTask.parse()` is appropriate when you need the AST for structural analysis.
- `JavacTask.analyze()` completes semantic analysis, catching undeclared names, type mismatches, and resolution errors.
- `JavacTask.generate()` produces class file outputs when actually needed.
- **Do not run `call()` and then continue calling `parse()` on the same task** as a guaranteed workflow. Pick the path upfront; create a new task if you need an independent run.

The compiler may still write certain messages that cannot be fully represented as a `Diagnostic` to its writer/output, even when a listener is provided. Thus a collector does not necessarily capture every piece of text the compiler could output under all circumstances.

### `Diagnostic.Kind` Provides Typed Severity

| Kind | Typical Meaning |
|---|---|
| `ERROR` | Error preventing valid compilation |
| `WARNING` | Compiler warning |
| `MANDATORY_WARNING` | Mandatory warning per API/compiler rules |
| `NOTE` | Explanatory note or annotation |
| `OTHER` | Other notifications |

A collector can hold warnings, notes, and errors together. Do not treat **total diagnostic count = error count**. When you need only errors:

```java
long errorCount = collector.getDiagnostics().stream()
    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
    .count();
```

This is a Java snippet inside a method with `collector` available. Even when `errorCount == 0` after `parse()`, **that does not prove** the code is type- and symbol-valid; `analyze()` or full compilation is needed.

## 4. `Diagnostic` Position API: 0-Based vs. 1-Based

`javax.tools.Diagnostic<S>` provides:

| Method | Information |
|---|---|
| `getKind()` | `ERROR`, `WARNING`, `NOTE`, ... |
| `getSource()` | `S` (usually `JavaFileObject`) or `null` if the message is not tied to a file |
| `getPosition()` | **0-based** **character** offset |
| `getStartPosition()` | Start offset of the source span tied to the issue |
| `getEndPosition()` | End offset of the source span tied to the issue |
| `getLineNumber()` | **1-based line number** |
| `getColumnNumber()` | **1-based column number** |
| `getCode()` | **Implementation-dependent** diagnostic code, may be `null` |
| `getMessage(Locale locale)` | Message text, which may be localized or vary by version |

**Very important:**

- `getPosition()` is a **0-based** character offset, not a UTF-8 byte offset in the source file.
- `getLineNumber()` and `getColumnNumber()` are **1-based**.
- When no position is available, Java uses **`Diagnostic.NOPOS`**, not `0`.
- `getSource()` can be `null`. Do not assume every error has a file, line, and column.
- When coordinates are present, the Javadoc specifies `startPosition <= position <= endPosition`.

Example source:

```java
package demo;
class Broken {
    void run() {
        int n = MISSING;
    }
}
```

In our test on JDK 24, the error for missing symbol `MISSING` had `Kind.ERROR`, `line=4`, `column=17`. Column 17 is counted from the start of the line, which has eight spaces before `int`. This is a **concrete observation**, not a guarantee that every compiler always selects the exact same caret token for all error types.

**Do not render `NOPOS` as `-1` in UIs ("line -1") or slice strings with a negative index.** A diagnostic about compiler options, an unreadable source, or a task-level issue may have no coordinates. Display it under general messages or attach it to the file if only `getSource()` is present without a position.

### Diagnostic Codes and Messages Are Not Portable Contracts

`getCode()` can help classify details within **a specific compiler/version**, yet these codes are **not standardized across compilers** and may be `null`. `getMessage(Locale)` is crafted for human readers and can change across locales, versions, error-recovery strategies, or compilers.

Do not write code like:

```java
if (message.contains("cannot find symbol")) {
    // Detect undeclared variable errors by parsing English text.
}
```

The snippet above illustrates an **anti-pattern**: message phrasing is not a stable error enum, and under another `Locale` that English phrase may not even appear. If your tool needs accurate symbol/type logic, use the Tree API, `Trees.getElement(TreePath)`, or compiler analysis rather than parsing English text.

## 5. Compiler Tree API: AST and Node Positions

`com.sun.source.tree.*` represents nodes in Java source: `CompilationUnitTree`, `ClassTree`, `MethodTree`, `VariableTree`, `MethodInvocationTree`, `BlockTree`, etc. This structure handles nested declarations, comments, generic signatures, switch expressions, text blocks, and valid Java syntax far better than a simple regular expression.

After creating a `JavacTask`:

```java
CompilationUnitTree unit = javac.parse().iterator().next();
Trees trees = Trees.instance(javac);
SourcePositions positions = trees.getSourcePositions();

new TreePathScanner<Void, Void>() {
    @Override
    public Void visitVariable(VariableTree node, Void ignored) {
        long start = positions.getStartPosition(unit, node);
        if (start != Diagnostic.NOPOS) {
            LineMap lm = unit.getLineMap();
            if (lm != null) {
                System.out.println(lm.getLineNumber(start) + ":" +
                                   lm.getColumnNumber(start));
            }
        }
        return super.visitVariable(node, ignored);
    }
}.scan(unit, null);
```

This is a snippet with appropriate imports and an initialized `JavacTask javac`. With multiple sources, process **each** `CompilationUnitTree` and query node positions against the **matching compilation unit**; `SourcePositions` does not promise useful offsets if asked about a node not belonging to the supplied unit.

### `SourcePositions` Returns Source Spans, Not Text Strings

`SourcePositions` has:

```java
long getStartPosition(CompilationUnitTree unit, Tree node)
long getEndPosition(CompilationUnitTree unit, Tree node)
```

Both values are character offsets from the start of the compilation unit. Per the Javadoc, values can be `Diagnostic.NOPOS` when the position is unknown or the node cannot be located.

For a `VariableTree` representing `int total = 7;`, on the tested JDK, the range `[start, end)` yielded the exact source slice:

```java
String statement = good.substring((int) start, (int) end);
// "int total = 7;" in the tested example.
```

**Safe guard before slicing:**

```java
if (start != Diagnostic.NOPOS &&
    end != Diagnostic.NOPOS &&
    start >= 0 && start <= end && end <= text.length()) {
    String fragment = text.substring((int) start, (int) end);
}
```

This is a snippet inside a method with `String text` and `long start/end`. Do not call `substring` blindly on synthetically generated nodes, ASTs with syntax errors, or unverified mappings. For syntactically broken code, the compiler may still create `ERRONEOUS` nodes to keep analyzing, yet **not every node will have accurate positions**.

### `LineMap` Converts Offsets to Line/Column

`CompilationUnitTree.getLineMap()` can provide a `LineMap` (or `null` if unavailable). Its methods:

- `getLineNumber(long pos)`: 1-based line number of the offset.
- `getColumnNumber(long pos)`: 1-based column number of the offset, accounting for **tab expansion**.
- `getPosition(long line, long column)`: converts line/column back to an offset.
- `getStartPosition(long line)`: offset of the start of the line.

Do not use a naive formula like "index minus line-start offset plus 1" in all cases, because tabs, CRLF, Unicode escapes, and editor display conventions can cause visual columns to differ from byte counts or Unicode graphemes on screen.

**Diagnostic positions and AST positions do not serve identical purposes:** a diagnostic marks where the compiler reports an issue; `SourcePositions` describes the span of a syntax node. An error message might point at an identifier, while the `VariableTree` spans the entire declaration. Do not replace the diagnostic caret location with the enclosing node's offset if you want users to see the exact offending token.

## 6. Distinguishing Syntax Errors from Semantic Errors

Two common phases when using `JavacTask`:

| Phase | Responsibility | Examples |
|---|---|---|
| `parse()` | Parses grammatical structure and builds trees | Missing `;`, unmatched braces, invalid keywords |
| `analyze()` | Resolves symbols, checks types, performs semantic analysis | `cannot find symbol`, invalid casts, missing methods |
| `generate()` | Produces output during full compilation | Emits class files; unnecessary for tools only inspecting ASTs |

Syntactically invalid source:

```java
class BrokenSyntax {
    void test() {
        int number = 10
    }
}
```

can be caught immediately during `parse()`. The compiler may still build a partial AST to support tooling, yet positions in a broken AST should not be assumed valid or unique.

Syntactically valid but semantically invalid source:

```java
class BrokenSemantic {
    void test() {
        int n = MISSING;
    }
}
```

requires `analyze()` to discover that `MISSING` is undeclared in that scope. Therefore, if a test asserts "parse finished with zero errors = compilation succeeded," **that conclusion is false**.

One syntax error can cause the compiler to emit multiple secondary errors. Diagnostic counts and ordering can change when a compiler uses different recovery strategies; UIs/CI should report by severity, source, and position rather than asserting an exact error count across **every** Java version.

## 7. Standalone Java 17+ Program: Retrieving AST Positions and `javac` Errors

The program below creates **two virtual source files completely in memory** via `SimpleJavaFileObject`. It does not create `demo/Example.java` or `demo/Broken.java` in the repository:

- `Example` is syntactically and type-valid; it parses the tree, visits the `VariableTree` named `total`, reads start/end positions, and extracts the snippet. After `analyze()`, the collector has zero `ERROR` diagnostics.
- `Broken` contains an undeclared identifier `MISSING`; after `parse()` and `analyze()`, the collector reports a semantic error with line/column coordinates.
- `JavacTask` is obtained from the JDK system compiler; `-proc:none` disables annotation processing since no processors need to run for inspection.
- Two separate tasks avoid reusing a completed compiler task and close each file manager cleanly.

Create **`CompilerLocationDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.LineMap;
import com.sun.source.tree.VariableTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.SourcePositions;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;

public class CompilerLocationDemo {
    private static final class Source extends SimpleJavaFileObject {
        private final String text;

        Source(String name, String text) {
            super(URI.create("string:///" +
                name.replace('.', '/') + Kind.SOURCE.extension),
                Kind.SOURCE);
            this.text = text;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }
    }

    private static JavacTask task(
            JavaCompiler compiler,
            StandardJavaFileManager files,
            DiagnosticCollector<JavaFileObject> collector,
            String className, String text) {
        return (JavacTask) compiler.getTask(
            null, files, collector, List.of("-proc:none"), null,
            List.of(new Source(className, text)));
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            System.out.println("compiler=unavailable");
            return;
        }

        String good = "package demo;\n"
                    + "class Example {\n"
                    + "    void run() {\n"
                    + "        int total = 7;\n"
                    + "    }\n"
                    + "}\n";

        DiagnosticCollector<JavaFileObject> validDiagnostics =
            new DiagnosticCollector<>();
        try (StandardJavaFileManager files = compiler.getStandardFileManager(
                validDiagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            JavacTask javac = task(
                compiler, files, validDiagnostics, "demo.Example", good);
            CompilationUnitTree unit = javac.parse().iterator().next();
            Trees trees = Trees.instance(javac);
            SourcePositions positions = trees.getSourcePositions();

            new TreePathScanner<Void, Void>() {
                @Override
                public Void visitVariable(VariableTree node, Void ignored) {
                    if (node.getName().contentEquals("total")) {
                        long start = positions.getStartPosition(unit, node);
                        long end = positions.getEndPosition(unit, node);
                        LineMap lines = unit.getLineMap();
                        System.out.println("tree.kind=" + node.getKind());
                        System.out.println("tree.line=" +
                            lines.getLineNumber(start));
                        System.out.println("tree.column=" +
                            lines.getColumnNumber(start));
                        System.out.println("tree.text=" +
                            good.substring((int) start, (int) end));
                    }
                    return super.visitVariable(node, ignored);
                }
            }.scan(unit, null);

            javac.analyze();
            long errors = validDiagnostics.getDiagnostics().stream()
                .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                .count();
            System.out.println("valid.errorCount=" + errors);
        }

        String broken = "package demo;\n"
                      + "class Broken {\n"
                      + "    void run() {\n"
                      + "        int n = MISSING;\n"
                      + "    }\n"
                      + "}\n";

        DiagnosticCollector<JavaFileObject> errors =
            new DiagnosticCollector<>();
        try (StandardJavaFileManager files = compiler.getStandardFileManager(
                errors, Locale.ROOT, StandardCharsets.UTF_8)) {
            JavacTask javac = task(
                compiler, files, errors, "demo.Broken", broken);
            javac.parse();
            javac.analyze();
        }

        long count = errors.getDiagnostics().stream()
            .filter(d -> d.getKind() == Diagnostic.Kind.ERROR).count();
        System.out.println("broken.errorCount=" + count);
        for (Diagnostic<? extends JavaFileObject> d :
                errors.getDiagnostics()) {
            if (d.getKind() == Diagnostic.Kind.ERROR) {
                System.out.println("error.kind=" + d.getKind());
                System.out.println("error.line=" + d.getLineNumber());
                System.out.println("error.column=" + d.getColumnNumber());
                System.out.println("error.positionPresent=" +
                    (d.getPosition() != Diagnostic.NOPOS));
                System.out.println("error.sourcePresent=" +
                    (d.getSource() != null));
            }
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 CompilerLocationDemo.java
java CompilerLocationDemo
```

**Exact stdout verified on OpenJDK 24:**

```text
tree.kind=VARIABLE
tree.line=4
tree.column=9
tree.text=int total = 7;
valid.errorCount=0
broken.errorCount=1
error.kind=ERROR
error.line=4
error.column=17
error.positionPresent=true
error.sourcePresent=true
```

Explanation:

1. `tree.kind=VARIABLE`: the visitor finds the exact variable declaration node instead of searching for `"total"` via `indexOf()`.
2. `tree.line=4`, `tree.column=9`: the AST declaration begins at line 4, column 9.
3. `tree.text=int total = 7;`: the slice extracted via `SourcePositions` matches the declaration.
4. `valid.errorCount=0`: `Example` passes both parse and semantic analysis with zero `ERROR` diagnostics in the verified run.
5. `broken.errorCount=1`: `Broken` produces one compiler error in the test run.
6. `error.kind=ERROR`, `error.line=4`, `error.column=17`: the diagnostic pinpoints the `MISSING` identifier.
7. `error.positionPresent=true` and `error.sourcePresent=true`: the compiler supplies an offset and a `JavaFileObject` source; tools can use these for highlighting.

**Note on determinism:** the printed output uses the literal source defined with `\n`, fixed spaces, and a single simple error. The program ran on OpenJDK 24 producing the stdout above. If indentation, compiler/JDK version, or additional errors change, diagnostic counts and positions may vary. This lesson **does not** assert exact verbatim matches of `getMessage(Locale.ROOT)` or `getCode()`, as those are not guaranteed stable across implementations.

**Why did `javac` compile the demo despite `MISSING`?** There is no broken Java source at the top-level program level. `"MISSING"` sits inside the `String broken` literal, which serves as compiler input **when the program executes**. `Example` and `Broken` are analyzed in memory, not executed as application classes.

## 8. `Trees.printMessage`: Emitting Diagnostics from Custom Analysis Rules

Compiler errors are one source; a lint tool can also detect organization-specific rules and report them precisely at an AST node. The public API `Trees.printMessage` has the signature:

```java
trees.printMessage(
    Diagnostic.Kind.WARNING,
    "Variable name should describe its purpose more clearly",
    node,
    unit);
```

This is a **snippet** inside a visitor that has `Trees trees`, `Tree node`, and `CompilationUnitTree unit` from the same task. The method prints a message of the given kind **at the node's position** within the compilation unit, avoiding manual filename/line/column formatting by scanning raw text.

**Do not misunderstand its effect:** emitting a custom warning in an analysis run **does not** permanently add a compile rule to every `javac` invocation on the machine. To integrate with an annotation processor or standalone tool, you must design the compiler invocation lifecycle and diagnostic destination.

For deeper analysis after `analyze()`, you can use:

- `Trees.getElement(TreePath)` to find the symbol/element associated with a node.
- `Trees.getTypeMirror(TreePath)` to inspect the type of an expression.
- `TreePathScanner.getCurrentPath()` to retrieve the context path inside the visitor.

These APIs are useful when distinguishing two methods with the same name in different classes or verifying an expression's type. If the source contains errors, elements or types may be unresolved, requiring null/error-type checks. If your task only needs syntactic positions, running semantic analysis is not mandatory.

## 9. Normalizing Coordinates for IDEs, CI, and Code Review

A custom tool data structure might look like:

```text
CompilerFinding
  severity       : ERROR | WARNING | ...
  sourceUri      : String?       (null if error has no file)
  line           : Long?         (1-based or unavailable)
  column         : Long?         (1-based or unavailable)
  startOffset    : Long?         (0-based or unavailable)
  pointOffset    : Long?         (0-based or unavailable)
  endOffset      : Long?         (0-based or unavailable)
  compilerCode   : String?       (non-portable)
  displayMessage : String        (localizable)
  sourceRevision : String/hash   (if content can change)
```

This is an **illustrative schema**, not a built-in JDK class. When building the pipeline:

1. Use `d.getKind()` as the primary severity.
2. Access `d.getSource().toUri()` only after verifying `getSource() != null`.
3. Check `d.getPosition() != Diagnostic.NOPOS` before converting an offset to a selection.
4. When an interval exists, check `0 <= start <= end <= source.length` before calling `substring`.
5. Use `getMessage(locale)` as the human-readable message; **do not** parse it into business-critical error codes.
6. Tag diagnostics with a **source revision** (hash/version) to track whether they still match the current editor content.
7. When source changes from revision A to B, **clear/recompute** stale findings; never apply old offsets onto new source text.

### Unicode, Tabs, and Display Differences

An editor column is not necessarily a "pixel/visual glyph count." Factors to test include tab stops, Java Unicode escapes processed by the compiler, CRLF vs. LF, Vietnamese diacritics, emojis, and supplementary Unicode characters.

- `Diagnostic.getPosition()` is defined as a **character offset**, not a UTF-8 byte index.
- Java's `String.substring()` uses UTF-16 code unit indices; with sources from `CharSequence`, be mindful of encoding and verify offsets before slicing.
- `LineMap.getColumnNumber()` accounts for **tab expansion**.
- Some editor APIs use UTF-16, while others use code points or visual display columns; build a coordinate adapter and test it on representative sources.

Do not assume `getPosition() + 1 == getColumnNumber()` for multi-line files or files with tabs, newlines, or multibyte characters. Especially for **Unicode source files**, mapping between byte offsets, Java `char`s, and display columns may be needed.

## 10. Semantics of `NOPOS` and Multiple Source Files

**Not every diagnostic has a location.** For example, an invalid compiler option, an I/O error, or a global diagnostic may not attach to a token. Safe code:

```java
for (Diagnostic<? extends JavaFileObject> d :
        collector.getDiagnostics()) {
    String source = d.getSource() == null
        ? "<no source>"
        : d.getSource().toUri().toString();

    String where = d.getPosition() == Diagnostic.NOPOS
        ? "<unknown position>"
        : d.getLineNumber() + ":" + d.getColumnNumber();

    System.out.println(d.getKind() + " " + source + " " + where);
}
```

This is a snippet with `DiagnosticCollector<JavaFileObject> collector` and appropriate imports. Escape or redact file paths/URLs if the output is exposed in HTML or public logs.

With multiple `JavaFileObject` inputs, identify files via `getSource()`/URI. `CompilationUnitTree` instances from `parse()` must also be matched with `CompilationUnitTree.getSourceFile()`. Never use file A's line map to display an offset belonging to file B.

**Do not assume the error list contains only one element** in production: the compiler can emit multiple warnings/errors for a single source. Do not rely on diagnostic ordering matching source order across all compilers/JDKs; when sorting for a UI, sort by source, line, column, and severity while preserving the actual diagnostic data.

## 11. Safety When Analyzing External Source Code

The compiler is a developer tool, yet it runs inside your application process with real permissions and resources. A service accepting external source code can encounter huge files, deep dependencies, uncontrolled classpaths, and annotation processors that execute arbitrary code. Current safeguards:

- Pass `-proc:none` when annotation processing is unneeded; the demo does this. That alone **does not turn the compiler into a sandbox**.
- Enforce limits on time, CPU, memory, source size, and file count. For untrusted input, consider **process/container isolation**.
- Control classpath/module path, file manager, and output directory; prevent external code from reading secrets or modifying workspace files accessible to the service.
- Do not log sensitive source code or local absolute paths in public telemetry/logs; sanitize messages and URIs.
- Do not pass `--add-opens`/`--add-exports` to reach implementation internals when a public API already exists.
- Close `StandardJavaFileManager` using `try-with-resources`, and create a fresh compilation task for each independent analysis run.
- If multiple worker/compiler tasks run concurrently, do not share mutable collectors or source buffers in a way that causes race conditions. Design clear ownership and task lifecycles.
- Record JDK version, compiler options, `--release`, and module/classpath settings in reports; these affect which errors the compiler detects.

When full compilation is needed, use `CompilationTask.call()`; when only the AST is needed, avoid generating bytecode or loading/running user classes. **Never execute untrusted source code just to obtain compile-time diagnostics.**

## 12. Common Mistakes and How to Fix Them

| Misconception | Why It Is Wrong | Fix |
|---|---|---|
| `getLineNumber()`/`getColumnNumber()` are 0-based | Specified as **1-based** | Convert coordinates if your editor UI is 0-based |
| `getPosition()` is a UTF-8 byte offset | It is a **0-based character offset** | Keep byte, character, and display columns distinct |
| `Diagnostic.NOPOS` means start of file | `NOPOS` means no position available | Guard for `NOPOS` and display a fallback |
| `getSource()` always returns a `JavaFileObject` | Some diagnostics have no associated source | Check for `null` |
| `getCode()` is a standard cross-compiler error code | Compiler-dependent and may be `null` | Use it conditionally as metadata only |
| `getMessage(Locale)` text can be parsed for rules | Messages vary by compiler and locale | Use `Kind`, AST, and semantic APIs |
| `parse()` success proves source compiles | Type/symbol errors require `analyze()` | Run the appropriate phase |
| AST nodes always have source positions | `NOPOS` occurs for unpositioned nodes | Validate `start`/`end` before using |
| `CompilationUnitTree.getLineMap()` is never `null` | Contract allows `null` | Guard and handle fallback |
| `getEndPosition` always gives a clean UI selection | AST spans differ from diagnostic carets | Verify source slices and highlight goals |
| Using regex to find Java declarations | Java syntax is complex with many node forms | Use `TreePathScanner` |
| `com.sun.source.*` is a forbidden internal API | It is the publicly exported JDK module API | Use the public API; avoid `com.sun.tools.javac.*` |
| Every Java runtime includes the compiler | Custom runtime images can omit `jdk.compiler` | Check `getSystemJavaCompiler()` |
| One `CompilationTask` can call `call()` then `parse()` | Tasks have a single-use lifecycle | Create a new task for each run |
| One source error always produces one diagnostic across versions | Recovery and compiler options can change counts | Test properties/`Kind`, not hard-coded counts across JVMs |
| Editor source changes after diagnostics are collected | Old offsets no longer match | Track revisions and invalidate stale findings |
| Disabling annotation processing is a full sandbox | `-proc:none` only disables processor execution | Use process isolation and resource limits when needed |

## 13. Checklist for Building a Java Code Diagnostic Tool

1. Run on a modern JDK containing `java.compiler`/`jdk.compiler`.
2. Use `JavaCompiler`/`DiagnosticCollector` instead of parsing `javac` stderr text.
3. Configure `getTask()` with the right sources, file manager, listener, and options (e.g., `-proc:none`).
4. When an AST is needed, cast to `JavacTask` only if supported; call `parse()` and `analyze()` as required.
5. For each diagnostic, inspect `Kind`, `getSource()`, `getPosition()`, and `Diagnostic.NOPOS` before rendering.
6. Remember line/column numbers are **1-based** and offsets are **0-based**.
7. Traverse the AST with `TreePathScanner`/`TreeScanner`; query `SourcePositions` against the matching unit and node.
8. Validate `start`/`end`, source length, and `LineMap` before slicing or highlighting.
9. Do not depend on compiler-specific diagnostic codes or English messages in portable tests.
10. Test both **valid code** and syntactically/semantically invalid code, sources with tabs/Unicode/CRLF, and positionless errors.
11. For custom rules, use `Trees.printMessage` to attach warnings to the exact node.
12. In IDEs/CI, bind diagnostics to a source revision and clear stale diagnostics when source changes.
13. For untrusted source, restrict resources, permissions, classpath, and annotation processing.
14. Do not use internal `com.sun.tools.javac.*` classes when `com.sun.source.*` suffices.

## Official References

- Oracle Java SE 25: **`javax.tools.Diagnostic<S>`**, semantics of offsets, line/column, `NOPOS`, and messages: https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/Diagnostic.html
- Oracle Java SE 25: **`DiagnosticCollector<S>`**, `getDiagnostics()` and `report()`: https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/DiagnosticCollector.html
- Oracle Java SE 25: **`JavaCompiler`**, `getTask()`, standard file manager, and in-memory sources: https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html
- Oracle Java SE 25: **`JavacTask`**, `parse()`, `analyze()`, `generate()`: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html
- Oracle Java SE 25: **`Trees`**, `getSourcePositions()`, `printMessage()`, and semantic mapping: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/Trees.html
- Oracle Java SE 25: **`SourcePositions`**, `getStartPosition()`/`getEndPosition()`: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/SourcePositions.html
- Oracle Java SE 25: **`CompilationUnitTree`**, `getLineMap()`, `getSourceFile()`: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CompilationUnitTree.html
- Oracle Java SE 25: **`LineMap`**, offset conversion and tab-expanded columns: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/LineMap.html
- Oracle Java SE 26: **module `jdk.compiler`**, published Compiler Tree API: https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/module-summary.html
