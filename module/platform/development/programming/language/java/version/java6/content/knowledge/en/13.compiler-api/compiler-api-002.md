# ToolProvider.getSystemJavaCompiler and Compiler-Capable Environments

## 1. What Does This Method Return?

`javax.tools.ToolProvider.getSystemJavaCompiler()` is the entry point of the **Java Compiler API**. This static method returns a `javax.tools.JavaCompiler` if the **Java environment running the application** provides a system Java compiler; if no such compiler is available, the method **returns `null`**.

~~~java
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    // The current runtime does not provide a system Java compiler.
} else {
    // The JavaCompiler API can be used to compile Java code.
}
~~~

This is an **illustrative snippet placed inside a method**, not a standalone Java program. It captures the most important contract: **always check for `null` before calling `compiler.getTask(...)` or `compiler.run(...)`**.

Common misconception: just because an application **can run Java bytecode** does not mean that environment **can compile Java code**. The JVM needed to run an application can be packaged minimally; a compiler is only needed when the program actually has to compile Java sources at runtime.

The `JavaCompiler` object is the API for invoking the compiler **directly from the current Java program**, with support for diagnostics, a file manager, and compilation tasks. It does not automatically grant permission to load or execute arbitrary code, does not provide a full build tool by itself, and cannot conjure up a compiler if the runtime does not package one.

## 2. Why Can Java Run While `getSystemJavaCompiler() == null`?

Since Java 9, the JDK uses the module system. Two active components must be distinguished:

| Module | Role | What happens if only this module is present? |
| --- | --- | --- |
| `java.compiler` | Defines APIs such as `javax.tools.JavaCompiler`, `javax.tools.ToolProvider`, `DiagnosticCollector`, `JavaFileManager`... | Code can compile against and call the API; **no guarantee a compiler implementation exists** |
| `jdk.compiler` | Provides the system compiler implementation (`javac`) in standard JDK distributions | When this module is present and available, `getSystemJavaCompiler()` can return a real compiler |

**Do not equate `java.compiler` with `jdk.compiler`.** The first module contains the *programming contract*; the second provides the *system implementation*. In current OpenJDK/Oracle JDK builds, `getSystemJavaCompiler()` uses the compiler provided by `jdk.compiler` when available and returns `null` when no system compiler is present.

Typical environments:

- **Running on a full JDK** containing `jdk.compiler`: typically returns a non-null `JavaCompiler` object.
- **Custom runtime image built with `jlink`** carrying only the modules the application needs to run, without `jdk.compiler`: code using the API can run if `java.compiler` is present, but `getSystemJavaCompiler()` returns `null`.
- **Container images / minimal runtimes:** the result depends on the exact image and actual modules, not on labels like "Java 17", "Java 21", or the image name.
- **Systems with multiple JDKs:** the `javac` command on `PATH` may point to a different JDK installation than the `java` command launching the application. The compiler on `PATH` **must not be used as a criterion** to conclude that the `JavaCompiler` API will work.

In modern Java, instead of guessing based on the old JRE/JDK model, **inspect the actual runtime image**: does it provide `jdk.compiler`, and does the API return a compiler?

## 3. How to Check for the Compiler at Runtime

### 3.1. Checking Directly in Java

Minimal check pattern:

~~~java
boolean available =
        javax.tools.ToolProvider.getSystemJavaCompiler() != null;
System.out.println("Compiler available: " + available);
~~~

When run on a JDK with a compiler, the output is `Compiler available: true`; when run on a runtime without a compiler, the output is `Compiler available: false`. This in-process check is more reliable than merely checking the `JAVA_HOME` variable name or the presence of the `javac` command on the machine.

### 3.2. Environment Inspection Commands

In a terminal on the **actual deployment environment**, you can run:

~~~sh
java -version
javac -version
java --list-modules
~~~

Check whether `java --list-modules` lists both `java.compiler` and `jdk.compiler`. `javac -version` only proves that **the shell found a `javac` command**; it does not prove that the application's `java` process uses the same runtime image. To be sure, check `java.home` **from the process itself**:

~~~java
System.out.println(System.getProperty("java.home"));
~~~

Both Java snippets in this section are **snippets** that can be placed inside `main`. On a machine with multiple Java installations, an IDE, build runner, container, or service manager may pick a different runtime than your terminal. Therefore, rely on the result of `getSystemJavaCompiler()` **inside the process that needs to compile**, rather than inferring from a development machine's terminal.

If the application runs as a named module, the module containing code that calls `javax.tools` must declare:

~~~java
requires java.compiler;
~~~

This is **a directive inside `module-info.java`**, not a complete `module-info.java` file. It grants access to the API; to compile successfully at runtime, an appropriate system compiler must still be packaged.

## 4. Complete Java 17+ Example: Checking and Actually Compiling Source Code

This example demonstrates both branches: **with a compiler** and **without a compiler**. When a compiler is present, the program creates `Generated.java` source **in memory**, compiles it into `Generated.class` using `JavaCompiler.getTask()`, and verifies that the class file was written. When no compiler is present, the program prints the status and exits gracefully without throwing a `NullPointerException`.

Save the following program as **`CompilerApiDemo.java`**:

~~~java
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
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;

public class CompilerApiDemo {
    private static final class Source extends SimpleJavaFileObject {
        private final String text;

        Source(String name, String text) {
            super(URI.create("string:///" + name + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.text = text;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            System.out.println("Compiler available: false");
            return;
        }

        System.out.println("Compiler available: true");
        Path output = Path.of("generated-classes");
        Files.createDirectories(output);

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager files =
                     compiler.getStandardFileManager(
                             diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

            files.setLocationFromPaths(
                    StandardLocation.CLASS_OUTPUT, List.of(output));

            JavaFileObject source = new Source(
                    "Generated",
                    "public class Generated { "
                            + "public static int answer() { return 42; } "
                            + "}");

            Boolean ok = compiler.getTask(
                    null,
                    files,
                    diagnostics,
                    List.of("--release", "17", "-proc:none"),
                    null,
                    List.of(source)
            ).call();

            System.out.println(
                    "Compilation success: " + Boolean.TRUE.equals(ok));
            System.out.println(
                    "Class file exists: " +
                    Files.isRegularFile(output.resolve("Generated.class")));

            if (!Boolean.TRUE.equals(ok)) {
                for (Diagnostic<? extends JavaFileObject> d
                        : diagnostics.getDiagnostics()) {
                    System.out.println(
                            d.getKind() + " at line " + d.getLineNumber()
                                    + ": " + d.getMessage(Locale.ROOT));
                }
            }
        }
    }
}
~~~

### 4.1. Compiling and Running on a Full JDK

In the directory containing `CompilerApiDemo.java`, using JDK 17+:

~~~sh
javac --release 17 CompilerApiDemo.java
java CompilerApiDemo
~~~

Exact output when run with a JDK containing a system compiler (verified with a JDK):

~~~text
Compiler available: true
Compilation success: true
Class file exists: true
~~~

At this point `generated-classes/Generated.class` has been created. The program **only compiled the source code**; it **has not loaded the `Generated` class via a class loader and has not called `answer()`**. Compilation and execution are two independent steps.

If an old `Generated.class` file already existed in the output directory, checking `Files.isRegularFile(...)` alone is not enough to confirm it was just produced. In the program, the most important check remains `Boolean.TRUE.equals(ok)`; in a real pipeline, you should compile into a clean output directory or manage artifacts by build ID.

### 4.2. Running the Program in a Minimal Runtime Without a Compiler

With a JDK that includes `jlink`, you can create a runtime containing only `java.base` and `java.compiler` (along with any required module dependencies added by `jlink` according to the module graph):

~~~sh
jlink --add-modules java.base,java.compiler --output runtime-no-compiler
~~~

On Linux/macOS, using the class compiled in section 4.1:

~~~sh
./runtime-no-compiler/bin/java -cp . CompilerApiDemo
~~~

On Windows PowerShell, the equivalent command is:

~~~powershell
.\runtime-no-compiler\bin\java.exe -cp . CompilerApiDemo
~~~

Verified output with the `jlink`-created runtime:

~~~text
Compiler available: false
~~~

**Explanation:** this runtime includes `java.compiler`, so the JVM can load `CompilerApiDemo` which references `javax.tools`, but it **lacks `jdk.compiler` to supply the implementation**. Consequently, the API returns `null`, and the program prints the status and exits normally.

This is a practical demonstration that **a program with the exact same bytecode** can see a compiler on one Java runtime and not see a compiler on another runtime. If you want the runtime to compile on its own, you must ensure the image packages `jdk.compiler` and its required dependencies. Do not alter the APIs in the example just to "bypass" the `null` check.

## 5. Explaining the Objects and Options in the Program

| Component | Role |
| --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Requests the system Java compiler; check for `null` before using |
| `JavaCompiler` | The compiler interface enabling `getTask(...)` or `run(...)` |
| `SimpleJavaFileObject` | Describes a virtual Java file; here it returns source code from a `String` |
| `JavaCompiler.CompilationTask` | A compilation task; call `call()` to execute and obtain success/failure status |
| `StandardJavaFileManager` | Manages file-based sources/outputs and standard locations |
| `StandardLocation.CLASS_OUTPUT` | Specifies the directory containing generated class files |
| `DiagnosticCollector<JavaFileObject>` | Collects diagnostics so the application can handle errors and warnings |
| `--release 17` | Instructs the compiler to target the Java 17 platform, including available standard APIs and corresponding bytecode |
| `-proc:none` | Disables annotation processing in the example |

The `getTask(writer, fileManager, listener, options, classes, compilationUnits)` method in the example receives:

1. `writer = null`: does not customize the default writer for output not turned into diagnostics.
2. `fileManager = files`: knows to write class files into `generated-classes`.
3. `listener = diagnostics`: collects compilation errors so they can be inspected.
4. `options`: sets `--release 17` and disables annotation processing with `-proc:none`.
5. `classes = null`: specifies no separate class names for annotation processing.
6. `compilationUnits = List.of(source)`: exactly one in-memory Java source.

`getTask(...)` **creates the task**, whereas `call()` **executes the compilation**. Depending on the compiler version, not every CLI option is valid through the API. With current `jdk.compiler`, do not pass launcher options such as `-J...`, `@file` argument files, or launcher-style classpath wildcards; pass actual option values and explicit classpath/module path entries to the compiler/file manager. The example uses common options suitable for Java 17+.

Be careful not to confuse **`javax.tools.ToolProvider`** with **`java.util.spi.ToolProvider`** (the API for command-line style tools). This lesson uses `javax.tools.ToolProvider.getSystemJavaCompiler()` because it needs a `JavaCompiler` instance and `CompilationTask`. If the goal is simply to invoke the tool named `javac` with CLI-like syntax, `java.util.spi.ToolProvider.findFirst("javac")` is another approach in a JDK with tools, though it does not replace the diagnostic/file manager handling of this example.

## 6. Handling Missing Compiler Cases in Real Applications

An application that runs across multiple environments should have a clear policy on whether the compiler is a **required feature** or an **optional feature**.

### Required Compiler

If the product must compile dynamic plugins/sources at runtime, failure should be reported **early at startup**, with a hint that the runtime must package the compiler:

~~~java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException(
            "This feature requires a Java runtime image with jdk.compiler");
}
~~~

This is a snippet placed inside a Java method. It merely reports an environment configuration missing a component; the fix is changing the runtime image/module deployment, not merely adding an `import`.

If building a custom runtime, you can include the compiler module when creating the image:

~~~sh
jlink --add-modules java.base,java.compiler,jdk.compiler --output runtime-with-compiler
~~~

This command is for the **packaging step using a JDK with `jlink`**. When run on a properly built image, `jdk.compiler` supplies the compiler. For projects with other modules or dependencies, `--add-modules` must include the modules the application requires; the compiler may also need appropriate filesystem providers, such as `jdk.zipfs` when reading JAR files. Do not assume that just the three modules in the example are sufficient for every production application.

### Optional Compiler Feature

If Java code is compiled **in CI/build**, and the production application only loads pre-built `.class` files or JARs, **the runtime does not necessarily need to contain `jdk.compiler`**. In that case, avoid calling the Compiler API on the regular execution path, or disable the dynamic compilation feature when `getSystemJavaCompiler() == null`.

You can use a separate build/compiler environment to handle requests that need compilation and then transfer verified artifacts to the runtime. This design reduces runtime size and separates compilation privileges from the process handling production requests.

## 7. Diagnosing Unexpected `getSystemJavaCompiler() == null`

Check step-by-step in the **actual environment running the application**:

1. **Print `System.getProperty("java.home")`** inside the process to find out which runtime image the current JVM is actually using. Do not rely solely on environment variables or the IDE.
2. **Verify the runtime image contains `jdk.compiler`** using `<runtime-path>/bin/java --list-modules`. If only `java.compiler` is present without `jdk.compiler`, the API exists but there is no system compiler.
3. **Compare the `java` and `javac` commands** used by your shell/IDE/CI: they may come from two different installations. The presence of `javac` on `PATH` cannot fix a Java process running on an image without a compiler.
4. **Check container or `jlink` packaging**: was the `jdk.compiler` module added to the runtime? Image minimization may have stripped that module.
5. **If the runtime has a compiler but compilation fails**, stop diagnosing it as a `null` result. Instead, inspect diagnostics, options, classpath, module path, output directory, permissions, and source code.

Do not "solve" the error by switching to unstable internal APIs. Add the required implementation module or adjust the architecture to perform compilation at build time.

## 8. Compiler Present Yet Compilation Fails: Distinguishing Three Problem Categories

**A. Compiler absent (`compiler == null`).** You cannot call `getTask` on an object that does not exist. This is a **runtime image or deployment** issue.

**B. Compiler available but source/options have errors (`task.call() == false`).** Causes may include invalid Java syntax, unsupported source version, missing dependencies, package/module not found, invalid output directory, or processor failures. Read `DiagnosticCollector` to determine the error kind, file, line, and message instead of returning a generic error.

**C. Task throws an exception:** depending on the situation, you may encounter `IllegalArgumentException` from invalid options, `IOException` when interacting with the file manager, or a runtime exception from the environment. These configuration errors should be logged/fixed rather than all being lumped into "compiler not found".

Example of handling any diagnostic (illustrative snippet within a scope that has the `diagnostics` variable):

~~~java
for (Diagnostic<? extends JavaFileObject> d
        : diagnostics.getDiagnostics()) {
    System.out.printf(
            "%s line %d: %s%n",
            d.getKind(),
            d.getLineNumber(),
            d.getMessage(Locale.ROOT));
}
~~~

Diagnostic messages can vary by compiler, locale, and JDK version. To write resilient tests, compare `task.call()`, `Diagnostic.Kind`, error codes, or source locations where appropriate; **do not require the exact wording of messages to match across every JDK**.

The Compiler API allows using either the standard file manager or a custom one. When sources depend on external libraries, you must configure the corresponding classpath/module path intentionally. Just as with CLI builds, **being able to find the compiler** does not mean **finding every dependency of the compiled program**.

## 9. Production Considerations

- **Security:** compiling untrusted code is **not** a safe operation simply because it is invoked through `JavaCompiler`. The compiler/processors/plugins can consume resources and execute code in-process. `-proc:none` disables annotation processing in the example, **not a sandbox mechanism**. For untrusted sources, prefer an isolated compilation environment with CPU, RAM, I/O, time, and permission limits; also design artifact checks before use.
- **Resource lifecycle:** close `StandardJavaFileManager` using `try-with-resources`; use an explicit output directory, avoid sharing output files across competing tasks, and clean up temporary artifacts according to policy.
- **Performance:** creating a compiler task per request has overhead. If you have many independent tasks, consider queue management, limiting concurrent compilations, and reusing a file manager **across sequential tasks** when appropriate; do not assume `JavaCompiler` or an arbitrary file manager is thread-safe.
- **Reproducibility:** pin the JDK/toolchain, `--release` option, dependencies, module path, locale, and annotation processor handling. A newer JDK may detect new errors or produce different bytecode; test against the target deployment environment.
- **Module deployment:** a named module needs `requires java.compiler` to use the API, while the runtime image needs `jdk.compiler` if it must actually compile with the system compiler. Additional compiler/application dependencies must be fully packaged.
- **Do not execute compiled code by default:** the compiler produces artifacts; loading or executing bytecode requires a separate class loader/module layer policy and access controls. Compilation success does not mean the code is approved for execution in production.

## 10. Self-Check

**Scenario 1.** A `jlink` runtime includes `java.base` and `java.compiler` but not `jdk.compiler`. Can a program containing `import javax.tools.JavaCompiler` run, and what does `getSystemJavaCompiler()` return?

**Answer:** The program can run because the API is present; the method returns **`null`** because the image lacks the system compiler implementation.

**Scenario 2.** The `javac -version` command runs normally in the terminal, yet the application inside a container receives `null`. Is there a contradiction?

**Answer:** No. The two commands can use different runtimes/images. Check `java.home` and the modules of the **process inside the container**.

**Scenario 3.** `getSystemJavaCompiler()` returns non-null, yet `CompilationTask.call()` returns `false`. Should you add `jdk.compiler`?

**Answer:** No. The compiler already exists; this is a **compilation or input configuration error**. Read the diagnostics and review the source, dependencies, options, and output path.

**Scenario 4.** Does enabling `-proc:none` guarantee that any unreviewed Java code can be safely compiled in production?

**Answer:** No. It only disables annotation processing; compilation and artifacts still require isolation, resource limits, and an appropriate trust policy.

**Key takeaway:** `ToolProvider.getSystemJavaCompiler()` is **the check for a system compiler in the currently running runtime**. A `null` result reflects a missing compiler implementation; only a non-null compiler lets you proceed with compilation via `JavaCompiler`, while success still depends on the source, options, file manager, and environment.

### Current API References

- [`javax.tools.ToolProvider` — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ToolProvider.html): the `getSystemJavaCompiler()` contract.
- [`javax.tools.JavaCompiler` — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, `getStandardFileManager`, diagnostics.
- [`jdk.compiler` Module — JDK API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/module-summary.html): system compiler implementation, modules/tools, and API boundaries.
