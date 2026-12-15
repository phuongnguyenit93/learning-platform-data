# Capturing Bytecode and Loading with an Appropriate ClassLoader

## 1. Goal: From In-Memory Source Code to a Usable Java Class

In Java, **in-memory compilation** typically consists of two independent parts:

1. **Capturing bytecode:** feed Java source code from a `String` or other data source into `JavaCompiler`, and replace `.class` output on disk with `JavaFileObject` instances writing into a `ByteArrayOutputStream`. The result is a `Map<String, byte[]>` keyed by each class's **binary name**.
2. **Loading classes:** supply the `.class` bytes to an appropriate `ClassLoader`. The loader calls `defineClass(binaryName, bytes, offset, length)` so the JVM defines the class, after which the application can use reflection or a shared interface to invoke the compiled code.

**Successful compilation does not mean the JVM has loaded or executed the new class.** `JavaCompiler.CompilationTask.call()` produces bytecode; `ClassLoader.loadClass(...)` locates/loads `Class<?>`; class initialization and method execution are subsequent steps governed by JVM rules.

Data flow diagram:

~~~text
String containing Java source code
    |
    v
SimpleJavaFileObject (Kind.SOURCE, URI string:///...)
    |
    v
JavaCompiler.getTask(...).call()
    |
    v
ForwardingJavaFileManager.getJavaFileForOutput(...)
    |
    +--> Bytecode JavaFileObject #1 --> byte[] of Foo.class
    +--> Bytecode JavaFileObject #2 --> byte[] of Foo$Helper.class
    +--> ... (every class file emitted by the compiler)
    |
    v
Map<binaryName, byte[]>
    |
    v
MemoryClassLoader.findClass(name)
    |
    v
defineClass(name, bytes, 0, bytes.length)
    |
    v
Class<?> --> reflection or shared interface
~~~

If you only want to produce `.class` files or JARs for a build, you do not necessarily have to load the bytecode into the current JVM. Conversely, if you need to create plugins, expressions, rules, or classes from source at runtime, choosing and managing the `ClassLoader` is an essential part of the design.

## 2. APIs to Understand and Their Individual Responsibilities

| API | Purpose |
| --- | --- |
| `javax.tools.ToolProvider.getSystemJavaCompiler()` | Obtains the system Java compiler; returns `null` if the runtime lacks an implementation |
| `javax.tools.JavaCompiler.getTask(...)` | Creates a compilation task with specified sources, options, and file manager |
| `javax.tools.SimpleJavaFileObject` | Creates virtual source/output objects with a URI and `Kind` for the compiler to read/write |
| `javax.tools.StandardJavaFileManager` | Default mechanism for locating sources, dependencies, module/classpath entries, and writing outputs |
| `javax.tools.ForwardingJavaFileManager` | Wraps another file manager so you override only the behaviors you want to replace |
| `JavaFileManager.getJavaFileForOutput(...)` | Extension point for intercepting the compiler's `Kind.CLASS` write requests |
| `java.io.ByteArrayOutputStream` | Receives the bytes written by the compiler to a virtual class file |
| `java.lang.ClassLoader.findClass(...)` | Locates classes that the parent loader could not resolve |
| `ClassLoader.defineClass(String, byte[], int, int)` | Defines a class from bytecode along with an explicit binary name |
| `Class<?>` | The resulting loaded class, used for reflection, type checking, and instantiation |

There are two commonly confused pairs:

- `JavaFileObject` represents a **source file or class file** at the compiler interface; it is not yet a JVM `java.lang.Class<?>`.
- `JavaFileManager` serves the **compilation path**; `ClassLoader` serves the **runtime class loading and linking path**. Creating an in-memory file manager does not automatically make the default `ClassLoader` aware of the newly created bytecode.

In a named-module application, code using `javax.tools` needs `requires java.compiler;` and the **runtime environment** must provide the system compiler (usually module `jdk.compiler`) if compilation is actually required. Having the `java.compiler` API without a compiler implementation causes `ToolProvider.getSystemJavaCompiler()` to return `null`.

## 3. Class Identification: Use Binary Names, Do Not Guess from Source Filenames

A source:

~~~java
package sample.generated;
public class Greeter {
    private static class Helper {}
}
~~~

can emit **two class files**:

~~~text
sample/generated/Greeter.class
sample/generated/Greeter$Helper.class
~~~

The binary names used with `ClassLoader.loadClass(...)` are:

- `sample.generated.Greeter`
- `sample.generated.Greeter$Helper`

Dots `.` separate packages and outer classes; `$` can appear in binary names of nested classes. Do not take `Greeter.java` and assume there is only one output class. The compiler can also generate bytecode for anonymous/local classes, records, or other classes depending on the source.

The bytecode map should be `Map<String, byte[]>`, **keyed by the exact binary name provided by the compiler via `getJavaFileForOutput(...)`**. When calling `defineClass`, pass that same name and the exact generated `.class` byte array.

Use the current `defineClass(String name, byte[] b, int off, int len)` overload. The older overload without `name` has long been deprecated and is unsuitable for modern code.

## 4. Complete Java 17+ Example: Compile, Capture Bytecode, and Load Immediately in RAM

The following program is structured as **a single file `MemoryCompilerLoaderDemo.java`**, with no external libraries. It creates the source `sample.generated.Greeter` in a Java text block, where `Greeter` calls a nested class `Helper`:

- `Source` lets the compiler read source text from RAM.
- `Bytecode` provides an `OutputStream` writing into a `ByteArrayOutputStream`.
- `MemoryFiles` wraps the standard file manager, intercepts every `Kind.CLASS` write request, and retains them by binary name.
- `MemoryLoader` loads classes from bytecode copies using `findClass`/`defineClass`, while preserving the default parent delegation model.
- `main` checks compilation status, invokes `Greeter.hello("Java")` via reflection, and compares class identity across two separate loaders.

Save the following code exactly as **`MemoryCompilerLoaderDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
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
import javax.tools.ToolProvider;

public class MemoryCompilerLoaderDemo {
    private static final class Source extends SimpleJavaFileObject {
        private final String content;

        Source(String binaryName, String content) {
            super(URI.create("string:///" + binaryName.replace('.', '/')
                    + Kind.SOURCE.extension), Kind.SOURCE);
            this.content = content;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return content;
        }
    }

    private static final class Bytecode extends SimpleJavaFileObject {
        private final ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        Bytecode(String binaryName, Kind kind) {
            super(URI.create("mem:///" + binaryName.replace('.', '/')
                    + kind.extension), kind);
        }

        @Override
        public OutputStream openOutputStream() {
            return bytes;
        }

        byte[] toByteArray() {
            return bytes.toByteArray();
        }
    }

    private static final class MemoryFiles
            extends ForwardingJavaFileManager<StandardJavaFileManager> {
        private final Map<String, Bytecode> generated = new TreeMap<>();

        MemoryFiles(StandardJavaFileManager standard) {
            super(standard);
        }

        @Override
        public JavaFileObject getJavaFileForOutput(
                JavaFileManager.Location location, String className,
                JavaFileObject.Kind kind, FileObject sibling) throws IOException {
            if (kind != JavaFileObject.Kind.CLASS) {
                return super.getJavaFileForOutput(
                        location, className, kind, sibling);
            }
            Bytecode output = new Bytecode(className, kind);
            generated.put(className, output);
            return output;
        }

        Map<String, byte[]> snapshot() {
            Map<String, byte[]> result = new TreeMap<>();
            generated.forEach((name, file) ->
                    result.put(name, file.toByteArray()));
            return result;
        }
    }

    private static final class MemoryLoader extends ClassLoader {
        private final Map<String, byte[]> classBytes = new HashMap<>();

        MemoryLoader(ClassLoader parent, Map<String, byte[]> source) {
            super(parent);
            source.forEach((name, bytes) ->
                    classBytes.put(name, bytes.clone()));
        }

        @Override
        protected Class<?> findClass(String binaryName)
                throws ClassNotFoundException {
            byte[] bytes = classBytes.get(binaryName);
            if (bytes == null) {
                throw new ClassNotFoundException(binaryName);
            }
            return defineClass(binaryName, bytes, 0, bytes.length);
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Runtime lacks a system Java compiler");
        }

        String name = "sample.generated.Greeter";
        String code = """
                package sample.generated;
                public class Greeter {
                    public static String hello(String name) {
                        return "Hello, " + Helper.upper(name);
                    }
                    private static class Helper {
                        static String upper(String name) {
                            return name.toUpperCase(java.util.Locale.ROOT);
                        }
                    }
                }
                """;

        Map<String, byte[]> compiled;
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        try (MemoryFiles files = new MemoryFiles(
                compiler.getStandardFileManager(
                        diagnostics, Locale.ROOT, StandardCharsets.UTF_8))) {
            Boolean ok = compiler.getTask(
                    null, files, diagnostics,
                    List.of("--release", "17", "-proc:none"),
                    null, List.of(new Source(name, code))
            ).call();

            System.out.println(
                    "Compilation successful: " + Boolean.TRUE.equals(ok));
            if (!Boolean.TRUE.equals(ok)) {
                for (Diagnostic<? extends JavaFileObject> d
                        : diagnostics.getDiagnostics()) {
                    System.err.println(d.getKind() + ": "
                            + d.getMessage(Locale.ROOT));
                }
                return;
            }
            compiled = files.snapshot();
        }

        System.out.println("Captured classes: " + compiled.keySet());
        MemoryLoader first = new MemoryLoader(
                MemoryCompilerLoaderDemo.class.getClassLoader(), compiled);
        Class<?> greeter = first.loadClass(name);
        System.out.println("Loaded by memory loader: "
                + (greeter.getClassLoader() == first));
        System.out.println("Invocation: "
                + greeter.getMethod("hello", String.class)
                         .invoke(null, "Java"));

        MemoryLoader second = new MemoryLoader(
                MemoryCompilerLoaderDemo.class.getClassLoader(), compiled);
        System.out.println("Distinct class identities: "
                + (greeter != second.loadClass(name)));
    }
}
~~~

Compile and run with JDK 17 or later in the directory containing the file:

~~~sh
javac --release 17 MemoryCompilerLoaderDemo.java
java MemoryCompilerLoaderDemo
~~~

**Exact output** (compiled and run on JDK 24):

~~~text
Compilation successful: true
Captured classes: [sample.generated.Greeter, sample.generated.Greeter$Helper]
Loaded by memory loader: true
Invocation: Hello, JAVA
Distinct class identities: true
~~~

The output is deterministically sorted thanks to `TreeMap`, independent of the order in which the compiler emits each class. The program does not intentionally write `Greeter.class` or `Greeter$Helper.class` to disk: both `Kind.CLASS` outputs go into `ByteArrayOutputStream`. The compiler can still **read** the JDK and dependencies in a real environment via the standard file manager; this is an example of **in-memory class output**, not a guarantee that "the entire compilation system never touches the filesystem."

## 5. Analyzing Each Link in the Example

### 5.1. Source in RAM: `SimpleJavaFileObject` of Kind `SOURCE`

`new Source(name, code)` creates a virtual file with a URI like `string:///sample/generated/Greeter.java`. It declares `Kind.SOURCE` and overrides `getCharContent(...)` to return the Java content from a `String`. Thus the compiler can analyze the source without having `Greeter.java` on disk.

A URI with a valid name and extension helps the compiler identify the compilation unit; the source must declare a matching package and public class name. When compiling multiple sources, pass an `Iterable<? extends JavaFileObject>` containing multiple `Source` objects to `getTask(...)`.

### 5.2. Output in RAM: Compiler Calls `getJavaFileForOutput`

In normal compilation, the standard file manager writes `.class` files to the output location. `MemoryFiles` extends `ForwardingJavaFileManager`, so it still uses the standard mechanism to read dependencies, while overriding:

~~~java
@Override
public JavaFileObject getJavaFileForOutput(
        JavaFileManager.Location location, String className,
        JavaFileObject.Kind kind, FileObject sibling) throws IOException {
    if (kind != JavaFileObject.Kind.CLASS) {
        return super.getJavaFileForOutput(
                location, className, kind, sibling);
    }
    Bytecode output = new Bytecode(className, kind);
    generated.put(className, output);
    return output;
}
~~~

This is an **excerpt from `MemoryFiles` in the full program**, not a standalone Java class. The compiler supplies a distinct `className` for each output. When the compiler opens the stream via `output.openOutputStream()`, `.class` bytes are written to the RAM buffer; only after `CompilationTask.call()` succeeds do we take the snapshot.

**Why keep a map instead of a single byte array?** One source can generate multiple `.class` files. For instance, `Greeter` and nested `Helper` produce two entries. If `Helper`'s entry is dropped, invoking `Greeter.hello(...)` can fail when the JVM needs to resolve `Greeter$Helper`, even though loading `Greeter` succeeded.

The example redirects only `Kind.CLASS` to RAM. Other output kinds, annotation processing, or resources written by the compiler require separate policies; `-proc:none` disables annotation processing in the demo. Do not treat this override as a complete implementation of a compiler system that uses no filesystem at all.

### 5.3. Bytecode Snapshot and Closing the File Manager

`snapshot()` returns a `Map<String, byte[]>` containing bytes copied from each `ByteArrayOutputStream`. After `call() == true`, the example takes the snapshot **before closing the file manager**:

~~~java
compiled = files.snapshot();
~~~

`MemoryFiles` implements `Closeable` via `JavaFileManager`. `try-with-resources` calls `ForwardingJavaFileManager.close()`, forwarding to the wrapped `StandardJavaFileManager`. Closing the file manager releases compilation resources; it **does not delete** the `Map<String, byte[]>` copy retained outside the `try` block.

When compilation errors occur, partially generated bytecode must not be snapshotted for class loading. A production system should only "publish" a batch's bytecode after all required tasks succeed and pass output checks.

### 5.4. `ClassLoader.findClass` and `defineClass`

`MemoryLoader` overrides only `findClass(String)`. When the application calls `first.loadClass(name)`, the default `ClassLoader.loadClass`:

1. Checks whether a class with that name has already been loaded by this loader.
2. Asks the parent loader to load it first.
3. If the parent cannot find it, calls `findClass` on the current loader.

Inside `findClass`, the program looks up `byte[]` by **binary name** and calls:

~~~java
return defineClass(binaryName, bytes, 0, bytes.length);
~~~

This is **a statement inside the `findClass` override** in the full program. `defineClass` performs class definition and applies JVM format and identity checks. The generated source is in package `sample.generated`; the name parameter and bytes must match. Malformed or mismatched bytecode can lead to `ClassFormatError`, `NoClassDefFoundError`, or other linkage errors rather than returning the expected `Class<?>`.

Passing `super(parent)` with the application's class loader lets generated classes see required libraries through the parent (when permitted by the parent), while maintaining default **parent-first delegation**. Do not override `loadClass(...)` to bypass parent-first just to prefer your own bytecode: doing so easily causes conflicts with core classes and shared API classes.

### 5.5. When Is the Class Executed?

`first.loadClass(name)` returns a `Class<?>`. In the example, checking `greeter.getClassLoader() == first` returns `true` because `sample.generated.Greeter` does not exist in the parent. Calling:

~~~java
greeter.getMethod("hello", String.class).invoke(null, "Java");
~~~

obtains the public static method and invokes it with receiver `null`. When the method runs, the JVM needs the nested `Helper`; it asks the loader that defined `Greeter` to resolve `sample.generated.Greeter$Helper`. Because the helper's bytecode is also in the map, linking and execution succeed, returning `Hello, JAVA`.

`loadClass` by default does not force **class initialization** immediately; active use such as invoking a static method triggers initialization according to JVM rules. Do not treat "compilation succeeded" as proof that all dynamic references resolve at runtime: dependency errors may surface only when a class or method is actually used.

## 6. Which `ClassLoader` Is "Appropriate"?

| Scenario | Suitable loading approach | Why |
| --- | --- | --- |
| Have `byte[]` from `JavaCompiler` and want to define normal classes | Custom `ClassLoader` with `findClass`/`defineClass(String, byte[], ...)` | Uses RAM bytes directly; controls parent and lifecycle |
| Packaged output into a JAR or `.class` directory | `URLClassLoader` (if suitable for classpath setup) or module loading | `URLClassLoader` reads from URLs/JARs; has no constructor taking raw `byte[]` |
| Create a class in the **same runtime package and same loader** as an existing class | `MethodHandles.Lookup.defineClass(byte[])` with a lookup having `PACKAGE` access | Avoids creating a custom loader; constrained to same package/loader |
| Create a helper implementation not needing lookup by regular binary name | `MethodHandles.Lookup.defineHiddenClass(...)` with a valid lookup | Hidden classes have separate identity/lifecycle rules, not used like regular public plugins |
| Plugin operates as a **named module** in JPMS | Configure module path, resolver, and `ModuleLayer`/loader accordingly | Plain custom `defineClass` does not register a class into a named module |

**This example uses a custom `ClassLoader` because there are multiple class outputs in RAM, classes reference one another, and they need to be loaded by standard binary names.** The two `Lookup` APIs are modern alternatives with specific constraints; they do not arbitrarily replace a plugin framework's class loader.

If you need a stronger plugin contract than reflection, generated classes can implement an interface defined by the application, such as `GreetingPlugin`. **That interface should be loaded once by the parent loader and shared between both host and plugin**; the host can then use `asSubclass(...)` or `instanceof` and cast. Defining a duplicate copy of the interface with the same binary name in a child loader gives them **different type identities**, easily causing `ClassCastException`.

## 7. Class Identity, Name Collisions, and Reloading New Versions

The JVM does not identify a class by name alone. Fundamentally, **the binary name together with the defining class loader** determines a class's runtime identity. In the example:

- `first.loadClass("sample.generated.Greeter")` returns a `Class<?>` defined by `first`.
- `second.loadClass("sample.generated.Greeter")` returns a different `Class<?>`, even though both loaders received the exact same bytes.
- Thus `greeter != second.loadClass(name)` evaluates to `true`.

Important consequences:

1. **One loader cannot arbitrarily "redefine" the same class.** If a binary name has already been defined by a loader, calling `defineClass` again for that name in the same loader results in a linkage error such as `LinkageError`. To load a new version, typically create a **new loader** with the new byte set, then switch usage references to that version.
2. **Parent-first can shadow an in-RAM version.** If the parent already has `sample.generated.Greeter`, `first.loadClass(name)` can return the parent's class without calling `MemoryLoader.findClass`. Use a dedicated namespace for generated code, design parent relationships carefully, and verify `result.getClassLoader()` when it matters.
3. **Two loaders having same-named classes still cannot exchange objects directly as the same type.** Do not cast an object of a class defined by loader A to the same-named class defined by loader B. Use APIs/DTOs owned by a shared parent loader to communicate.
4. **There is no `ClassLoader.unloadClass(...)`.** The JVM can reclaim classes only when reachability and class unloading conditions are met. Live references to `Class<?>`, instances, loaders, threads, static caches, or resources keep old versions alive. Systems generating many versions need strict lifecycle and caching management.

If the task is simply **loading additionally generated bytecode** into a stable scope, an independent custom loader is simple. If long-lived hot reload is required, treat each version set as a generation with explicit transition and reference-release mechanisms.

## 8. Distinguishing Compile Errors, Load Errors, and Execution Errors

| Stage | Typical symptoms | How to handle |
| --- | --- | --- |
| **No compiler available** | `ToolProvider.getSystemJavaCompiler() == null` | Check whether runtime has `jdk.compiler`; never invoke `getTask` on `null` |
| **Compiler reports source error** | `CompilationTask.call()` returns `false` | Read `DiagnosticCollector`: syntax, package, type, classpath/module path, options |
| **Missing bytecode for a class** | `ClassNotFoundException` when `findClass` cannot locate the name | Check that map includes main class, nested/anonymous classes, and generated dependencies |
| **Invalid bytecode or unsupported JVM version** | `ClassFormatError`, `UnsupportedClassVersionError` | Verify bytes, binary name, and target bytecode via `--release` |
| **Missing dependency during link/resolve** | `NoClassDefFoundError`, relevant `LinkageError` subclasses | Ensure parent loader or bytecode loader knows the actual dependency |
| **Cannot invoke method/constructor** | `NoSuchMethodException`, `IllegalAccessException` | Check signature, visibility, and package/module access |
| **Invoked code throws exception** | `InvocationTargetException` wrapping error from invoked method | Separate errors inside plugin code from reflection failures; inspect `getCause()` |

**Compiler success is necessary, not sufficient**: source may reference a dependency present on the compile classpath that is absent from the runtime class loader. A `ClassLoader` also does not automatically know about sources or class files existing only in memory unless supplied to its loading map.

When there are multiple sources, especially with cross-dependencies, treat compilation output as **one batch**. Never silently reuse stale cached class files when a new task fails to compile.

## 9. Classpath, Modules, and Access Permissions

The example uses only `java.base` in the compiled source, so no external libraries are needed. In a real system:

- If sources use external dependencies, configure `--class-path` or `--module-path` / corresponding file manager locations for the **compiler**.
- When loading bytes, the **parent loader** or application loader/module layer must also see those dependencies. Compile classpath and runtime visibility are two separate concerns.
- Standard custom `ClassLoader.defineClass` places classes in the **unnamed module of that loader**. It does not make a generated class part of a named module merely because the source uses the same package as a named module.
- Java rules for `public`, package-private, module exports/opens, readability, and reflection still apply. Do not use reflection with `setAccessible(true)` as a blanket workaround to bypass module boundaries; design public APIs or compliant access mechanisms.
- If sources need resources such as `META-INF/services/...` or `.properties`, providing bytecode via `findClass` **does not automatically provide resources**. The plugin loader must implement resource lookup as well or package into a JAR/module.

It is recommended to use binary names that clearly separate generated code namespaces from host classes. Packages with identical names defined by two different class loaders may also not belong to the **same runtime package**, resulting in package-private access errors.

## 10. Security: A `ClassLoader` Is Not a Sandbox

A custom `ClassLoader` **does not make compiled code safe**. If an application compiles, loads, and executes untrusted source:

- The code can consume CPU and RAM, open files or network connections, or call APIs accessible to the host process.
- The compiler, annotation processors, or plugins can have side effects. `-proc:none` in the example only disables annotation processing; **it does not prevent loaded code from performing dangerous operations**.
- Filtering source with regex, "blocking imports," or relying solely on parent delegation is not a strong enough security boundary.
- `defineClass` performs certain name, package, and class format checks, but **that is not a plugin permission isolation policy**.
- For untrusted code, perform compilation and execution in an **isolated process/container** with limits on resources, filesystem, network, permissions, and time; communicate with the host via a controlled protocol/data contract.

Many applications should pre-compile in a build/CI pipeline and load only signed, reviewed, and approved artifacts in production. In-memory compilation fits scenarios with genuine dynamic needs and a clear trust model.

## 11. Proper Lifecycle Management of Memory and Resources

`ByteArrayOutputStream` and `byte[]` copies consume RAM proportional to the number and size of classes; `MemoryFiles.generated` also retains output objects until the file manager is no longer referenced. In the example:

1. After `call() == true`, `snapshot()` copies bytes into an independent map.
2. `try-with-resources` closes `MemoryFiles` and the underlying standard file manager.
3. `MemoryLoader` copies each byte array again so it does not depend on the caller mutating the input arrays.
4. When the loader, instances, and classes are no longer needed, the application drops references; the garbage collector can reclaim them subject to JVM class unloading rules.

In production, cap the number of generated classes, total bytecode size, compilation time, and live loaders. If a pipeline generates thousands of classes per minute, leaking `ClassLoader` instances or caches holding `Class<?>` can grow class metadata/metaspace. Avoid holding bytecode maps and loaders in unbounded global caches.

**Closing the compiler file manager does not unload already-defined classes.** These are two distinct lifecycles: the file manager manages compilation resources; the class loader and JVM manage runtime types.

## 12. Common Implementation Mistakes

1. **Overriding only `getJavaFileForOutput` and then calling `Class.forName(...)` with the default loader:** the default loader does not know about the byte map. You must use the custom loader or an appropriate class-definition mechanism.
2. **Saving only the main output class:** dropping nested `$Helper` classes or auxiliary outputs causes code to fail during linking or execution.
3. **Passing slash-separated `/` paths to `loadClass`:** `loadClass` requires dot-separated binary names, e.g. `sample.generated.Greeter`; slashes `/` are for file paths and URIs.
4. **Redefining the same name in the same loader:** `defineClass` is not an arbitrary class-replacement API. Create a new loader for a new class generation.
5. **Not checking `call()` and diagnostics:** you may capture an incomplete snapshot after a failed compile and get confusing loader errors.
6. **Not closing the file manager:** compiler JAR readers, streams, and caches may remain held; use `try-with-resources`.
7. **Using a loader that cannot see dependencies or host APIs:** source compiles, but runtime fails to find classes, or duplicate interface definitions cause cast errors.
8. **Assuming `loadClass` invokes methods automatically:** compilation, class definition, initialization, and execution are separate stages.
9. **Assuming `defineClass` places classes into a named module:** JPMS requires proper module resolution and layers.
10. **Assuming a class loader isolates untrusted code:** it is a loading and type-identity mechanism, not a security sandbox.

## 13. Verification Exercises

**Exercise 1.** Source `Outer` has a nested class `Outer.Inner`; the compiler generates `Outer.class` and `Outer$Inner.class`, but you only put `Outer.class` in the loader map. What can happen?

**Answer:** `Outer` may load, but when the JVM needs `Outer$Inner`, the loader cannot find the bytecode and may throw a linkage error. You must capture **all `Kind.CLASS` outputs** by the binary names reported by the compiler.

**Exercise 2.** Two loaders receive the exact same bytes for `pkg.Task`. Is `loaderA.loadClass("pkg.Task") == loaderB.loadClass("pkg.Task")` always true?

**Answer:** No. If each loader **independently defines** a class with the same binary name, they are two distinct `Class<?>` objects. If both delegate that name to **the same parent class**, the result can be the same `Class<?>`. You must check which loader actually defined the class, not just look at the name.

**Exercise 3.** `compiler.getTask(...).call()` returns `true`. Does that guarantee `loader.loadClass(...)` and reflection will always succeed?

**Answer:** No. The bytecode map, target runtime, dependencies, access permissions, and method signatures must still be valid. Separate compilation diagnostics from loading/linking/invocation errors.

**Exercise 4.** Can users submit arbitrary source code to be compiled in memory and executed on the server using a custom loader without extra controls?

**Answer:** No. A custom loader does not restrict execution permissions. Untrusted code requires an isolated environment and appropriate resource limits.

**Key takeaway:** Use `JavaCompiler` with `JavaFileObject`/`ForwardingJavaFileManager` to **capture the complete set of `.class` bytes by binary name**; once compilation succeeds, use a **`ClassLoader` with the right parent and `findClass`/`defineClass(String,...)`** to define and use the classes. Controlling dependencies, class identity, loader lifecycle, and security boundaries is essential for a reliable solution.

### References — Current APIs

- [Java SE 26 — `JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): compilation tasks, standard file manager, and diagnostics.
- [Java SE 26 — `JavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileManager.html): redirecting output and managing Java file objects.
- [Java SE 26 — `ForwardingJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ForwardingJavaFileManager.html): wrapping and overriding a file manager.
- [Java SE 26 — `ClassLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): parent delegation, `findClass`, `defineClass`, and loader identity.
- [Java SE 26 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineClass` and `defineHiddenClass` in a lookup context.
