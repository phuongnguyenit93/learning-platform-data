# JSR 199 and the Need to Compile Java Programmatically

## Learning Objectives

After this lesson, you will be able to:

- Explain what problem **JSR 199 (Java Compiler API)** solves and why it is still used in modern Java.
- Distinguish between **compiling** source code into `.class` files and **loading and running** compiled code; understand what the Java Compiler API does and does not do.
- Call `ToolProvider.getSystemJavaCompiler()`, and use `JavaCompiler.getTask(...)`, `JavaFileObject`, `StandardJavaFileManager`, and `DiagnosticCollector` to compile Java directly inside an application.
- Write and run a Java 17+ program that compiles source stored in a string, collects structured errors, and configures `--release` and an output directory.
- Know when you need the API instead of invoking a command-line tool, as well as how to handle the classpath, modules, annotation processing, resource lifecycle, and untrusted source code.

**Scope:** JSR 199 was introduced in Java 6, yet `javax.tools` and `JavaCompiler` **remain the standard API in active use**. The examples use Java 17+ and current packaging practices; they do not rely on obsolete Java tool mechanisms.

## 1. Why Would a Program Need to Compile Java?

Normally, a developer types:

```bash
javac -d out src/example/Hello.java
java -cp out example.Hello
```

`javac` turns `.java` source code into `.class` bytecode; the `java` command then loads the class and runs the program. However, many applications **must initiate or control the compilation step itself**:

| Real-world use case | Why compile directly inside the program? |
| --- | --- |
| IDEs, editors, and educational tools | Check code, display errors with line/column numbers, and provide feedback as the user edits. |
| Online judges or Java exercise platforms | Accept source code, compile automatically, and distinguish syntax/type errors from runtime errors. |
| Source code generation systems from schemas or templates | Generate Java classes, then validate/transform them into `.class` files within a Java-orchestrated pipeline. |
| Build, testing, or compatibility-checking tools | Proactively select the file set, classpath, and Java version, and process results as structured data. |
| Certain internal extension systems | Compile system-generated code, then **in a separate step** inspect, package, or load the artifact if permitted. |

The common essence: **the source code or compilation arguments are only available while the application is running**, or the application needs to receive errors as data for further processing.

Dynamic compilation is not always necessary. For a typical application with fixed source code, let Maven/Gradle or your build tool compile **before deployment**. If you only need to call code already present in a dependency, there is no need to create a compiler task.

A comparative example:

```text
Typical flow:
.java --(javac at build time)--> .class/JAR --(java)--> run

JSR 199:
Java application --(JavaCompiler API)--> compiler task
                  --(JavaFileObject)--> source code
                  <--(Diagnostic)----- structured errors/warnings
                  <--(output)--------- .class (or target defined by the file manager)
                                            |
                                            v
                                separate load/run step, if any
```

**Compiling does not mean executing the newly compiled program.** Simply obtaining `.class` files does not automatically invoke `main()`, create a class loader, or execute the resulting class's code. Specifically, **annotation processors or compiler plugins**, if enabled, can execute code during the compilation phase itself; therefore, they must be managed separately (see the safety section).

## 2. What Is JSR 199 and How Does It Apply Today?

**JSR 199** is the specification that standardizes the interface for a Java program to locate and invoke the Java compiler tool, supply input sources, receive diagnostics, and customize how the compiler reads/writes files. The core API resides in the **`javax.tools`** package.

In the modern Java module architecture:

- **`java.compiler`**: the standard module defining the API and interfaces such as `JavaCompiler`, `JavaFileManager`, `JavaFileObject`, `Diagnostic`, and `ToolProvider`.
- **`jdk.compiler`**: the JDK module providing the system compiler implementation (corresponding to `javac`). It may be absent in a runtime image depending on how it is packaged.
- A **named module** application that uses the API directly must declare `requires java.compiler;` in `module-info.java`. Applications running on the traditional classpath do not need to create a `module-info.java` file.

Common point of confusion: the package name is still **`javax.tools`**, not a Jakarta API. This API was not replaced simply because modern applications use Java 9+ modules.

Obtaining the system compiler:

```java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException(
            "A JDK with the system Java compiler is required");
}
```

`getSystemJavaCompiler()` **can return `null`** when the runtime does not provide a compiler. Just because a system can run Java bytecode does not mean its runtime includes the `jdk.compiler` module. For containers or stripped-down `jlink` runtime images, proactively check whether the compiler is available before enabling compilation features.

**JSR 199 vs. JSR 269:** JSR 199 invokes and orchestrates the compiler. JSR 269 describes **annotation processing**; if a compiler task enables processors, those processors can run during compilation. The two capabilities are related but serve different purposes.

## 3. Core Components of the Compiler API

| Component | Primary role |
| --- | --- |
| `ToolProvider` | Looks up the system compiler via `getSystemJavaCompiler()`. |
| `JavaCompiler` | The compiler interface; creates `StandardJavaFileManager` and `CompilationTask`. |
| `JavaCompiler.CompilationTask` | Represents **a single compilation run**; call `call()` to execute it and obtain a success/failure result. |
| `JavaFileObject` | Abstracts a `.java` source or compilation-related file; does not have to be a file on disk. |
| `SimpleJavaFileObject` | Convenient base class when building a custom `JavaFileObject`, such as Java source stored in a `String`. |
| `StandardJavaFileManager` | The compiler's default file manager; handles source files, dependencies, and outputs at standard locations. |
| `DiagnosticCollector<JavaFileObject>` | Collects compiler errors, warnings, and notes as `Diagnostic` objects. |
| `Diagnostic` | Provides message kind (`ERROR`, `WARNING`, ...), line/column position, diagnostic code, and message text. |
| `JavaFileManager` / `ForwardingJavaFileManager` | Extends or delegates read/write mechanisms, useful when in-memory storage, virtual filesystems, or special outputs are needed. |

Typical workflow:

1. Verify that the compiler is present.
2. Prepare one or more `JavaFileObject` instances representing the source code.
3. Create a `DiagnosticCollector` if you need to store error-reporting results.
4. Create a `StandardJavaFileManager` inside a `try-with-resources` block.
5. Call `compiler.getTask(...)` with the sources, compiler options, and output destination.
6. Call `task.call()`; if it returns `true`, the compilation succeeded according to the compiler.
7. Read the diagnostics and process the output artifacts. Close the file manager when it is no longer needed.

**`getTask(...)` creates the task; `call()` is what executes the compilation.** `CompilationTask` is not a command that runs automatically in the background, and should not be treated as an already-started background job.

## 4. Complete Java 17+ Example: Compiling a Java String and Collecting Errors

The following example **requires no Maven/Gradle or libraries outside the JDK**. The program obtains the current compiler, wraps source code in `StringSource`, compiles a valid class and a syntactically invalid class, and then reports success/failure. It does not execute the generated bytecode in order to keep the scope focused on the Compiler API.

Create the file **`CompilerApiDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class CompilerApiDemo {
    private static final class StringSource extends SimpleJavaFileObject {
        private final String text;

        StringSource(String className, String text) {
            super(URI.create("string:///" +
                    className.replace('.', '/') + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.text = text;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }
    }

    private static boolean compile(
            JavaCompiler compiler,
            StandardJavaFileManager fileManager,
            DiagnosticCollector<JavaFileObject> messages,
            Path output,
            JavaFileObject source) {
        List<String> options = List.of(
                "--release", "17", "-proc:none", "-d", output.toString());

        Boolean result = compiler.getTask(
                null, fileManager, messages, options, null, List.of(source))
                .call();
        return Boolean.TRUE.equals(result);
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "A JDK with the system Java compiler is required");
        }

        Path output = Files.createTempDirectory("jsr199-demo-");
        try (StandardJavaFileManager files = compiler.getStandardFileManager(
                null, Locale.ROOT, StandardCharsets.UTF_8)) {
            JavaFileObject good = new StringSource(
                    "demo.Greeter",
                    "package demo; public class Greeter {" +
                    " public static String message() { return \"OK\"; } }");

            var goodMessages = new DiagnosticCollector<JavaFileObject>();
            boolean goodOk = compile(compiler, files, goodMessages, output, good);
            System.out.println("Good source compiles: " + goodOk);
            System.out.println("Class file exists: " +
                    Files.exists(output.resolve("demo/Greeter.class")));

            JavaFileObject bad = new StringSource(
                    "demo.Broken",
                    "package demo; public class Broken { int x = ; }");

            var badMessages = new DiagnosticCollector<JavaFileObject>();
            boolean badOk = compile(compiler, files, badMessages, output, bad);
            System.out.println("Bad source compiles: " + badOk);

            boolean hasError = badMessages.getDiagnostics().stream()
                    .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR);
            System.out.println("Error diagnostic received: " + hasError);
        } finally {
            Files.deleteIfExists(output.resolve("demo/Greeter.class"));
            Files.deleteIfExists(output.resolve("demo"));
            Files.deleteIfExists(output);
        }
    }
}
```

### Compile and Run

From the directory containing `CompilerApiDemo.java`, with **JDK 17+ including the compiler**:

```bash
javac CompilerApiDemo.java
java CompilerApiDemo
```

**Expected output** (verified with JDK 21):

```text
Good source compiles: true
Class file exists: true
Bad source compiles: false
Error diagnostic received: true
```

The program cleans up the temporary output directory after finishing. The output is the `.class` file for `demo.Greeter`, placed temporarily at `<temp>/demo/Greeter.class` during verification; `demo.Broken` fails to compile.

The verbatim compiler error message is not printed to `stdout` because detailed diagnostic wording and language can depend on the compiler/JDK/locale. What is reliably verified here is that invalid code produces at least one `Diagnostic.Kind.ERROR`.

### Explaining Each Key Component

**Java source from a `String`:** `StringSource` extends `SimpleJavaFileObject`. The URI `string:///demo/Greeter.java` and `Kind.SOURCE` tell the compiler that this is a compilation unit whose name corresponds to the class `demo.Greeter`. `getCharContent(...)` returns the source content; therefore, there is no need to create `demo/Greeter.java` on the filesystem.

**File manager:** `getStandardFileManager(...)` returns a file manager that supports standard paths and outputs. Here, `try-with-resources` is used to close resources when finished. A file manager can be reused across **multiple sequential compilation runs** if you need to reduce setup overhead.

**Compiler options:** `--release 17` requests language features, platform APIs, and bytecode target matching Java 17; `-d <path>` sets the directory where `.class` files are written; `-proc:none` explicitly disables annotation processing in the example. Options are passed as a `List<String>`, not concatenated into a single command-line string.

**Diagnostics:** each compilation run uses its own `DiagnosticCollector`. `getTask(...)` receives the collector, then `call()` executes the task; afterward, you read `getDiagnostics()`. Using a fresh collector avoids mixing errors across runs and allows the application to associate errors accurately with the document being edited.

**Result:** `call()` returns a `Boolean`; the example uses `Boolean.TRUE.equals(result)`. When the code has a syntax error, the method returns `false` and error messages are collected, rather than requiring the application to parse text printed to the console.

**Class loading and execution:** the example only verifies the existence of the `.class` file. If you later need to load the class, that is a separate step with a `ClassLoader` and appropriate security boundaries; **JSR 199 does not automatically execute the `message()` method**.

## 5. What If the Source Code Already Exists on Disk?

`SimpleJavaFileObject` is not always needed. With an existing `src/example/Hello.java` file, `StandardJavaFileManager` can convert paths into a list of compilation units:

```java
// Snippet for integration into a program that already has compiler and fileManager,
// not a standalone main program.
Iterable<? extends JavaFileObject> files =
        fileManager.getJavaFileObjectsFromPaths(
                List.of(Path.of("src/example/Hello.java")));

var diagnostics = new DiagnosticCollector<JavaFileObject>();
boolean ok = Boolean.TRUE.equals(
        compiler.getTask(
                null,
                fileManager,
                diagnostics,
                List.of("--release", "17", "-proc:none", "-d", "out"),
                null,
                files)
        .call());
```

Here, `out` must be an output path suitable for the environment (create the directory before compiling if needed). The snippet above illustrates an approach using a real source file without repeating the entire complete program.

When a project has dependencies:

- Configure `--class-path` / `-classpath` for the required classpath dependencies; do not assume the compiler will automatically know every dependency of the calling application.
- For named modules, use `--module-path`, `--module-source-path`, and appropriate module options matching the actual build layout.
- For code targeting Java 17, prefer `--release 17` over setting only the bytecode target; `--release` also checks the corresponding platform APIs.
- Source/output/dependency paths must be controlled; do not take untrusted input directly and concatenate it into a shell command.

If the compiler processes multiple interdependent source files, pass all necessary compilation units or configure the source path appropriately. Do not arbitrarily compile one file at a time and assume the compiler will find all other types.

## 6. Structured Diagnostics Instead of Reading `stderr`

In an IDE or code evaluation system, a generic message like "compilation failed" is usually not enough. A `Diagnostic` can give you:

- `getKind()`: `ERROR`, `WARNING`, `MANDATORY_WARNING`, `NOTE`...;
- `getSource()`: the corresponding source unit (may be `null` for some global messages);
- `getLineNumber()` / `getColumnNumber()`: error position according to the compiler; if unavailable, usually `Diagnostic.NOPOS`;
- `getCode()`: a compiler-dependent diagnostic code, useful in some systems;
- `getMessage(Locale)`: a human-readable message localized to the given locale when supported.

Additional processing snippet, assuming `DiagnosticCollector<JavaFileObject> diagnostics` already exists:

```java
for (Diagnostic<? extends JavaFileObject> d
        : diagnostics.getDiagnostics()) {
    if (d.getKind() == Diagnostic.Kind.ERROR) {
        String source = d.getSource() == null
                ? "<unknown>"
                : d.getSource().toUri().toString();

        System.out.printf(
                "Source=%s, line=%d, column=%d, kind=%s%n",
                source,
                d.getLineNumber(),
                d.getColumnNumber(),
                d.getKind());
        System.out.println(d.getMessage(Locale.ROOT));
    }
}
```

This is an **illustrative snippet inside a method**, using imports `javax.tools.Diagnostic` and `java.util.Locale`. Exact messages and positions depend on the source/compiler; do not hard-code logic against a specific error string. Across multiple compilation runs, group collectors by run or document so the UI displays errors on the right file.

**Note:** `DiagnosticCollector` captures messages emitted through the listener; the API documentation permits the compiler to write certain diagnostics that cannot be represented as a `Diagnostic` to a separate output stream. A serious system should also manage text output when needed rather than assuming the collector captures every single message.

## 7. When Do `getTask(...)` and `run(...)` Differ?

`JavaCompiler` has two common usage patterns:

| Invocation style | Best suited when | Result and limitations |
| --- | --- | --- |
| `compiler.getTask(writer, manager, diagnostics, options, classes, units).call()` | You want a structured interface, `JavaFileObject` from files/strings, structured diagnostics, and a custom file manager. | `call()` returns `Boolean`; most applications integrating the compiler choose this approach. |
| `compiler.run(in, out, err, args...)` | You want to invoke the compiler like a command-line tool via the API and handle I/O streams. | Returns an **`int` status code**, does not provide a `DiagnosticCollector` with the structure of `getTask`; closer to passing CLI tool arguments. |

A tool-style invocation example, **illustrative only when the files and directories already exist**:

```java
int status = compiler.run(
        null,
        System.out,
        System.err,
        "-proc:none",
        "--release", "17",
        "-d", "out",
        "src/example/Hello.java");

if (status != 0) {
    throw new IllegalStateException("javac failed: status=" + status);
}
```

Do not confuse this `run(...)` with the `java` command for executing a compiled program. `JavaCompiler.run(...)` is still **compilation**.

Choose `getTask(...)` when the system needs per-run control over source objects, file managers, diagnostics, locale, and results.

## 8. Fully In-Memory Compilation: Understanding the Scope

There are two distinct levels of requirement:

1. **Java source in memory:** such as `StringSource` in the example; no physical `.java` file is needed. This is a common capability and sufficient for many code checkers.
2. **`.class` output also in memory:** this does not happen automatically just from using `StringSource`. You must build an appropriate `JavaFileManager`/`JavaFileObject` to capture the class bytes, typically by wrapping `StandardJavaFileManager` with `ForwardingJavaFileManager` and overriding where the compiler creates outputs.

If you plan to load bytecode in memory, the responsible `ClassLoader` must receive and define the classes with clear lifecycle management. The Compiler API is only responsible for turning source into artifacts; loading/execution is an independent concern.

A task using classes across multiple compilation runs can fail because:

- the class version already loaded in an old class loader differs from the new bytecode;
- the classpath lacks a dependency or does not match the binary name;
- output from a previous run still exists and causes confusion;
- the module/class loader cannot see the proper API/runtime dependencies.

Depending on requirements, writing `.class` files to an isolated temporary directory and processing the artifacts in a separate process is often easier to control than putting all loaders and bytecode into the application's memory.

## 9. Java Versions, Annotation Processing, and Safety

### 9.1. Choosing Version and Classpath

- **Runtime needs the compiler:** ensure the `jdk.compiler` module is present. In a full JDK environment, `ToolProvider.getSystemJavaCompiler()` usually returns the system compiler; in some stripped-down runtime images it returns `null`.
- **`--release`:** locks the target Java version along with its corresponding platform APIs. For example, when running the compiler from JDK 21/24/26 while compiling for Java 17, use `--release 17`; the compiler must support the chosen target version.
- **Classpath/module path:** explicitly specify the dependencies the source is allowed to use. The compiler's classpath does not automatically equal the calling application's runtime classpath in every environment.
- **Character encoding:** if source files reside on disk, specify the charset explicitly (for instance UTF-8 via `getStandardFileManager(..., StandardCharsets.UTF_8)`) when appropriate; the URI and content of `StringSource` are already character strings inside the JVM.

### 9.2. Annotation Processing Can Execute Code During Compilation

`javax.annotation.processing` is a current, useful capability for many code generation tools. However, a compiler task can **run processors** if enabled/configured. Therefore:

- The self-compiling source example above chooses **`-proc:none`** to explicitly disable annotation processing.
- If your application genuinely needs processors, proactively configure trusted processors/paths and control their versions, errors, permissions, and lifecycle.
- **Starting in JDK 23**, `javac` requires explicit configuration to enable annotation processing rather than automatically discovering processors solely from the classpath as some older JDKs did. Do not write logic that depends on defaults that vary across JDK releases; always set an explicit option (`-proc:none` when not needed; appropriate processing configuration when needed).

This is an operational difference active in modern Java, not advice to rely on historical behavior.

### 9.3. Compiling Untrusted Code Is Not a Sandbox

An online judge or system accepting third-party code must separate two risks:

- **The compiler task:** can consume CPU/memory/disk; annotation processors, plugins, or configured components can execute code during compilation. Disabling processing does not turn the compiler itself into a sandbox.
- **Running the artifact:** the generated `.class` code is arbitrary code; **do not load and run it directly inside the service JVM** simply because compilation succeeded.

For untrusted input, use an appropriately isolated process/container with limits on time, CPU, memory, I/O, filesystem/network permissions, file count, and input size; do not turn the compiler inside a web server into an unrestricted execution mechanism. Control compiler options and paths, and avoid letting users arbitrarily add processors/plugins to the execution environment.

**Do not equate `-proc:none` with an absolute security measure**: it only addresses the scope of annotation processing.

## 10. Designing a Production Compiler Integration API

A clean, testable compilation service typically accepts:

```text
CompileRequest {
  sourceName     // e.g., demo.Greeter
  sourceText     // Java source or list of sources
  targetRelease  // e.g., 17, checked against the current JDK compiler
  dependencies   // allowed classpath/module path
}

CompileResult {
  success        // compiler result
  diagnostics    // kind, source, line, column, message
  artifacts      // paths/bytecode produced by the file manager
}
```

The names above only represent an **illustrative data contract**, not standard classes or methods of JSR 199.

A sensible processing pipeline:

1. **Validate request:** enforce limits on size, class/file names, encoding, release version, paths, and dependencies.
2. **Resolve compiler:** verify that the compiler is available and supports the target.
3. **Prepare units and file manager:** create `JavaFileObject` instances, choose an isolated output, and ensure resources will be closed.
4. **Invoke task:** pass exact options, disable processors if unneeded, and call `getTask(...).call()`.
5. **Normalize diagnostics:** convert `Diagnostic` objects into information sufficient for the UI, avoiding dependence on exact JDK-specific text.
6. **Publish result:** only publish artifacts from successful runs; manage temporary outputs and prevent stale files from causing false conclusions.
7. **Separate execution:** if you need to run the compiled code, do so in a separate step with an isolation policy.

If there are multiple compilation tasks, do not share a closed file manager or a single output directory across concurrent requests without coordination. The `JavaCompiler` documentation permits reusing a standard file manager to reduce overhead across **sequential compilations**; that is not proof that every implementation/file manager is safe for concurrent sharing.

## 11. Common Pitfalls and How to Fix Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `getSystemJavaCompiler() == null` | Runtime lacks a system compiler implementation. | Use a JDK/runtime image with `jdk.compiler` or configure an appropriate compiler provider. |
| Task `call()` returns `false` | Compilation error; diagnostics may contain details. | Display `Diagnostic.Kind.ERROR`, line/column, and source to the user. |
| String source reports class name mismatch | URI, package, and public class name do not match. | Set URI `string:///demo/Greeter.java` for `package demo; public class Greeter`. |
| Compile cannot find dependency symbol | Missing classpath/module path or required sources. | Check `--class-path`, `--module-path`, units, and target release. |
| Compile succeeds but `.class` is not in expected place | Output is determined by the file manager/options. | Verify `-d` and the actual path; check diagnostics and artifacts. |
| Program targets Java 17 but uses newer APIs | Setting only bytecode target is not enough for platform APIs. | Use `--release 17` and check that the compiler supports that release. |
| Annotation processor runs unexpectedly | Compiler/path configuration enables processing. | Explicitly set `-proc:none` if unneeded; if needed, select only trusted processors. |
| Diagnostic messages vary across machines | Different locale or compiler/JDK. | Handle via `kind`, `source`, `line`, `column`; do not parse messages as a stable protocol. |
| Source compiles successfully but application does not run | Compile and run are two separate stages. | Check the class loader, runtime dependencies, execution command, and separate output. |

## 12. Self-Check Questions

**1. Why does an IDE application use `JavaCompiler.getTask(...)` instead of just running a shell command?**

Because the API allows passing sources via `JavaFileObject`, retrieving structured diagnostics, and controlling the file manager/compiler options directly in Java. An external `javac` process still has its place, especially when isolation is required, but reading logs does not provide the same object model as `DiagnosticCollector`.

**2. Does `JavaCompiler.getTask(...)` compile the code immediately?**

No. That step creates the `CompilationTask`. Calling `call()` executes the task.

**3. Can you use a string as source without creating a `.java` file on disk?**

Yes. Create an appropriate `JavaFileObject`, typically using `SimpleJavaFileObject` and overriding `getCharContent(...)`. To keep `.class` output in memory as well, you must add a custom output file manager.

**4. Does `call()` returning `true` mean an application with a new `main` method will run automatically?**

No. Success only indicates that the compiler task compiled successfully; loading/running the bytecode is an independent job.

**5. Why does the example use `-proc:none`?**

To make clear that the lesson is testing source compilation without needing to run annotation processors. This is an intentional configuration consistent across JDKs; it does not replace isolation measures for untrusted input.

**6. Do you need to migrate `javax.tools` to a different package name when moving to modern JDKs?**

No. `javax.tools` remains the standard package of the `java.compiler` module; `jdk.compiler` provides the system compiler implementation on the corresponding JDK.

## Official and Actively Maintained References

- [JCP — JSR 199 Java Compiler API](https://jcp.org/aboutJava/communityprocess/final/jsr199/index.html): original specification for invoking the compiler programmatically.
- [Java SE 26 — `javax.tools.JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, diagnostics, standard file manager, and extensibility.
- [Java SE 26 — `javax.tools.ToolProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ToolProvider.html): obtaining the system compiler and unavailability cases.
- [Java SE 26 — `java.compiler` module](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/module-summary.html): standard API in the Java module system.
- [Java SE 26 — `jdk.compiler` module](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/module-summary.html): `javac` and system compiler implementation.
- [JDK 23 Release Notes — annotation processing default change](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): why processors must be configured explicitly.

**Key takeaway:** JSR 199 allows a Java program to orchestrate the compiler through a **standard API**: supply sources, set options, execute tasks, collect diagnostics, and retrieve outputs. Apply dynamic compilation only when genuinely needed; manage compiler/runtime, dependencies, and security separately. Successful compilation **does not automatically load or run** the generated class.
