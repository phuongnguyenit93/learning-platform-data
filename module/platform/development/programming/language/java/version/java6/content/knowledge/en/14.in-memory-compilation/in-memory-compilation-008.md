# Testing Compilation Success, Failure, and Missing Dependencies

## Learning Objectives

In the **In-Memory Compilation** topic, a Java program can pass a `String` containing source code to `JavaCompiler` and receive results and diagnostics without writing `.java` source files to disk. This lesson focuses on **testing compilation behavior** rather than simply calling the compiler once.

After this lesson, you will be able to:

- Write independent tests for **valid source**, **syntax-broken source**, and **source with a missing dependency**.
- Capture outcomes from `JavaCompiler.CompilationTask.call()` and errors from `DiagnosticCollector<JavaFileObject>`, without relying on verbatim error message text.
- Control classpath, output, and per-task isolation so tests are not polluted by leftover `.class` files or libraries.
- Confirm a missing-dependency error with a control check: keep the consumer source unchanged, provide the missing library bytecode, and recompile successfully.
- Distinguish source code errors from missing compiler, invalid arguments, I/O failures, and risks of handling user-supplied code.

The APIs below belong to `javax.tools` and remain supported in **modern Java**. The full example uses Java 17+ and was verified on JDK 24; no deprecated legacy Java mechanisms are used.

## 1. Why Should a Compilation Test Suite Cover Failure Cases Too?

An IDE, grading system, code generator, or source validation service must determine not only when the compiler produces bytecode, but also when the compiler **must reject** a source unit.

```text
Source String
    |
    v
JavaFileObject (Kind.SOURCE, virtual URI)
    |
    v
JavaCompiler.getTask(...).call()
    |
    +-- true  --> no fatal errors --> output per file manager
    |
    +-- false --> inspect DiagnosticCollector --> source/dependency error
```

However, `false` alone is not enough to classify the cause. Both a syntactically invalid source and a valid source missing a library class can yield `call() == false` and one or more `Diagnostic.Kind.ERROR` diagnostics. You must intentionally construct dedicated **fixtures** and environments for each case.

| Test case | Content | Classpath for application dependencies | Expectation |
| --- | --- | --- | --- |
| Success | `demo.Hello` with method returning `42` | Empty directory | `call() == true`, no `ERROR`, `Hello.class` exists |
| Syntax error | `demo.Broken` containing `int x = ;` | Empty directory | `call() == false`, has `ERROR` |
| Missing dependency | `app.UseHelper` calls `lib.Helper.say()` | Empty directory | `call() == false`, has `ERROR` |
| Fixing missing dependency | **Exact same `app.UseHelper` source** | Contains `lib/Helper.class` | `call() == true`, no `ERROR`, `UseHelper.class` exists |

The last case is the decisive control test: if the source stays unchanged and only the dependency is supplied properly, transitioning from failure to success proves the issue was dependency visibility. Do not attempt to identify "missing dependency" solely by matching an English error string.

## 2. Testing Tools in the Java Compiler API

| API | Purpose |
| --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Obtains the system compiler; may return `null` if the runtime lacks a compiler. |
| `JavaCompiler.getTask(...)` | Creates a compilation task with specified compilation units, options, file manager, and diagnostics. |
| `CompilationTask.call()` | **Actually executes compilation**, returning a `Boolean` indicating success/failure. |
| `SimpleJavaFileObject` | Convenient base class for feeding source stored in a `String` to the compiler. |
| `JavaFileObject.Kind.SOURCE` | Marks the object as Java source code, distinct from `Kind.CLASS` for bytecode. |
| `getCharContent(boolean)` | Returns source content from a `String`. |
| `StandardJavaFileManager` | Manages files, dependencies, and outputs using standard mechanisms. |
| `DiagnosticCollector<JavaFileObject>` | Captures errors, warnings, and notes as structured objects. |
| `Diagnostic.Kind.ERROR` | Error kind used to assert outcomes without matching verbatim messages. |

**Important distinction:** lacking a compiler is an **environment** failure, not a valid source rejection. If `ToolProvider.getSystemJavaCompiler()` returns `null`, a trimmed runtime image may omit the `jdk.compiler` implementation. Report a configuration error rather than grading the source code as invalid.

A compilation task can throw an exception when given invalid options or when the file manager hits an error. That is distinct from the compiler running normally and returning `false` due to source errors.

## 3. Standalone Java 17+ Example: Four Verification Cases

The example creates `JavaFileObject` instances from strings, compiles multiple times with **separate classpaths and outputs**, collects diagnostics, and uses a `check` helper to **genuinely fail** if any expectation is violated. `check` explicitly throws `AssertionError`, so it does not depend on whether Java `assert` is enabled via `-ea`.

Create file **`CompileCasesDemo.java`** with the following full contents:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class CompileCasesDemo {
    static final class StringSource extends SimpleJavaFileObject {
        private final String code;

        StringSource(String binaryName, String code) {
            super(URI.create("string:///" +
                    binaryName.replace('.', '/') + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return code;
        }
    }

    record Result(boolean success, boolean hasError) {}

    static Result compile(
            JavaCompiler compiler,
            Path classpath,
            Path output,
            JavaFileObject... sources) throws Exception {
        Files.createDirectories(output);
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (StandardJavaFileManager files = compiler.getStandardFileManager(
                null, Locale.ROOT, StandardCharsets.UTF_8)) {
            boolean success = Boolean.TRUE.equals(
                    compiler.getTask(
                            null,
                            files,
                            diagnostics,
                            List.of("--release", "17", "-proc:none",
                                    "-classpath", classpath.toString(),
                                    "-d", output.toString()),
                            null,
                            List.of(sources))
                    .call());
            boolean hasError = diagnostics.getDiagnostics().stream()
                    .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR);
            return new Result(success, hasError);
        }
    }

    static void check(String label, boolean condition) {
        if (!condition) {
            throw new AssertionError(label);
        }
        System.out.println(label + ": true");
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Compiler not available");
        }

        Path root = Files.createTempDirectory("compiler-cases-");
        try {
            Path empty = Files.createDirectories(root.resolve("empty"));
            Path dependencies = Files.createDirectories(root.resolve("deps"));

            var valid = new StringSource("demo.Hello",
                    "package demo; public class Hello {" +
                    " public static int value() { return 42; } }");
            Result ok = compile(compiler, empty, root.resolve("valid"), valid);
            check("Success", ok.success() && !ok.hasError());
            check("Success class exists",
                    Files.exists(root.resolve("valid/demo/Hello.class")));

            var malformed = new StringSource("demo.Broken",
                    "package demo; public class Broken { int x = ; }");
            Result syntax = compile(compiler, empty, root.resolve("syntax"), malformed);
            check("Syntax failure", !syntax.success());
            check("Syntax ERROR diagnostic", syntax.hasError());

            var consumer = new StringSource("app.UseHelper",
                    "package app; public class UseHelper {" +
                    " public String message() { return lib.Helper.say(); } }");
            Result missing = compile(compiler, empty, root.resolve("missing"), consumer);
            check("Missing dependency fails", !missing.success());
            check("Missing dependency ERROR diagnostic", missing.hasError());

            var helper = new StringSource("lib.Helper",
                    "package lib; public class Helper {" +
                    " public static String say() { return \"ok\"; } }");
            Result lib = compile(compiler, empty, dependencies, helper);
            check("Helper compiled", lib.success() && !lib.hasError());

            Result fixed = compile(compiler, dependencies, root.resolve("fixed"), consumer);
            check("After classpath fix", fixed.success() && !fixed.hasError());
            check("Restored class exists",
                    Files.exists(root.resolve("fixed/app/UseHelper.class")));
        } finally {
            try (var tree = Files.walk(root)) {
                for (Path p : tree.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(p);
                }
            }
        }
    }
}
```

### Compile and Execute

From the directory containing `CompileCasesDemo.java`, using **JDK 17+ with `javac`**:

```bash
javac CompileCasesDemo.java
java CompileCasesDemo
```

**Verified output on JDK 24:**

```text
Success: true
Success class exists: true
Syntax failure: true
Syntax ERROR diagnostic: true
Missing dependency fails: true
Missing dependency ERROR diagnostic: true
Helper compiled: true
After classpath fix: true
Restored class exists: true
```

These are not merely informational messages. Each line is printed only when the `check` condition holds; if any condition is false, `AssertionError` terminates the test program with a failure. No external testing library is required beyond the standard Java API.

The application creates a temporary `root` and subdirectories `empty`, `deps`, `valid`, `syntax`, `missing`, and `fixed`, then cleans up in `finally`. The sources `Hello`, `Broken`, `UseHelper`, and `Helper` exist only as `String`s; bytecode for successful cases is written by the standard file manager to the temporary directories.

## 4. Explaining Design Choices in the Demo

### 4.1. Why Does `StringSource` Use a Virtual URI?

An in-memory Java source unit must be described by a `JavaFileObject`. `StringSource` extends `SimpleJavaFileObject`, initialized with:

```java
URI.create("string:///" +
        binaryName.replace('.', '/') + Kind.SOURCE.extension)
```

For `app.UseHelper`, the virtual URI is `string:///app/UseHelper.java`. It reflects the package and public top-level class name. `getCharContent(...)` returns the source from a `String`; the compiler does not need `app/UseHelper.java` on disk.

The URI is only an **identifier** so the compiler and diagnostics can attach errors to the source; it does not mean Java sends a network request to a `string` URL or writes the source to the filesystem. Never use `Kind.CLASS` for input compilation units containing source.

### 4.2. Why Have `record Result`?

`Result` holds two pieces of information:

- `success`, derived from `Boolean.TRUE.equals(task.call())`;
- `hasError`, the result of scanning `DiagnosticCollector.getDiagnostics()` for `Diagnostic.Kind.ERROR`.

A **passing** test case needs `success == true` and zero errors; an **intended failure** test case needs `success == false` and at least one error. In a real application, keep the full list of diagnostics to display source, line/column, and error explanations. The demo summarizes so stdout is reliably testable across machines.

### 4.3. Why Create a New File Manager for Each Test?

`StandardJavaFileManager` manages inputs, dependencies, and outputs. The demo creates an instance inside `try-with-resources` on each call to `compile(...)` and closes it afterward. This keeps resource lifecycles and individual test scopes clean; in practice the API allows reusing a standard file manager across multiple **sequential** compilation tasks when managed properly.

**Do not call `call()` again on the same task** to test a different source or configuration. Create a new task for each case, especially when changing the classpath. Also, never share one file manager across multiple threads without explicitly verifying thread safety of the implementation.

### 4.4. Meaning of the Compiler Options

```java
List.of(
    "--release", "17",
    "-proc:none",
    "-classpath", classpath.toString(),
    "-d", output.toString())
```

- `--release 17`: requests compilation targeting Java 17 language, platform APIs, and bytecode when supported by the current JDK. It is not a mechanism for automatically supplying third-party libraries.
- `-proc:none`: disables annotation processing for the fixture; prevents unrelated annotation processors from interfering with results. It does not turn the compiler into a security sandbox.
- `-classpath <dir>`: specifies the root where the compiler looks for **application** classes/libraries. `root/empty` lacks `lib.Helper`; `root/deps` contains `lib/Helper.class`.
- `-d <dir>`: specifies where `.class` outputs are written. Packages map to subdirectories, e.g. `app.UseHelper` becomes `app/UseHelper.class`.

The options list consists of separate elements, **not concatenated into a single command-line string**. For classpaths with multiple entries, use the platform-appropriate `File.pathSeparator` rather than hard-coding `;` or `:`.

An empty application classpath **does not remove `java.base`** or Java platform APIs; sources using only standard Java still compile. The goal here is to restrict where the compiler finds **user-written** classes.

## 5. Success Case: Do Not Check Only `call() == true`

The valid source is:

```java
package demo;
public class Hello {
    public static int value() {
        return 42;
    }
}
```

The demo asserts:

```java
check("Success", ok.success() && !ok.hasError());
check("Success class exists",
        Files.exists(root.resolve("valid/demo/Hello.class")));
```

Checking `success` confirms the compiler task completed per contract. Checking `!hasError` confirms there were no `ERROR` diagnostics. Checking the `.class` file detects cases where outputs go to an unintended location or the file manager fails to produce the expected artifact.

**Do not check `Files.exists(...)` alone if reusing an output directory from an earlier run.** Stale bytecode can give a false positive even when the new task failed. The demo uses a fresh output directory inside a unique temporary tree to prevent cross-contamination.

If using a custom output manager writing bytecode to RAM, replace the `Files.exists` check with checking that the bytecode map contains an entry under the right class name with valid data. That is a full in-memory output variant distinct from this demo.

## 6. Syntax Error Case: A Test That Passes When the Compiler Reports Failure

The intentionally broken source:

```java
package demo;
public class Broken {
    int x = ;
}
```

`int x = ;` does not contain a valid Java expression. When calling `compile(...)`, the compiler cannot successfully compile this unit. Two assertions:

```java
check("Syntax failure", !syntax.success());
check("Syntax ERROR diagnostic", syntax.hasError());
```

**Meaning:** a compilation failure in a negative test case does not make the **test suite** fail. Conversely, if the compiler unexpectedly accepted this source, `check` would throw `AssertionError`.

Do not assert by comparing a phrase like "illegal start of expression" verbatim. Error wording, locale, and compiler version can vary. `Diagnostic.Kind.ERROR` together with a fixed source fixture is far more reliable evidence.

In a user-facing application, you can still retrieve the full `getMessage(Locale)` for display. Just do not make variable compiler wording the basis of JDK-independent test assertions.

## 7. Missing Dependency Case: Controlling the Classpath Properly

Consumer source:

```java
package app;
public class UseHelper {
    public String message() {
        return lib.Helper.say();
    }
}
```

This code is **syntactically valid**, yet depends on another class: `lib.Helper`. When testing the missing-dependency case, the compiler receives only `consumer` and a classpath pointing to `root/empty`.

Expected result:

```java
Result missing = compile(compiler, empty, root.resolve("missing"), consumer);
check("Missing dependency fails", !missing.success());
check("Missing dependency ERROR diagnostic", missing.hasError());
```

Why must `-classpath` be **explicit**?

- When omitted, the compiler may fall back to the environment's default classpath or current working directory.
- If a copy of `lib.Helper.class` happens to reside there, the missing-dependency case compiles successfully and the test becomes meaningless.
- If the compiler finds a `Helper.java` source on another source path, it can resolve and implicitly compile it, also invalidating the test.

A good fixture must **actively ensure the dependency is absent**, rather than hoping the test machine lacks the library. In modular projects, besides classpath you must also control `--module-path`, `--module-source-path`, and `requires` as appropriate.

A "cannot find symbol" diagnostic can have many causes: missing JAR, wrong package declaration, misspelled method name, or typo in the source. To prove a missing dependency is the cause, perform the control test immediately afterward.

## 8. Adding the Dependency and Re-Running the Exact Original Source

Valid dependency:

```java
package lib;
public class Helper {
    public static String say() {
        return "ok";
    }
}
```

The demo constructs `new StringSource("lib.Helper", ...)` and compiles it into `root/deps`. Then it passes the **root directory `deps`** to `-classpath` when recompiling `consumer`:

```java
Result lib = compile(compiler, empty, dependencies, helper);
check("Helper compiled", lib.success() && !lib.hasError());

Result fixed = compile(compiler, dependencies, root.resolve("fixed"), consumer);
check("After classpath fix", fixed.success() && !fixed.hasError());
check("Restored class exists",
        Files.exists(root.resolve("fixed/app/UseHelper.class")));
```

Notice **`consumer`'s source is unchanged** between the two compilations. The deliberate change is where dependencies are searched. `deps/lib/Helper.class` satisfies the reference `lib.Helper.say()`. The compiler locates the class on the classpath, so `UseHelper` becomes type-valid.

A classpath entry for classes in packages is **the root directory containing the package hierarchy**, i.e. `deps`, not the direct path to `deps/lib/Helper.class`. If the dependency is packaged in a JAR, the classpath entry is the path to the JAR.

**This tests cause and effect:** the missing-library case fails; the library is supplied; the exact same consumer succeeds. Never alter the consumer source just to make the final case green.

## 9. Reading `DiagnosticCollector` in Real Tests

For an IDE or grading platform, a boolean `hasError` is not enough to identify the offending file and line. You can inspect the `Diagnostic` list and extract fields:

```java
// Illustrative snippet inside a method with a diagnostics collector.
for (Diagnostic<? extends JavaFileObject> d
        : diagnostics.getDiagnostics()) {
    String sourceId = d.getSource() == null
            ? "<unknown>"
            : d.getSource().toUri().toString();

    System.out.printf(
            "kind=%s, source=%s, line=%d, column=%d%n",
            d.getKind(),
            sourceId,
            d.getLineNumber(),
            d.getColumnNumber());
    System.out.println(d.getMessage(Locale.ROOT));
}
```

This is an **additional usage snippet**, not a standalone `main` program. It requires the imports `javax.tools.Diagnostic`, `javax.tools.JavaFileObject`, and `java.util.Locale` as in the main example.

- `getKind()` can be `ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`, etc.
- `getSource()` can be `null` when a diagnostic is not tied to a specific source unit.
- `getLineNumber()` and `getColumnNumber()` can equal `Diagnostic.NOPOS` when no coordinates exist.
- `getCode()` can help with deeper analysis for a specific compiler, though do not assume codes are standardized across all compilers.
- `getMessage(Locale)` is for human readers and may vary by environment or version.

`DiagnosticCollector` receives messages emitted by the compiler through the diagnostic listener. Some messages that cannot be represented as a `Diagnostic` may go through the task's text writer; if a product needs full logs, manage the task's `Writer` as well.

### Should Syntax Errors and Missing Dependencies Be Classified by `getMessage`?

Use messages only as data **for display or diagnostic assistance**, not as the sole proof of root cause in test suites. A syntax-broken source is constructed explicitly; a missing-dependency source is a fixed fixture whose outcome changes with classpath. Those are two independent tests that remain meaningful even if the compiler changes error wording.

## 10. Distinguishing Source Errors from Infrastructure Errors

A reliable test suite design should classify:

| Status | Example | Should the source be blamed? |
| --- | --- | --- |
| No compiler available | `getSystemJavaCompiler() == null` | No. This is a runtime/toolchain issue. |
| Unsupported option | Compiler rejects `--release` or another flag | No. This is compiler configuration. |
| File manager error | Cannot create output, missing I/O permissions, inaccessible dependency path | Not yet. Fix the environment and retry. |
| Task runs and emits `ERROR` for broken source | `int x = ;` | Grounded evidence of a syntax fixture error. |
| Task runs and emits `ERROR` because library is absent | `lib.Helper` absent from controlled classpath | Grounded evidence of a missing dependency. |
| Exact same consumer succeeds when library is added | `UseHelper` compiles with `deps` | Confirms the earlier missing-dependency diagnosis. |

`JavaCompiler.getTask(...)` creates a task; `call()` executes compilation. Never re-invoke the same task expecting it to run again with a new classpath; create a new task.

If the compiler or an application-provided file manager hits a severe failure, the API may throw an exception. Do not catch all exceptions and turn them into `Result(false, true)`, because doing so misrepresents diagnostics and hides real faults.

## 11. Isolating In-Memory Compilation Tests

The following practices make tests reproducible:

1. **Create a fresh temporary directory per test suite.** When different fixtures share a class directory, old bytecode can accidentally be picked up as an available dependency.
2. **Use a dedicated output directory per compilation.** This ensures you verify new artifacts without stale `.class` files from prior runs.
3. **Pass an explicit classpath.** Do not rely accidentally on an ambient `CLASSPATH` environment variable or IDE configuration.
4. **Control the source path.** When `.java` files exist on disk, the compiler can discover additional sources depending on configuration; in this lesson's test suite, all target sources are explicit `StringSource`s.
5. **Use a new collector per task.** Do not carry syntax errors into dependency tests because the same collector still holds old entries.
6. **Close the file manager.** `try-with-resources` keeps resource lifetimes explicit; long-term, you can optimize by reusing a manager across sequential tasks where appropriate.
7. **Keep the source identical in control tests.** Changing source content alongside the classpath no longer proves the dependency caused the difference.
8. **Do not parse messages in a single language.** Rely on `Kind`, source, position, and fixture setup.
9. **Specify the release explicitly.** For example, `--release 17`; the runtime JDK running the compiler must support that target.
10. **Clean up artifacts in `finally`.** Avoid accumulating files on CI runners over many test runs.

In multithreaded unit tests, do not share a single output directory or a dynamic classpath being mutated by another thread. Limit uncontrolled concurrent compilation requests, especially for user-supplied source code.

## 12. Source in RAM Does Not Mean Output in RAM

In the full runnable program:

- Java sources are `String`s.
- `StringSource` creates `JavaFileObject.Kind.SOURCE` with a virtual URI.
- `JavaCompiler` takes these units and executes the task.
- `StandardJavaFileManager` writes `.class` files to the directory specified via `-d`.

If you want `.class` bytecode in RAM too:

1. Use an output `JavaFileObject` of kind `CLASS` backed by a byte-writing buffer.
2. Use `ForwardingJavaFileManager` or an equivalent file manager to override `getJavaFileForOutput(...)`.
3. Collect bytes keyed by class name instead of checking `Files.exists(...)`.
4. When testing missing dependencies, supply that bytecode to the file manager/classpath in a controlled manner.
5. If generated classes must be executed, add a separate class loading/execution step. `JavaCompiler` does not automatically run `main` of compiled classes.

The success/failure/dependency test logic stays identical. Only how **outputs are verified and supplied** changes.

## 13. Extended Scenarios Worth Testing in Production

| Category | Test suggestion |
| --- | --- |
| Multiple sources in one task | `List.of(apiSource, implSource)` so the compiler resolves types across compilation units. |
| Dependency packaged in a JAR | Place the JAR on the classpath and verify the consumer compiles cleanly. |
| Right dependency name, wrong version | Class exists yet lacks a method/signature: a completely different error from missing class. |
| Wrong package or public class name | Verify the source URI must match the class name; do not confuse filename errors with dependency errors. |
| Named modules | Use `--module-path`, `requires`, and `module-info.java` if the project actually uses JPMS. |
| Unavailable compiler | Separate runtime error instead of attributing it as a student code error. |
| Multiple diagnostics | Verify the application preserves kind/source/line/column for every error rather than a single boolean. |
| Unicode source | Ensure bytes → String decoding uses the right charset before constructing `StringSource`. |
| Concurrent builds | Avoid shared output roots or uncoordinated file managers; verify cleanup. |
| Annotation processing | Use `-proc:none` if unneeded; if needed, select trusted processors and paths. |

You do not need JUnit to follow this lesson: the `check` helper provides a minimal automated check. When moving into a project with a test framework, replace it with the framework's assertions while keeping the same fixture, classpath, diagnostic, and output isolation.

## 14. Common Pitfalls

**Pitfall 1 — Checking only `call() == false`.** Failures can stem from syntax, missing classes, compiler options, or the file manager. Inspect diagnostics and environment explicitly.

**Pitfall 2 — Failing to create a truly empty classpath.** The compiler may accidentally find the dependency on the test machine and pass. Point `-classpath` to a dedicated empty directory.

**Pitfall 3 — Reusing old output.** `Files.exists(...class)` can pass because of a prior artifact. Isolate output per request and clean up after tests.

**Pitfall 4 — Changing both source and dependency.** The classpath-fix case no longer proves causality. Reuse the exact `consumer` that failed earlier.

**Pitfall 5 — Hard-coding error strings.** Messages vary across JDKs and locales. Use `Diagnostic.Kind.ERROR` and fixture setup, reserving messages for human display.

**Pitfall 6 — Using Java `assert` and forgetting `-ea`.** Java assertions may be disabled. Use a test framework's assertions or explicitly throw `AssertionError` like `check(...)`.

**Pitfall 7 — Assuming in-memory source writes nothing to disk.** `StringSource` only keeps source in RAM; the standard file manager still writes bytecode per `-d`.

**Pitfall 8 — Thinking `-proc:none` or `--release` is a sandbox.** These options control compilation and target version; they do not substitute for isolating untrusted code.

## 15. Security and Limits When Testing Untrusted Code

A system accepting external Java source must distinguish **compiling** from **running bytecode**. Although `CompilationTask.call()` does not invoke `main` of the output, compilation still consumes CPU, memory, and I/O, and can encounter huge sources or hard-to-bound dependency graphs.

- Bound source size, number of compilation units, time, memory, disk usage, and concurrency.
- Never let users arbitrarily specify processor paths, classpaths, or output directories in a privileged JVM.
- This fixture uses `-proc:none` to disable annotation processing; if you deliberately enable processors/plugins, understand they can execute code during compilation.
- Consider running compilation in an isolated process/container when inputs are untrusted and could affect service stability.
- Do not directly load or execute newly generated classes in a JVM serving user requests. Running code is a separate problem with strict containment requirements.
- Never treat the compiler returning `true` as proof that the compiled code is safe or free of runtime faults.

## 16. Self-Check Questions

**1. Source `demo.Hello` is valid; is checking that `Hello.class` exists enough for the test to pass?**

No. The file could be left over from an earlier run. Verify `call() == true`, appropriate diagnostics, and the artifact inside an isolated output directory.

**2. The compiler rejects source `int x = ;`. Is that a test failure?**

No. When intentionally testing that the compiler rejects invalid syntax, `call() == false` with an `ERROR` is a **passing** test outcome.

**3. How do you prove a source is missing a dependency rather than having a syntax error?**

Use a syntactically valid source referencing a known class, compile it with a classpath lacking that class, then recompile **the exact same source** after adding that dependency; expect failure followed by success.

**4. Why pass the root `deps` to the classpath instead of the file `deps/lib/Helper.class`?**

Classpaths take root directories of package hierarchies or JAR files. The compiler resolves `lib/Helper.class` beneath a root automatically.

**5. Why is `Diagnostic.Kind.ERROR` usually better than matching verbatim error messages?**

`Kind` is part of the standard API; message phrasing can change across compilers, JDKs, and locales. Test causality should be backed by fixtures and controlled classpath changes.

**6. Does `--release 17` automatically supply `lib.Helper`?**

No. It constrains target language, bytecode, and Java platform APIs. Application dependencies must still be supplied via compilation units or an appropriate classpath/module path.

**7. If `getSystemJavaCompiler() == null`, should you return "invalid source"?**

No. That is an environment/compiler availability error. Handle and report that the JDK or runtime image is missing `jdk.compiler`.

## Current Official Documentation

- [Java SE 26 — `JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): invoking `getTask`, `call`, diagnostics, and standard file managers.
- [Java SE 26 — `SimpleJavaFileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html): Java source as a String and virtual URIs.
- [Java SE 26 — `DiagnosticCollector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DiagnosticCollector.html): collecting structured diagnostics.
- [Java SE 26 — `StandardJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): managing dependencies and outputs.
- [Java SE 26 — `javac`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `--class-path`, `-d`, `--release`, `-proc:none`, and how dependent classes are located.

**Key takeaway:** Testing in-memory compilation requires controlling **source, classpath, diagnostics, and output**. The three core cases are **success**, **failure due to invalid source**, and **failure due to missing dependency**; to confirm the last case, add the dependency and recompile **the exact original source**. A negative test passes when the compiler rejects the input as expected.
