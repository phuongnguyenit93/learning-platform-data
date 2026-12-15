# Trust Boundaries When Compilation Inputs Come from External Sources — Java Compiler API

## 1. The Problem: Compiling Code Is Not Ordinary Data Processing

A Java application may receive source code from an online form, plugin, grading platform, user-submitted job, or external repository, and then invoke `javax.tools.JavaCompiler` to validate or produce `.class` files. When inputs come from outside, the application is handling **untrusted input**. The trust boundary encompasses more than just the Java source string:

- **Source code:** syntax, file count, size, complexity, path/class names; can overload the compiler or exploit compiler bugs.
- **Compiler options:** `-proc:...`, `-processor`, `-Xplugin:...`, `--class-path`, `--module-path`, `-d`, `-s`, and other flags that alter where the compiler reads/writes or which extension code is invoked.
- **Dependencies and build extensions:** third-party JARs/processors/plugins can contain bytecode that executes **during the build process**, without waiting to run the newly compiled classes.
- **File manager, diagnostic listener, and custom callbacks:** application components invoked by the compiler must be designed and audited as code running with the process's privileges.
- **Outputs and logs:** `.class` files are bytecode executable later; diagnostics/file names/messages may carry externally controlled text.

This lesson is about **trust boundaries**, not how to turn `JavaCompiler` into a sandbox. The Java API does not promise to isolate externally submitted sources from the compiler process's privileges.

Distinguish three behaviors:

1. **Normal source parsing/compilation:** the compiler reads and analyzes Java text and emits bytecode. Merely having `static { ... }` code inside the source **does not cause that initializer to run while `javac` compiles it**.
2. **Code execution during build:** annotation processors or compiler plugins, if enabled and loaded from the classpath/module path, can **execute Java code inside the compiler process**. This is a risk that must be blocked at the boundary.
3. **Executing the artifact later:** when the application loads/initializes/runs the generated class, **the submitter's code executes**. `CompilationTask.call()` returning `true` does not make bytecode safe.

Appropriate protections depend on trust level: code from a vetted repository differs from code submitted by anonymous Internet users. For genuinely untrusted parties, restricting options alone does not replace **operating-system-level isolation**.

## 2. In-Process Compilation: Benefits and Limits

Typical invocation flow:

~~~java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
JavaCompiler.CompilationTask task =
        compiler.getTask(null, fileManager, diagnostics, options, null, sources);
Boolean success = task.call();
~~~

This is a **snippet fitting into a program where those variables are already declared**; it does not run standalone. `ToolProvider` belongs to `javax.tools`.

`getTask(...)` creates the task; `call()` starts compilation and returns a `Boolean` indicating **no compilation errors**. When using the system compiler via `JavaCompiler` inside an application, compilation runs in **the same JVM/process as the calling application**. The API does not grant a separate security zone or lower privilege level to `task.call()`.

Consequences of in-process compilation:

- The compiler consumes **the process's CPU, heap, metaspace, and resources**. Large or complexly structured sources can exhaust resources even without processors.
- A severe failure in the compiler or a library/compiler extension can impact the application serving other requests.
- If the application allows attaching annotation processors, `javac` plugins, or custom callbacks from untrusted sources, that code can execute with the process's privileges.
- `Future.cancel(true)` or `Thread.interrupt()` is not a reliable mechanism to stop all running compiler/extension work. Do not design timeouts as if they can safely force-stop a hung compilation in the same JVM.
- `StandardJavaFileManager` must be closed after use; do not feed file manager or output paths from user requests directly into configuration without validation.

**Principle:** If sources come from outside yet have passed a trusted review process, in-process compilation can be an efficient choice. If the system must accept **arbitrary sources from untrusted parties**, treat the compiler as a workload requiring isolation; run it in a separate worker/process with OS-level limits, never embedded directly inside a JVM holding sensitive data/credentials.

### Cannot Rely on `SecurityManager`

On **JDK 24+**, the Java Security Manager is **permanently disabled** (JEP 486). Do not use `SecurityManager` or `java.policy` as a sandboxing solution for the compiler. In modern Java, execution boundaries must rely on **OS/container/VM isolation, process privileges, file/network permissions, and resource limits**. A separate class loader or JPMS module boundaries **do not create an OS privilege sandbox** either.

## 3. Which Inputs Are Allowed Across the Boundary?

| Data from request | Risk if passed directly | Effective control |
| --- | --- | --- |
| Source text | Huge/complex source overloads compiler; can invoke arbitrary APIs if class is later executed | Limit bytes/chars, file count, execution timeout in a separate process; do not load/run artifacts arbitrarily |
| File, package, class names | Path traversal, file collisions, writing to wrong locations, or diagnostics leaking sensitive paths | Names determined/validated by the application; joined with a dedicated job directory; never trust absolute paths from requests |
| List of `javac` options | Enables processors/plugins; alters classpath/output; accesses out-of-scope files | **Application builds fixed options from an allowlist**; users never pass a raw command string or arbitrary options list |
| Classpath/module path | Loads unexpected dependencies, processors, or plugins | Use only trusted/pinned artifacts; create dedicated per-job class lookup locations; never append the server classpath arbitrarily |
| Annotation processors | Can run code at compile time, generate arbitrary sources and files with JVM privileges | Disable with `-proc:none` if unneeded; if processors are required, run only trusted processors inside an isolated worker |
| Javac plugin `-Xplugin:...` | Plugins can execute code inside the compiler | Do not accept options from users; do not register untrusted plugins |
| Output `.class` / JAR | Unsafe bytecode when loaded/run; may contain unexpected logic | Store in dedicated temp area, cap size; publish only after checks; run tests/bytecode in an isolated environment |
| Diagnostic/error text | Path disclosure, log injection, XSS when rendered raw, oversized output | Limit line count/length, escape when rendering HTML, avoid returning absolute paths/secrets, never treat diagnostics as trusted content |

### Watch Out for `-proc:none` and JDK Default Changes

`-proc:none` **disables annotation processing** in `javac`. This is essential for pipelines that do not intend to run processors bundled in dependencies. Starting in **JDK 23**, `javac` also changed its default behavior: annotation processing must be explicitly requested/configured; however, other options or integrated tools can re-enable it. Using `-proc:none` explicitly therefore makes intent easy to verify across multiple JDKs.

`-proc:none` **is not a sandbox flag**: it does not limit compiler CPU, RAM, network, or file read/write, does not restrict plugins if you still allow `-Xplugin`, and does not guarantee compiled classes are safe to run.

### `--release` Is Also Not a Sandbox

`--release 17` instructs `javac` to use Java 17 language rules, bytecode, and public APIs. It enforces compatibility, **not removal of standard Java APIs capable of reading files, opening network connections, or spawning processes when the program runs later**. Never use `--release` as a mechanism to block malicious code.

## 4. Java 17+ Example: Constraining Options, Output Files, and Not Running Artifacts

The example below demonstrates **an API-boundary defense layer**, suitable for study and testing. It performs the following:

1. The application accepts **only source text**, never externally supplied paths, classpaths, or compiler options.
2. Caps source size; class name and `JavaFileObject` are determined by the program.
3. Creates an isolated job directory, isolated output, and an empty classpath to reduce visibility into application dependencies; also disables annotation processing via `-proc:none`.
4. Collects `Diagnostic` objects to detect errors; prints only **status and error count**, without echoing raw source or sensitive paths.
5. **Does not load/execute** the `.class` output; cleans up the temporary directory.

**This is still not a sandbox:** `JavaCompiler` executes in the current JVM. For untrusted Internet sources, real work must run in a worker with OS isolation and resource limits as in section 6.

Create the file **`CompileBoundaryDemo.java`**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;

import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class CompileBoundaryDemo {
    private static final int MAX_CHARS = 10_000;

    // Application-created JavaFileObject: does not read user-supplied paths.
    static final class Source extends SimpleJavaFileObject {
        private final String content;

        Source(String content) {
            super(URI.create("string:///Example.java"), Kind.SOURCE);
            this.content = content;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return content;
        }
    }

    record Report(boolean success, long errorCount, boolean classExists) {}

    private static Report compile(JavaCompiler compiler,
                                  String source,
                                  Path jobDir) throws IOException {
        if (source.length() > MAX_CHARS) {
            throw new IllegalArgumentException("Source too large");
        }

        Path output = Files.createDirectories(jobDir.resolve("classes"));
        Path emptyCp = Files.createDirectories(jobDir.resolve("empty-cp"));
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager manager =
                compiler.getStandardFileManager(
                        diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

            List<String> options = List.of(
                    "--release", "17",
                    "-proc:none",
                    "--class-path", emptyCp.toString(),
                    "-d", output.toString()
            );

            JavaCompiler.CompilationTask task = compiler.getTask(
                    null, manager, diagnostics, options,
                    null, List.of(new Source(source)));

            boolean success = Boolean.TRUE.equals(task.call());
            long errors = diagnostics.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();

            return new Report(success, errors,
                    Files.isRegularFile(output.resolve("Example.class")));
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "A JDK/compiler-enabled runtime is required");
        }

        Path root = Files.createTempDirectory("compile-boundary-");
        try {
            // If this class is only compiled, the static initializer does not run.
            String valid = "public class Example {"
                    + " static { System.out.println(\"INITIALIZED\"); }"
                    + " public static int answer() { return 42; }"
                    + " }";
            String invalid = "public class Example {"
                    + " public static int answer() { return \"bad\"; }"
                    + " }";

            Report good = compile(
                    compiler, valid,
                    Files.createDirectory(root.resolve("good")));
            Report bad = compile(
                    compiler, invalid,
                    Files.createDirectory(root.resolve("bad")));

            System.out.println("good compiled: " + good.success());
            System.out.println("good errors: " + good.errorCount());
            System.out.println("good class exists: " + good.classExists());
            System.out.println("bad compiled: " + bad.success());
            System.out.println("bad has errors: " + (bad.errorCount() > 0));
            System.out.println("artifact executed: no");
        } finally {
            List<Path> paths;
            try (Stream<Path> walk = Files.walk(root)) {
                paths = walk.sorted(Comparator.reverseOrder()).toList();
            }
            for (Path path : paths) {
                Files.deleteIfExists(path);
            }
        }
    }
}
~~~

Run with **JDK 17+ including the compiler** in the directory containing the file:

~~~bash
javac CompileBoundaryDemo.java
java CompileBoundaryDemo
~~~

Exact expected stdout on a standard JDK with the unmodified example:

~~~text
good compiled: true
good errors: 0
good class exists: true
bad compiled: false
bad has errors: true
artifact executed: no
~~~

You do **not** see `INITIALIZED` because the program only compiled `Example` without loading or initializing that class. Compilation success provides no safety guarantee for running this code.

### Explaining Why Each Measure Has Limits

- `new Source(source)` creates a unit from a string, preventing the user from directly controlling the source file's path. However, the source still enters the compiler's parser/type checker.
- `MAX_CHARS` caps input size in the example, not total resources consumable. In a real service, also limit total file count, bytes, concurrent tasks, memory, CPU, disk, and wall time.
- `empty-cp` and fixed `--class-path` avoid automatically using the application's classpath to resolve dependencies. This is a **dependency visibility** limit, not an OS access-permission policy.
- `-proc:none` ensures the sample task does not run annotation processors. The sample code does not accept `-Xplugin` or arbitrary client options.
- `-d` and separate directories prevent mixing outputs across jobs. Temporary directories do not stop a compiler/process with broader privileges from reading external files, so do not treat this as a filesystem sandbox.
- `DiagnosticCollector` is convenient for demos, yet it **can grow memory with diagnostic count**. For services accepting untrusted input, design mechanisms to cap diagnostics/output rather than buffering all diagnostics unboundedly.
- `Files.walk` deletes outputs at the end of the test. If a job is killed abruptly, you need a sweep mechanism to clean up leftover job directories; cleanup code in `finally` is not enough for all failures.
- An existing `.class` is merely an artifact. The application never loads that class, calls `Class.forName`, instantiates objects, or invokes `main`.

## 5. When Can the Compiler Execute Code During Build?

### Annotation Processors

An annotation processor is executable class code implementing `javax.annotation.processing.Processor` that can read/generate sources, write files, or perform side effects up to the process's permissions. If a processor from an untrusted dependency is enabled, **compiling source** can trigger that code even if you never run the generated bytecode.

Ways to enable processors depend on `javac` options and toolchain, such as `-processor`, `--processor-path`, `--processor-module-path`, and `-proc:full`. Therefore **do not** accept these options freely from requests. If the application has legitimate annotation processing needs (Lombok, MapStruct, internal code generators, etc.), place processors in a vetted dependency set and run them inside a worker isolated according to their trust level.

### Javac Plugins, Dependencies, and Callbacks

`-Xplugin:Name` installs a `javac` plugin; plugins are code running alongside the compiler. Classpath/module path can influence which classes/processors/plugins the tool discovers. Custom `JavaFileManager`, `DiagnosticListener`, and `JavaFileObject` implementations are also code invoked by the compiler: if those components perform complex operations on externally supplied data, they themselves can become vulnerabilities.

**Key distinction:** ordinary Java source does not execute its constructors, methods, or static initializers during compilation. Build-time execution risks come from **tools/extensions invoked by the compiler**, along with implementation bugs and the resources they are permitted to access.

### After Compilation: Never Auto-Promote to Trusted Code

Do not use `call() == true` to decide to `ClassLoader#defineClass` or run `main` directly inside a JVM holding sensitive data. If the product must execute user-submitted code, that is **a second execution boundary**, requiring an isolated worker/VM/container, restricted privileges, syscall/file/network controls, and dedicated resource limits; a safer compile stage does not automatically make runtime execution safe.

## 6. Recommended Architecture for Systems Accepting Arbitrary Sources

~~~mermaid
flowchart TD
    A[Request with untrusted source] --> B[Validate size, quota, schema, auth]
    B --> C[Task queue and dedicated directory]
    C --> D[Worker isolated via OS/container/VM]
    D --> E[Fixed compiler options + trusted JDK/dependencies]
    E --> F{CompilationTask.call succeeds?}
    F -->|No| G[Return bounded and escaped diagnostics]
    F -->|Yes| H[Inspect artifacts, publication policy]
    H --> I{Need to execute code?}
    I -->|No| J[Store output within allowed permissions/quota]
    I -->|Yes| K[Separate isolated runtime worker]
    G --> L[Cleanup, audit log, and release quota]
    J --> L
    K --> L
~~~

In the diagram above, the **isolated worker** is the primary boundary against untrusted inputs. A separate child JVM running as the same user, with full filesystem/network access and no resource limits, is **not strong enough isolation**.

A practical design requires the following control layers (scaled to risk):

1. **Admission:** authentication/authorization, per-user quotas, limits on concurrent jobs, source size/encoding/kind, total file count, and dependencies.
2. **Trusted toolchain:** managed and patched JDK, compiler options controlled by application code, trusted dependencies/JARs, version/checksum pinning where appropriate, processors/plugins disabled by default; never let callers override classpath, processor path, or output path.
3. **Execution isolation:** run the compiler in an ephemeral process/VM/container with a low-privilege user, minimal private filesystem, restricted network egress, CPU/memory/process/file-descriptor/disk limits, and hard timeouts enforced by a supervisor **outside** the worker.
4. **Artifact isolation:** separate source, classpath, output, and cache directories; never mix tenants. On failure, do not publish outputs even if some classes were already emitted. Control copying artifacts to other environments.
5. **Observability and cleanup:** cap logs/diagnostics; escape when rendering HTML; mask internal paths and avoid printing secret-bearing sources; audit job ID, submitter, outcome, and resource usage; kill/clean up even on timeouts.
6. **Separate runtime isolation:** if running code, establish an independent execution boundary; control network, file access, resources, and wall time. Never run user artifacts inside the application process simply because compilation succeeded.

Safety cannot be proven with a keyword denylist like "ban `Runtime`, `java.io`, `java.net`" or by catching `SecurityException`. Java has reflection, multiple equivalent APIs, and extensible surfaces; source analysis to enforce access permissions does not replace an OS sandbox. Compiler option allowlists and business policies remain useful, yet only as supplemental defense layers.

## 7. Error Handling, Diagnostics, and Data Leaks

`DiagnosticCollector` receives a list of `Diagnostic<? extends JavaFileObject>` so the application can inspect `Kind.ERROR`/`WARNING`, line, column, and message. For untrusted sources:

- **Separate compilation errors from infrastructure errors.** `CompilationTask.call()` returns `false` for normal compilation errors; however, timeouts, OOM, worker crashes, file manager failures, IO errors, or invalid option configuration must be reported as distinct statuses. Do not turn every exception into "source invalid".
- **Cap output.** A single source can generate massive numbers of errors. Wrap the listener, truncate the number of stored/returned diagnostics, cap stdout/stderr bytes, and terminate jobs exceeding quota. `DiagnosticCollector` in the demo buffers everything for clarity, so do not copy it as-is into multi-tenant production.
- **Distrust messages.** Class/file names, source snippets, and some messages may include user-controlled strings. Escape when rendering HTML/Markdown, and prevent log injection and path disclosure. `Diagnostic.getSource()` may be `null`; line/column may be `Diagnostic.NOPOS`; exact messages depend on locale and compiler version.
- **Do not return full internal paths.** Diagnostics may mention classpath/JDK/workspace paths. When exposing public APIs, normalize to the minimal information needed without leaking application or other tenants' paths.
- **Create a new task object for each new compilation.** `CompilationTask` is a single-use task. `reload` or calling `call()` a second time is not how you recompile. A new job requires its own scope/temp directory/diagnostics.

## 8. Misconceptions That Often Lead to Vulnerabilities

| Misconception | Reality |
| --- | --- |
| "Just calling `getTask`/`call` never runs foreign code." | Compiler-triggered processors/plugins or callbacks can run code; compiled code is also untrusted to load |
| "`-proc:none` creates a sandbox." | It only disables annotation processing; OS privileges and compiler resource usage remain |
| "`--release 17` blocks dangerous APIs." | It controls language/API compatibility, not runtime permissions |
| "A separate `ClassLoader`/`ModuleLayer` restricts filesystem access." | Class/module boundaries are not an OS sandbox |
| "Code that compiles cleanly is safe code." | `true` only means no compilation errors occurred |
| "Wrapping `task.call()` in a thread timeout is enough." | Interruption is not guaranteed to stop the compiler; a supervisor able to kill a worker process is required |
| "Output in a temp directory cannot access files outside it." | The compiler has the process's privileges unless an OS sandbox actually blocks it |
| "Diagnostics are trusted text safe to render directly." | They can contain user-controlled data and must be escaped/bounded |
| "`SecurityManager` can lock down compiler permissions." | JDK 24+ permanently disabled Security Manager; use OS/container/VM isolation |
| "Catching all `Exception`s and returning a syntax error is enough." | Must distinguish invalid code, policy denial, compiler crash, quota, timeout, and infrastructure failure |

## 9. Self-Check Scenarios

1. **An API accepts customer-submitted source and runs `CompilationTask.call()` directly in the web server JVM. State the risks.** Server CPU/heap can be impacted; compiler/parser or callbacks can fail; lacks a hard timeout; if processors/plugins are enabled, code can run inside a JVM holding sensitive privileges. The fix is an isolated job worker.
2. **From a user request, the backend receives `List<String> options` and passes it straight to `getTask`. Why is this dangerous?** The submitter can configure processors/plugins, classpath/module path, or output write paths. The application must build options from a policy allowlist.
3. **Using `-proc:none`, a source has `static { System.out.println("hello"); }`. When calling the compiler, does "hello" appear?** With normal Java source compilation and no other code triggering the class, that class's static initializer does not run. However, this **does not** prove the pipeline is secure.
4. **Compile returns `true`; may the user's class now run inside the server?** No. Running bytecode is a new execution boundary requiring separate controls.
5. **A build returns `false` yet the directory contains several `.class` files—should they be published?** No; treat the entire job as failed and discard unverified outputs.
6. **Why not use `SecurityManager` in a new Java system?** It was permanently disabled starting in JDK 24; use OS isolation instead.

## 10. Current References

- [Java SE 25 — JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, file manager, and compiler API.
- [Java SE 25 — JavaCompiler.CompilationTask](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.CompilationTask.html): `call()` and task lifecycle.
- [Java SE 25 — Diagnostic](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/Diagnostic.html): diagnostic kind, source, position, message.
- [Java SE 26 — javac command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-proc:none`, `--release`, processor options, and `-Xplugin`.
- [JDK 23 release notes — annotation processing defaults](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): changes to annotation processing defaults.
- [Java SE 25 Security Guide — Security Manager permanently disabled](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): JDK 24+ behavior and alternatives.

**Key takeaway:** `JavaCompiler` is built for compiling and reporting errors, not as a safe execution sandbox for untrusted sources. Controlling inputs/options and processors is necessary; to withstand arbitrary external sources, **an OS-level boundary capable of enforcing privileges and forcibly terminating execution** determines isolation strength.
