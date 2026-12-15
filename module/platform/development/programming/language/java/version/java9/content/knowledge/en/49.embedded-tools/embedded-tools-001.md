# Finding and Invoking Tools with `java.util.spi.ToolProvider` (Java 9+)

## 1. What Are Embedded Tools?

A Java application may need to run operations that are normally performed from the command line: compiling a `.java` file into `.class` with `javac`, packaging files into a JAR with `jar`, creating a custom runtime with `jlink`, or invoking a tool provided by a library. The traditional approach is to spawn an operating system process, but for tools **with an appropriate SPI implementation**, Java provides a way to invoke them directly through **`java.util.spi.ToolProvider`**.

`ToolProvider` is a **standard interface in the `java.base` module, introduced in Java 9**. It represents a named command-line-style tool that accepts a list of arguments, two output streams (normal and error), and returns a status code. The platform typically discovers tools through the **`java.util.ServiceLoader`** mechanism.

Usage flow:

```text
Java Application
   |
   | ToolProvider.findFirst("javac")
   v
ServiceLoader: find provider with name() = "javac"
   |
   +-- Not found: Optional.empty() → report missing tool
   |
   +-- Found: ToolProvider
                      |
                      | run(out, err, "-d", "...", "Source.java")
                      v
              Execute tool logic
                      |
                      +-- Write messages to out / err
                      +-- Return integer 0 or non-zero
```

The strength is that **you do not have to launch a new JVM** just to invoke the tool. However, the API contract does not promise that every provider always runs completely in the same process: the implementation strategy is up to the provider. Therefore, do not treat `ToolProvider` as a sandbox, timeout mechanism, or security boundary.

In this lesson, the focus is on **finding and invoking tools with the current API**, handling missing tools, arguments, error codes, and runtime packaging conditions. Examples run with **Java 17+** for convenient testing; the underlying API has been available since Java 9.

## 2. Methods to Know

```java
import java.util.spi.ToolProvider;
```

| Method | Role | Value to Check |
| --- | --- | --- |
| `ToolProvider.findFirst(String name)` | Finds a provider with the matching name using `ServiceLoader` and the system class loader | Returns `Optional<ToolProvider>`; may be empty |
| `tool.name()` | Gets the tool name of the provider | Usually matches the command-line name: `javac`, `jar`, `jlink` |
| `tool.run(PrintWriter out, PrintWriter err, String... args)` | Invokes the tool with two output writers and an argument array | `0` means success; non-zero indicates a tool-specific error |
| `tool.run(PrintStream out, PrintStream err, String... args)` | Convenience overload for byte streams (wraps them in `PrintWriter` by default) | Same return code semantics |
| `tool.description()` | Short description, which may be absent | `Optional<String>`; default method added in **Java 19** |

**Important distinctions:**

- `findFirst(...)` **only finds the provider**. It does not run `javac` or create files.
- `run(...)` **actually performs the work**; the parameters after `out` and `err` are **individual tool arguments**, not a single shell command string.
- `out` receives normal/expected output; `err` receives error or diagnostic messages. The fact that a tool writes to `err` does not mean every run failed: **the return code is the primary signal**.
- `run` returns `int`, **not** `boolean` or `Process`. Do not assume every error code has the same meaning across different tools.
- The parameters `name`, `out`, `err`, and each element of `args` must not be `null` per contract; validate inputs instead of accidentally passing `null`.

### Example of Finding a Tool Without Executing It

```java
import java.util.Optional;
import java.util.spi.ToolProvider;

Optional<ToolProvider> compiler = ToolProvider.findFirst("javac");

if (compiler.isPresent()) {
    System.out.println("Found: " + compiler.get().name());
} else {
    System.out.println("Runtime does not have the javac provider");
}
```

This is an **illustrative code snippet** placed inside a method/class; it does not have a `main` method to run standalone. On a JDK that includes the `jdk.compiler` module and its corresponding provider, the typical result is `Found: javac`. On a runtime image from which this module has been stripped, `Optional.empty()` is a valid result; do not automatically search for a `javac.exe` executable on `PATH` as a fallback.

When searching by name, use the **exact identifier published by the provider**; names or aliases guessed by the user may not match. `findFirst` retrieves the **first matching provider**; if an application allows multiple providers with the same name, do not rely on discovery order to execute sensitive tools.

## 3. Where Do Providers Come From?

`ToolProvider` is a **service interface**, and each tool is a **service provider**. Java can discover providers declared in modules or in service configuration files of suitable libraries through the `ServiceLoader` mechanism.

On a full JDK, familiar examples include:

| Requested Name | Module Typically Providing It | Purpose |
| --- | --- | --- |
| `javac` | `jdk.compiler` | Compiles Java source code |
| `jar` | `jdk.jartool` | Creates, updates, lists, and extracts JARs |
| `jlink` | `jdk.jlink` | Creates a Java runtime image containing selected modules |
| `jmod` | `jdk.jlink` | Creates, describes, and inspects JMOD files |
| `javadoc` | `jdk.javadoc` | Generates API documentation from Java source code |

**Do not infer backward:** having an executable such as `java`, `jimage`, or an arbitrary OS command **does not mean** `ToolProvider.findFirst("command-name")` will return a result. Only tools that **actually provide the SPI** can be found this way.

### Why Might `javac` Still Not Be Found When Using a JDK?

- The application is running inside a **custom runtime image** built with `jlink` that omits `jdk.compiler`.
- The runtime uses a module/class loader or packaging mechanism that does not expose the provider in the searched service set.
- A custom library provider was not registered/resolved properly.
- There is a configuration error in the service declaration, resulting in a `ServiceConfigurationError` during lookup.

`java.util.spi.ToolProvider` belongs to `java.base`, so **the API class may still exist** in a minimal runtime, while **the specific tool** does not. Handling `Optional.empty()` is mandatory for applications that must run across multiple runtime configurations.

### Modules When Building an Application

If your program **uses the `ToolProvider` API** from a module you created, it can call `ToolProvider.findFirst(...)` because the interface resides in `java.base`. If your program **calls `ServiceLoader.load(ToolProvider.class)` directly from a named module**, the caller module must declare `uses java.util.spi.ToolProvider;`.

When building a runtime with `jlink`, make sure the modules providing the tools are included in the runtime image. For example, `jdk.compiler` must be present when the `javac` provider is needed. Checking `findFirst` on the **target runtime** is more reliable than assuming “the developer machine has a JDK, so the deployed application also has javac”.

## 4. Safe Workflow for Finding and Invoking a Tool

An application should follow this sequence:

1. **Identify the tool and task** using the standard SPI name verified in the environment. For example, `javac` for compilation, `jar` for packaging.
2. **Find the provider:** `ToolProvider.findFirst("javac")`, handling `Optional.empty()` explicitly.
3. **Build arguments as a list:** each option or path is a separate `String` element. Do not concatenate a full command string using shell syntax.
4. **Create output and error sinks:** `PrintWriter` and `StringWriter` when you want to keep diagnostics in memory; `PrintStream` can be used if printing directly.
5. **Call `run(...)` and inspect the return code:** treat only `0` as success; for non-zero codes, display or log diagnostics in a controlled manner.
6. **Verify output artifacts** (`.class`, `.jar` files, etc.) instead of assuming every file is valid just because the tool returned `0`. Clean up temporary directories on failure.
7. If the operation is long-running or triggered from a GUI/server, offload it to an appropriate thread/background job and enforce resource and permission limits per the application model.

Short example with `PrintStream`, **not runnable standalone**:

```java
ToolProvider tool = ToolProvider.findFirst("javac")
    .orElseThrow(() -> new IllegalStateException("Missing javac"));

int status = tool.run(System.out, System.err, "-version");
if (status != 0) {
    throw new IllegalStateException("javac -version failed: " + status);
}
```

The version output depends on the runtime, such as `javac 17.x` or `javac 25.x`, so **do not write tests that compare against a hardcoded version string**.

### Avoiding the Single Command String Mistake

**Wrong:**

```java
tool.run(System.out, System.err, "-d classes Hello.java");
```

The argument string is treated as **a single argument**. It is not split into three tokens like a shell does.

**Right:**

```java
tool.run(System.out, System.err,
    "-d", "classes", "Hello.java");
```

If a path contains spaces, simply pass that path as one element of the `args` array. Do not add shell-style `"..."` quotes inside the argument value; those quotes will become literal characters unless the tool API parses them itself.

## 5. Complete Java 17+ Example: Invoking `javac` Then `jar` Programmatically

The following example:

- Finds `javac` via `ToolProvider.findFirst`, without calling `ProcessBuilder` or `Runtime.exec`.
- Creates a test Java file in a **temporary directory** and compiles it with explicit `--release 17` and `-d`.
- When the `jar` provider is available, creates a JAR from the newly compiled `.class` file.
- Captures both output and errors with `PrintWriter`, checking the return code and actual artifacts.
- Deletes the temporary directory even if the operation fails.

**Single file `EmbeddedToolsDemo.java`:**

```java
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.spi.ToolProvider;
import java.util.stream.Stream;

public class EmbeddedToolsDemo {
    private record ToolResult(int exitCode, String output, String errors) {}

    public static void main(String[] args) throws Exception {
        ToolProvider javac = ToolProvider.findFirst("javac")
            .orElseThrow(() ->
                new IllegalStateException("Runtime is missing the javac provider"));

        Path work = Files.createTempDirectory("embedded-tools-");
        try {
            Path source = work.resolve("HelloTool.java");
            Path classes = Files.createDirectory(work.resolve("classes"));

            Files.writeString(source, """
                public class HelloTool {
                    public static String greeting() {
                        return "Hello from a tool!";
                    }
                }
                """, StandardCharsets.UTF_8);

            ToolResult compile = execute(
                javac,
                "--release", "17",
                "-encoding", "UTF-8",
                "-d", classes.toString(),
                source.toString()
            );

            if (compile.exitCode() != 0) {
                throw new IllegalStateException(
                    "javac failed: " + compile.errors()
                );
            }

            Path classFile = classes.resolve("HelloTool.class");
            if (!Files.isRegularFile(classFile)) {
                throw new IllegalStateException("Missing HelloTool.class");
            }

            System.out.println("Compiler name: " + javac.name());
            System.out.println("Compiler exit: " + compile.exitCode());
            System.out.println("Class created: " + Files.isRegularFile(classFile));

            // jar is optional depending on the runtime's modules.
            Optional<ToolProvider> jarTool = ToolProvider.findFirst("jar");
            if (jarTool.isPresent()) {
                Path archive = work.resolve("example.jar");
                ToolResult pack = execute(
                    jarTool.get(),
                    "--create",
                    "--file", archive.toString(),
                    "-C", classes.toString(), "HelloTool.class"
                );

                if (pack.exitCode() != 0) {
                    throw new IllegalStateException(
                        "jar failed: " + pack.errors()
                    );
                }
                if (!Files.isRegularFile(archive)) {
                    throw new IllegalStateException("Missing example.jar");
                }
                System.out.println("Jar exit: " + pack.exitCode());
                System.out.println("Jar created: " + Files.isRegularFile(archive));
            } else {
                System.out.println("Jar tool unavailable");
            }
        } finally {
            // Collect the full list before deleting to avoid holding handles on Windows.
            List<Path> paths;
            try (Stream<Path> stream = Files.walk(work)) {
                paths = stream.sorted(Comparator.reverseOrder()).toList();
            }
            for (Path path : paths) {
                Files.deleteIfExists(path);
            }
        }
    }

    private static ToolResult execute(ToolProvider tool, String... args) {
        StringWriter output = new StringWriter();
        StringWriter errors = new StringWriter();

        PrintWriter out = new PrintWriter(output);
        PrintWriter err = new PrintWriter(errors);

        int exitCode = tool.run(out, err, args);
        out.flush();
        err.flush();

        return new ToolResult(exitCode, output.toString(), errors.toString());
    }
}
```

Run on JDK 17+ **with the `jdk.compiler` and `jdk.jartool` modules**:

```bash
javac -encoding UTF-8 EmbeddedToolsDemo.java
java EmbeddedToolsDemo
```

**Expected stdout when both providers are available and succeed:**

```text
Compiler name: javac
Compiler exit: 0
Class created: true
Jar exit: 0
Jar created: true
```

If the runtime has `javac` but not `jar`, the first three lines remain the same and the last line is `Jar tool unavailable`. If `javac` is missing, the program throws `IllegalStateException` with the specific cause and **does not compile**. Do not hardcode the JDK version name or temporary directory path into stdout.

### Part-by-Part Explanation

- `ToolProvider.findFirst("javac")` looks up the SPI provider, not an executable on `PATH`.
- `Files.writeString` creates a simple source file; `--release 17` selects the Java 17 API/bytecode level when running on a supporting JDK. Depending on the application's purpose, allow users to select `--release` from versions **supported by the current compiler**, rather than assuming every JDK supports every version.
- `-d classes` specifies the output directory; compilation has filesystem side effects, so the demo uses a temporary directory instead of the user's repository.
- `ToolResult` separates the exit code, stdout, and stderr. The demo prints only stable checks; only when the exit code is non-zero does it include error messages in the exception.
- `jar --create --file example.jar -C classes HelloTool.class` matches current CLI usage and creates an archive containing the compiled class.
- `Files.walk` traverses the created files and deletes them from deepest to shallowest. In a real application, the workspace directory may need to be retained so users can retrieve artifacts: in that case, **do not delete** it immediately, and instead manage it as an explicit output directory.

**Point to watch:** the demo builds source code from a **fixed, trusted** string. If an application compiles user-supplied source code, **do not assume this is a safe sandbox**. Within the toolchain, annotation processors, plugins, and the build process can execute unintended logic; untrusted code or inputs require an isolated environment, least privilege, and appropriate resource limits.

## 6. Writing a Small Helper API to Reuse `ToolProvider`

For multiple tools, encapsulate the “find, run, check, return diagnostics” behavior:

```java
// ILLUSTRATIVE SNIPPET: place inside a utility class with appropriate imports.
static int runNamedTool(
        String name,
        PrintWriter out,
        PrintWriter err,
        String... arguments) {

    ToolProvider tool = ToolProvider.findFirst(name)
        .orElseThrow(() -> new IllegalStateException(
            "Tool is not installed in the runtime: " + name
        ));

    int code = tool.run(out, err, arguments);
    out.flush();
    err.flush();
    return code;
}
```

This is a **method snippet**, not a self-contained runnable Java class. When calling it, pass two valid `PrintWriter` instances and a validated argument array:

```java
int status = runNamedTool(
    "javac",
    new PrintWriter(System.out, true),
    new PrintWriter(System.err, true),
    "-version"
);
```

Advantages: one place handles the “missing provider” message, invocations are constructed from controlled data, and the caller receives the completion code. Limitation: do not reuse the same tool concurrently across multiple threads unless the provider explicitly confirms thread safety; when a library requires concurrency, queue tasks or create separate execution environments.

### When You Need to List Tools Instead of Finding One Name

`ToolProvider.findFirst(name)` is a good choice when **the name is already known**. For an “Available tools” screen, you can use `ServiceLoader` directly:

```java
import java.util.ServiceLoader;
import java.util.spi.ToolProvider;

for (ToolProvider tool : ServiceLoader.load(ToolProvider.class)) {
    System.out.println(tool.name());
}
```

This is an **illustrative snippet**; the list and order of providers depend on the runtime. In a **named module** that calls `ServiceLoader.load` directly, you must declare:

```java
module my.application {
    uses java.util.spi.ToolProvider;
}
```

When `findFirst(name)` is used, discovery happens inside the standard `ToolProvider` implementation; manually calling `ServiceLoader.load` from application code is not required. If multiple providers share the same name, inspect the module/implementation class identity or use explicit configuration, because picking the “first” is not a sufficiently reliable policy.

## 7. Registering a Custom Tool (SPI)

A library can supply its own provider by implementing `ToolProvider`. **Illustrative** example of an `echo-demo` tool:

**`EchoTool.java`:**

```java
package example.tools;

import java.io.PrintWriter;
import java.util.spi.ToolProvider;

public final class EchoTool implements ToolProvider {
    @Override
    public String name() {
        return "echo-demo";
    }

    @Override
    public int run(PrintWriter out, PrintWriter err, String... args) {
        if (args.length != 1) {
            err.println("Usage: echo-demo <message>");
            return 2;
        }
        out.println(args[0]);
        return 0;
    }
}
```

If the provider is packaged as a **named module**, the library module declares:

**`module-info.java` (provider's module):**

```java
module example.tools {
    provides java.util.spi.ToolProvider with example.tools.EchoTool;
}
```

Another application can invoke it:

```java
var echo = ToolProvider.findFirst("echo-demo")
    .orElseThrow(() -> new IllegalStateException("Missing echo-demo"));

int result = echo.run(
    new PrintWriter(System.out, true),
    new PrintWriter(System.err, true),
    "Hello"
);
```

The snippets above describe **three parts across different modules/classes**, not a single Java program that can all be pasted into one file. The provider must be present on the module path and **resolved** at startup (or registered via the classpath service file mechanism). If the provider is distributed as a JAR running on the classpath, the `ServiceLoader` convention is a `META-INF/services/java.util.spi.ToolProvider` file containing the **fully qualified class name** `example.tools.EchoTool`.

Merely implementing `ToolProvider` does not make a provider discoverable: **proper service registration** is required, and it must be loaded in the runtime used by the caller. Do not use reflection into internal JDK classes as a substitute for service registration.

## 8. Distinguishing from Commonly Confused APIs

### 8.1. `java.util.spi.ToolProvider` vs. `javax.tools.ToolProvider`

Despite sharing the same name, the two APIs serve different purposes:

| API | Use When | Key Differences |
| --- | --- | --- |
| `java.util.spi.ToolProvider.findFirst("javac")` | You need a **CLI-like tool invocation** with String arguments and an exit code | General SPI for many tools, in `java.base` |
| `javax.tools.ToolProvider.getSystemJavaCompiler()` | You need a **structured compilation API**, diagnostics, file manager, in-memory `JavaFileObject` | Returns `JavaCompiler` or `null` if absent, in the `java.compiler` module |
| `ProcessBuilder` | You need a **separate process** with I/O, exit status, timeout/process lifecycle | Relies on an OS executable, not an SPI |
| `ServiceLoader<ToolProvider>` | You need to iterate, filter, or manually manage multiple providers | General service mechanism; requires `uses` when called directly from a named module |

Choose **`javax.tools.JavaCompiler`** when the application needs to control Java sources in memory, receive a structured `DiagnosticListener`, or manage a `JavaFileManager`. Choose **`java.util.spi.ToolProvider`** when you want to invoke `javac`/`jar` in a CLI-like manner and simplify integration. Choose **`ProcessBuilder`** when you need process isolation, execution timeouts, JVM options, or to run a tool that does not provide an SPI.

**Illustrative JavaCompiler example, not a standalone program:**

```java
javax.tools.JavaCompiler compiler =
    javax.tools.ToolProvider.getSystemJavaCompiler();

if (compiler == null) {
    throw new IllegalStateException("Runtime does not have a compiler");
}
```

There is no need to use both `ToolProvider` classes in a single task without a clear reason. Both coexist and are supported; **do not** import the wrong package and then call `findFirst` on `javax.tools.ToolProvider`.

### 8.2. ToolProvider Is Not the Ability to Run Arbitrary Terminal Commands

If an application calls:

```java
ToolProvider.findFirst("git");
```

the result is **not guaranteed to be present** even if `git --version` works from the terminal. An actual provider publishing the name `git` is required; Java does not automatically turn every program on `PATH` into a `ToolProvider`.

`ToolProvider.run(...)` accepts a Java array of arguments; it **does not** perform shell parsing, `*` wildcard expansion, `|` pipes, environment variable substitution, or `>` redirection. For those operations, implement them with file/stream APIs or use an appropriate process mechanism intentionally.

## 9. Error Handling and Reliable Design

| Scenario | Symptom | Resolution |
| --- | --- | --- |
| Provider not installed | `findFirst(...)` returns `Optional.empty()` | Display the required module/tool, configure the runtime, or use a designed fallback |
| Faulty service declaration | `ServiceConfigurationError` during lookup/loading | Inspect `provides`, `uses`, module path, service file, and class loader |
| Invalid tool arguments | `run(...)` returns non-zero, with messages on `err` | Log the exit code and relevant messages, fix the specific arguments |
| Tool prints nothing to stderr but returns an error | `code != 0` with empty `err` | Still treat as an error; do not rely on stderr to decide |
| Tool throws a runtime exception | May not produce a return code | Catch and report at the appropriate call boundary, clean up resources |
| `javac` present in IDE but missing in runtime image | `findFirst("javac")` is empty when deployed | Ensure `jdk.compiler` is in the runtime and test on the actual deployed build |
| Path with spaces fails to compile | All options concatenated into one string | Pass each option, value, and path as a separate `args` element |
| Tool reports success but output file is missing | Wrong target directory/arguments or tool-specific logic | Verify output files and expected structure even after exit code `0` |
| Two concurrent tool runs cause intermittent failures | Provider holds shared state or output file names collide | Separate output directories; verify reentrancy and serialize when necessary |
| Cannot stop an operation running inside the JVM | Tool runs synchronously or does not support cancellation | Execute in a separate process if strict timeouts/cancellation are mandatory |

### Security Constraints to Maintain

- **Only invoke trusted tools.** Providers run logic within the application environment or manage their own execution; `ToolProvider` does not automatically grant least-privilege isolation.
- **Do not run build tools on untrusted source code inside the same JVM as a critical server.** Compilers, plugins, annotation processors, and toolchains can do far more than syntax compilation. If users upload arbitrary code, use an isolated worker/VM/container with restricted permissions matching your security architecture.
- **Validate arguments and paths.** Bypassing the shell reduces quoting/shell injection issues, but does not eliminate **option injection, file overwriting, path traversal**, or misuse of dangerous tool flags.
- **Limit resources and execution time.** When strict CPU, RAM, I/O limits, or guaranteed termination are needed, consider a separate process and appropriate sandbox; do not treat `Future.cancel(true)` as a guarantee that every provider will stop.
- **Do not swallow errors and report success.** Any `run(...)` returning a non-zero code must be recorded; partial artifacts may remain and require cleanup or verified atomic output commits.
- **Do not log raw secrets** from arguments, output, errors, or temporary files. Cap output size to avoid excessive memory usage when capturing via `StringWriter`.

### Recommended Tests

1. **Provider present**: look up by exact name and verify the expected `name()`.
2. **Provider absent**: application clearly reports the missing capability without throwing a meaningless `NoSuchElementException`.
3. **Valid command**: `run` returns `0` and actual artifacts are correct.
4. **Invalid command**: non-zero code is handled, diagnostics are logged, and faulty artifacts are not used.
5. **Paths with spaces/Unicode**: still work because arguments are passed individually.
6. **Custom runtime image**: with/without tool modules, `findFirst` behaves appropriately.
7. **Repeated or concurrent runs**: do not overwrite directories and do not exceed the provider's supported concurrency.
8. **Untrusted inputs**: processed in an environment with appropriate permissions and resource limits.

## 10. Practical Selection Guidelines

For a **JDK build/IDE/tooling application**, use `java.util.spi.ToolProvider` when you need to invoke capabilities like `javac`, `jar`, or `jlink` with CLI arguments and read the exit code directly in code. The API is small and easy to integrate, though you must manage provider availability and artifact lifecycles.

For a **server service**, first ask whether users need to upload or generate code. If running tools on externally supplied content, **isolate the execution environment** for security and resource control, even though `ToolProvider` makes in-JVM invocation convenient. For compilation requiring structured diagnostics and advanced file management, use `JavaCompiler` in `javax.tools`.

For an **application using a minimal runtime image**, verify the tool-providing module names during packaging, then confirm with `findFirst` at runtime. Do not equate the presence of `ToolProvider` with the availability of all JDK tools.

**Core API rule:** `findFirst(name)` → check `Optional` → prepare separate arguments → `run(out, err, args...)` → verify return code, output, and artifacts. That workflow has remained stable from Java 9 through current JDKs.

## 11. Official Documentation

- [Java SE 25 — java.util.spi.ToolProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/ToolProvider.html): defines `findFirst`, `name`, `run`, `description`, and the return code contract.
- [Java SE 17 — java.util.spi.ToolProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/spi/ToolProvider.html): confirms API availability for the Java 17+ examples.
- [Java SE 25 — java.util.ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): provider registration, module/classpath loading, and `uses` requirements.
- [Java SE 25 — jdk.compiler module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/module-summary.html): `javac` as a `ToolProvider` and the JavaCompiler SPI.
- [Java SE 25 — jdk.jartool module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jartool/module-summary.html): `jar` providing `ToolProvider`.
- [Java SE 25 — jdk.jlink module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jlink/module-summary.html): `jlink`/`jmod` providing `ToolProvider` and describing runtime images.
- [Java SE 25 — javax.tools.ToolProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html): API for obtaining the Java compiler, distinct from `java.util.spi.ToolProvider`.
- [Java SE 25 — javax.tools.JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): compilation with structured diagnostics and file managers.

This article uses **standard, currently supported APIs** and avoids relying on internal JDK implementation classes. When deploying to production, verify providers on the actual **deployed runtime**, because the available tool set depends on included modules.