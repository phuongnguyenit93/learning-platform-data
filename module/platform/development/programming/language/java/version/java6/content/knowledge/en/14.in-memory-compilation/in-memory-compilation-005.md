# Generated Code Dependencies and Type Visibility During In-Memory Compilation

## 1. Problem Statement

In Java, `JavaCompiler` (in `javax.tools`) allows compiling source generated as strings or `JavaFileObject` instances, then capturing the `.class` results in a custom `JavaFileManager`. This technique is commonly used for dynamic code generation, template engines, code analysis tools, rule engines, adapter generators, and testing tools. The API remains supported in modern JDKs, including Java 17+.

**Key point:** a successfully generated/compiled class **does not automatically appear as a dependency** for *a subsequent compilation pass*. The compiler must see the dependent type's definition through source being compiled in the same task, through the classpath/module path, or through a `JavaFileManager` capable of supplying classes/sources from memory. After compilation, **the JVM still needs a `ClassLoader`** that can load that bytecode at runtime.

Example scenario:
- Pass 1 generates and compiles `lesson.api.Greeter` into `byte[]` existing only in RAM.
- Pass 2 compiles `lesson.impl.Hello implements lesson.api.Greeter`.
- If pass 2's compiler is not given `Greeter` via input sources/classfiles, it reports that it cannot find the type; **storing `Greeter.class` in an application `Map<String, byte[]>` is not enough**.
- Once `Greeter.class` is supplied properly to the file manager, pass 2 compiles; to invoke `Hello.greet`, the runtime loader must be able to load **both** `Greeter` and `Hello`.

After this lesson, you will be able to distinguish *compile-time type visibility* from *runtime class loading*, know how to supply in-memory dependencies across compilation passes, and understand common pitfalls of this mechanism.

## 2. Two Boundaries: Compiler Type Visibility and Runtime Class Loading

```text
             COMPILE Phase
source being compiled (JavaFileObject)
               |
               v
   JavaCompiler + JavaFileManager
       |       |        |
       |       |        +-- platform classes / modules
       |       +----------- dependency: .java / .class / JAR / RAM
       +------------------- output: bytecode .class -> Map<String,byte[]>
                                              |
                                              v
              RUNTIME Phase
            ClassLoader receives bytes
               |             |
          lesson.api.Greeter  lesson.impl.Hello
               \             /
                 JVM links types
                        |
                  call greet(...)
```

**Compiler type visibility** means the symbol resolver can read `lesson.api.Greeter`'s metadata when checking `implements`, imports, method signatures, constructors, return types, and call sites. This goes through `JavaFileManager` and its configured search locations.

**Runtime class loading** means the JVM uses a `ClassLoader` to define and link `Class<?>` from bytecode. These are **different phases and different APIs**. Putting a class into a `ClassLoader` does not make the compiler find it; conversely, the compiler can read a dependency from a JAR, yet the runtime will fail if that JAR is missing at execution time.

Illustrative example of source relationships:

```java
// lesson/api/Greeter.java
package lesson.api;

public interface Greeter {
    String greet(String name);
}
```

```java
// lesson/impl/Hello.java
package lesson.impl;

public class Hello implements lesson.api.Greeter {
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

These two snippets are **two illustrative source files** with matching packages. If included in the same compilation task, `javac` can resolve `Greeter` directly from the source list. If compiled separately, `Hello`'s task must be provided the dependency.

## 3. Where Does the Compiler Obtain Dependencies?

| Dependency source | How to provide it to `JavaCompiler` | Notes |
| --- | --- | --- |
| **Multiple sources in the same task** | `getTask(..., units)` with `JavaFileObject`s for both API and implementation | Resolved together; convenient when all code is generated in one batch. |
| **Class outputs written to a directory** | `StandardJavaFileManager` with `StandardLocation.CLASS_PATH` or `--class-path` option | Directory must contain the proper package hierarchy, e.g. `lesson/api/Greeter.class`. |
| **External library JAR** | Add the JAR to the compile classpath | Also needed at runtime (unless the dependency is compile-only). |
| **Classfiles residing only in RAM** | Custom `JavaFileManager` returning `JavaFileObject.Kind.CLASS` from `byte[]` | Must support the class-lookup operations the compiler uses, not just output capture. |
| **Sourcefiles residing only in RAM from another pass** | Re-supply sources in the new task or configure the file manager to supply sources on lookup | Storing Java strings in a `Map` does not automatically expose them to the compiler. |
| **Named Java modules (JPMS)** | Module path, module locations, and proper `requires`/`exports` | Do not mechanically mix with unnamed-module classpath rules. |

There is no algorithm that "scans all classes in the JVM" to auto-discover dependencies. In the standard setup, `StandardJavaFileManager` performs standard queries against the filesystem/JARs/classpath; to use classfiles existing only in RAM, you must wire that data into the **next compilation task's file manager**.

In particular, **having the same fully qualified name does not guarantee the same runtime type**: class identity also depends on the defining `ClassLoader`. Never let host and generated code define two independent copies of a shared interface and then cast across loader boundaries.

## 4. Core APIs for In-Memory Compilation

### 4.1. String Source: `SimpleJavaFileObject`

A virtual source file can be represented with `SimpleJavaFileObject`:

```java
final class Source extends SimpleJavaFileObject {
    final String code;

    Source(String binaryName, String code) {
        super(
            URI.create("string:///" +
                    binaryName.replace('.', '/') +
                    Kind.SOURCE.extension),
            Kind.SOURCE
        );
        this.code = code;
    }

    @Override
    public CharSequence getCharContent(boolean ignoreEncodingErrors) {
        return code;
    }
}
```

This is a **snippet**; place the class in a Java file with `java.net.URI` and `javax.tools.SimpleJavaFileObject` imported. The URI acts as a virtual file identifier such as `string:///lesson/api/Greeter.java`. The source name must match the filename rules for the top-level public class/interface being compiled.

### 4.2. Capturing Class Output in RAM

`JavaFileManager.getJavaFileForOutput(...)` determines where the compiler writes `.class` files. To keep bytecode in RAM, return a `Kind.CLASS` object whose `openOutputStream()` writes into a `ByteArrayOutputStream`.

A `ForwardingJavaFileManager` typically wraps `StandardJavaFileManager`, preserving default behaviors and **overriding only the required hooks**:

- `getJavaFileForOutput`: captures generated class bytes.
- `getJavaFileForInput`: supplies *pre-existing* class bytes from earlier compile passes.
- `list`: lets the compiler enumerate classes in a package being resolved.
- `inferBinaryName`: returns a fully qualified name like `lesson.api.Greeter` for a virtual class file managed by this manager.

**Very common mistake:** overriding only `getJavaFileForOutput` and expecting a later compile to automatically see the previous bytes. That override governs only **the current task's output**, not a new task's inputs.

`JavaFileManager` includes additional APIs for module locations; the example below focuses on **unnamed module / classpath** on Java 17+. For JPMS projects, the file manager must handle module paths and module metadata rather than placing everything onto `CLASS_PATH`.

### 4.3. Platform Libraries and JDK Compiler

`ToolProvider.getSystemJavaCompiler()` returns the system compiler when the runtime includes the `jdk.compiler` implementation; it can return `null` in a minimal runtime image lacking the compiler. `javax.tools` is the API exported by the `java.compiler` module.

`--release 17` in the example specifies the **language version, class file version, and Java platform APIs** for the source. This option **does not supply application dependencies** such as `lesson.api.Greeter` or external libraries.

## 5. Complete Runnable In-RAM Example: Missing Dependency, Then Provided

This example creates sources for two separate types, compiles `Greeter` first, attempts to compile `Hello` without the dependency, then provides `Greeter`'s class bytes through `JavaFileManager` and compiles again. Finally, a `ClassLoader` loads both classes from RAM and invokes a method.

**Requirements:** JDK 17+, no Maven/Gradle, no `.java` or `.class` files created for the two generated types. Save just **one test driver file** `MemoryDependencyDemo.java` to invoke the Compiler API.

### 5.1. File `MemoryDependencyDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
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

public class MemoryDependencyDemo {

    // Virtual Java source: no need to write to filesystem.
    static final class Source extends SimpleJavaFileObject {
        private final String source;

        Source(String binaryName, String source) {
            super(URI.create("string:///" +
                    binaryName.replace('.', '/') + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.source = source;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return source;
        }
    }

    // Virtual class: writes output to RAM or reads dependency bytecode from RAM.
    static final class Bytes extends SimpleJavaFileObject {
        final String binaryName;
        final ByteArrayOutputStream output = new ByteArrayOutputStream();
        final byte[] input;

        Bytes(String binaryName) {
            super(URI.create("mem:///" +
                    binaryName.replace('.', '/') + Kind.CLASS.extension),
                    Kind.CLASS);
            this.binaryName = binaryName;
            this.input = null;
        }

        Bytes(String binaryName, byte[] input) {
            super(URI.create("mem:///" +
                    binaryName.replace('.', '/') + Kind.CLASS.extension),
                    Kind.CLASS);
            this.binaryName = binaryName;
            this.input = input;
        }

        @Override
        public OutputStream openOutputStream() {
            if (input != null) {
                throw new UnsupportedOperationException("Read-only class");
            }
            return output;
        }

        @Override
        public InputStream openInputStream() {
            return new ByteArrayInputStream(content());
        }

        byte[] content() {
            return input == null ? output.toByteArray() : input;
        }
    }

    // Connects previous class bytes to the compiler's input lookup path.
    static final class MemoryManager
            extends ForwardingJavaFileManager<StandardJavaFileManager> {

        final Map<String, Bytes> generated = new LinkedHashMap<>();
        final Map<String, Bytes> dependencies = new LinkedHashMap<>();

        MemoryManager(StandardJavaFileManager standard,
                      Map<String, byte[]> previousClassFiles) {
            super(standard);
            previousClassFiles.forEach((name, bytes) ->
                    dependencies.put(name, new Bytes(name, bytes)));
        }

        @Override
        public JavaFileObject getJavaFileForOutput(
                Location location,
                String className,
                JavaFileObject.Kind kind,
                FileObject sibling) throws IOException {

            if (kind != JavaFileObject.Kind.CLASS) {
                return super.getJavaFileForOutput(
                        location, className, kind, sibling);
            }
            Bytes result = new Bytes(className);
            generated.put(className, result);
            return result;
        }

        @Override
        public JavaFileObject getJavaFileForInput(
                Location location,
                String className,
                JavaFileObject.Kind kind) throws IOException {

            if (location == StandardLocation.CLASS_PATH
                    && kind == JavaFileObject.Kind.CLASS
                    && dependencies.containsKey(className)) {
                return dependencies.get(className);
            }
            return super.getJavaFileForInput(location, className, kind);
        }

        @Override
        public Iterable<JavaFileObject> list(
                Location location,
                String packageName,
                Set<JavaFileObject.Kind> kinds,
                boolean recurse) throws IOException {

            List<JavaFileObject> result = new ArrayList<>();
            for (JavaFileObject file :
                    super.list(location, packageName, kinds, recurse)) {
                result.add(file);
            }

            if (location == StandardLocation.CLASS_PATH
                    && kinds.contains(JavaFileObject.Kind.CLASS)) {
                for (Bytes file : dependencies.values()) {
                    String name = file.binaryName;
                    String pkg = name.contains(".")
                            ? name.substring(0, name.lastIndexOf('.'))
                            : "";

                    if (pkg.equals(packageName)
                            || (recurse && (packageName.isEmpty()
                            || pkg.startsWith(packageName + ".")))) {
                        result.add(file);
                    }
                }
            }
            return result;
        }

        @Override
        public String inferBinaryName(Location location, JavaFileObject file) {
            if (file instanceof Bytes bytes) {
                return bytes.binaryName;
            }
            return super.inferBinaryName(location, file);
        }
    }

    // Runtime: loads bytecode; this is not a compile-time resolver.
    static final class MemoryLoader extends ClassLoader {
        private final Map<String, byte[]> classes;

        MemoryLoader(Map<String, byte[]> classes) {
            super(ClassLoader.getPlatformClassLoader());
            this.classes = classes;
        }

        @Override
        protected Class<?> findClass(String name)
                throws ClassNotFoundException {

            byte[] bytes = classes.get(name);
            if (bytes == null) {
                throw new ClassNotFoundException(name);
            }
            return defineClass(name, bytes, 0, bytes.length);
        }
    }

    static boolean compile(
            JavaCompiler compiler,
            JavaFileObject source,
            Map<String, byte[]> dependencies,
            Map<String, byte[]> output) throws IOException {

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (MemoryManager manager = new MemoryManager(
                compiler.getStandardFileManager(
                        diagnostics, Locale.ROOT, StandardCharsets.UTF_8),
                dependencies)) {

            JavaCompiler.CompilationTask task = compiler.getTask(
                    null,
                    manager,
                    diagnostics,
                    List.of("--release", "17", "-proc:none"),
                    null,
                    List.of(source));

            boolean ok = Boolean.TRUE.equals(task.call());
            if (ok) {
                manager.generated.forEach((name, file) ->
                        output.put(name, file.content()));
            }
            // diagnostics are collected but not printed: deterministic demo output.
            return ok;
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Need a JDK containing jdk.compiler");
        }

        var api = new Source(
                "lesson.api.Greeter",
                "package lesson.api; "
                + "public interface Greeter { String greet(String name); }"
        );

        var impl = new Source(
                "lesson.impl.Hello",
                "package lesson.impl; "
                + "public class Hello implements lesson.api.Greeter { "
                + "public String greet(String name) { "
                + "return \"Hello, \" + name; } }"
        );

        Map<String, byte[]> apiBytes = new LinkedHashMap<>();
        Map<String, byte[]> missingBytes = new LinkedHashMap<>();
        Map<String, byte[]> implBytes = new LinkedHashMap<>();

        System.out.println(
                "api=" + compile(compiler, api, Map.of(), apiBytes));
        System.out.println(
                "implWithoutApi=" +
                compile(compiler, impl, Map.of(), missingBytes));
        System.out.println(
                "implWithApi=" +
                compile(compiler, impl, apiBytes, implBytes));

        Map<String, byte[]> all = new LinkedHashMap<>(apiBytes);
        all.putAll(implBytes);

        Class<?> type = new MemoryLoader(all).loadClass("lesson.impl.Hello");
        Object instance = type.getConstructor().newInstance();

        System.out.println(
                "result=" +
                type.getMethod("greet", String.class).invoke(instance, "Lan"));
    }
}
```

### 5.2. Compile and Run

From the directory containing `MemoryDependencyDemo.java`:

```bash
javac MemoryDependencyDemo.java
java MemoryDependencyDemo
```

Expected Java output verified on a modern JDK supporting `--release 17`:

```text
api=true
implWithoutApi=false
implWithApi=true
result=Hello, Lan
```

The program prints only `true/false` results; compiler diagnostic wording varies by JDK version and is omitted from standard output. Both `lesson.api.Greeter` and `lesson.impl.Hello` are genuinely compiled into bytes in RAM, not into `.class` files beside the program.

### 5.3. Step-by-Step Walkthrough

**Step 1: create the API.** `compile(compiler, api, Map.of(), apiBytes)` uses `Greeter`'s source. The compiler needs no application dependencies, so it returns `true` and stores `lesson.api.Greeter -> byte[]`.

**Step 2: missing API.** `compile(..., impl, Map.of(), missingBytes)` receives only `Hello`'s source. Because the compiler cannot see `lesson.api.Greeter` from the file manager or the demo's runtime classpath, it cannot resolve `implements`; result is `false`. Here `apiBytes` holds data, yet **was not passed to task 2**, so it is completely invisible to it.

**Step 3: provide the API from RAM.** `compile(..., impl, apiBytes, implBytes)` constructs `MemoryManager` with `Greeter` as an input class. When the compiler searches package `lesson.api`, `list` yields the virtual class, `inferBinaryName` returns the right name, and `getJavaFileForInput` supplies bytecode when the compiler asks by name. Compilation succeeds, writing `Hello.class` into `implBytes`.

**Step 4: run.** `MemoryLoader` receives both `apiBytes` and `implBytes`; the JVM can define `Greeter` and `Hello` in the same loader. Reflection instantiates the class and calls `greet("Lan")`. Giving only `Hello` to the runtime loader without `Greeter` would still fail type linking at runtime even though compilation succeeded.

**Scope of the example:** `MemoryManager` illustrates a simple classpath use case. It does not by itself solve complex annotation processing, compilation with `module-info.java`, package conflicts, multi-tenant classloader isolation, or production plugin lifecycles. This is the standard mechanism to extend as needed, not a complete hot-reload framework.

## 6. Simpler Approach When All Sources Are Generated Together

If `Greeter` and `Hello` are both source strings in RAM and **do not need two independent compilation stages**, pass both to the same task:

```java
JavaCompiler.CompilationTask task = compiler.getTask(
        null,
        manager,
        diagnostics,
        List.of("--release", "17", "-proc:none"),
        null,
        List.of(apiSource, implementationSource));

boolean ok = Boolean.TRUE.equals(task.call());
```

This is an **illustrative** snippet inside a method that has prepared `compiler`, `manager`, `diagnostics`, `apiSource`, and `implementationSource`. Because the compiler receives all sources in the same compilation unit set, it can resolve cross-type references directly from the available sources. No earlier task outputs need to be turned into input dependencies.

However, if class/package names are dynamically generated and depend on one another across multiple batches, design an explicit **dependency graph**: compile base/API types first; supply them to later tasks; detect cycles or group mutually cyclic types into the same task. Do not assume compiler results propagate automatically across separate tasks.

## 7. Using Dependencies on Disk/JARs Instead of RAM

If dependencies are already compiled and packaged into JARs or class directories, `StandardJavaFileManager` can manage the compile classpath. Illustrative snippet:

```java
try (StandardJavaFileManager manager =
             compiler.getStandardFileManager(
                     diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

    manager.setLocationFromPaths(
            StandardLocation.CLASS_PATH,
            List.of(Path.of("libs/api.jar"), Path.of("build/classes/java/main")));

    var task = compiler.getTask(
            null, manager, diagnostics,
            List.of("--release", "17", "-proc:none"),
            null, List.of(sourceObject));

    boolean success = Boolean.TRUE.equals(task.call());
}
```

This is a **snippet**, not a standalone program. It assumes variables `compiler`, `diagnostics`, `sourceObject`, and actual dependency paths exist, with imports `java.nio.file.Path`, `java.util.List`, and `javax.tools.*`. With the classpath configured on the file manager, `javac` searches those JARs/directories for inputs. `sourceObject` can still live in RAM; outputs can also be captured in RAM by wrapping the manager with `ForwardingJavaFileManager` as in the main example.

Alternatively, you can use the `"--class-path", <path-string>` option with the OS-specific separator (`File.pathSeparator`). **Do not mix the two configuration mechanisms unpredictably**. When multiple dependencies are required, verify that transitive dependencies are included, classfile versions are compatible with the compiler, and unwanted duplicate packages do not exist.

### 7.1. Gradle and Maven

In real projects, to minimize differences between developer machines and CI:
- **Gradle:** declare dependencies on the appropriate configuration (`implementation`, `compileOnly`, or configurations dedicated to plugins/compilers) and pass **the paths resolved by Gradle** into the embedded `JavaCompiler` call. Code running under Gradle does not automatically ensure `ToolProvider.getSystemJavaCompiler()` inherits the same compile classpath as the `JavaCompile` task.
- **Maven:** use dependencies/plugin configuration to specify artifacts on the compile path; if the application invokes the Compiler API at runtime, the application itself must supply the classpath/module path to that compilation task.
- **Do not build a classpath by blindly scanning the whole process:** this can cause compilation to depend on JARs accidentally present on a machine, causing divergence between local and production environments.
- **When source must run on a specific Java release:** use `--release` to lock down platform APIs and bytecode, noting that `--release` **does not** downgrade or verify a third-party dependency compiled against a newer release if incompatible.

## 8. Compile-Time Classpath Differs from Runtime `ClassLoader`

Suppose a plugin has `PluginApi` and `PluginImpl`. The compiler is given `PluginApi.class` via a JAR or RAM file manager to check signatures. When the application instantiates `PluginImpl`, the runtime loader must also see `PluginApi` with the **same runtime identity** as the plugin.

| Scenario | Compilation | Runtime |
| --- | --- | --- |
| API and implementation in the same task, complete output | Compiler resolves references across sources | Loader must provide both classes or inherit API from parent. |
| API as `.class` in RAM not supplied to file manager | Compiler cannot see the dependency | Runtime loader may see API, yet compilation still fails. |
| API on compiler classpath but absent at runtime | Compilation can pass | JVM can throw `NoClassDefFoundError` when linking/loading classes needing API. |
| API present in two different defining loaders | Compilation can pass against one API copy | Casting can fail because two `Class<?>` objects have different identities. |
| API in parent loader, implementation in child loader | Compilation needs API supplied properly | Child can delegate to parent to share API, if loader is configured properly. |

To avoid duplicate types, keep **one shared API contract** in the host/parent loader and have generated implementations use that exact API. Do not package a duplicate copy of the same API FQCN inside the plugin's classloader and expect casts to the host's API type to succeed.

Example using a host-defined API:

```java
ClassLoader parent = PluginApi.class.getClassLoader();
ClassLoader generatedLoader = new GeneratedClassLoader(parent, classes);
```

This is solely an architectural illustration: `PluginApi` and `GeneratedClassLoader` are application-defined types. `ClassLoader` solves only **runtime visibility**; when compiling the implementation, the file manager must still see `PluginApi` from the proper source/classpath/module path.

**Do not confuse `JavaFileManager.getClassLoader(Location)` with supplying all compiler dependencies:** that method is also used for tool classloaders such as annotation processors and serves a distinct role. Returning a loader from `getClassLoader` does not replace implementing `getJavaFileForInput`/`list` for `javac` to resolve source/classpath types.

## 9. Module Path, JPMS, and Access Layers

If generated code is a **named module** (`module-info.java`), the compiler also checks:
- `module-info.java` with `requires` pointing to dependency modules.
- `exports` of API packages accessed by other modules.
- Module path and module resolution on the appropriate locations.
- Non-conflicting module/class copies and module readability.

Simple example of a module contract:

```java
module lesson.generated {
    requires lesson.api;
}
```

This is a **`module-info.java` snippet**, valid only when a named module `lesson.api` exports the required package and the module path is configured properly. For SPI or cross-module reflection, `uses`/`provides`, `opens`, or module permissions may be needed depending on the scenario.

**Do not put all bytes of a named module onto `StandardLocation.CLASS_PATH` and assume JPMS is handled.** The file manager must represent module locations when the compiler uses the module path; the runtime may require a corresponding `ModuleLayer`. The complete example in Section 5 **intentionally uses unnamed-module/classpath** to focus on in-memory dependencies of generated code.

## 10. Type Visibility and Member Visibility Are Different Things

Having `lesson.api.Greeter.class` on the compile classpath does not mean code in every package can access every class or member.

Java still enforces:
- Whether a top-level class is `public` or package-private.
- Whether methods/constructors are `public`, `protected`, package-private, or `private`.
- Generic type compatibility, overload resolution, and assignability.
- `exports`/`requires` when using named modules.

Example:

```java
package lesson.api;

class InternalHelper {
    static String version() {
        return "v1";
    }
}
```

If `lesson.impl.Hello` in another package tries to call `lesson.api.InternalHelper.version()`, the compiler can find the classfile and **still report an access error** because the class is not `public`. This is not a missing-classpath bug; fix the API/visibility design rather than "hacking" the file manager to bypass language rules.

Another scenario is when class names resolve properly, yet the runtime loader cannot define a dependency. Compilation success does not prove runtime binary compatibility; verify after loading and linking classes.

## 11. Diagnostics, Generated Code Versioning, and Reproducibility

When compiling dynamically, do not return just a `boolean` without error details. `DiagnosticCollector<JavaFileObject>` captures diagnostics including `kind`, `code`, `lineNumber`, `columnNumber`, and messages. Snippet to use after `task.call()`:

```java
for (var diagnostic : diagnostics.getDiagnostics()) {
    System.err.printf(
        "%s %s:%d:%d %s%n",
        diagnostic.getKind(),
        diagnostic.getSource() == null ? "(unknown)" :
                diagnostic.getSource().getName(),
        diagnostic.getLineNumber(),
        diagnostic.getColumnNumber(),
        diagnostic.getMessage(Locale.ROOT)
    );
}
```

This snippet lives inside a method that has a `diagnostics` variable. In real code, classify **missing dependency**, **inaccessible member**, **syntax error**, **unsupported release**, and **file manager system error**; do not merely suggest "add an import."

Settings worth pinning down:
- `--release 17` (or the application's target release) to constrain language/bytecode/JDK APIs.
- Compile classpath/module path from a resolved dependency list with stable versions.
- Non-conflicting source lists, binary names, and packages.
- Explicit encoding (`StandardCharsets.UTF_8` on the file manager).
- Explicit annotation processing: the demo uses `-proc:none` to avoid running processors from the classpath; production may need vetted processors under control.
- One compilation task can emit multiple output files, including inner classes such as `Outer$Inner.class`; the file manager should store them by **full binary name**, not just the initial source name.

If API bytes are reused from a cache, cache keys should include **source content + compiler/release/options + dependency versions**. Caching solely by class name can serve stale or incompatible bytecode when a dependent type changes signature.

## 12. Common Error Table

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| `package lesson.api does not exist` | Compiler cannot see the API's source/classfile | Supply API in the same compilation task, or via valid classpath/input file manager. |
| `cannot find symbol: class Greeter` | Wrong name/package, missing dependency, or inaccessible symbol | Read diagnostics; check FQCN/visibility/module exports. |
| Pass 1 compiles, pass 2 fails | Pass 1 bytecode exists only in the output Map | Pass bytes into pass 2's **input** file manager. |
| Overrode `getJavaFileForInput` yet still not found | Compiler also needs to list packages/classes | Implement `list` and `inferBinaryName` properly on your file manager. |
| Compilation passes, `ClassNotFoundException` on `loadClass` | Runtime loader cannot find the class by name | Verify byte map/JAR and parent delegation. |
| Compilation passes, `NoClassDefFoundError` during linking | Dependency missing at runtime, or class could not be defined | Provide the right dependency to loader/runtime and inspect cause. |
| `ClassCastException` between two interfaces with the same FQCN | Interface defined by two different class loaders | Share contract from a single parent loader; avoid duplicating API. |
| `IllegalAccessError` or access failure | Member/package disallows runtime access | Check Java access control and proper JPMS `exports`/`opens`. |
| `UnsupportedClassVersionError` | Bytes compiled for a newer Java release than the running JVM | Set `--release` to the target; test on the target JVM. |
| Intermittent failures after source updates | Stale bytecode cache or old loader retained | Version caches, create new loaders/layers per lifecycle, do not assume JVM redefines existing classes. |
| `ToolProvider.getSystemJavaCompiler() == null` | Runtime image lacks the compiler module | Use a JDK or image containing `jdk.compiler`, or design an external compiler service. |
| Two tasks share a mutable manager and hit races | Output/dependency state mutated concurrently | Create separate manager/task instances per compilation; synchronize shared maps/caches properly. |

## 13. Production Integration Checklist

1. **Map the dependency type graph:** which interfaces/DTOs do generated classes use, and are APIs sourced from Java source, JARs, or RAM?
2. **Decide compilation batches:** combine interdependent sources into one task when simple; when compiling in stages, publish dependency byte snapshots after each successful pass.
3. **Build a clean read/write file manager:** separate source input, classfile input, and output; preserve accurate binary names, packages, and module locations.
4. **Pin target and dependency versions:** compiler version, `--release`, classpath/module path, encoding, and processor config; prevent stale caching.
5. **Handle errors properly:** collect diagnostics; handle missing types, access errors, and configuration failures; discard incomplete class outputs after compile failure.
6. **Prepare the runtime loader:** let generated code see the exact same API contract as the host; manage cache/loader lifetimes to avoid memory leaks.
7. **Run real smoke tests:** compile classes with dependencies, load them with the intended loader, instantiate them, and invoke a method; test missing-dependency and duplicate-class cases.
8. **Contain untrusted code:** compilation is not a sandbox. Annotation processors can execute during compilation; loaded/executed bytecode runs with process permissions. Use an isolated environment if source is untrusted.
9. **Mind concurrency:** never assume `JavaCompiler.CompilationTask` or a custom file manager holding mutable maps is thread-safe; isolate task lifecycles and synchronize shared data.
10. **Keep the right level of abstraction:** for stable plugins, use JARs on the classpath/module path; build an in-memory compiler/file manager only when dynamism, latency, or content lifecycle genuinely benefits.

## 14. Self-Check Questions

**Question 1.** You compiled `A` to `byte[]` and stored it in a `Map`. When compiling `B extends A` in a new `JavaCompiler` task, will `B` automatically find `A`?

**Answer:** No. You must supply `A` as source in the task or as classfile input via `JavaFileManager`/classpath/module path.

**Question 2.** Is overriding only `getJavaFileForOutput` on `ForwardingJavaFileManager` enough for a later compiler pass to see earlier output?

**Answer:** No. That manages output. To provide in-RAM class inputs, support lookup queries such as `getJavaFileForInput`, `list`, and `inferBinaryName`.

**Question 3.** The compiler sees `Greeter.class` via the file manager and compiles `Hello` successfully. Why can runtime execution still fail?

**Answer:** The runtime loader might lack `Greeter`/`Hello` bytes, use a conflicting API identity, or lack another dependency. Compile-time visibility does not guarantee runtime visibility.

**Question 4.** Two classloaders independently define a class named `lesson.api.Greeter`. Can they be treated as the same type because the names match?

**Answer:** No. The JVM distinguishes types by binary name and defining loader; use a shared service/API contract when communicating.

**Question 5.** When using `module-info.java` and named module dependencies, is adding bytes only to `CLASS_PATH` sufficient?

**Answer:** Not necessarily. Both compiler and runtime must also respect module path, `requires`, `exports`, and appropriate module layers.

## 15. Official References

- [Java SE 17 — JavaCompiler](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, source units, diagnostics, and file managers.
- [Java SE 17 — JavaFileManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaFileManager.html): APIs for finding `JavaFileObject` instances and class input/output.
- [Java SE 17 — ForwardingJavaFileManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/ForwardingJavaFileManager.html): decorator for the standard manager.
- [Java SE 17 — StandardJavaFileManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): classpath/module path search locations and input files.
- [Java SE 17 — ToolProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/ToolProvider.html): system compiler.
- [Java SE 17 — ClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): class loading, parent delegation, and runtime type definition.
