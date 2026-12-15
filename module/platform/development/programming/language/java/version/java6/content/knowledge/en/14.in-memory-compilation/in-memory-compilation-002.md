# ForwardingJavaFileManager and Intercepting Class Output During In-Memory Compilation

## Objectives

When an application uses the Java Compiler API to compile a Java source string, placing the **source code** in RAM is not enough to call it **fully in-memory compilation**. If you still use the standard file manager without handling output, the compiler can write `.class` files to disk. To receive bytecode as `byte[]` for storage, testing, class loading, or passing to another processing step, the application must **intercept where the compiler requests to write class files**.

`ForwardingJavaFileManager<M extends JavaFileManager>` in `javax.tools` solves this: it **delegates** most `JavaFileManager` operations to the underlying manager, while allowing you to override only the methods that need to change. For class bytecode, the main interception point is `getJavaFileForOutput(...)`.

This lesson belongs to the **In-Memory Compilation** topic and focuses on combining:

- `ToolProvider.getSystemJavaCompiler()` and `JavaCompiler.CompilationTask` to compile within the same JVM process.
- `StandardJavaFileManager` to preserve normal resolution of libraries, platform classes, and classpath/module path.
- `ForwardingJavaFileManager` to redirect write requests for `JavaFileObject.Kind.CLASS` at `StandardLocation.CLASS_OUTPUT` to memory.
- `SimpleJavaFileObject` and `ByteArrayOutputStream` to capture each class file.
- `DiagnosticCollector` to collect errors instead of silently assuming compilation succeeded.
- A dedicated `ClassLoader` when you need to **use** the compiled bytecode.

The standalone example uses **Java 17 or later**, using APIs still supported in current JDKs. It does not rely on internal `com.sun.tools.javac.*` classes, hard-coded temporary paths, or outdated legacy APIs.

## 1. Why Intercept Class Output?

### 1.1. Source Code in RAM Does Not Mean Bytecode in RAM

Example:

```java
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();

JavaFileObject source = /* a SOURCE object created from a String */;
JavaCompiler.CompilationTask task = compiler.getTask(
        null, standardFileManager, diagnostics,
        List.of("--release", "17"), null, List.of(source));

Boolean success = task.call();
```

*This is illustrative code; `standardFileManager`, `diagnostics`, and `source` must be initialized.* A custom source `JavaFileObject` can read content from a `String`, but the `standardFileManager` object still manages how output artifacts are created. Without redirecting class writes, the Java compiler may create `.class` files at its corresponding output location on the filesystem.

Processing flow when **intercepting output**:

```text
String containing Java source
   │
   ▼
SimpleJavaFileObject (Kind.SOURCE)
   │    getCharContent(...)
   ▼
JavaCompiler.getTask(...).call()
   │
   ├── asks JavaFileManager about classpath, module path, dependencies...
   │         │
   │         ▼
   │    ForwardingJavaFileManager
   │         └── delegates to StandardJavaFileManager
   │
   └── requests JavaFileObject for .class output
              │
              ▼
       getJavaFileForOutput(...)
              │
              ├─ CLASS_OUTPUT + Kind.CLASS
              │      └─ BytecodeFile (Kind.CLASS)
              │             └─ openOutputStream()
              │                    └─ ByteArrayOutputStream
              │                           └─ byte[] by binary class name
              │
              └─ non-intercepted requests
                     └─ delegates to underlying manager
```

Core benefit: **only change how the targeted class outputs are written**, while the rest of the compiler system continues relying on the standard manager. This leverages built-in JDK capabilities without having to build an entire file manager from scratch.

### 1.2. Distinguishing Four Components

| Component | Responsibility |
| --- | --- |
| `JavaCompiler` | Creates and runs the compilation task. |
| `JavaFileManager` | Abstract interface for finding sources, reading dependencies, and requesting output files. |
| `StandardJavaFileManager` | Standard implementation for filesystem, JAR, classpath, and module locations. |
| `ForwardingJavaFileManager` | Delegating wrapper; can selectively change behavior such as creating output file objects. |
| `JavaFileObject` | Describes **one** source/class file, providing actual read or write methods. |

`ForwardingJavaFileManager` does not allocate memory for writing on its own. To actually intercept output, it must return a `JavaFileObject` whose `openOutputStream()` writes into a byte buffer.

## 2. Why Use Forwarding Instead of Replacing the Entire File Manager?

`StandardJavaFileManager` is typically created via:

```java
StandardJavaFileManager standard =
        compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8);
```

The JDK provides a **configured object** rather than requiring applications to subclass its internal implementation class. The Java Compiler API recommends the `ForwardingJavaFileManager` wrapper pattern, similar to the decorator/delegation pattern:

```java
final class CapturingFileManager
        extends ForwardingJavaFileManager<StandardJavaFileManager> {

    CapturingFileManager(StandardJavaFileManager standard) {
        super(standard);
    }

    // Override only the required interception points.
}
```

Most other calls, such as locating classes on the classpath, querying locations, or closing the manager, are forwarded by the forwarding manager to the underlying manager. This preserves standard behavior when resolving dependencies and modules.

By comparison:

- **Subclassing an internal javac implementation:** depends on details outside the public Java Compiler API; should not be used.
- **Implementing `JavaFileManager` completely from scratch:** requires handling many location types, modules, inputs, outputs, and lifecycle methods; overly complex when you only want to intercept `.class` files.
- **`ForwardingJavaFileManager`:** overrides only the operations that need redirection and delegates everything else.

The wrapper does not automatically make the manager or the bytecode map thread-safe. Lifecycle and ownership design remain the application's responsibility.

## 3. The Key Interception Point: `getJavaFileForOutput(...)`

The `JavaFileManager` contract:

```java
JavaFileObject getJavaFileForOutput(
        JavaFileManager.Location location,
        String className,
        JavaFileObject.Kind kind,
        FileObject sibling
) throws IOException;
```

Parameter meanings:

| Parameter | Meaning | In this lesson |
| --- | --- | --- |
| `location` | Target location managed by the compiler. | Intervene only on `StandardLocation.CLASS_OUTPUT`. |
| `className` | **Binary name** of the class to write. | `demo.dynamic.Hello`, `demo.dynamic.Hello$Nested`. |
| `kind` | Requested file kind. | Intercept only `JavaFileObject.Kind.CLASS`. |
| `sibling` | Related file helping the manager decide output placement; may be `null`. | Not needed for a RAM buffer; **preserve when delegating**. |

Simple override:

```java
@Override
public JavaFileObject getJavaFileForOutput(
        JavaFileManager.Location location,
        String className,
        JavaFileObject.Kind kind,
        FileObject sibling) throws IOException {

    if (location == StandardLocation.CLASS_OUTPUT
            && kind == JavaFileObject.Kind.CLASS) {
        ClassBytes target = new ClassBytes(className, kind);
        compiled.put(className, target);
        return target;
    }

    return super.getJavaFileForOutput(
            location, className, kind, sibling);
}
```

*The snippet above belongs to `CapturingFileManager` in the full example, where `ClassBytes` and `compiled` are defined below.*

Key points to understand:

1. **`getJavaFileForOutput` is where the file object is requested**; actual bytes are written when the compiler calls `openOutputStream()` on the returned object.
2. Targets must be stored by **`className`**. One Java source can produce **multiple `.class` files**, such as an outer class and nested classes, anonymous classes, or other classes in the same compilation unit.
3. Distinguish `CLASS_OUTPUT` from `SOURCE_OUTPUT`. Annotation processors can generate `.java` files or resources elsewhere; intercepting `CLASS_OUTPUT` does not cover them.
4. Only intercept `kind == CLASS` at the desired location. For out-of-scope outputs, return the result of `super.getJavaFileForOutput(...)` to preserve standard capability.
5. `className` is a binary name, not a file path. Use `replace('.', '/') + ".class"` to construct a symbolic URI.

### Output API by Originating Files in Modern JDKs

Since Java 18, `JavaFileManager` also has `getJavaFileForOutputForOriginatingFiles(...)`. According to the current `ForwardingJavaFileManager` contract, when a subclass overrides `getJavaFileForOutput(...)` as above, the version accepting originating files delegates to that override (using the first originating file as `sibling` if present).

This keeps the interception in our example effective with the newer output call path; **do not assume every output API goes through it**. For resource write requests or generated sources, you must also consider methods such as `getFileForOutput(...)` and their corresponding locations. Annotation processor calls are a separate topic and must be tested for your specific case.

## 4. The Object Holding Bytecode: `SimpleJavaFileObject`

### 4.1. Creating the Right URI and Kind

A class file does not require a `Path`. We can use a synthetic URI, for example:

```text
mem:///demo/dynamic/Hello.class
mem:///demo/dynamic/Hello$Nested.class
```

These are URIs **identifying objects**, not file paths that must exist on disk.

`SimpleJavaFileObject` accepts a URI and a `Kind` in its constructor. To capture bytecode, create a subtype of it:

```java
private static final class ClassBytes extends SimpleJavaFileObject {
    private final ByteArrayOutputStream buffer =
            new ByteArrayOutputStream();

    ClassBytes(String binaryName, Kind kind) {
        super(URI.create("mem:///"
                + binaryName.replace('.', '/')
                + kind.extension), kind);
    }

    @Override
    public OutputStream openOutputStream() {
        return buffer;
    }

    byte[] copy() {
        return buffer.toByteArray();
    }
}
```

In the complete program below, the imports `ByteArrayOutputStream`, `OutputStream`, and `URI` are already provided.

**Why override `openOutputStream()`?** The default implementation of `SimpleJavaFileObject.openOutputStream()` throws `UnsupportedOperationException`. If you just instantiate `new SimpleJavaFileObject(uri, Kind.CLASS)` without overriding the write method, the compiler has no way to obtain an output stream to store bytecode in RAM.

**Why does `copy()` return a new `byte[]`?** `ByteArrayOutputStream.toByteArray()` returns a copy of the written content. Consumers cannot directly mutate the buffer managed by the file object. However, `byte[]` itself is still mutable, so a long-lived registry should still manage ownership and copy at trust boundaries when needed.

**Why not name the file using the simple class name?** A source can produce classes like `demo.dynamic.Hello$Nested`. Using only `Hello.class` or taking the part before `$` causes multiple outputs to overwrite one another. Store by **full binary name**.

### 4.2. Input Source Can Also Be in RAM

Input source is a `JavaFileObject.Kind.SOURCE` with `getCharContent(...)`:

```java
private static final class SourceCode extends SimpleJavaFileObject {
    private final String code;

    SourceCode(String binaryName, String code) {
        super(URI.create("string:///"
                + binaryName.replace('.', '/')
                + Kind.SOURCE.extension), Kind.SOURCE);
        this.code = code;
    }

    @Override
    public CharSequence getCharContent(boolean ignoreEncodingErrors) {
        return code;
    }
}
```

Input and output are two independent roles:

- **`SourceCode`:** the compiler reads source via `getCharContent(...)`.
- **`ClassBytes`:** the compiler writes bytes via `openOutputStream()`.
- **`CapturingFileManager`:** connects the compiler's output file request to `ClassBytes`.

You can use source files on disk via `standard.getJavaFileObjectsFromPaths(List.of(path))` and **still intercept class output into RAM**. Where the input lives and where the output goes are two separate decisions.

## 5. Complete Example: Compile Java in RAM and Capture All `.class` Outputs

The example creates a `demo.dynamic.Hello` class with a nested class `Nested`. One source produces **two** class files. When the compilation task succeeds, the program prints the list of binary names and loads `Hello` with a custom class loader to invoke the `message()` method.

### 5.1. Save as `InMemoryCompileDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;

public class InMemoryCompileDemo {

    // Input: Java source code held in a String.
    private static final class SourceCode extends SimpleJavaFileObject {
        private final String code;

        SourceCode(String binaryName, String code) {
            super(URI.create("string:///"
                    + binaryName.replace('.', '/')
                    + Kind.SOURCE.extension), Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return code;
        }
    }

    // Output: where the compiler writes bytecode for one class.
    private static final class ClassBytes extends SimpleJavaFileObject {
        private final ByteArrayOutputStream buffer =
                new ByteArrayOutputStream();

        ClassBytes(String binaryName, Kind kind) {
            super(URI.create("mem:///"
                    + binaryName.replace('.', '/')
                    + kind.extension), kind);
        }

        @Override
        public OutputStream openOutputStream() {
            return buffer;
        }

        byte[] copy() {
            return buffer.toByteArray();
        }
    }

    // Wrapper: delegates normal operations to standard manager,
    // while redirecting class output to ClassBytes in memory.
    private static final class CapturingFileManager
            extends ForwardingJavaFileManager<StandardJavaFileManager> {
        private final Map<String, ClassBytes> compiled =
                new TreeMap<>();

        CapturingFileManager(StandardJavaFileManager standard) {
            super(standard);
        }

        @Override
        public JavaFileObject getJavaFileForOutput(
                JavaFileManager.Location location,
                String className,
                JavaFileObject.Kind kind,
                FileObject sibling) throws IOException {

            if (location == StandardLocation.CLASS_OUTPUT
                    && kind == JavaFileObject.Kind.CLASS) {
                ClassBytes target = new ClassBytes(className, kind);
                compiled.put(className, target);
                return target;
            }

            return super.getJavaFileForOutput(
                    location, className, kind, sibling);
        }

        // Only take a snapshot after the compilation task returns success.
        Map<String, byte[]> snapshot() {
            Map<String, byte[]> result = new TreeMap<>();
            compiled.forEach((name, file) ->
                    result.put(name, file.copy()));
            return result;
        }
    }

    // Loading is a separate step: the file manager does not execute classes.
    private static final class MemoryClassLoader extends ClassLoader {
        private final Map<String, byte[]> classes;

        MemoryClassLoader(Map<String, byte[]> classes) {
            super(InMemoryCompileDemo.class.getClassLoader());
            this.classes = classes;
        }

        @Override
        protected Class<?> findClass(String name)
                throws ClassNotFoundException {
            byte[] code = classes.get(name);
            if (code == null) {
                throw new ClassNotFoundException(name);
            }
            return defineClass(name, code, 0, code.length);
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "JDK compiler not available");
        }

        DiagnosticCollector<JavaFileObject> issues =
                new DiagnosticCollector<>();

        Map<String, byte[]> bytes;
        try (CapturingFileManager manager = new CapturingFileManager(
                compiler.getStandardFileManager(
                        issues, Locale.ROOT, StandardCharsets.UTF_8))) {

            JavaFileObject source = new SourceCode(
                    "demo.dynamic.Hello",
                    """
                    package demo.dynamic;
                    public class Hello {
                        public static String message() {
                            return "from memory";
                        }
                        public static class Nested {}
                    }
                    """);

            boolean ok = Boolean.TRUE.equals(compiler.getTask(
                    null, manager, issues,
                    List.of("--release", "17", "-proc:none"),
                    null, List.of(source)).call());

            long errors = issues.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();

            System.out.println("compiled=" + ok);
            System.out.println("errors=" + errors);

            if (!ok) {
                throw new IllegalStateException("Compilation failed");
            }
            bytes = manager.snapshot();
        }

        System.out.println("class files=" + bytes.size());
        System.out.println("classes=" + bytes.keySet());
        System.out.println("bytecode nonempty="
                + bytes.values().stream()
                        .allMatch(value -> value.length > 0));

        ClassLoader loader = new MemoryClassLoader(bytes);
        Class<?> generated =
                loader.loadClass("demo.dynamic.Hello");
        Object message =
                generated.getMethod("message").invoke(null);
        System.out.println("loaded method=" + message);
    }
}
```

### 5.2. Running on JDK 17+

Save the file with the exact name `InMemoryCompileDemo.java`, open a terminal in the directory containing the file, and execute:

```bash
javac --release 17 InMemoryCompileDemo.java
java InMemoryCompileDemo
```

On Windows, run the same commands in PowerShell if `javac` and `java` are in `PATH`.

**Exact stdout:**

```text
compiled=true
errors=0
class files=2
classes=[demo.dynamic.Hello, demo.dynamic.Hello$Nested]
bytecode nonempty=true
loaded method=from memory
```

**Output explanation:**

1. `compiled=true`: `CompilationTask.call()` returned `true`, meaning the compilation succeeded.
2. `errors=0`: there were no `Diagnostic.Kind.ERROR` entries.
3. `class files=2`: the source has the outer class `Hello` and the nested class `Hello.Nested`; they produce two separate bytecode outputs.
4. `classes=[...]`: `TreeMap` sorts binary names so the output order is deterministic. The `$` in `Hello$Nested` is part of the nested class's **binary name**.
5. `bytecode nonempty=true`: every entry has non-empty bytes.
6. `loaded method=from memory`: the class loader read `byte[]`, defined the class, and reflection invoked the method successfully.

In the CLI command, `javac` writes the `.class` files for the **demo program itself** next to `InMemoryCompileDemo.java`. However, the classes **`demo.dynamic.Hello` and `demo.dynamic.Hello$Nested` produced by the inner compilation task** are intercepted at `CLASS_OUTPUT` and stored only in the example's `Map<String, byte[]>`. Those are two distinct compilation levels.

The options `List.of("--release", "17", "-proc:none")` apply to the **dynamic compilation inside the JVM**: selecting target Java 17 and disabling annotation processing in the demo. This is an intentional choice so that the output consists only of basic class bytecode; it does not represent every configuration needed by a real build tool.

## 6. Important Details of Interception

### 6.1. Why Intercept `CLASS_OUTPUT` Instead of Every `Kind.CLASS`?

The compiler requests file objects for many reasons, including reading input classes from the classpath or module path, generating class outputs, and writing generated sources or resources. Only when **`location == StandardLocation.CLASS_OUTPUT` and `kind == CLASS`** do we know the request matches the exact goal of this wrapper: capturing class bytecode at the standard output location.

Returning a wrong in-memory object for any other request can break how the compiler looks up dependencies, writes generated sources, or writes resources. `super.getJavaFileForOutput(...)` is where out-of-scope requests are delegated.

In multi-module compiler setups, there are also **module-specific output locations** determined by the manager from `CLASS_OUTPUT`. A wrapper used for multi-module JPMS needs to inspect the actual locations sent by the compiler and determine which output locations to intercept. The `location == CLASS_OUTPUT` comparison in the minimal demo is appropriate for compiling sources **without `module-info.java`**.

### 6.2. One Source Does Not Equal One Class

The following constructs can emit multiple `.class` files:

```java
public class Outer {
    static class Nested {}
    Runnable r = new Runnable() {
        public void run() {}
    };
}
```

The snippet above only illustrates a source with nested/anonymous classes; the number and names of outputs depend on the source code structure. **Do not write an implementation that keeps only a single `ByteArrayOutputStream`** or maps only by simple name. Each time the compiler calls `getJavaFileForOutput(...)`, it needs a target matching the **full binary name**, and the map must collect **all** outputs after the task succeeds.

In the example, `compiled.put(className, target)` works for an independent task producing one output per binary name. If managing multiple compiles with one manager, actively decide on a policy for duplicate class names: overwrite, version, or namespace per task. Never publish unfinished compilation results.

### 6.3. `SimpleJavaFileObject` Does Not Own Data by Default

The `SimpleJavaFileObject` constructor only stores a URI and kind, providing default method implementations. Default unsupported methods may throw `UnsupportedOperationException`:

- For source in RAM, you must provide `getCharContent(...)` or a suitable read mechanism.
- For class output in RAM, you must provide `openOutputStream()`.
- If you want the compiler to read previously generated classes as dependencies for a later compile, the file object needs a **byte reading mechanism** such as `openInputStream()`, and the file manager must know how to list/find those classes.

A `mem:///...` URI is only a logical name; it **has no built-in content** and triggers no filesystem I/O.

### 6.4. `ByteArrayOutputStream` and Closing the Output Stream

The compiler typically calls `openOutputStream()`, writes bytes, and closes the stream. `ByteArrayOutputStream.close()` has no effect on releasing native resources like a file stream, so the bytes can still be read via `toByteArray()` after the task finishes.

This example keeps one buffer per output object. If building a system capable of concurrent writes, reading snapshots mid-write, or reopening the same output object for multiple writes, you must design a clear ownership protocol; `ByteArrayOutputStream` and `TreeMap` are not thread-safe on their own.

Do not conclude compilation succeeded merely because `compiled` has entries. The compiler may have created one or more outputs **before encountering an error**. You must check `task.call() == true` before publishing the map.

### 6.5. Diagnostics and Compilation Errors

`DiagnosticCollector<JavaFileObject>` receives warnings and errors. When compilation fails, present diagnostics with context:

```java
boolean ok = Boolean.TRUE.equals(task.call());

if (!ok) {
    for (Diagnostic<? extends JavaFileObject> d :
            diagnostics.getDiagnostics()) {
        System.err.printf(
                "%s %s:%d:%d %s%n",
                d.getKind(),
                d.getSource() == null
                        ? "<unknown>" : d.getSource().getName(),
                d.getLineNumber(),
                d.getColumnNumber(),
                d.getMessage(Locale.ROOT));
    }
    throw new IllegalStateException("Compilation failed");
}
```

This is a **snippet to integrate into a compilation flow that already has** `task` and `diagnostics`, not a standalone program. Line/column can be `Diagnostic.NOPOS` when no position is available. Do not assert exact diagnostic message text across JDK versions because wording/locale can change.

In addition to normal Java source errors, file manager operations can throw `IOException`, and the compiler API can encounter errors from configuration, processors, or the runtime. Do not turn every exception into `false` and discard diagnostics.

## 7. Preserving `StandardJavaFileManager` Capabilities

The most important advantage of `ForwardingJavaFileManager` is **delegation**:

- Finding JDK platform APIs and dependent classes.
- Reading resources/JARs/classpath via the standard file manager.
- Respecting options, locations, and module path configurations.
- Managing file objects outside the intercepted class output group.
- Forwarding `flush()` and `close()` when not overridden.

If dynamic source needs to reference a library outside the JDK, the application must configure the appropriate classpath or module path. For example, on a `StandardJavaFileManager standard` before wrapping it:

```java
standard.setLocationFromPaths(
        StandardLocation.CLASS_PATH,
        List.of(Path.of("libs/library.jar")));
```

This is a **configuration illustration**, assuming the JAR at that path actually exists; it is not required in the standalone demo. `setLocationFromPaths` replaces the configured location, so you must pass all required dependencies. If using the module path, you must set up JPMS and per-module output locations properly.

A common misconception: seeing output intercepted in RAM and assuming **all compiler I/O stays in RAM**. The standard manager can still read JDK modules, JARs, and files on the filesystem. The scope here is **in-memory class output**; fully isolating all I/O requires a much broader implementation.

## 8. Separating Bytecode Capture and Class Loading

After the task finishes, we have `Map<String, byte[]>`. **The Compiler API does not create a class loader and does not automatically execute newly compiled code**. You can keep the bytes as artifacts, write files only when actually needed, or load them with a custom class loader.

In the demo, `MemoryClassLoader.findClass(String name)`:

1. Looks up bytes by binary name.
2. If absent, throws `ClassNotFoundException` to satisfy the class loader contract.
3. If present, calls `defineClass(name, bytes, 0, bytes.length)`.
4. `loadClass(...)` still uses the default delegation mechanism; in the example, the name `demo.dynamic.Hello` was chosen to avoid colliding with existing application classes.

Notes:

- Nested class data must also be saved, even though the demo program only invokes a method on the outer class directly.
- Class loaders typically follow **parent-first** delegation. If the parent loader has already loaded a class with the same name, `loadClass` may return the parent's class instead of the new bytes; real plugin systems need clear naming and isolation policies.
- A class already defined in a class loader cannot be arbitrarily redefined with the same name in that loader. If multiple code versions are needed, you may need to manage a **new class loader** along with the version's lifecycle.
- A class loader does not make untrusted code safe. For code coming from users or external sources, you must design permission/resource isolation at the process or runtime environment level; the file manager's role is solely redirecting compilation output data.
- Do not store bytes in an unbounded static map with no cleanup mechanism; it can retain large amounts of data, class loaders, and related objects longer than desired.

## 9. Intercepting Other Outputs: Generated Sources and Resources

The hands-on example disables annotation processing with `-proc:none` to limit the types of objects handled. In an application with annotation processors, the compiler/processors can produce:

- `JavaFileObject.Kind.SOURCE` at `StandardLocation.SOURCE_OUTPUT`.
- Class output at `CLASS_OUTPUT`.
- Resources via `JavaFileManager.getFileForOutput(...)` or its originating-files variant.

Intercepting `getJavaFileForOutput(...)` for `CLASS_OUTPUT/CLASS` **does not send generated `.java` files or resources to RAM**. If a system requirement is to write zero generated files to the filesystem, you must extend interception to the exact location/kind pairs and output methods the task will use.

When using JDK 18+, the API also provides:

```java
getJavaFileForOutputForOriginatingFiles(...)
getFileForOutputForOriginatingFiles(...)
```

In the current `ForwardingJavaFileManager`, overloads taking originating files have appropriate forwarding rules to the older overrides when a subclass has overridden the corresponding method. Even so, do not confuse **Java files** (source/class) with **arbitrary resources**: the two groups have different extension points.

Do not intercept every output with the same `JavaFileObject.Kind.CLASS`; if a processor writes `.java` text via `openWriter()`, a class object providing only `openOutputStream()` may fail the contract.

## 10. A Second Compilation Depending on First-Pass RAM Bytecode

The example implements enough to **capture bytecode** after one task and **load classes to run**. Another goal is compiling `B.java` which `import`s class `A` compiled earlier that exists only in the byte map.

In that case, overriding only `getJavaFileForOutput(...)` is **not enough**. In the subsequent compilation task, the compiler must have a way to **find and read** class `A` as a dependency. A complete in-RAM file manager design needs to consider:

- `getJavaFileForInput(location, className, kind)` to locate `Kind.CLASS` by binary name.
- `list(location, packageName, kinds, recurse)` to list classes in a package that the compiler needs to resolve.
- `inferBinaryName(location, JavaFileObject)` when the compiler asks to derive the class name from a custom file object.
- `hasLocation(...)`/location mapping, `getClassLoader(...)`, and module-specific methods if the architecture uses JPMS.
- `openInputStream()` on the bytecode object to return the captured data; across multiple compilation tasks, you need to synchronize lifecycles and manage output snapshots.

You do not necessarily have to override every method for all cases; determine how the compiler queries dependencies in your workflow and verify with a test running **two consecutive compilation tasks**. Having `A.class` in your map does not automatically make the standard manager find it, because the standard manager does not know that map exists.

If the product only needs a single compile pass followed by loading/running or saving bytecode, the minimal design in this lesson is sufficient and easier to maintain.

## 11. Integration with the Module System (JPMS)

Java 9+ supports compiling named modules with `module-info.java`. In that case, the compiler may request a **module-specific output location** rather than a plain `CLASS_OUTPUT`.

The tested example only compiles a source **without a module declaration**. If your system needs to compile multiple modules in RAM:

1. Identify module source path, module path, and module graph.
2. Inspect the locations used by the compiler, including module-specific locations.
3. Build interception rules that do not rely solely on `StandardLocation.CLASS_OUTPUT` identity if actual output uses module-specific locations.
4. Ensure binary names and module identities are stored accurately so classes from different modules are not confused.
5. Test `module-info.class` artifacts, per-module class files, and how class loaders/module layers consume the artifacts.

Do not apply the classpath demo code to JPMS and assume all outputs are intercepted: the `location == CLASS_OUTPUT` scope is intentionally limited to the non-modular case.

## 12. Properly Testing the In-Memory Class Writer

Tests should focus on the public contract and observable results:

| Test | Input | Expected verification |
| --- | --- | --- |
| Single source | Simple `Hello` class | `task.call() == true`; map contains `Hello`; bytes non-empty. |
| Multiple classes from one source | `Hello` class with `static class Nested` | Map has both `Hello` and `Hello$Nested`; each class has its own bytes. |
| Package | `package demo.dynamic` | Key uses full binary name; output URI reflects logical path. |
| Syntax error | Source missing `}` | Task fails, collector has `ERROR`; snapshot is not published as success. |
| Missing compiler | Runtime lacks `jdk.compiler` | Clear error reported from `getSystemJavaCompiler() == null`. |
| JDK dependency | Source uses `java.util.List` | Standard manager continues resolving JDK classes normally. |
| External library | Source needs a class from a configured JAR | Manager delegates classpath properly; class output stays in the map. |
| No filesystem leak | Check test-managed output path | No target `Hello.class` created in the physical output folder. |
| Class loading | Use class loader backed by byte map | `loadClass` and method invocation succeed on compiled input. |
| Duplicate class name across tasks | Two versions with the same binary name | Version/snapshot policy and separate class loader work; old data is not mispublished as new version. |

JUnit Jupiter-style example asserting output contents for a controlled fixture (this is an **illustrative snippet**, depending on `bytes` from the demo and JUnit on the test classpath):

```java
assertTrue(bytes.containsKey("demo.dynamic.Hello"));
assertTrue(bytes.containsKey("demo.dynamic.Hello$Nested"));
assertTrue(bytes.values().stream().allMatch(v -> v.length > 0));
assertEquals(2, bytes.size());
```

Do not assert exact **bytecode length** or entire byte arrays tied to a specific JDK version: the compiler can emit different metadata/classfile structures across JDK versions, options, and debug information even for semantically identical programs.

A good complementary test intentionally breaks the source and asserts that the compiler returns `false` and diagnostics contain at least one `Diagnostic.Kind.ERROR`. After a failure, do not strictly require the map to be empty: depending on the situation, the compiler may have created partial outputs before failing.

## 13. Common Errors and Fixes

### 13.1. Using the Default `SimpleJavaFileObject.openOutputStream()`

**Symptom:** the compiler throws `UnsupportedOperationException` or fails to produce bytecode.

**Cause:** `SimpleJavaFileObject` does not provide a byte destination by itself. **Fix:** override `openOutputStream()` with a real stream such as `ByteArrayOutputStream`.

### 13.2. Overriding the Right Method Name but Not Passing the Wrapper to `getTask(...)`

**Symptom:** output is still written to the filesystem.

**Cause:** the code accidentally passed `standard` instead of `capturingManager` when creating the task:

```java
// Wrong for capturing: bypasses the wrapper.
compiler.getTask(null, standard, issues, options, null, units);

// Right: pass the wrapper that overrides getJavaFileForOutput.
compiler.getTask(null, capturingManager, issues, options, null, units);
```

This is an illustrative snippet using existing variables. Ensure the compiler always receives the wrapped file manager instance.

### 13.3. Writing All Class Files into a Single Buffer

**Symptom:** only the last class's bytecode remains, or data is concatenated/corrupted.

**Fix:** create one `ClassBytes` per **`className`** and map by binary name. One source file does not guarantee one class file.

### 13.4. Intercepting Sources and Resources as `Kind.CLASS`

**Symptom:** annotation processing or other file writes fail.

**Fix:** intercept only the right location/kind pair and delegate the rest. If you need to intercept `SOURCE_OUTPUT` or resources, implement dedicated objects and appropriate write operations.

### 13.5. Treating `compiled.size() > 0` as Compilation Success

**Symptom:** accepting incomplete bytecode or artifacts from a failed task.

**Fix:** check `Boolean.TRUE.equals(task.call())` and diagnostics, publishing bytes only after success. To isolate state, create a separate map per task and swap the snapshot after completion.

### 13.6. Forgetting Class Loader and Classpath Handling

**Symptom:** compilation succeeds, but `loadClass` fails or returns an older version of the class.

**Fix:** load bytes with an appropriate class loader, manage parent delegation, and resolve dependencies at both compile and load time. `ForwardingJavaFileManager` does not load classes automatically.

### 13.7. Redefining the Same Binary Name in One `ClassLoader`

**Symptom:** `LinkageError` or new code versions are not observed.

**Fix:** design class loader version management; do not rely on `getJavaFileForOutput` as a hot-swap mechanism for already-loaded classes.

### 13.8. Scaling from a Single-Threaded Demo to Parallel Tasks Without Isolating State

**Symptom:** outputs mix across tasks or the map exposes incomplete state.

**Fix:** create a separate manager/map per compilation task, or run tasks sequentially with explicit synchronization. The Java Compiler API does not guarantee `TreeMap` and `ByteArrayOutputStream` are thread-safe.

### 13.9. Forgetting to Close the Manager

**Symptom:** file handles/caches held by the standard manager remain open.

**Fix:** use `try-with-resources`. `ForwardingJavaFileManager.close()` forwards to the underlying manager if not overridden; the example closes the wrapper enclosing the standard manager.

### 13.10. Assuming `-proc:none` Sandboxes the Compiler

**Symptom:** feeding untrusted source in the same process and allowing generated bytecode to run directly.

**Fix:** separate compile, load, and execute; consider process isolation and resource limits for untrusted code. `-proc:none` only disables annotation processing via option; it does not sandbox loaded/executed code.

## 14. Practical Implementation Checklist

1. Obtain `JavaCompiler` via `ToolProvider.getSystemJavaCompiler()` and check for `null`.
2. Create `DiagnosticCollector` and `StandardJavaFileManager` with an explicit charset.
3. Define `SourceCode` (`Kind.SOURCE` + `getCharContent`) or read sources from the filesystem.
4. Define `ClassBytes` (`Kind.CLASS` + `openOutputStream`) per binary name.
5. Wrap the standard manager with `ForwardingJavaFileManager` and override `getJavaFileForOutput` for the target location/kind.
6. Pass the **wrapper** to `compiler.getTask(...)`; configure options deliberately.
7. Call `task.call()` once and verify success before publishing bytecode.
8. Take a snapshot of the byte map and close the manager; manage memory/ownership explicitly.
9. If execution is needed, create an appropriate class loader; if subsequent compiles depend on RAM classes, implement `getJavaFileForInput`/`list`/`inferBinaryName`.
10. Test nested classes, syntax errors, classpath, zero disk writes, and class loader lifecycle.

## 15. Self-Check Questions

**1. We already used `SimpleJavaFileObject` as a RAM source; will the compiler automatically return bytes in RAM?**  
No. The source object only changes how input is read. You must intercept output via `JavaFileManager`.

**2. Why must we override `getJavaFileForOutput(...)`?**  
This is where the compiler requests the `JavaFileObject` representing a class output. The returned object determines where `openOutputStream()` writes bytecode.

**3. If one `.java` source produces 3 classes, how many entries does the map need?**  
Typically three entries with their three corresponding binary names, because each `.class` file is requested individually.

**4. Does `ForwardingJavaFileManager` replace the `ClassLoader`?**  
No. It participates only in compile I/O. Loading and execution are separate responsibilities.

**5. To compile `B` depending on `A` compiled in RAM in an earlier task, is an output map alone enough?**  
No. The compiler in the later pass needs methods to find and read input classes from memory, such as `getJavaFileForInput`, `list`, and `inferBinaryName` depending on the scenario.

**6. When the compiler fails but the map already contains some bytes, should we publish the result?**  
No. Only use an official snapshot when `task.call()` succeeds and the data passes required checks.

**7. Does `getJavaFileForOutputForOriginatingFiles(...)` in modern JDKs always bypass an override of `getJavaFileForOutput(...)`?**  
No. The current `ForwardingJavaFileManager` contract forwards through the corresponding override when the subclass overrides that method. However, other outputs such as resources require checking separate interception points.

## Official, Current API Documentation

- [Java SE 26 — `ForwardingJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ForwardingJavaFileManager.html): wrapper and delegation rules, including output overloads.
- [Java SE 26 — `JavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileManager.html): `getJavaFileForOutput`, `getJavaFileForInput`, `list`, locations, and originating files.
- [Java SE 26 — `SimpleJavaFileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html): default `openOutputStream`, `getCharContent`, and override requirements.
- [Java SE 26 — `JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): compiler API and forwarding file manager usage.
- [Java SE 26 — `StandardJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): filesystem, classpath, and module path reading capabilities.
- [Java SE 26 — `JavaFileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileObject.html) and [`DiagnosticCollector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/DiagnosticCollector.html): source/class file contracts and diagnostic collection.

**Key takeaway:** Intercepting class output in RAM with `ForwardingJavaFileManager` means changing **the target of `getJavaFileForOutput(CLASS_OUTPUT, ..., CLASS, ...)`** to an object whose `openOutputStream()` writes into a buffer. The entire dependency lookup mechanism can continue to be handled by `StandardJavaFileManager`; only when a workflow needs in-RAM dependent inputs, generated sources/resources, or complex JPMS setups should you extend additional interception points.
