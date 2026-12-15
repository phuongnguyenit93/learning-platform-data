# Testing Annotation Processors with the Java Compiler API

## 1. Why Test a Processor Through an Actual Compilation?

An annotation processor is Java code executing **inside a compilation task**, typically to validate annotation rules or generate new sources, classes, and resources. Testing a processor solely by calling its `process(...)` method directly **does not faithfully simulate** the environment `javac` provides: `ProcessingEnvironment`, `RoundEnvironment`, `Element`, `TypeMirror`, `Filer`, and `Messager` each enforce their own contracts.

The **Java Compiler API** in module `java.compiler` lets a Java program launch a compilation task right inside the test JVM. You can supply fixture sources, enable the exact annotation processor, capture diagnostics, and inspect artifacts produced by the processor. This is integration testing at the **compiler invocation** level, not runtime reflection on annotation classes.

A reliable processor test must verify all three result layers:

1. **Compilation outcome:** Did `JavaCompiler.CompilationTask.call()` return `true` or `false`?
2. **Diagnostics:** Which `Diagnostic`s were emitted? Is there a `Diagnostic.Kind.ERROR` when annotation configuration is invalid?
3. **Processor outputs:** Were `.java` files generated with the right names and contents? Did generated sources successfully compile into `.class` files?

In addition to success and failure scenarios, include a **disabled-processor control** using `-proc:none`. A class with a valid annotation compiles cleanly **even when the processor never runs**. Therefore, asserting `call() == true` alone does not prove the annotation processor executed.

### Expected Results in This Lab

| Scenario | Input | Processor | `call()` | Diagnostics | Generated File |
| --- | --- | --- | --- | --- | --- |
| Valid annotation | `@RequiredId("alpha")` | Explicitly enabled | `true` | No ERROR | `ValidCaseIdInfo.java` and `ValidCaseIdInfo.class` exist |
| Invalid annotation | `@RequiredId("")` | Explicitly enabled | `false` | ERROR from `Messager` | `InvalidCaseIdInfo.java` not created |
| Disabled-processor control | `@RequiredId("alpha")` | `-proc:none` | `true` | No ERROR | `DisabledCaseIdInfo.java` not created |

The third scenario is a **negative control** that catches tests or build setups that accidentally rely on default annotation processing.

## 2. Current APIs to Understand

| API | Role in Testing |
| --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Obtains the compiler implementation in the current JDK environment; may return `null` if the runtime image lacks a compiler |
| `JavaCompiler` | Creates compilation tasks |
| `JavaCompiler.CompilationTask` | Represents one compilation run; invoke `call()` to execute; a task is single-use |
| `StandardJavaFileManager` | Converts `Path`s to `JavaFileObject`s and manages compiler inputs/outputs |
| `JavaFileObject` | Abstraction for a source unit processed by the compiler |
| `DiagnosticCollector<JavaFileObject>` | Collects diagnostics emitted by the compiler and processors |
| `Diagnostic.Kind.ERROR` | Identifies meaningful build failures |
| `AbstractProcessor` | Base class for the processor under test |
| `ProcessingEnvironment.getFiler()` | Creates generated sources |
| `ProcessingEnvironment.getMessager()` | Reports annotation errors attached to `Element`s |
| `RoundEnvironment` | Lists annotated elements within a processing round |

Processing flow:

~~~text
Java fixture source (.java)
     |
     v
JavaCompiler + StandardJavaFileManager + compiler options
     |
     +--> processor path holds compiled processor classes
     |
     v
CompilationTask.call()
     |
     +--> javac invokes processor via RoundEnvironment
     |       |
     |       +--> Messager emits ERROR if input is invalid
     |       +--> Filer creates generated .java if input is valid
     |
     +--> compiler processes generated source in next round
     |
     v
Boolean result + DiagnosticCollector + output directories
     |
     v
Assertions: compile status / errors / generated .java / generated .class / content
~~~

**Keep the two classpaths distinct:** `-classpath` is where the compiler finds types referenced by fixture sources; `-processorpath` is where the compiler finds **processor code** to execute. In the lab both point to the same build directory for convenience, whereas real projects usually keep them as separate dependency sets.

## 3. Rules to Prevent False-Positive Tests

Before writing code, adopt these safeguards:

- Run a **real compilation task** via `JavaCompiler.getTask(...)` and `call()`, rather than instantiating `Processor` and calling `process` with mock objects.
- Give each test **isolated** source, classes, and generated-source directories so files from an earlier test cannot affect later tests.
- **Enable the processor explicitly** with `-processor demo.apt.RequiredIdProcessor` and provide `-processorpath`. Starting in JDK 23, `javac` no longer automatically enables processing merely because a processor sits on the classpath without explicit annotation processing configuration.
- In the control test, pass `-proc:none`. If the compiler still produces the generated file, the fixture is polluted with stale artifacts or unexpected file generation.
- Close every `StandardJavaFileManager` after compilation to release resources, especially on Windows.
- Assert errors based on **`Diagnostic.Kind.ERROR`**, not exact localized error message text across JDK versions.
- Check **both generated source and generated class files**. Having source alone does not prove the generated source compiled cleanly.
- Assert **meaningful content**, such as the constant `ID_LENGTH = 5` for `"alpha"`, rather than merely checking that a non-empty file exists.
- Whenever `call()` returns `false`, never load or execute output artifacts as though the build succeeded.

The example chooses `@Retention(SOURCE)` because the processor handles the annotation at compile time; runtime reflection **does not need** to read it.

## 4. Runnable Project Structure for JDK 17+

Create the layout:

~~~text
processor-test/
└── src/
    ├── demo/
    │   └── apt/
    │       ├── RequiredId.java
    │       └── RequiredIdProcessor.java
    └── ProcessorTestHarness.java
~~~

This lesson requires no JUnit, Maven, Gradle, or external libraries to run. Testing uses the **Java standard library** and explicit assertions throwing `AssertionError` on unexpected results.

### 4.1. Fixture Source Annotation

File `src/demo/apt/RequiredId.java`:

~~~java
package demo.apt;

import java.lang.annotation.*;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface RequiredId {
    String value();
}
~~~

`@RequiredId("alpha")` is valid input; `@RequiredId("")` is invalid under the domain rule **identifier must not be blank**.

`SOURCE` retention is intentional: the processor reads the annotation via `Element.getAnnotation(...)` **during compilation**; the annotation does not need to survive into application bytecode. Choosing `SOURCE` never hides the annotation from a processor.

### 4.2. Processor with Both Success and Error Branches

File `src/demo/apt/RequiredIdProcessor.java`:

~~~java
package demo.apt;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.*;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.*;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.apt.RequiredId")
public final class RequiredIdProcessor extends AbstractProcessor {
    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) return true;

        for (Element element : round.getElementsAnnotatedWith(RequiredId.class)) {
            if (!(element instanceof TypeElement type)) continue;
            String id = type.getAnnotation(RequiredId.class).value();
            if (id.isBlank()) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR, "RequiredId must not be blank", element);
                continue;
            }

            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String simpleName = type.getSimpleName() + "IdInfo";
            try (Writer writer = processingEnv.getFiler()
                    .createSourceFile(pkg + "." + simpleName, type).openWriter()) {
                writer.write("package " + pkg + ";\n"
                        + "public final class " + simpleName + " {\n"
                        + "  private " + simpleName + "() {}\n"
                        + "  public static final int ID_LENGTH = " + id.length() + ";\n"
                        + "}\n");
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR, "Generation failed: " + e.getMessage(),
                        element);
            }
        }
        return true;
    }
}
~~~

**Reading the processor step by step:**

1. `@SupportedAnnotationTypes("demo.apt.RequiredId")` declares the supported annotation type; it does not activate the processor on its own.
2. `getSupportedSourceVersion()` announces the supported source level. `SourceVersion.latestSupported()` is standard API; the build commands below test output targeting `--release 17`.
3. `round.processingOver()` keeps the processor from generating files in the final round.
4. `round.getElementsAnnotatedWith(RequiredId.class)` retrieves `@RequiredId`-annotated `Element`s in the current round.
5. `element instanceof TypeElement` ensures we are inspecting a type declaration, matching `@Target(TYPE)`.
6. `type.getAnnotation(RequiredId.class)` on the **compiler model `Element`** reads the annotation value; this is not runtime reflection's `Class.getAnnotation`.
7. `id.isBlank()` detects empty or whitespace-only values. If invalid, `Messager.printMessage(Diagnostic.Kind.ERROR, ..., element)` emits a source-located diagnostic and **generates no file** for that type.
8. If valid, `Filer.createSourceFile(...)` creates `<ClassName>IdInfo` in the same package as the input type. The `Writer` is closed via `try-with-resources` so the generated source enters the next round.
9. The generated source defines constant `ID_LENGTH` equal to `id`'s length. For `"alpha"`, that value is `5`.
10. Returning `true` only means the processor **claims** its supported annotation types; it does **not** directly mean compilation succeeded.

In production code generation, embedding untrusted strings directly into Java source requires proper string escaping and careful handling of complex type/package names. The example generates only an **integer** derived from annotation length to avoid distracting from compiler-testing goals.

## 5. Test Harness: Creating Fixtures, Invoking JavaCompiler, and Asserting Results

File `src/ProcessorTestHarness.java`:

~~~java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;
import javax.tools.*;

public final class ProcessorTestHarness {
    private record Result(boolean success, long errors, Path source, Path generated,
                          Path generatedClass) {}

    private static Result compile(Path root, String name, String annotationValue,
                                  boolean enableProcessor, Path processorClasses)
            throws Exception {
        Path source = root.resolve("src/demo/app/" + name + ".java");
        Path classes = root.resolve("classes");
        Path generated = root.resolve("generated");
        Files.createDirectories(source.getParent());
        Files.createDirectories(classes);
        Files.createDirectories(generated);

        String code = "package demo.app;\n"
                + "import demo.apt.RequiredId;\n"
                + "@RequiredId(\"" + annotationValue + "\")\n"
                + "public final class " + name + " {}\n";
        Files.writeString(source, code, StandardCharsets.UTF_8);

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) throw new IllegalStateException("JDK compiler missing");
        DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
        boolean success;
        try (StandardJavaFileManager manager = compiler.getStandardFileManager(
                diagnostics, null, StandardCharsets.UTF_8)) {
            List<String> options = new ArrayList<>(List.of(
                    "--release", "17",
                    "-encoding", "UTF-8",
                    "-classpath", processorClasses.toString(),
                    "-d", classes.toString(),
                    "-s", generated.toString()));

            if (enableProcessor) {
                options.addAll(List.of(
                        "-processorpath", processorClasses.toString(),
                        "-processor", "demo.apt.RequiredIdProcessor"));
            } else {
                options.add("-proc:none");
            }

            var compilationUnits =
                    manager.getJavaFileObjectsFromPaths(List.of(source));
            success = Boolean.TRUE.equals(
                    compiler.getTask(null, manager, diagnostics,
                            options, null, compilationUnits).call());
        }

        long errors = diagnostics.getDiagnostics().stream()
                .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                .count();
        String generatedName = name + "IdInfo";
        return new Result(success, errors, source,
                generated.resolve("demo/app/" + generatedName + ".java"),
                classes.resolve("demo/app/" + generatedName + ".class"));
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("processor classes path");
        Path processorClasses = Path.of(args[0]).toAbsolutePath();
        Path root = Files.createTempDirectory("processor-tests-");
        try {
            Result valid = compile(root.resolve("valid"),
                    "ValidCase", "alpha", true, processorClasses);
            require(valid.success && valid.errors == 0, "valid compile failed");
            require(Files.exists(valid.generated), "generated .java missing");
            require(Files.exists(valid.generatedClass), "generated .class missing");
            require(Files.readString(valid.generated).contains("ID_LENGTH = 5"),
                    "unexpected generated content");
            System.out.println("valid=PASS");
            System.out.println("generated-source=true");
            System.out.println("generated-class=true");

            Result invalid = compile(root.resolve("invalid"),
                    "InvalidCase", "", true, processorClasses);
            require(!invalid.success && invalid.errors > 0, "invalid case passed");
            require(!Files.exists(invalid.generated), "invalid generated a file");
            System.out.println("invalid=FAIL_EXPECTED");
            System.out.println("invalid-diagnostic=true");
            System.out.println("invalid-generated=false");

            Result disabled = compile(root.resolve("disabled"),
                    "DisabledCase", "alpha", false, processorClasses);
            require(disabled.success && disabled.errors == 0, "disabled compile failed");
            require(!Files.exists(disabled.generated), "processor ran when disabled");
            System.out.println("proc-none=PASS");
            System.out.println("proc-none-generated=false");
        } finally {
            try (Stream<Path> paths = Files.walk(root)) {
                for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(p);
                }
            }
        }
    }
}
~~~

**This is a standalone, runnable Java program**, not pseudocode. Records, `var`, and `String.isBlank` are all supported in Java 17. It requires a JDK containing a compiler implementation (typically `jdk.compiler`); a stripped-down runtime image might lack `ToolProvider.getSystemJavaCompiler()`.

### 5.1. Why Does the Harness Create Three Separate Directories?

- `valid`: gets its own `src/demo/app/ValidCase.java`, `classes/`, and `generated/`.
- `invalid`: gets `InvalidCase.java` and two separate output directories; files from the passing test **cannot** cause the error test to falsely pass.
- `disabled`: gets `DisabledCase.java` and separate outputs to verify the effect of `-proc:none`.

All directories are created under a temporary root via `Files.createTempDirectory(...)` and cleaned up in `finally`. Using fresh fixtures on every run avoids stale generated sources/classes from prior compilations.

### 5.2. `compile` Does Not "Run the Compiled Java Class"

`compile(...)` writes the source, configures the compiler, invokes `CompilationTask.call()`, and returns the test outcome. The processor runs **its own** code inside the compiler environment, yet the harness never executes `ValidCase` or `InvalidCase`. What is under test is the **compile + annotation processing pipeline**.

For a separate test verifying runtime behavior of generated classes, you can create an isolated `ClassLoader` and load `.class` outputs after compilation succeeds. Loading and execution are an **additional phase**, not to be conflated with the result of `call()`.

### 5.3. Understanding the Compiler Options

| Option in `getTask(...)` | Effect |
| --- | --- |
| `--release 17` | Compile targeting Java 17 API/source/bytecode even when running on a newer JDK |
| `-encoding UTF-8` | Read source files as UTF-8 |
| `-classpath <processorClasses>` | Expose `demo.apt.RequiredId` to compiled fixture sources |
| `-processorpath <processorClasses>` | Expose `RequiredIdProcessor` implementation to the compiler for execution |
| `-processor demo.apt.RequiredIdProcessor` | Specify the **exact** processor to run without relying on auto-discovery |
| `-d <classes>` | Write class files for original and generated sources |
| `-s <generated>` | Write `.java` sources generated by `Filer.createSourceFile` |
| `-proc:none` | Compile **without** running annotation processing |

In the harness, `-processorpath` and `-processor` are added **only for the two tests enabling processing**. In the disabled control, sources still compile because the annotation type is on `-classpath`, yet the processor never executes and no generated source appears.

**Note:** the Compiler API takes options as a **token-separated `List<String>`**, not a single concatenated command-line string. Pass `List.of("-d", output.toString())`, never `List.of("-d " + output)`.

### 5.4. Checking Diagnostics

`DiagnosticCollector.getDiagnostics()` returns diagnostics collected during the task. The harness filters `Diagnostic.Kind.ERROR`:

~~~java
long errors = diagnostics.getDiagnostics().stream()
        .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
        .count();
~~~

This is an **excerpt** from the Section 5 program. In the negative test, the processor sees `@RequiredId("")` and emits `ERROR` via `Messager`, so the test asserts `!invalid.success && invalid.errors > 0`. `invalid=FAIL_EXPECTED` **is not a harness failure**; it confirms the harness proved the compiler rejected invalid input as designed.

Do not assert exact literal wording `"RequiredId must not be blank"` in integration assertions unless you genuinely need a message-text contract. Message text, location formatting, locale, and secondary diagnostics can vary; stronger contracts check **kind, source, line, and the enforced business condition**.

## 6. Compiling and Running the Lab

Navigate in a terminal to the `processor-test` directory containing `src`.

On Linux/macOS (Bash), create the output directory for annotation and processor:

~~~bash
mkdir -p classes
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force classes | Out-Null
~~~

**Step 1 — build the annotation and processor first:**

~~~bash
javac -encoding UTF-8 --release 17 -proc:none -d classes src/demo/apt/RequiredId.java src/demo/apt/RequiredIdProcessor.java
~~~

`-proc:none` here is deliberate: we are compiling the **processor itself** and do not want processors accidentally activated during bootstrapping.

**Step 2 — compile the harness:**

~~~bash
javac -encoding UTF-8 --release 17 -proc:none -classpath classes -d classes src/ProcessorTestHarness.java
~~~

**Step 3 — run the tests in the JVM:**

~~~bash
java -classpath classes ProcessorTestHarness classes
~~~

All temporary directories for the three cases are created and deleted automatically by the harness. You do not manually create `ValidCase.java` or `InvalidCase.java` beforehand: the harness writes the fixture sources via `Files.writeString(...)`.

### Verified Stdout

~~~text
valid=PASS
generated-source=true
generated-class=true
invalid=FAIL_EXPECTED
invalid-diagnostic=true
invalid-generated=false
proc-none=PASS
proc-none-generated=false
~~~

Commands and stdout were verified on **OpenJDK 24**, compiling with `--release 17`. If any assertion fails, `require(...)` throws `AssertionError`, terminating the program with failure rather than printing deceptive output.

Note: `invalid=FAIL_EXPECTED` means the invalid source **was rejected by the compiler as expected**. The harness passes only when all three scenarios pass their assertions.

## 7. Understanding the Three Test Scenarios Precisely

### 7.1. Positive Test: Processor Runs and Generates Valid Java

With source:

~~~java
package demo.app;

import demo.apt.RequiredId;

@RequiredId("alpha")
public final class ValidCase {}
~~~

The processor generates `demo.app.ValidCaseIdInfo` with one constant:

~~~java
package demo.app;

public final class ValidCaseIdInfo {
  private ValidCaseIdInfo() {}
  public static final int ID_LENGTH = 5;
}
~~~

This is **generated** source, not hand-written. The test asserts:

- `call() == true` and zero `ERROR`s;
- `generated/demo/app/ValidCaseIdInfo.java` exists;
- `classes/demo/app/ValidCaseIdInfo.class` exists;
- Generated source contains `ID_LENGTH = 5`.

Checking the `.class` file proves compilation processed the generated source in the next round and emitted bytecode, rather than stopping after processing.

### 7.2. Negative Test: Processor Reports a Business Error

With source:

~~~java
package demo.app;

import demo.apt.RequiredId;

@RequiredId("")
public final class InvalidCase {}
~~~

The processor reads the `SOURCE` annotation from the compiler model, detects the blank string with `id.isBlank()`, and emits `Diagnostic.Kind.ERROR` via `Messager`. It does not create `InvalidCaseIdInfo.java`.

Assertions require **all three**:

- `call() == false`: full compilation failed.
- `errors > 0`: an `ERROR`-level diagnostic was emitted.
- `!Files.exists(generatedPath)`: the invalid branch generated no file.

**Do not assume every failing compilation produces zero artifacts.** The compiler may already have written earlier files before encountering an error. Assert specifically that **forbidden files** for the invalid branch do not exist, and never load/execute artifacts unless the entire task succeeded.

### 7.3. Negative Control: Annotation Present, Processor Disabled

With source:

~~~java
package demo.app;

import demo.apt.RequiredId;

@RequiredId("alpha")
public final class DisabledCase {}
~~~

The source is completely valid Java syntax, and the annotation type is present on the compile classpath. However, compiler options include `-proc:none`. Consequently **compilation succeeds** with **no `DisabledCaseIdInfo.java`**.

This demonstrates why a test asserting only `call() == true` ("processor compile test passed") easily yields false positives. Always assert the artifacts or diagnostics the processor **is actually responsible for producing**.

## 8. Subtleties of the Java Compiler API

### 8.1. `getTask(...)` Creates a Task; `call()` Executes It

`JavaCompiler.getTask(out, fileManager, diagnosticListener, options, classes, compilationUnits)` takes several optional arguments. In the lab:

- `out = null`: the compiler uses its default writer for supplemental output;
- `fileManager = manager`: manages `JavaFileObject`s and output locations;
- `diagnosticListener = diagnostics`: collects warnings and errors;
- `options = List<String>`: controls compiler and annotation processing flags;
- `classes = null`: no extra class names requested for processing;
- `compilationUnits`: Java sources to compile.

`getTask(...)` returns a `CompilationTask`. Calling `task.call()` runs compilation; a task **cannot have `call()` invoked a second time** to "retry." To test another scenario, create a fresh task, ideally with isolated fixtures, diagnostics, and file manager.

`Boolean.TRUE.equals(task.call())` keeps the check explicit and avoids accidental null-unboxing on `Boolean`. In the harness, each task is created and invoked within the file manager's `try-with-resources` block.

### 8.2. File Manager Must Be Closed

`StandardJavaFileManager` implements `Closeable`. Across repeated compilations in one JVM, JAR handles and file caches may remain open. Use:

~~~java
try (StandardJavaFileManager manager =
        compiler.getStandardFileManager(diagnostics, null, StandardCharsets.UTF_8)) {
    // Obtain JavaFileObjects, create task, and invoke task.call() here.
}
~~~

This is an **illustrative snippet**, not a standalone program; `compiler` and `diagnostics` are already created. Closing the file manager before inspecting outputs and deleting temporary directories prevents file-locking failures on Windows.

For a build pipeline optimizing many consecutive compilations, the API permits **reusing a file manager** deliberately; when doing so, manage caching, isolation, dependencies, and resource closing at proper lifecycle boundaries. Small test suites should prioritize isolation over micro-optimization.

### 8.3. Diagnostics Carry Sources and Positions, Though Not Guaranteed Always Complete

`Diagnostic<? extends JavaFileObject>` exposes `getKind()`, `getCode()`, `getMessage(Locale)`, `getSource()`, `getLineNumber()`, and `getColumnNumber()`. Some diagnostics lack an associated source or exact position (such as option or build-level errors), so `getSource()` can be `null` and line/column can be `Diagnostic.NOPOS`.

A test asserting the error location for `@RequiredId("")` can check source/line when present, but never write a general helper assuming every diagnostic always has `line > 0`.

### 8.4. Checking Generated Source vs. Generated Class Are Distinct Assertions

A processor calls `Filer.createSourceFile` to write `.java`. During full compilation, `javac` compiles generated sources into `.class`. Options `-s` and `-d` control **two separate output destinations**.

If you switch to `-proc:only`, the compiler runs annotation processing and **skips subsequent full compilation**. In that mode, generated `.java` exists while generated `.class` cannot be used as a general assertion. The lab intentionally uses **full compilation with `-processor`**, not `-proc:only`.

### 8.5. Supplying Processors Directly via API vs. Processor Path

`JavaCompiler.CompilationTask` provides `setProcessors(Iterable<? extends Processor>)` to pass **processor instances** directly. This is convenient when the processor class is already loaded in the test harness JVM. Illustrative example:

~~~java
JavaCompiler.CompilationTask task =
        compiler.getTask(null, manager, diagnostics, options, null, units);
task.setProcessors(List.of(new RequiredIdProcessor()));
boolean ok = Boolean.TRUE.equals(task.call());
~~~

**This snippet is not a standalone runnable file.** It assumes `RequiredIdProcessor` is imported and `compiler`, `manager`, `diagnostics`, `options`, and `units` already exist. This is an **alternative configuration approach**, not meant to be mixed casually with `-processor ...` on the same task. The main demo explicitly tests processor lookup via `-processorpath`/`-processor`, matching real builds where processors live in build artifacts.

**Testing note:** using `setProcessors` can bypass packaging and discovery issues because it runs directly inside the test JVM. When your goal is verifying that the processor artifact is packaged properly and discoverable by the compiler on a real dependency path, use `-processor`/`-processorpath` as in the lab.

### 8.6. JDK 23+ Does Not Run Processors the Legacy Way

Starting in **JDK 23**, `javac` requires an explicit annotation-processing option; merely having a processor on the classpath **is not sufficient** to guarantee execution. Current ways to enable processing include:

- `-processor demo.apt.RequiredIdProcessor` to name the processor explicitly;
- `-processorpath <path>` or `--processor-path <path>` to declare the processor search path;
- `--processor-module-path <path>` for modular processors;
- `-proc:full` to enable annotation processing with compilation (paired with appropriate discovery);
- `-proc:only` to run annotation processing only;
- `-proc:none` to disable processing, as in the negative control.

The lab does not rely on default auto-discovery. Specifying the processor explicitly reduces the risk of executing unintended processors from dependencies.

Never pass `-J...` into `JavaCompiler.getTask(...)` thinking it configures `javac` options: `-J` is a CLI launcher flag for the JVM hosting `javac`, **not a valid compiler option for `getTask`**. To configure the JVM running the Compiler API, configure the JVM executing the test harness itself.

## 9. Extending Tests Meaningfully

### 9.1. Testing Multiple Sources and Multiple Rounds

A processor can generate source containing annotations processed in a **subsequent round**. With an appropriate fixture, also test:

- Sources generated in round 1 are visible to the compiler in round 2.
- `RoundEnvironment.processingOver()` is observed in the final round.
- The processor never calls `Filer.createSourceFile(...)` with duplicate names within one build.
- Generation terminates instead of looping infinitely on self-triggering annotations.
- Emitting `Messager.printMessage(ERROR, ...)` in any round causes the whole compilation task to fail.

Use clean output directories to separate current generated files from leftovers. To test exact round behavior, build a deterministic multi-step fixture and inspect observable outputs rather than relying on internal `javac` debug logs whose format may change.

### 9.2. Testing Syntactically Invalid Generated Code

A processor might run without throwing exceptions yet **emit invalid Java source**. An important test verifies that `Filer` created the file while `CompilationTask.call()` returns `false` and `DiagnosticCollector` reports an `ERROR` attached to the generated source.

Never treat `Files.exists(generatedSource)` as sufficient proof of a healthy processor. When compiling generated code is part of production usage, you must test compilation outcome and key generated contents.

### 9.3. Testing Duplicate Outputs and FilerException

Within one compilation, `Filer` forbids creating the same file/path/type name twice. If multiple annotated inputs map to the same generated fully qualified name, the processor must emit a diagnostic or the test should see `FilerException`/task failure.

Tests should construct **two inputs causing a name collision** and assert the build fails with a contextual error. Never catch `IOException` and silently pretend output was created.

### 9.4. Testing the Packaged Processor Artifact

The lab runs against compiled `.class` files in `classes`. When distributing a processor as a JAR, add an integration test:

1. Build the processor JAR containing `RequiredIdProcessor.class` and its dependencies.
2. Put the JAR on the processor path.
3. Invoke the `JavaCompiler` API on a fixture with an explicit `-processor`.
4. Assert diagnostics, generated sources/classes, and usability of the resulting artifacts.
5. If using service discovery, verify `META-INF/services/javax.annotation.processing.Processor` **actually exists inside the JAR**, not just in source resources.

Processors run Java code inside the compiler process. Use only trusted processors and restrict search paths; the `JavaCompiler` API **does not sandbox** untrusted sources or processors.

### 9.5. Comparing with External Testing Libraries

Ecosystem compile-testing libraries can make fixture, diagnostic, and generated-source assertions more concise, yet **they are not part of the JDK**. For understanding the core Compiler API, the harness here is complete without external dependencies.

JUnit Jupiter can wrap these scenarios as test methods using `assertTrue`, `assertFalse`, and `assertEquals`, while still running the **real compiler**. Never mock `RoundEnvironment` unless unit-testing a tiny pure-Java helper isolated from the JSR 269 lifecycle.

## 10. Common Mistakes When Writing Processor Tests

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `ToolProvider.getSystemJavaCompiler() == null` | JDK runtime image lacks the system compiler implementation | Run tests on a JDK containing `jdk.compiler`; inspect runtime modules |
| `Cannot find symbol RequiredId` | Fixture source cannot see annotation type on compile classpath | Check `-classpath`/module path, package, and outputs |
| `Annotation processor not found` | Wrong full name, processor uncompiled, or wrong processor path | Check `-processor` and `-processorpath` |
| `call() == true` yet generated file is missing | Processor not enabled, annotation unseen, or wrong output dir | Check explicit processing options and `-s` |
| Compiler reports ERROR on valid source | Processor generated invalid code, validation too strict, or missing dependency | Inspect `DiagnosticCollector` for both input and generated sources |
| Negative test has `call() == false` but no ERROR | Different compilation failure or test harness bug | Print all diagnostics to find the actual cause |
| Negative test produced a generated file despite invalid input | Stale output or generator ran before validation | Isolate per-test directories and check validation-before-generation order |
| `FilerException` | Recreated same name/path within a task or collided with input type | Track generated FQNs; never create twice |
| `getTask(...)` throws option error | Malformed or unsupported option | Pass individual tokens in `List<String>`; check compiler version |
| Test results vary across JDKs | Relied on unguaranteed diagnostic text or ordering | Assert `Kind.ERROR`, paths, generated content, and compile status |
| File manager locks JAR/temp dir | Failed to close `StandardJavaFileManager` or class loader | Close resources in `try-with-resources` |
| Test passes even when processor never ran | Only asserted compile success or reused pre-existing output | Add `-proc:none` negative control and assert exact artifacts |

**Do not test a processor via runtime reflection on `SOURCE`-retention annotations**: they do not exist for the JVM to read with `Class.getAnnotation(...)`. Compiler tests must inspect the compile-time model and verify generated artifacts and diagnostics.

## 11. Designing Test Suites for CI and Production

Practical principles:

1. **Pin toolchain and source release:** use a supported JDK for the processor and `--release` matching application sources; remember the processor **runs on the compiler's actual JVM**, while input sources can target an older release.
2. **Configure processors explicitly:** use dedicated processor paths/plugin dependencies and list active processors; starting in JDK 23, never rely on implicit activation.
3. **Isolate test inputs:** give each test separate source/output directories or clean directories before each run.
4. **Assert stable generated artifacts:** type names, packages, contract content, compiler diagnostics, and class outputs; avoid assertions tied to log ordering or unrelated warnings.
5. **Report errors via `Messager`:** emit `Diagnostic.Kind.ERROR` on rule violations rather than printing to `System.out` and reporting success.
6. **Keep file managers clean:** close immediately after each test and do not retain references to compilation units or outputs beyond needed scope.
7. **Write meaningful negative tests:** do not assert only the happy path; test invalid inputs, disabled processors, missing dependencies, and invalid generated sources.
8. **Avoid executing generated code unintentionally:** annotation processors run during compilation; runtime loading/invocation is a separate intentional test step.
9. **Never run untrusted code in the main JVM:** an in-process compiler and processor path inherit the test process's privileges. When testing external sources or processors, use process isolation and appropriate limits/controls.

Testing can be layered: pure-Java unit tests for naming/validation helpers, `JavaCompiler` compile tests for JSR 269 behavior, and integration tests on the final packaged processor artifact in Maven/Gradle/CI. **Never** replace compile tests with pure mocks when verifying compiler integration.

## 12. Self-Check Questions

**Question 1.** If a Java source bearing `@RequiredId("alpha")` compiles cleanly, did the processor definitely run?

**Answer:** No. A valid annotation type is still accepted by the compiler under `-proc:none`. You must verify generated files or diagnostics emitted by the processor, as in the control scenario.

**Question 2.** Does `AbstractProcessor.process(...)` returning `true` mean `CompilationTask.call()` also returns `true`?

**Answer:** No. `process(...)` returns `true` to claim annotation types; errors in source, processor, or generated code can still cause the overall compilation task to fail.

**Question 3.** A processor calls `Messager.printMessage(ERROR, ...)`. What should the test assert?

**Answer:** `call() == false` and that `DiagnosticCollector` contains at least one diagnostic with `getKind() == Diagnostic.Kind.ERROR`, plus assertions on source/line or message content when a specific contract requires it.

**Question 4.** Why assert generated `.class` files in addition to generated `.java` files?

**Answer:** To prove the compiler actually compiled the processor-generated source during full compilation. A `.java` file can exist even if generated code has syntax errors or the task stopped at `-proc:only`.

**Question 5.** A test runs on JDK 24 with `--release 17`. Which JVM executes the processor, and what is the target bytecode level?

**Answer:** The processor runs inside the JDK 24 JVM executing the compiler; compiled sources and generated classes target Java 17 per `--release 17`. These are two distinct contexts.

**Question 6.** Can `StandardJavaFileManager` be left open for the lifetime of the JVM?

**Answer:** No, it shouldn't be. It manages I/O resources and can retain caches and file handles; use `try-with-resources` and close it after compilation.

**Question 7.** On JDK 23+, is putting a processor JAR on the regular classpath sufficient to guarantee annotation processing runs?

**Answer:** No. Configure processing explicitly using `-processor`, processor path/module path, or `-proc:full` per documented mechanisms.

**Exercise.** Extend `RequiredIdProcessor` to reject IDs containing whitespace and emit an `ERROR` attached to the `Element`. Add three tests to `ProcessorTestHarness`:
- `@RequiredId("a b")` must be rejected;
- `@RequiredId("xyz")` must generate `ID_LENGTH = 3`;
- Disabling the processor with `-proc:none` must generate no files even for valid source.

Each test must use isolated outputs and check compilation status, diagnostics, and generated output together.

## 13. Currently Supported Official Java Documentation

- [Java SE 26 — JavaCompiler](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, file manager, diagnostics, compilation lifecycle.
- [Java SE 26 — JavaCompiler.CompilationTask](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.CompilationTask.html): `call`, `setProcessors`.
- [Java SE 26 — ToolProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ToolProvider.html): `getSystemJavaCompiler`.
- [Java SE 26 — DiagnosticCollector](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DiagnosticCollector.html): collecting diagnostics.
- [Java SE 26 — StandardJavaFileManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): creating compilation units and managing I/O.
- [Java SE 26 — AbstractProcessor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): processor lifecycle.
- [Java SE 26 — Filer](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Filer.html): source generation and subsequent rounds.
- [Java SE 26 — Messager](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Messager.html): reporting errors attached to the compiler model.
- [Java SE 26 — javac command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-processor`, `-processorpath`, `-proc:none`, `-proc:only`, `-proc:full`.
- [Oracle JDK 23 release notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): annotation processing disabled by default when no explicit enabling option is present.

**Remember:** to test an annotation processor, **run it through an actual `JavaCompiler` task**. A solid test does not stop at `call() == true`: it verifies `Diagnostic`s, generated `.java`, generated `.class`, output contents, and the case where the processor **does not run**.
