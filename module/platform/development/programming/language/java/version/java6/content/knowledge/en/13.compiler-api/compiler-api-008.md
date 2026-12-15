# Reusing the File Manager and Closing Resources in the Java Compiler API

## 1. Why Is the File Manager Important When Compiling Multiple Times?

In the Java Compiler API (`javax.tools`), `JavaCompiler` is responsible for creating and running compilation tasks, while `JavaFileManager` is responsible for locating, reading, and writing file objects involved in compilation: source files, class files, dependencies in directories/JARs, the module path, and output files.

When using the system compiler, an application typically obtains a `StandardJavaFileManager`:

~~~java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException("System Java compiler is unavailable");
}
StandardJavaFileManager files =
        compiler.getStandardFileManager(null, Locale.ROOT, StandardCharsets.UTF_8);
~~~

The snippet above is a **code fragment** inside a Java method; it requires importing `javax.tools.*`, `java.util.Locale`, and `java.nio.charset.StandardCharsets`. In a real application, place `files` in a `try-with-resources` block as shown in the complete example below.

**Main point:** a `StandardJavaFileManager` can be **reused across multiple compilation tasks running sequentially**, instead of creating and closing a file manager for every task. According to current `JavaCompiler` documentation, doing so *may* reduce filesystem scanning and JAR-reading overhead because the file manager may retain state/caches; there is no guarantee that every case will run faster. On the other hand, the file manager manages resources and therefore must be closed at the right time.

Appropriate lifecycle diagram:

~~~text
JavaCompiler
  └── getStandardFileManager(...) -> 1 file manager
        ├── Task #1: create new CompilationTask, call() completes
        ├── Task #2: create new CompilationTask, call() completes
        ├── Task #3: create new CompilationTask, call() completes
        └── close() once at the end of the ownership lifecycle
~~~

Here **the file manager is shared**, while **each compilation must have its own `CompilationTask`**. Reusing the file manager **does not mean** reusing a `CompilationTask` on which `call()` has already been called.

## 2. Distinguishing the Roles of Compiler, Task, and File Manager

| Component | Role | Lifecycle strategy |
| --- | --- | --- |
| `JavaCompiler` | API that creates compilation tasks | Obtain via `ToolProvider.getSystemJavaCompiler()` if the runtime includes a compiler |
| `StandardJavaFileManager` | Manages input/output files, locations, and sources like JARs | Create one instance for a sequential series of tasks; close when finished |
| `JavaCompiler.CompilationTask` | One compilation run with specific sources/options | Create a fresh instance for **each** run; invoke `call()` once |
| `DiagnosticCollector<JavaFileObject>` | Collects diagnostics emitted by a single compilation run | Create a new one for each task when isolating errors and warnings |
| `JavaFileObject` | Represents a source/class read or written by the compiler | Create or obtain from the file manager per task input |
| `StandardLocation.CLASS_PATH` | Where classes and dependencies on the classpath are found | Configure properly for each compilation sequence's requirements |
| `StandardLocation.CLASS_OUTPUT` | Where emitted `.class` files are stored | Choose a valid directory; not automatically deleted when closing the file manager |

**A file manager is not a compilation result.** Options/sources passed to `compiler.getTask(...)` belong to that specific task. Location state or resources managed by the file manager may remain active across tasks; manage this explicitly when reusing it.

## 3. When to Reuse vs. When to Create a New One

### Reusing Across Sequential Compilations

A suitable scenario is an application/build tool needing to compile multiple source sets consecutively with a shared classpath, module path, or libraries. Each pass is a new task, yet can share one open file manager:

~~~text
Create file manager
  -> configure CLASS_PATH, CLASS_OUTPUT
  -> getTask(sourceA, optionsA).call()  -> done
  -> getTask(sourceB, optionsB).call()  -> done
  -> close file manager
~~~

The `JavaCompiler` documentation specifies that `StandardJavaFileManager` **must work across multiple sequential compilations**. This is the API basis for the usage pattern above, rather than relying on internal behavior of a specific JDK release.

What can be optimized is path scanning, class lookup, and JAR reading; **do not claim the file manager always caches every dependency** or reduces time by a fixed percentage. If optimization is needed, measure time/CPU/I/O on actual workloads.

### Creating a New File Manager for Independent Lifecycles

Separate file managers when jobs have substantially different classpaths/module paths, require distinct resource isolation, have updated dependencies, or run concurrently without an appropriate thread-safety contract. The same file manager is guaranteed for **sequential compilations**; **do not infer** it is safe when multiple tasks run concurrently on one instance.

If multiple jobs must compile in parallel, an easy-to-control design is one file manager per job, or serializing tasks sharing a manager under a single owner. Sharing a file manager across threads without synchronization can cause contention over locations, streams, and caches.

### Do Not Treat the File Manager as a Build Result Cache

`StandardJavaFileManager` is not a complete incremental build system. It does not compute dependency graphs to decide which classes need recompiling, automatically synchronize the module path after external dependency changes, or automatically clean stale class files. If an application supports incremental builds, change detection, output cleaning, dependency versioning, and reproducibility are separate responsibilities.

## 4. Complete Java 17+ Example: One File Manager, Two Compilations

The following example performs **two sequential compilations**:

1. Compiles `First` with a `value()` method returning `7`.
2. Compiles `Second`, whose source references `First.value()`.
3. Shares **the same `StandardJavaFileManager`**, configures `CLASS_OUTPUT` as a temporary directory, and sets `CLASS_PATH` to point to that directory so the second task sees the class produced by the first task.
4. Closes the file manager automatically upon leaving `try-with-resources`, even if an exception occurs inside the block.

Save as **`FileManagerReuseDemo.java`** (complete standalone program):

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

public class FileManagerReuseDemo {
    private static final class Source extends SimpleJavaFileObject {
        private final String code;

        Source(String className, String code) {
            super(URI.create("string:///" + className + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return code;
        }
    }

    private static boolean compile(JavaCompiler compiler,
                                   StandardJavaFileManager files,
                                   String className, String sourceCode) {
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        JavaFileObject source = new Source(className, sourceCode);

        Boolean result = compiler.getTask(
                null, files, diagnostics,
                List.of("--release", "17", "-proc:none"),
                null, List.of(source)
        ).call();

        for (Diagnostic<? extends JavaFileObject> d
                : diagnostics.getDiagnostics()) {
            if (d.getKind() == Diagnostic.Kind.ERROR) {
                System.err.println("Line " + d.getLineNumber() + ": "
                        + d.getMessage(Locale.ROOT));
            }
        }
        return Boolean.TRUE.equals(result);
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "System Java compiler is unavailable");
        }

        Path output = Files.createTempDirectory("compiled-classes-");
        try (StandardJavaFileManager files =
                     compiler.getStandardFileManager(
                             null, Locale.ROOT, StandardCharsets.UTF_8)) {
            files.setLocationFromPaths(
                    StandardLocation.CLASS_OUTPUT, List.of(output));
            files.setLocationFromPaths(
                    StandardLocation.CLASS_PATH, List.of(output));

            boolean first = compile(
                    compiler, files, "First",
                    "public class First { "
                            + "public static int value() { return 7; } "
                            + "}");
            System.out.println("First compilation: " + first);
            if (!first) {
                throw new IllegalStateException("First compilation failed");
            }

            boolean second = compile(
                    compiler, files, "Second",
                    "public class Second { "
                            + "public static int value() { "
                            + "return First.value() * 2; } "
                            + "}");
            System.out.println("Second compilation: " + second);
            System.out.println("Both class files exist: "
                    + (Files.isRegularFile(output.resolve("First.class"))
                            && Files.isRegularFile(output.resolve("Second.class"))));
        }

        System.out.println("File manager closed");
    }
}
~~~

In the directory containing `FileManagerReuseDemo.java`, run:

~~~sh
javac --release 17 FileManagerReuseDemo.java
java FileManagerReuseDemo
~~~

Standard output (compiled and executed on JDK 24):

~~~text
First compilation: true
Second compilation: true
Both class files exist: true
File manager closed
~~~

**Mechanism explanation:**

- `ToolProvider.getSystemJavaCompiler()` can return `null` when the runtime lacks a system compiler. The program stops with a clear message instead of dereferencing `null`.
- `Files.createTempDirectory(...)` creates a uniquely named output directory so class files from prior runs are not confused with current ones. Both tasks write to **this same** directory.
- `setLocationFromPaths(CLASS_OUTPUT, ...)` specifies where `First.class` and `Second.class` are written. The path must exist before configuration; `Files.createTempDirectory` guarantees that.
- `setLocationFromPaths(CLASS_PATH, ...)` allows the second task to find `First.class` from the first task. If an application needs external libraries, add the appropriate directories/JARs to the classpath rather than only an output folder as in this example.
- `compile(...)` creates **a fresh collector and a fresh task** for each source, yet receives the same `files`; the two calls are sequential because the first task finishes before the second starts.
- `List.of("--release", "17", "-proc:none")` selects Java 17 target and disables annotation processing for a simple example. In a real application, decide processor/options according to the build contract.
- Upon exiting the `try` block, `files.close()` is invoked automatically. The `File manager closed` line at the end illustrates that the program exited the block normally. It is not an API check of a "closed" state and does not replace handling `IOException` if `close()` fails.
- Both `.class` files remain on disk after the file manager closes. The example retains the temporary directory for illustration; a real application must decide whether to keep or clean up temporary artifacts under its own policy.

**Do not reuse `CompilationTask`:** call `getTask(...)` a second time to create a new task. One `CompilationTask` object represents a single compilation run; `call()` is designed to be called once on that task.

## 5. `close()`, `flush()`, and What Happens After Closing

### `close()`: Releasing the File Manager's Resources

`JavaFileManager.close()` is defined to **release resources opened directly or indirectly by the file manager**. Depending on the implementation and operations performed, resources may include streams, handles to archives/JARs, filesystem caches, and buffers tied to file operations. `close()` **does not mean** deleting source files, JARs, or `.class` outputs on disk.

`StandardJavaFileManager` extends `Closeable`/`AutoCloseable`, so `try-with-resources` can be used:

~~~java
try (StandardJavaFileManager files =
             compiler.getStandardFileManager(null, null, null)) {
    // Create multiple sequential compilation tasks using files.
} // close() is called automatically even if an operation inside throws an exception.
~~~

This snippet requires a valid `compiler` variable. Keep code using the file manager **inside the `try` scope**; do not leak the `files` reference outside and continue using it uncontrolled.

When `close()` throws `IOException`, `try-with-resources` propagates the exception through normal handling; if another exception was already thrown inside the `try` block, the exception from `close()` is recorded in `getSuppressed()` of the primary exception. This prevents cleanup errors from being silently ignored.

### `flush()`: Flushing Output Data While Still Owning the Manager

`JavaFileManager.flush()` is used to **flush resources opened for writing**. `flush()` is not a guaranteed replacement for `close()` at the end of the lifecycle. For example, archives/streams opened for reading are not necessarily released merely because you called `flush()`.

A sensible usage sequence is:

~~~text
Create and configure file manager
 -> compile task A
 -> compile task B
 -> (flush if required by the operation contract)
 -> close when the entire sequence of work finishes
~~~

After `CompilationTask.call()` returns, the compiler has completed that compilation pass; normally there is no need to call `flush()` manually after each task just to run the next task. If using a custom file manager with special buffering, follow that implementation's contract.

### An Easy-to-Miss API Detail: Standard File Manager Can Reopen Automatically

The `JavaCompiler.getStandardFileManager(...)` documentation specifies that **the standard file manager is automatically reopened if accessed after `flush()` or `close()`**. Therefore, **do not claim `close()` permanently disables every subsequent use of a compiler-provided `StandardJavaFileManager`**.

That does not change the recommended lifecycle pattern: **close once at the end of the ownership scope**. If a closed object is accessed again, the implementation may reopen resources, defeating the purpose of releasing resources at the previous logical boundary. Furthermore, **custom file managers** do not automatically share the same reopening behavior; check their contracts. If the next step is an independent work session, explicitly creating a new file manager is usually easier to manage.

## 6. How Long Should a File Manager Live in a Real System?

| Ownership scope | Example | Handling strategy |
| --- | --- | --- |
| **Single independent compile** | Small tool invoking the compiler once | Create manager in `try-with-resources` and close immediately after the task |
| **Sequential batch** | Compiling multiple files/jobs with shared dependencies | Create one manager for the batch, one task per compile, close at end of batch |
| **Long-running service** | Queue of continuous build requests | Manage owner, cap lifetime/resources, batch appropriately, and clean periodically; avoid an unbounded open manager |
| **Parallel jobs** | Multiple concurrent compilation requests | One manager per job or explicit serialization; do not assume one shared manager is safe |
| **Changing dependencies** | JARs/classpath modified between jobs | Re-evaluate locations, invalidation, and outputs; create a new manager when clean state is needed |

The deciding factor is **resource boundaries**: the manager holds state needed for related compilations and is then closed. Do not keep a `static StandardJavaFileManager` alive for the lifetime of the process merely thinking "caching is always faster"; that design can hold JAR/file handles longer than needed and complicate handling changed dependencies.

Some `StandardJavaFileManager` implementations may cache JAR reads; if dependencies are deleted/overwritten while the manager is still in use, behavior depends on the implementation and caching mechanism. A safe practice is to **treat a batch's dependencies as immutable**, or close the old scope and create a new scope/manager when dependencies change.

## 7. Diagnostics and Cleanup When a Task Fails

Reusing a file manager does not mean sharing one `DiagnosticCollector` and ignoring stale diagnostics. When reporting per compilation, create a fresh collector for each task (like `compile(...)` in the example), then:

1. Call `compiler.getTask(..., diagnostics, ...).call()` and check `Boolean.TRUE.equals(result)`.
2. On failure, read `diagnostics.getDiagnostics()`; each `Diagnostic` can indicate kind (`getKind()`), line (`getLineNumber()`), code (`getCode()`), and message.
3. Report to the caller the errors of **the current task**, without conflating them with previous tasks.
4. Ensure the file manager is still closed at the `try-with-resources` boundary, even when returning early or throwing an exception.

Do not conclude that `call() == false` means the file manager is corrupted: the source may have syntax errors, a missing classpath entry, or bad options. Conversely, `getTask()` may throw `IllegalArgumentException` on invalid options, and file manager operations may throw `IOException`. Each failure path should be handled according to its cause.

In the example above, when the first task fails, the program throws `IllegalStateException` **inside the `try` block**; `try-with-resources` still invokes `files.close()`. This is a major advantage over calling `files.close()` only at the end of the method: if an earlier return or throw happens, a manual close at the bottom might never execute.

If you must manage resources outside the file manager (for example, manually opened `InputStream`s, `FileSystem`s, custom file objects, temporary build directories, or class loaders loading artifacts), do not assume `files.close()` closes or deletes all of them for you. Each resource needs its own owner and cleanup per its own contract.

## 8. With Custom File Managers: Close the Right Owner

`JavaCompiler` can accept a non-standard `JavaFileManager`, such as wrapping the standard manager with `ForwardingJavaFileManager` to customize file reading/writing. In that case:

- Identify **which object owns the underlying resources** (standard manager, archive FS, streams, caches).
- When using a wrapper, ensure `close()` is forwarded or handled properly so underlying resources are actually released.
- Do not close the file manager from another thread while a compiler task is running.
- Do not rely on a custom file manager automatically reopening after `close()`; auto-reopening is specifically documented for **the standard file manager** obtained from `JavaCompiler`.
- Avoid closing a file manager owned by another component unless the ownership contract specifies that your component must close it.

If you supply a custom file manager to `getTask(...)`, ensure it handles the `StandardLocation`s the compiler requires, including appropriate source/classpath/output/module path locations. If you only need to compile `String` sources while writing class files to disk, using `SimpleJavaFileObject` for sources **does not require** writing a file manager from scratch; the example in section 4 illustrates the simpler path.

## 9. Common Mistakes

1. **Creating a new manager for every file in a batch:** not incorrect in behavior, yet misses the opportunity to share caches/scans/JARs across related tasks. Measure performance before over-optimizing.
2. **Calling `getTask(...)` once and calling `call()` repeatedly:** `CompilationTask` is single-use; to compile again, create a new task.
3. **Using the same manager for concurrently running tasks:** the documentation guarantees **sequential** compilations, not thread safety under concurrent sharing.
4. **Forgetting `close()` or omitting `try-with-resources`:** may retain JAR/file handles, holding resources too long and making file replacement/deletion difficult in some environments.
5. **Thinking `flush()` suffices to clean up all resources:** flushing output data does not replace closing at the end of the lifecycle.
6. **Thinking `close()` deletes class files or temporary directories:** written artifacts remain files on the filesystem; an explicit cleanup step is needed.
7. **Thinking a closed manager is always permanently disabled:** the standard manager specifies auto-reopening when accessed; avoid reusing outside the ownership scope even though it may technically work.
8. **Thinking the second task automatically sees every newly compiled class:** `CLASS_PATH`/`MODULE_PATH` and `CLASS_OUTPUT` must be configured explicitly. The example works only because `CLASS_PATH` was set to the first task's output directory.
9. **Reading diagnostics mixed across runs:** a shared collector keeps prior records; create a separate collector per task to avoid misreporting errors.
10. **Feeding untrusted code to the compiler in the main process:** the compiler, processors, and plugins can consume resources or run extension logic. `-proc:none` only disables annotation processing, not a sandbox; isolate untrusted sources according to system security requirements.

## 10. Self-Check Questions

**Question 1:** Two source sets need to be compiled sequentially with the same classpath—can one manager be used for both?  
**Answer:** Yes. `StandardJavaFileManager` is designed to work across multiple sequential compilations; each compilation still needs its own `CompilationTask`.

**Question 2:** After the first task, why does the second task report it cannot find `First` even though `First.class` exists in the output directory?  
**Answer:** The compiler does not automatically search everywhere on disk for dependencies. Check and configure `StandardLocation.CLASS_PATH` (or module path if appropriate) so it includes where classes from the first task were placed.

**Question 3:** Should you call `flush()` instead of `close()` at the end of a batch?  
**Answer:** No. `flush()` pushes buffered output data; `close()` marks the end of the lifecycle and releases managed resources. Use `try-with-resources` to close even on error.

**Question 4:** If you call a standard file manager again after `close()`, must Java throw a "closed" error?  
**Answer:** No. The `JavaCompiler.getStandardFileManager(...)` documentation states that the standard manager **reopens automatically when accessed after `flush` or `close`**. However, this is no reason to extend the manager's lifetime uncontrolled.

**Question 5:** When compiling two jobs in parallel and wanting higher throughput, can you share one manager without synchronization?  
**Answer:** Do not do that. The contract explicitly specifies reuse across sequential runs; parallel work requires separate management or one manager per job.

**Key takeaway:** **Reusing `StandardJavaFileManager` across a sequential compilation batch** can save library-reading overhead; **create a separate `CompilationTask` and diagnostics per compilation**, and **close the file manager at its ownership boundary** using `try-with-resources`. `flush`, `close`, caches, and output artifacts are distinct concepts that must be kept separate to avoid resource leaks or reliance on stale state.

### Current API Documentation

- [Java SE 26 — `JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): contract for reusing the standard file manager across sequential compilations and auto-reopening rules.
- [Java SE 26 — `StandardJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): locations, `Path`, file objects, and lifecycle.
- [Java SE 26 — `JavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileManager.html): `close()`, `flush()`, and file management.
