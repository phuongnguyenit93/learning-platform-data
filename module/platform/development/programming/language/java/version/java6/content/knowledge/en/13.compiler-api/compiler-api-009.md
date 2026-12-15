# Separating Compilation from Class Loading and Execution with the Java Compiler API

## 1. Three Distinct Phases of a Java Program

When an application generates Java source code at runtime or receives source code from a code generator, three phases must be distinguished:

1. **Compilation (compile):** `JavaCompiler` parses and analyzes `.java` source code and emits `.class` bytecode (or reports syntax, type, dependency errors...). A successful result is a **loadable artifact**, not the result of running the program.
2. **Class loading and linking (load/link):** the JVM uses an appropriate `ClassLoader` to locate and define the class from bytecode, verifying and linking required elements. Loading a class does not mean executing application methods or initializing the class.
3. **Initialization and execution (initialize/execute):** the JVM initializes the class upon an initialization-triggering action, such as invoking a `static` method on an uninitialized class. Only then does application code actually run and produce results or side effects.

This is the core distinction of **"Separating compilation from class loading and execution"** in the Compiler API.

~~~text
.java source code
      |
      v
JavaCompiler / CompilationTask.call()
      |
      +---- fails --> diagnostics; do not proceed to execution
      |
      v
.class bytecode in output directory
      |
      v
ClassLoader / Class.forName(..., false, loader)
      |
      v
Class<?> object (class initialization not forced yet)
      |
      v
Invoke method / Class.forName(..., true, loader)
      |
      v
Class initialized if needed, then code executes
~~~

The Java Compiler API `javax.tools` has existed since Java 6 and **remains the standard API in modern Java**. The examples below use **JDK 17 or later**, employing only supported APIs, suitable for a runtime containing a compiler.

### 1.1. Why Separate Them?

- **Early error detection:** only load when `CompilationTask.call()` returns success.
- **Independent observability:** capture compiler diagnostics, verify `.class` file existence, and then check load-stage or invocation-stage errors using appropriate exception types.
- **Dependency management:** the classpath used at **compile time** and where the class loader finds dependencies at **runtime** are two separate configurations that must align.
- **Lifecycle control:** you can create a dedicated class loader per generated-code version instead of mixing everything into the application's class loader.
- **Avoiding unintended side effects:** confirming compilation succeeded does not mean the target code has already executed; the application itself chooses when to trigger it.

Applicable scenarios include code generation systems, experimentation tools, code-checking pipelines, and plugin/script engines with a `.class` build step. For ordinary Java applications, compiling during the build process and running the built artifact is usually simpler and more stable than compiling dynamically on every request.

## 2. What Role Does Each API Play?

| API | Responsibility | What does it NOT do automatically? |
| --- | --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Obtains the Java compiler provided by the current environment | Does not compile or run the application itself |
| `JavaCompiler.getStandardFileManager(...)` | Manages sources, outputs, and compiler resources | Does not substitute for a runtime class loader |
| `JavaFileObject` / `StandardJavaFileManager` | Represents source files and compilation locations | Does not execute bytecode |
| `DiagnosticCollector<JavaFileObject>` | Collects errors/warnings during compilation | Does not decide class loading |
| `JavaCompiler.getTask(...).call()` | Starts the compilation work, returns `Boolean` success/failure | Does not automatically call `main()` or methods of the generated class |
| `URLClassLoader` | Creates a class loader capable of finding classes from designated directories or JARs | Does not compile source |
| `Class.forName(name, false, loader)` | Locates/loads a class without requesting class initialization | Does not invoke business methods |
| `Class.getMethod(...).invoke(...)` | Looks up and invokes a method via reflection | Does not fix compile errors that occurred earlier |

In modern Java, the compiler API interfaces belong to the `java.compiler` module; the `javac` implementation is normally supplied by the `jdk.compiler` module. `ToolProvider.getSystemJavaCompiler()` **may return `null`** when the runtime image lacks a compiler, such as a custom image containing only modules for running the app. Programs must check for this case before invoking further APIs.

**Important note:** compiling code inside the JVM is a compilation operation, **not automatic execution of `main` or methods of the compiled class**. However, the compiler can run **annotation processors** or plugins configured for the compilation. The learning example below uses `-proc:none` to disable annotation processing and keep observed behavior stable. Do not treat compiling external source as a security sandbox.

## 3. Complete Example: Compile → Verify Class File → Load → Invoke

The example uses a single program named `CompileLoadRunDemo.java`. The program writes Java source into a temporary directory, compiles it with `JavaCompiler`, creates a `URLClassLoader` for the output, loads the class **without initializing**, and then invokes a `static` method via reflection.

File `CompileLoadRunDemo.java`:

~~~java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;
import javax.tools.*;

public final class CompileLoadRunDemo {
    public static void main(String[] args) throws Exception {
        Path work = Files.createTempDirectory("compiler-api-");
        try {
            Path source = work.resolve("src/demo/generated/Hello.java");
            Path output = work.resolve("classes");
            Files.createDirectories(source.getParent());
            Files.createDirectories(output);
            String program = """
                    package demo.generated;

                    public final class Hello {
                        static { System.out.println("initialized"); }

                        public static String greet(String name) {
                            return "Hello, " + name + "!";
                        }
                    }
                    """;
            Files.writeString(source, program, StandardCharsets.UTF_8);

            JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
            if (compiler == null) {
                throw new IllegalStateException("A JDK with jdk.compiler is required");
            }

            DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
            boolean compiled;
            try (StandardJavaFileManager files = compiler.getStandardFileManager(
                    diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
                Iterable<? extends JavaFileObject> units =
                        files.getJavaFileObjectsFromPaths(List.of(source));
                compiled = Boolean.TRUE.equals(
                        compiler.getTask(null, files, diagnostics,
                                List.of("-proc:none", "-d", output.toString()),
                                null, units).call());
            }

            System.out.println("compiled=" + compiled);
            if (!compiled) {
                for (Diagnostic<? extends JavaFileObject> d
                        : diagnostics.getDiagnostics()) {
                    System.err.println(d.getKind() + ": "
                            + d.getMessage(Locale.ROOT));
                }
                return;
            }

            System.out.println("class-file=" + Files.exists(
                    output.resolve("demo/generated/Hello.class")));
            try (URLClassLoader loader = new URLClassLoader(
                    new URL[] { output.toUri().toURL() },
                    ClassLoader.getPlatformClassLoader())) {
                Class<?> hello = Class.forName("demo.generated.Hello", false, loader);
                System.out.println("loaded=" + hello.getName());
                System.out.println("before-invoke");
                Object result = hello.getMethod("greet", String.class)
                        .invoke(null, "An");
                System.out.println("result=" + result);
            }
        } finally {
            try (Stream<Path> paths = Files.walk(work)) {
                for (Path p : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(p);
                }
            }
        }
    }
}
~~~

**Commands to compile and run the driver program** (in the directory containing the file):

~~~bash
javac -encoding UTF-8 CompileLoadRunDemo.java
java CompileLoadRunDemo
~~~

**Observed output:**

~~~text
compiled=true
class-file=true
loaded=demo.generated.Hello
before-invoke
initialized
result=Hello, An!
~~~

There are **two distinct compilation processes** here:

- Running `javac CompileLoadRunDemo.java` in the terminal builds the class of **the driver program**.
- While `CompileLoadRunDemo` is running, `compiler.getTask(...).call()` compiles the `Hello.java` source it just wrote. `Hello.class` is the artifact we want to verify and then load.

## 4. Interpreting Results at Each Phase Boundary

### 4.1. Compiling Does Not Run `Hello`'s Code

`getTask(...)` only creates the `CompilationTask`; calling `call()` starts compilation. `call()` returns `true` when all compilation units complete without compile errors; it returns `false` if compilation fails. A task may only have `call()` invoked **once**.

The `-d <directory>` option controls output placement: here, `work/classes/demo/generated/Hello.class`. Because `Hello.java` declares package `demo.generated`, the JVM expects the corresponding class file path under the classpath root.

The `-proc:none` option disables annotation processing for the lesson. It **does not** mean the `JavaCompiler` system never executes any code under any configuration; it is an intentional constraint of this fixture.

The lines:

~~~text
compiled=true
class-file=true
~~~

confirm two separate facts: the compiler reported success, and the artifact was found at the expected output path. They **do not yet** prove the class has been loaded or that `greet` has executed.

### 4.2. Loading a Class Does Not Force Class Initialization

The code:

~~~java
Class<?> hello =
        Class.forName("demo.generated.Hello", false, loader);
System.out.println("loaded=" + hello.getName());
~~~

is an **excerpt** from the complete program in section 3. The `false` argument indicates **not to request class initialization** during the `Class.forName` call. The JVM locates and loads the class from `URLClassLoader` and returns a `Class<?>` object. The program prints:

~~~text
loaded=demo.generated.Hello
before-invoke
~~~

yet has still not printed `initialized`.

`ClassLoader.loadClass("demo.generated.Hello")` can also load a class without directly requesting initialization. Conversely, `Class.forName(name, true, loader)` requests class initialization; thus changing `false` to `true` in the example would cause `initialized` to appear right at the `Class.forName` step.

### 4.3. When Does the Class's Code Actually Execute?

The following snippet in the main program:

~~~java
Object result = hello.getMethod("greet", String.class)
        .invoke(null, "An");
System.out.println("result=" + result);
~~~

looks up the public method `public static String greet(String)` via reflection. Because it is a `static` method, the receiver argument to `invoke` is `null`. The `"An"` argument is passed for the `String` parameter.

Invoking the `static` method causes the JVM to initialize `Hello` if not yet initialized, which produces:

~~~text
initialized
result=Hello, An!
~~~

This is observable proof of the **sequence**: compile succeeds → file found → class loaded → initialization triggered on invoke → logic inside `greet` runs.

Do not equate **compile success** with **execution success**: valid Java methods can still throw business/runtime exceptions when run.

### 4.4. Why Use `URLClassLoader` with the `classes` Directory as Classpath Root?

`Class.forName("demo.generated.Hello", ..., loader)` takes a **binary name** including the package, not a path like `demo/generated/Hello.class`. `URLClassLoader` is configured with a URL pointing to **the output root** (`work/classes`), from which the class loader can locate `demo/generated/Hello.class`.

The example uses `ClassLoader.getPlatformClassLoader()` as parent because the generated source depends only on the Java platform; this prevents accidentally picking up a same-named class already on the application classpath. In a real application, generated source may need to use shared host interfaces. In that case, choose the parent loader and dependency URLs so **both compile time and runtime see the exact same API**, avoiding type identity mismatches.

`URLClassLoader` implements `AutoCloseable` and is closed via `try-with-resources`. Closing the loader releases resources accessing JARs/URLs; **it does not immediately force the JVM to unload already-loaded classes**.

## 5. Compile Error Case: Must Stop Before Loading

To verify the failure branch, create a standalone file `CompilerErrorDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.List;
import javax.tools.*;

public class CompilerErrorDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("compiler-error-");
        try {
            Path src = root.resolve("Broken.java");
            Files.writeString(src, "public class Broken { int n = ; }",
                    StandardCharsets.UTF_8);
            JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
            if (compiler == null) {
                throw new IllegalStateException("JDK compiler unavailable");
            }
            DiagnosticCollector<JavaFileObject> diagnostics =
                    new DiagnosticCollector<>();
            boolean success;
            try (StandardJavaFileManager fm = compiler.getStandardFileManager(
                    diagnostics, null, StandardCharsets.UTF_8)) {
                var units = fm.getJavaFileObjectsFromPaths(List.of(src));
                success = Boolean.TRUE.equals(compiler.getTask(null, fm,
                        diagnostics, List.of("-proc:none", "-d", root.toString()),
                        null, units).call());
            }
            boolean hasErrors = diagnostics.getDiagnostics().stream()
                    .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR);
            System.out.println("compiled=" + success);
            System.out.println("has-errors=" + hasErrors);
            System.out.println("class-file=" + Files.exists(
                    root.resolve("Broken.class")));
        } finally {
            try (var paths = Files.walk(root)) {
                for (Path p : paths.sorted(
                        java.util.Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(p);
                }
            }
        }
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 CompilerErrorDemo.java
java CompilerErrorDemo
~~~

Output from the intentional syntax error case:

~~~text
compiled=false
has-errors=true
class-file=false
~~~

`DiagnosticCollector` collects `Diagnostic` items and allows checking `Diagnostic.Kind.ERROR`, line/column positions, error codes, and messages. Avoid writing tests that depend on exact compiler error message wording: text can vary across environments, locales, and JDK versions. This example only verifies **that a compile error occurred**, rather than asserting a fixed error string.

**Design rule:** if `call()` does not return `true`, **do not proceed to the load/execution stage** for that build's output. If an output directory is shared across multiple builds, old `.class` files may still exist even when a new build fails; therefore, production pipelines should use a fresh output directory or validate that artifacts correspond to the compiled source version.

## 6. Each Phase Has a Distinct Set of Failures

| Phase | Error or symptom | Typical cause | How to respond |
| --- | --- | --- | --- |
| Obtain compiler | `getSystemJavaCompiler() == null` | Runtime image lacks a compiler implementation | Require an environment with `jdk.compiler` |
| Prepare compilation task | `IllegalArgumentException`, I/O error | Unsupported option or invalid file manager/path | Check options, permissions, and paths |
| Compile | `call() == false`, `Diagnostic.Kind.ERROR` | Syntax/type error in source, missing compile dependency | Stop and report diagnostics |
| Load | `ClassNotFoundException` | Wrong binary class name or loader cannot see the file | Check `-d`, package, output root, and loader URLs |
| Link/resolve | `NoClassDefFoundError`, `LinkageError`, or subclass | Missing runtime dependency, incompatible bytecode or linkage | Check runtime classpath and library versions |
| Init | `ExceptionInInitializerError` | Static initializer or static field initialization failed | Inspect cause of initialization failure |
| Reflection setup | `NoSuchMethodException`, `IllegalAccessException` | Wrong method name/signature or access visibility | Check public API and parameter types |
| Invoke | `InvocationTargetException` | Invoked method threw an exception | Inspect `getCause()` and handle business error |

A compilation can succeed yet **lack dependencies at runtime**, or a method can fail when executed. Good tests must therefore have **separate assertions** for each phase: compiler succeeds, artifact exists, loader loads the right class, API is invokable, and return value is accurate.

`java.lang.reflect.Method.invoke` wraps exceptions thrown by the invoked method inside `InvocationTargetException`. This differs from `JavaCompiler` compile errors; do not use one catch-all handler that obscures causes belonging to different phases.

## 7. When Compilation Needs External Dependencies

The generated source in the example only uses the Java standard library. In real projects, generated source might reference `com.example.api.Plugin` inside an application JAR. Then **two sides** must be handled:

- **Compile classpath:** supply the API JAR via `--class-path` / `-classpath` or configure `StandardJavaFileManager` at `StandardLocation.CLASS_PATH`; otherwise, the compiler may report symbol/package not found.
- **Runtime lookup:** the class loader used to load the generated class must also have access to the matching dependency via its parent loader or corresponding URLs. A class compiled against one API version yet run against an incompatible version can fail at link or invoke time.

Illustrative example showing how to set options once `dependencyJar` and `outputDir` are known:

~~~java
List<String> options = List.of(
        "-proc:none",
        "--class-path", dependencyJar.toString(),
        "-d", outputDir.toString());
~~~

**This is an illustrative snippet**, not a standalone program. `dependencyJar` and `outputDir` are validated `Path` variables. Do not assume passing `--class-path` to the compiler automatically configures the classpath of `URLClassLoader`: they serve two separate steps.

If the generated code is a **named module** (JPMS), consider `--module-path`, module descriptors, and corresponding class loaders/module layers. Do not force the simple classpath model of the example above onto complex named modules without redesigning resolution.

## 8. Implementation Architecture: Keeping Boundaries Between Components

In a system with dynamic compilation, responsibilities can be divided by contract:

~~~text
SourceGenerator
    -> generates and validates Java source
CompilerService
    -> compiles, records diagnostics, artifact path, success
ArtifactStore
    -> versions .class/JAR outputs
ClassLoadService
    -> creates loader for an artifact/version, loads class by binary name
ExecutionService
    -> verifies interface/signature, invokes method, captures result/exception
LifecycleManager
    -> closes loader, releases resources, cleans up unused artifacts
~~~

This is a suggested architectural diagram, not built-in JDK classes. The benefit is being able to test each question independently: **"Does the source compile?"**, **"Does the artifact load?"**, and **"When invoked, is the behavior right?"**

Practical rules for implementation:

1. **Tie artifacts to source versions:** source hash, compiler options, dependency fingerprint, and output path must belong to a single build; never accidentally load a stale class.
2. **Fresh output for fresh compilations:** when source with the same binary name changes, create a new loader for the new artifact. A loader that already defined a class cannot normally redefine the same name within itself.
3. **Resource management:** close `StandardJavaFileManager` and `URLClassLoader`; avoid retaining class, object, thread context loader, or static cache references unnecessarily across versions.
4. **Tag errors by phase:** compiler diagnostics differ from `ClassNotFoundException`, linkage errors, init errors, and invocation business errors.
5. **Do not run unintended code:** only the designed execution step should invoke methods on target classes. If users submit source code, treat both compilation (due to annotation processors) and execution as risky operations; never use a class loader as a sandbox boundary.
6. **Untrusted code execution pipeline:** if you genuinely must run code from untrusted sources, use an isolated environment with appropriately designed permissions, resource quotas, and monitoring. A `URLClassLoader` only handles class loading; it provides no security isolation.

### 8.1. Scenario Requiring `main(String[] args)` Invocation

If the generated class has a `public static void main(String[] args)` method, it can be called via reflection after loading the class:

~~~java
// Illustrative snippet inside a method that already has Class<?> generatedClass:
generatedClass.getMethod("main", String[].class)
        .invoke(null, (Object) new String[] {"one", "two"});
~~~

The `(Object)` cast is intentional so the `String[]` array is passed as **one argument** to `Method.invoke(Object, Object...)`, rather than being unpacked as varargs arguments. The main example in section 3 calls `greet` and therefore does not need `main` in the generated source.

Loading a class and calling `main` via reflection inside **the same JVM** differs from running `java -cp ... GeneratedMain` in **a new JVM process**. If you need isolation of faults, memory, or process lifecycle, design a process-launching mechanism with separate output and exit-code handling.

### 8.2. Does Successful Compilation Load the Class Automatically?

**No.** `CompilationTask.call()` operates at the compiler layer, writing artifacts per the file manager configuration. The JVM does not automatically "register" a new output directory with existing class loaders. In the example, the `classes` directory is added to the search path only when `URLClassLoader` is constructed with its URL.

Even once a class is loaded, that does not mean any business method has run. You can observe the initialization phase separately via `Class.forName(name, false, loader)` and then trigger execution with a controlled invocation.

## 9. Common Mistakes

- **"Once `compile()` finishes, the program has already run."** False; the compiler returns compilation status. Execution requires loading and invoking a method, or launching a JVM with the proper classpath/module path.
- **"If `Hello.class` exists, `Class.forName(...)` will find it automatically."** False; the file must lie within the search path of the class loader used, with matching binary name and package path.
- **"Changing `-d` is enough for the runtime class loader to find output."** False; `-d` only specifies where the compiler writes files.
- **"`getTask(...)` already compiled."** Not yet; `call()` starts the task, and only runs once.
- **"Missing compiler is always a source compile error."** No; `getSystemJavaCompiler() == null` is a runtime configuration issue.
- **"Catching compile errors also catches errors when the method runs."** No; compiler diagnostics, linkage, initialization, and invocation occur in separate steps.
- **"Reusing a loader reloads the same-named class after recompiling."** Do not assume so. Use a different artifact/version along with a new loader when loading updated versions.
- **"ClassLoader completely isolates arbitrary code."** False; it is not a sandbox. Setting `-proc:none` also does not automatically make compilation safe for untrusted input.
- **"Using `javac` message strings as a test contract."** Fragile. Assert `Boolean`, diagnostic kind, and output files/behavior instead.

## 10. Self-Check and Practice

**Question 1.** `CompilationTask.call()` returns `true`, yet later `Class.forName("x.Y", false, loader)` throws `ClassNotFoundException`. What can you conclude?

**Answer:** Compilation likely succeeded; the **load** step used the wrong class name, output root, or class loader. Check the path of `x/Y.class` and the loader's URLs before blaming the compiler.

**Question 2.** When does the `initialized` line appear in section 3's example?

**Answer:** After `before-invoke`, when `Method.invoke` calls the static method on the uninitialized class. It does not appear when the compiler returns `true` or during `Class.forName(..., false, loader)`.

**Question 3.** Can you test a buggy constructor or static initializer using only `compiler.getTask(...).call()`?

**Answer:** No. Those failures happen when the class is **initialized or executed**; you need separate tests covering load/init/invoke. Runtime failures may surface as `ExceptionInInitializerError` or `InvocationTargetException` depending on where they originate.

**Question 4.** The source depends on an API JAR present on the compile classpath, yet the new loader cannot find that JAR. What risk arises?

**Answer:** Load/link/runtime errors, such as `NoClassDefFoundError`, even though compilation succeeded. Compile dependencies and runtime visibility must both be resolved.

**Question 5.** Can `getSystemJavaCompiler()` be used in every Java runtime?

**Answer:** No. Some runtime images do not include the `jdk.compiler` module and the method returns `null`. Always check before using and specify deployment environment requirements properly.

**Exercise:** Extend `CompileLoadRunDemo` into a `compile(Path source, Path output)` method returning a result with `success` and a `Diagnostic` list; then write separate tests for each condition: syntax error, loading with a wrong name, invoking with a wrong signature, and a method throwing an exception. Only the "execute" step may invoke, and each output version must be loaded by an explicitly chosen loader.

## 11. Current Official References

- [Java SE 26 — JavaCompiler](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): creating `CompilationTask`, file manager, diagnostics.
- [Java SE 25 — JavaCompiler.CompilationTask](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.CompilationTask.html): `call()` executes compilation, returns result, and cannot be called again.
- [Java SE 25 — ToolProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html): obtaining the system Java compiler and possible `null` return.
- [Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): class loading, binary names, parent delegation.
- [Java SE 25 — Class.forName](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#forName(java.lang.String,boolean,java.lang.ClassLoader)): controlling initialization during class loading.
- [Java SE 25 — jdk.compiler module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/module-summary.html): where the compiler implementation lives in modern JDKs.

**Key takeaway:** `JavaCompiler` produces loadable code; `ClassLoader` determines which code is visible; the JVM initializes and executes only when the program enters an appropriate invocation path. Use these boundaries to test and handle errors in the right phase.
