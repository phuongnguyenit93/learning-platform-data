# In-Memory Compilation: Managing Class Names, URIs, and Multiple Compilation Units

## Objectives

When an application compiles dynamically generated Java code in RAM, there are no `.java` and `.class` files on disk for the compiler to infer names, paths, and output locations from. The tool author must supply that information consistently to the **Java Compiler API**.

After this lesson, you will be able to:

1. Distinguish **class binary name**, **package**, source file name, bytecode file name, and the **URI** of a `JavaFileObject`.
2. Create an **in-memory compilation unit** using **SimpleJavaFileObject** with **Kind.SOURCE**, holding source code as a **String**.
3. Supply multiple `JavaFileObject` instances to a single call to **JavaCompiler.getTask(...)**, even when classes cross-reference one another across different packages.
4. Capture multiple **.class** outputs from the compiler via **ForwardingJavaFileManager**, **Kind.CLASS**, and **getJavaFileForOutput(...)**, without writing bytecode to disk.
5. Read diagnostics by URI, validate class names, manage results, and then load the compiled classes with an appropriate **ClassLoader**.
6. Recognize mismatched-name errors, invalid URIs, class collisions, missing dependencies, and understand the boundaries of fully in-RAM compilation.

This lesson uses the **javax.tools** API still supported in modern JDKs. The standalone example requires **JDK 17+** and uses no external libraries.

## 1. Why Do Class Names and URIs Matter When Compiling in RAM?

In a normal compilation workflow, a Java file already exists on disk:

~~~text
src/demo/app/Runner.java
           │
           ├── package demo.app;
           ├── public class Runner { ... }
           └── compiler creates demo/app/Runner.class in output directory
~~~

With in-memory compilation, the source is only a **String**, and the output is a **byte[]** array. The compiler still needs to know which compilation unit each source string represents, what its name is, and which object the corresponding output should be written to.

~~~text
("demo.app.Runner", String containing Java source)
                  │
                  ▼
  JavaFileObject SOURCE
  URI string:///demo/app/Runner.java
                  │
            JavaCompiler
                  │
                  ▼
  JavaFileObject CLASS
  URI mem:///demo/app/Runner.class
                  │
                  ▼
  Map<String, byte[]>: "demo.app.Runner" → bytecode
                  │
                  ▼
       ClassLoader / defineClass
~~~

**A URI does not have to be a path existing on disk.** The URI gives the file object a structured identity and lets compiler and diagnostic operations call **toUri()**, **getName()**, **getKind()**, and file abstraction methods.

## 2. Correctly Understanding Four Commonly Confused Names

Consider the source:

~~~java
package demo.app;

public class Runner {
    public static String value() {
        return "OK";
    }
}
~~~

Names and roles:

| Concept | Example value | Meaning |
| --- | --- | --- |
| Package | **demo.app** | Namespace declared in the source |
| Simple name | **Runner** | Name of the top-level class |
| Binary name | **demo.app.Runner** | Name used by the JVM and `ClassLoader.loadClass` |
| Compatible source file name | **Runner.java** | A public top-level class requires a file with this name |
| In-RAM source URI | **string:///demo/app/Runner.java** | Identifies the `JavaFileObject` holding the source |
| In-RAM output URI | **mem:///demo/app/Runner.class** | Identifies the `JavaFileObject` receiving bytecode |
| Key in output Map | **demo.app.Runner** | Name used to locate the right bytecode during class loading |

Important notes:

- In the source, **package demo.app** and **public class Runner** form the identity **demo.app.Runner**. Set the URI to match the package and class name so the compiler can verify the source unit name.
- **Binary names** of nested classes typically contain a **$** character: for example **demo.app.Outer$Inner**; source code refers to the member using **Outer.Inner**. Do not turn every nested class into a separate SOURCE unit if it is already declared inside `Outer.java`.
- One source file may contain **non-public** top-level classes alongside the public class. The number of **.class** outputs can exceed the number of SOURCE units.
- For sources without a package, the binary name is the simple class name, e.g. **Runner**; however, in real projects you should organize packages explicitly.
- A JPMS **module name** (e.g. **com.example.module**) differs from a Java class binary name. This lesson demonstrates compilation on the classpath/unnamed module; the JPMS section later explains the boundary.

**Rule:** You only need one source entry per **compilation unit**, not one entry per expected **.class** output file.

## 3. JavaFileObject, Kind, and URI Rules

**JavaFileObject** represents a source file or class file that the compiler operates on. **SimpleJavaFileObject** helps implement the minimal behaviors needed for an in-RAM object.

### 3.1. SOURCE: Class Name → URI → String

~~~java
// Illustrative code snippet; see the full runnable program in Section 6.
final class Source extends SimpleJavaFileObject {
    private final String code;

    Source(String binaryName, String code) {
        super(URI.create("string:///" +
                binaryName.replace('.', '/') + Kind.SOURCE.extension),
                Kind.SOURCE);
        this.code = code;
    }

    @Override
    public CharSequence getCharContent(boolean ignoreEncodingErrors) {
        return code;
    }
}
~~~

Key points:

1. **binaryName** is the fully qualified name of the public top-level class or interface, e.g. **demo.api.Message**. Calling **replace('.', '/')** turns the package part into path segments.
2. **Kind.SOURCE.extension** is **.java**. The URI **string:///demo/api/Message.java** is an absolute URI with the **string** scheme; it opens no network connection.
3. **getCharContent(...)** returns the string containing the source directly. The compiler does not need to read a real file; the **ignoreEncodingErrors** parameter has no effect on byte decoding because the source is already a **CharSequence**.
4. When the source comes from **byte[]** or a file, the application must decode it with the proper charset **before** passing the data into this object; **-encoding UTF-8** cannot fix an already misdecoded String.
5. URIs should be valid and stable within a compilation task; avoid generating a random URI on each access to the same source.

This is an **illustrative snippet**; it cannot run standalone because it needs imports and an enclosing program.

### 3.2. CLASS: Class Name → URI → OutputStream

To receive output without writing to disk, create a `JavaFileObject` of kind **CLASS** whose **openOutputStream()** returns a byte stream writing to RAM:

~~~java
// Illustrative code snippet; full definition in Section 6.
final class Bytecode extends SimpleJavaFileObject {
    private final ByteArrayOutputStream content = new ByteArrayOutputStream();

    Bytecode(String binaryName, Kind kind) {
        super(URI.create("mem:///" +
                binaryName.replace('.', '/') + kind.extension), kind);
    }

    @Override
    public OutputStream openOutputStream() {
        return content;
    }

    byte[] getBytes() {
        return content.toByteArray();
    }
}
~~~

- **Kind.CLASS.extension** is **.class**.
- The output URI uses the **mem** scheme to semantically distinguish it from source; this is an application convention, not a requirement to use specifically **string/mem**.
- The output name is supplied by the **compiler** in **getJavaFileForOutput(...)**, and may be an auxiliary or nested class generated from the source; do not assume one source produces only one output.
- Only call **getBytes()** after the compilation task has completed and succeeded; bytes written mid-compilation may be incomplete.

### 3.3. Why Must the URI Shape Match?

The `.java` path component tied to the public class name lets the compiler check compatibility. For example:

~~~text
Registered name: demo.api.Message
Source URI:      string:///demo/api/Message.java
Content:         package demo.api; public interface Message { ... }
Result:          valid
~~~

If the URI were instead **string:///demo/api/Other.java** while the source declared **public interface Message**, `javac` would report that the public interface must be declared in a file named **Message.java**.

Conversely, merely changing the display name without editing the **package** or public class name inside the source will not make the compiler arbitrarily "rename the class." The actual identity of types is always determined by the Java syntax in the source.

For dynamically generated code, define a data structure tightly pairing **binaryName** and **code**, and validate both before adding them to the compilation units list.

### 3.4. Handling URIs When Input Is Untrusted

The **binaryName.replace('.', '/')** pattern is used in examples with **fixed, valid package/class names**. If a system receives names from users or another service, it must validate names against Java identifier rules and allowed constraints before creating a URI:

- Reject strings containing **/**, **\\**, **..**, control characters, or arbitrary schemes to "inject" paths into the URI.
- Do not treat **URI.create(...)** as a Java identifier validator. It only checks URI syntax.
- For Unicode identifiers, perform standard URI encoding rather than assuming raw string concatenation is always valid. **Binary name** and **URI** may have different character representations while still referring to the same logical unit.
- Do not use URIs as a security guarantee: the compiler can process the provided Java code; compiling and running untrusted code requires separate security boundaries.

## 4. Multiple Compilation Units in a Single Task

Consider three units:

~~~text
demo.api.Message               (interface)
         ▲
         │ implements
demo.impl.VietnameseMessage
         ▲
         │ instantiated and called by
demo.app.Main
~~~

If all three **JavaFileObject.Kind.SOURCE** units are in the **same** **compilationUnits** list of one task, the compiler can resolve type relationships among them without creating intermediate libraries on disk.

~~~java
// Illustrative snippet, not a standalone runnable file.
List<JavaFileObject> units = List.of(
        new Source("demo.api.Message", apiSource),
        new Source("demo.impl.VietnameseMessage", providerSource),
        new Source("demo.app.Main", mainSource)
);

Boolean success = compiler.getTask(
        null, fileManager, diagnostics,
        List.of("--release", "17", "-proc:none"),
        null, units).call();
~~~

**getTask(...)** accepts **Iterable<? extends JavaFileObject>**; all elements in the example are SOURCE. **One task** checks and compiles a unified set of sources; the listing order in **List.of(...)** does not need to match import or dependency order across units. However, do not rely on the order in which the compiler emits **.class** files; that order is not a contract.

If split across multiple **getTask(...)** calls:

- The second task must be able to find the classes generated by the first task.
- When the first output resides only in an in-RAM Map, a standard `StandardJavaFileManager` **does not automatically know about** that Map. To perform multi-stage compilation completely in RAM, you must extend the file manager to support lookup/listing of previously compiled classes (e.g., **getJavaFileForInput(...)**, **list(...)**, **inferBinaryName(...)** per contract), or provide suitable artifacts/classpath to the later task.
- Do not expect to reuse **CompilationTask.call()** on the same task; each compilation requires a new task.
- When multi-stage compilation is unnecessary, **putting all dependent sources in the same task** requires less configuration and is easier to verify.

## 5. Capturing Multiple CLASS Files via FileManager

A standard **StandardJavaFileManager** normally writes classes to the filesystem. To change the destination to RAM, use **ForwardingJavaFileManager<StandardJavaFileManager>** and customize only the necessary output path.

~~~java
// Excerpt from the complete example in Section 6.
private static final class MemoryFiles
        extends ForwardingJavaFileManager<StandardJavaFileManager> {
    private final Map<String, Bytecode> classFiles = new LinkedHashMap<>();

    MemoryFiles(StandardJavaFileManager delegate) {
        super(delegate);
    }

    @Override
    public JavaFileObject getJavaFileForOutput(
            Location location, String className, JavaFileObject.Kind kind,
            FileObject sibling) throws IOException {
        if (location == StandardLocation.CLASS_OUTPUT
                && kind == JavaFileObject.Kind.CLASS) {
            Bytecode file = new Bytecode(className, kind);
            classFiles.put(className, file);
            return file;
        }
        return super.getJavaFileForOutput(location, className, kind, sibling);
    }
}
~~~

When the compiler wants to write a class:

1. It calls **getJavaFileForOutput(...)** with **className** determined by the compiler.
2. The FileManager creates a **Bytecode** object with that exact `className`, `kind`, and output URI.
3. It stores the object keyed by binary name in **Map<String, Bytecode>**.
4. The compiler writes the class bytes to the stream returned by **openOutputStream()**.
5. Once the task succeeds, the application extracts **Map<String, byte[]>**; only then does it load classes if needed.

Using a **Map** instead of a single `byte[]` variable is architecturally mandatory for multiple classes: keeping only the last output loses earlier dependent classes.

**CLASS_OUTPUT** must be intercepted at the right location. Other outputs, such as **SOURCE_OUTPUT** generated by annotation processing, have their own lifecycles. This example uses **-proc:none** to skip executing annotation processors during the exercise; if a system uses annotation processing, you must also design file object read/write paths for those related outputs.

## 6. Complete Java 17+ Program: 3 Sources → 3 Classes in RAM

Create **a single file** named **MemoryCompileDemo.java** with the following content. This is a standalone program and does not require creating `.java` files inside the **demo** package. The three units are created from Java text blocks at runtime.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.StandardLocation;
import javax.tools.ToolProvider;

public final class MemoryCompileDemo {
    private static final class Source extends SimpleJavaFileObject {
        private final String code;

        Source(String binaryName, String code) {
            super(URI.create("string:///" +
                    binaryName.replace('.', '/') + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return code;
        }
    }

    private static final class Bytecode extends SimpleJavaFileObject {
        private final ByteArrayOutputStream content = new ByteArrayOutputStream();

        Bytecode(String binaryName, Kind kind) {
            super(URI.create("mem:///" +
                    binaryName.replace('.', '/') + kind.extension), kind);
        }

        @Override
        public OutputStream openOutputStream() {
            return content;
        }

        byte[] getBytes() {
            return content.toByteArray();
        }
    }

    private static final class MemoryFiles
            extends ForwardingJavaFileManager<StandardJavaFileManager> {
        private final Map<String, Bytecode> classFiles = new LinkedHashMap<>();

        MemoryFiles(StandardJavaFileManager delegate) {
            super(delegate);
        }

        @Override
        public JavaFileObject getJavaFileForOutput(
                Location location, String className, JavaFileObject.Kind kind,
                FileObject sibling) throws IOException {
            if (location == StandardLocation.CLASS_OUTPUT
                    && kind == JavaFileObject.Kind.CLASS) {
                Bytecode file = new Bytecode(className, kind);
                classFiles.put(className, file);
                return file;
            }
            return super.getJavaFileForOutput(location, className, kind, sibling);
        }

        Map<String, byte[]> snapshot() {
            Map<String, byte[]> result = new HashMap<>();
            classFiles.forEach((name, file) ->
                    result.put(name, file.getBytes()));
            return Map.copyOf(result);
        }
    }

    private static final class MemoryLoader extends ClassLoader {
        private final Map<String, byte[]> bytecodes;

        MemoryLoader(Map<String, byte[]> bytecodes) {
            super(MemoryCompileDemo.class.getClassLoader());
            this.bytecodes = bytecodes;
        }

        @Override
        protected Class<?> findClass(String binaryName)
                throws ClassNotFoundException {
            byte[] bytes = bytecodes.get(binaryName);
            if (bytes == null) {
                throw new ClassNotFoundException(binaryName);
            }
            return defineClass(binaryName, bytes, 0, bytes.length);
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler is unavailable");
        }

        List<JavaFileObject> units = List.of(
                new Source("demo.api.Message", """
                        package demo.api;
                        public interface Message {
                            String text();
                        }
                        """),
                new Source("demo.impl.VietnameseMessage", """
                        package demo.impl;
                        public class VietnameseMessage implements demo.api.Message {
                            @Override public String text() {
                                return "Xin chào Java";
                            }
                        }
                        """),
                new Source("demo.app.Main", """
                        package demo.app;
                        public class Main {
                            public static String message() {
                                return new demo.impl.VietnameseMessage().text();
                            }
                        }
                        """)
        );

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        Map<String, byte[]> compiled;

        StandardJavaFileManager standard =
                compiler.getStandardFileManager(
                        diagnostics, Locale.ROOT, StandardCharsets.UTF_8);
        try (MemoryFiles files = new MemoryFiles(standard)) {
            Boolean ok = compiler.getTask(
                    null, files, diagnostics,
                    List.of("--release", "17", "-proc:none"),
                    null, units).call();
            if (!Boolean.TRUE.equals(ok)) {
                diagnostics.getDiagnostics().forEach(System.err::println);
                throw new IllegalStateException("Compilation failed");
            }
            compiled = files.snapshot();
        }

        System.out.println(compiled.keySet().stream().sorted().toList());
        Class<?> entry = new MemoryLoader(compiled).loadClass("demo.app.Main");
        System.out.println(entry.getMethod("message").invoke(null));
    }
}
~~~

### 6.1. Run Commands

In the directory containing **MemoryCompileDemo.java**, using JDK 17 or later:

~~~bash
javac -encoding UTF-8 --release 17 MemoryCompileDemo.java
java MemoryCompileDemo
~~~

**Exact stdout:**

~~~text
[demo.api.Message, demo.app.Main, demo.impl.VietnameseMessage]
Xin chào Java
~~~

The program generates **MemoryCompileDemo.class** and the driver's own nested classes on disk due to the initial **javac** command. However, **the three classes `demo.api.Message`, `demo.impl.VietnameseMessage`, and `demo.app.Main`** are compiled only into **byte[] in RAM** by the internal **JavaCompiler.getTask(...)** call; the example does not write them to **demo/**/*.class** files.

**The example was compiled and run successfully on OpenJDK 24.0.2** with the **--release 17** option, producing the exact stdout above.

### 6.2. Why Is the Output Deterministic?

- The three sources use packages and public types matching the **binaryName** passed to the **Source** constructor.
- The **source URI** is built properly with **Kind.SOURCE.extension**, giving the file manager and diagnostics consistent source identity.
- A single **getTask(...)** receives the interface, implementation, and consumer together, avoiding the need to expose bytecode output from an earlier task to the compiler.
- **getJavaFileForOutput(...)** intercepts CLASS writes and stores them under the exact name generated by the compiler.
- **snapshot()** builds a Map of class name → bytecode after the task succeeds.
- **MemoryLoader.findClass(...)** uses **defineClass** to define the compiled names; the parent class loader continues serving JDK classes and the driver itself.
- **sorted()** makes the printed name order deterministic; the actual order in which the compiler emits outputs must not be assumed.
- The Vietnamese output is already in a Java **String/CharSequence**, so it does not depend on byte-to-character decoding of dynamic source files. The outer **javac -encoding UTF-8** command still needs to match how **MemoryCompileDemo.java** is saved.

### 6.3. What Changes When There Are Nested Classes?

Suppose another source contains:

~~~java
package demo.app;

public class Outer {
    public static class Inner {
        public String label() {
            return "inner";
        }
    }
}
~~~

This is **one** source unit with an example URI **string:///demo/app/Outer.java**, yet it normally emits **two** CLASS outputs:

~~~text
demo.app.Outer        → mem:///demo/app/Outer.class
demo.app.Outer$Inner  → mem:///demo/app/Outer$Inner.class
~~~

When loading the nested class by binary name, **ClassLoader.loadClass("demo.app.Outer$Inner")** uses the name containing **$**. The Java syntax in source code to reference it is **Outer.Inner**. If this unit is added to the same task, the output Map must accommodate **both keys**; you cannot assume the number of `.class` files equals the number of SOURCE `JavaFileObject` instances.

## 7. Reliably Managing Multi-Source Sets

When building a real tool (editor, rule compiler, code generator, template runtime), do not store sources as anonymous lists of Strings. A minimal source record needs:

~~~text
SourceUnit {
    binaryName: demo.app.Main
    sourceUri:  string:///demo/app/Main.java
    content:    package demo.app; public class Main { ... }
}
~~~

Validation steps before compiling:

1. **Non-empty and valid name:** determine the binary name of the public top-level type, validate package/name, and construct a compatible URI.
2. **One identity → one source unit:** avoid two objects with different contents sharing the same binary name/URI in the same task. If updates are allowed, specify clearly which revision is compiled and remove old versions before building the list.
3. **Package matches content:** do not blindly trust external metadata outside the source. For untrusted input or high accuracy, you can use a parse/compile step to verify via compiler diagnostics.
4. **Complete source set:** gather all required units and external dependencies for a single compilation pass.
5. **Limits and deterministic ordering:** sort inputs by name when reproducible logs/debugging are needed, but do not rely on input order for type resolution.
6. **Dedicated output Map per task:** do not let failed bytecode or older versions leak into new results.
7. **Publish only successful results:** when **call()** returns false, discard any `byte[]` that may have been partially produced.

Remember that **binary name** is the Java class identity. A file object's URI is an abstract file representation tool, not a "mechanism to rename a class after compilation."

### 7.1. Diagnostics: Locating Errors by Source URI

**DiagnosticCollector<JavaFileObject>** records diagnostics produced by the compiler. A diagnostic may contain:

- **getKind()**: ERROR/WARNING/NOTE or another level.
- **getSource()**: the associated `JavaFileObject`; may be null.
- **getSource().toUri()**: the source URI you assigned, allowing errors to be mapped back to an editor/source item.
- **getLineNumber() / getColumnNumber()**: position in the source content, or **Diagnostic.NOPOS** if unavailable.
- **getMessage(Locale.ROOT)**: error explanation in the corresponding locale.

Illustrative snippet to insert **when the task fails**:

~~~java
for (var diagnostic : diagnostics.getDiagnostics()) {
    String uri = diagnostic.getSource() == null
            ? "<unknown>"
            : diagnostic.getSource().toUri().toString();

    System.err.printf("%s %s at %s:%d:%d: %s%n",
            diagnostic.getKind(),
            uri,
            uri,
            diagnostic.getLineNumber(),
            diagnostic.getColumnNumber(),
            diagnostic.getMessage(Locale.ROOT));
}
~~~

In this example the URI is repeated in the format string to illustrate both source and position; in production, choose a concise log structure containing only needed and security-appropriate info. **This is an illustrative snippet**, not a standalone runnable Java file.

If a source unit has URI **string:///demo/app/Main.java**, diagnostics can trace errors back to that exact entry without relying on physical file paths. Do not hard-code verbatim compiler messages in unit tests: language and phrasing can change across JDKs. Prefer checking **Kind.ERROR**, source identity, and valid positions.

### 7.2. Common Errors Related to Names, URIs, and Output Counts

| Symptom | Typical cause | Fix |
| --- | --- | --- |
| **class X is public, should be declared in a file named X.java** | Source URI ends with a filename different from the public class/interface | Align `binaryName`, package, public type, and `.java` suffix |
| **package ... does not exist** | Missing dependent source in units or missing class/JAR on the task's classpath | Bundle all sources in one task, or supply a path/MemoryFileManager that can read outputs from earlier tasks |
| **cannot find symbol** | Wrong class/interface name, wrong import, unloaded unit, or missing dependency | Check package/type, unit list, compiler diagnostics, and classpath |
| Output Map has only one class | File manager uses a single `byte[]` variable or keys overwrite one another | Use a Map keyed by **className** provided by the compiler |
| Compiler reports success but no **.class** file on disk | File manager intentionally writes outputs to RAM | Inspect the bytecode Map instead of looking on the filesystem |
| Fetching bytecode too early | Reading OutputStream/Map before the task finishes | Wait for **call()** to finish and publish only when true |
| **ClassNotFoundException** when loading | Wrong binary name requested or class missing from Map | Use the exact full name, including **$** for nested classes; verify all outputs |
| **NoClassDefFoundError** when initializing/invoking a class | A dependency of the loaded class cannot be found | Ensure related classes are loaded in the same loader scope or available from parent |
| **IllegalArgumentException** when creating URI | Invalid URI string, characters not encoded per URI rules | Validate names, construct valid URIs, and check results |
| Class collision / wrong version | Multiple bytecode versions with the same name across loaders/classpaths or inconsistent source units | Enforce a single source of truth per binary name and define loader boundaries |
| **ToolProvider.getSystemJavaCompiler() == null** | Runtime lacks an available JDK compiler implementation | Run in a full JDK or a runtime image containing the compiler module |
| Second task cannot see RAM output from first task | File manager intercepts output without providing **CLASS_PATH** input from the Map | Combine into one task, or implement in-memory input supporting API lookup/list |

## 8. Lifecycle, Class Loading, and Known Limitations

### 8.1. Compiling in RAM Does Not Mean Safe Execution

**JavaCompiler** parses and generates bytecode; **ClassLoader.defineClass** defines classes in the JVM. Neither creates a sandbox. Executed code has the permissions of the host process unless proper isolation boundaries exist. Specifically:

- Do not compile and run untrusted user-submitted code directly inside the main JVM.
- **-proc:none** in the example disables annotation processing for the task, limiting one kind of code execution during compilation. It **does not** make the compiled source or resulting bytecode safe.
- For untrusted input, use proper isolation (dedicated process/container, resource/permission limits, library and network restrictions).
- Bound source count, string sizes, CPU, memory, execution time, and bytecode volume per system requirements.

### 8.2. ClassLoader Does Not Replace Bytecode of an Already-Defined Class

Each **defineClass** call binds a class name to a bytecode version within a loader. When you need to recompile and load a new version with the same binary name, do not call **defineClass** a second time for the same name in the same loader, as that can throw **LinkageError**. Design a **new loader per version or bytecode batch** when dynamic loading is needed.

Classes stay alive while references remain to instances, `Class` objects, the loader, or related objects. For clean lifecycles, avoid retaining loaders/bytecode/instances indefinitely, and clean up application resources under an explicit contract. The Java Compiler API does not manage plugin lifecycles automatically.

### 8.3. Library and Module Compatibility

- The example uses the **classpath/unnamed module** with a parent loader providing JDK platform classes. If sources reference external JARs, supply an appropriate classpath to the compiler and make compatible libraries visible to the runtime loader.
- For **named modules (JPMS)**, account for **module-info.java**, **module source path/module path**, module names, and module layers. Do not assume a class's **string:///...** URI is enough for the compiler to understand modules.
- For complex multi-package/multi-module sources or annotation processing, build a more complete FileManager; overriding only **getJavaFileForOutput** is the minimal example for CLASS output.
- Do not accept arbitrary classpath or module path entries from untrusted input that could grant elevated privileges to the compiler/runtime.

### 8.4. Memory Limits and Deployment Considerations

The sample program holds source Strings, **ByteArrayOutputStream** instances, and **byte[]** copies in a Map. In production, enforce explicit limits to avoid retaining too many versions. Depending on the use case, bytecode can be cached keyed by a fingerprint of source and options, and evicted by age or usage. Cache keys must include **all sources, dependencies, compiler options, and target JDK**; keying solely by binary name is insufficient.

If a system does not truly need to execute code inside the same JVM, a separate compiler process with temporary/managed artifacts may be simpler, easier to observe, and easier to isolate. That does not change the fundamentals of class names, URIs, and compilation units in the API.

## 9. Self-Practice Exercises

1. Add a source unit **demo.api.Version** containing a constant and have **demo.impl.VietnameseMessage** use it. Predict the number of class outputs, re-run, and inspect the key list in the Map.
2. Create a source unit **demo.app.Outer** with a nested class **Inner**. Confirm that **MemoryFiles** receives both **Outer** and **Outer$Inner**, even though there is only one corresponding source unit.
3. Intentionally register URI **string:///demo/app/Wrong.java** for a source containing **public class Main**. Observe the diagnostic with its URI/line and fix it by aligning the unit name.
4. Remove unit **demo.api.Message** from the list. Read the compiler diagnostics and explain why **Message** cannot be used without a fallback classpath.
5. Modify **MemoryLoader** to look up bytecode by binary name and create two separate loaders for two compile runs. Compare the **Class** identity of the same class name across the two loaders.
6. Write tests asserting that every output `byte[]` is non-empty, keys are binary names, a task returning false does not publish bytecode, and the program creates the demo classes only in RAM.

## Conclusion

To compile multiple Java sources in memory reliably, preserve this chain of relationships:

**Valid binary name ↔ compatible SOURCE URI ↔ matching package/public type content → complete list of compilationUnits → JavaCompiler.getTask(...).call() → FileManager stores every CLASS output by className → ClassLoader loads bytecode by binary name.**

**The number of source units does not necessarily equal the number of class outputs**; class loading and subsequent compilation tasks must know the exact Map/loader holding the generated classes. Always inspect diagnostics, publish results only after compilation succeeds, and maintain clear security boundaries when running dynamic code.

**Applicable Official References:**

- [JavaCompiler — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html)
- [JavaFileObject — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileObject.html)
- [SimpleJavaFileObject — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html)
- [ForwardingJavaFileManager — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ForwardingJavaFileManager.html)
- [JavaFileManager — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileManager.html)
