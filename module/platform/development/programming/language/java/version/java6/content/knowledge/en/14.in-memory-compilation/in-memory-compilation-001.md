# SimpleJavaFileObject and Representing Java Source Code as a String

## Learning Objectives

After this lesson, you will be able to:

- Understand why `javax.tools.JavaFileObject` can represent Java source code stored in a `String`, without needing a `.java` file on disk.
- Write a class extending `SimpleJavaFileObject`, choose the right `JavaFileObject.Kind.SOURCE`, construct a valid virtual URI, and override `getCharContent(boolean)`.
- Pass multiple in-memory sources to `JavaCompiler.getTask(...)`, receive errors via `DiagnosticCollector`, and understand the meaning of virtual paths in diagnostics.
- Distinguish **in-memory source** from **in-memory `.class` bytecode**: using `StringSource` alone does not automatically move output to RAM.
- Know the new `SimpleJavaFileObject.forSource(...)` option for JDK 23+, alongside the subclass approach that works from JDK 17, and recognize common issues regarding class names, classpath, memory, and security.

This knowledge is **supported in modern Java**. The main hands-on example uses JDK 17+ and standard APIs; syntax available only from JDK 23 onward is labeled separately.

## 1. The Problem: `javac` Needs a "Source File" When the Source Is Only a String

A Java code editor, automated grader, or code generation tool may hold the content a user just typed as:

```java
String code = """
        package demo;
        public class Greeter {
            public static String message() {
                return "Hello";
            }
        }
        """;
```

We want to ask the compiler: "Is this code valid? If so, compile it to bytecode." If we were forced to create a physical file for every check, the application would also have to manage paths, temporary files, disk writes/deletes, and concurrent compilations.

The Compiler API in the JDK uses the `JavaFileObject` abstraction for a **compilation unit**. An implementation can read source code from disk, from a string, from a database, or from another source. The compiler interacts with the `JavaFileObject` contract instead of assuming where the source code must reside.

`SimpleJavaFileObject` is a base class that helps create custom `JavaFileObject` implementations without rewriting every method of the interface.

```text
String containing Java code
   |
   v
StringSource extends SimpleJavaFileObject
   |  toUri()       -> string:///demo/Greeter.java
   |  getKind()     -> SOURCE
   |  getCharContent(...) -> String content
   v
JavaCompiler.getTask(..., List.of(source))
   |
   | task.call()
   v
Java compiler  ------> Diagnostic if code is invalid
   |
   +---------------> .class according to file manager / output options
```

Key point: **The virtual URI is used to identify the source**; it does not mean the compiler downloads Java code over HTTP or actually reads that path from disk.

## 2. `JavaFileObject`, `SimpleJavaFileObject`, and `Kind.SOURCE`

Three related concepts:

| Component | Meaning |
| --- | --- |
| `FileObject` | Contract for an abstract file object: URI, name, character or stream reading, etc. |
| `JavaFileObject` | Extends `FileObject` with Java file type (`Kind`), class name information, and related metadata. |
| `SimpleJavaFileObject` | Base class implementing default `JavaFileObject` behavior, allowing you to override only the methods actually needed. |

For Java source code stored in a string, we typically need:

1. **`URI`** representing the virtual source file name, such as `string:///demo/Greeter.java`.
2. **`Kind.SOURCE`** marking this as a unit containing Java source, not bytecode.
3. **`getCharContent(boolean ignoreEncodingErrors)`** returning the Java content as a `CharSequence`, usually a `String`.

Some values of `JavaFileObject.Kind`:

| Kind | Used for | Typical extension |
| --- | --- | --- |
| `SOURCE` | Java source | `.java` |
| `CLASS` | Java bytecode | `.class` |
| `HTML` | HTML documentation | `.html` |
| `OTHER` | Other file object types | No fixed suffix |

The compiler accepts **compilation units of type `SOURCE`**. Passing a `Kind.CLASS` object instead of source into the compilation units list of `getTask(...)` violates the contract, even if the object contains characters that look like Java.

### Why Not Use `SimpleJavaFileObject` Directly Instead of Overriding?

The base class constructor takes a `URI` and a `Kind`. However, the default implementation of `getCharContent(...)` **throws `UnsupportedOperationException`**; an object with only a URI and Kind does not automatically have source content.

When `getCharContent(...)` is overridden, the compiler can retrieve characters directly from the string. The base class's default `openReader(...)` relies on `getCharContent(...)`, so in the basic case you do not need to write a custom `Reader`. Methods using binary streams may still be unsupported unless overridden accordingly.

## 3. Writing the `StringSource` Class: Four Key Design Lines

Here is the core part that turns a string into source code understood by the compiler:

```java
import java.net.URI;
import java.util.Objects;
import javax.tools.SimpleJavaFileObject;

public final class StringSource extends SimpleJavaFileObject {
    private final String code;

    public StringSource(String binaryName, String code) {
        super(URI.create("string:///" +
                binaryName.replace('.', '/') + Kind.SOURCE.extension),
                Kind.SOURCE);
        this.code = Objects.requireNonNull(code);
    }

    @Override
    public CharSequence getCharContent(boolean ignoreEncodingErrors) {
        return code;
    }
}
```

**Trial run note:** This is a **standalone class** that can be saved as `StringSource.java` when used with the compiler. In the complete runnable example below, a similar class is nested inside `StringSourceDemo` so it is easy to compile a single file.

Explanation:

- `StringSource extends SimpleJavaFileObject`: inherits a basic implementation of `JavaFileObject`.
- `String binaryName`: the fully qualified Java name of the source class, e.g. `demo.Greeter`. In multi-unit scenarios, each unit needs a corresponding name and its own content.
- `binaryName.replace('.', '/')`: turns `demo.Greeter` into the path `demo/Greeter`; `Kind.SOURCE.extension` appends `.java` cleanly via the API.
- `URI.create("string:///" + ...)`: creates a virtual identifier with **scheme `string`** and absolute path `/demo/Greeter.java`. This is only an identifier, not a path that needs to exist.
- `Kind.SOURCE`: explicitly states that this object represents source code.
- `code` is an immutable `String`; the compiler reads the same content throughout the compilation pass.
- `getCharContent(...)`: returns the source to the compiler. Because the content is already a character string in the JVM, the `ignoreEncodingErrors` parameter does not affect byte decoding in this example.

If `StringSource` is used to represent source code that is not on disk, do not add logic to create a `File` or `Path` for the virtual URI. Creating real files is a separate responsibility if the application needs to export source for storage.

## 4. Java Name, Package, and Virtual URI Must Match

Given the source:

```java
package demo;
public class Greeter {
    public static String message() { return "Hello"; }
}
```

Use:

```java
JavaFileObject source = new StringSource(
        "demo.Greeter",
        "package demo; public class Greeter {" +
        " public static String message() { return \"Hello\"; } }");
```

Then `source.toUri()` is `string:///demo/Greeter.java`.

| Item | Valid value in the example |
| --- | --- |
| Package in `code` | `demo` |
| Public top-level class in `code` | `Greeter` |
| Fully qualified name when creating `StringSource` | `demo.Greeter` |
| Source URI | `string:///demo/Greeter.java` |
| Kind | `JavaFileObject.Kind.SOURCE` |
| Typical output (if `-d out`) | `out/demo/Greeter.class` |

For a class in the **default package**, the name is `Greeter` and the corresponding URI is `string:///Greeter.java`.

Why does consistency matter? The compiler uses the source unit name and URI for class name compatibility checks, error messages, and in some situations finding or compiling dependencies. If the package or public class does not match, you may get an error like "public class ... should be declared in a file named ..." or have trouble locating a dependent type. **Do not create an arbitrary URI like `string:///Snippet.txt` for a Java compilation unit containing a public class `Greeter`.**

Do not concatenate unchecked input strings directly into a URI if the input may contain special characters or invalid paths. Applications accepting source from outside should normalize/validate the class name, package name, and source before creating the virtual identifier.

## 5. Complete Java 17+ Example: Compiling a String Without Creating a `.java` File

The following example runs on **JDK 17+ with `jdk.compiler`**. It creates one valid source and one intentionally syntax-broken source, invokes the compiler with `getTask(...).call()`, checks that the `.class` file is written, and reads diagnostics. There is no real `Greeter.java` or `Broken.java` on disk.

Create **`StringSourceDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class StringSourceDemo {
    static final class StringSource extends SimpleJavaFileObject {
        private final String code;

        StringSource(String binaryName, String code) {
            super(URI.create("string:///" +
                    binaryName.replace('.', '/') + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.code = Objects.requireNonNull(code);
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return code;
        }
    }

    static boolean compile(
            JavaCompiler compiler,
            StandardJavaFileManager manager,
            DiagnosticCollector<JavaFileObject> diagnostics,
            Path target,
            JavaFileObject unit) {
        List<String> options = List.of(
                "--release", "17", "-proc:none", "-d", target.toString());
        return Boolean.TRUE.equals(compiler.getTask(
                null, manager, diagnostics, options, null, List.of(unit)).call());
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler is unavailable");
        }

        Path target = Files.createTempDirectory("java-string-source-");
        try (StandardJavaFileManager manager = compiler.getStandardFileManager(
                null, Locale.ROOT, StandardCharsets.UTF_8)) {

            JavaFileObject valid = new StringSource("demo.Greeter",
                    "package demo; public class Greeter {" +
                    " public static String message() { return \"Hello\"; } }");
            var validDiagnostics = new DiagnosticCollector<JavaFileObject>();
            System.out.println("Source URI: " + valid.toUri());
            System.out.println("Valid source: " +
                    compile(compiler, manager, validDiagnostics, target, valid));
            System.out.println("Class file exists: " +
                    Files.exists(target.resolve("demo/Greeter.class")));
            System.out.println("Valid errors: " +
                    validDiagnostics.getDiagnostics().stream()
                            .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                            .count());

            JavaFileObject invalid = new StringSource("demo.Broken",
                    "package demo; public class Broken { int value = ; }");
            var invalidDiagnostics = new DiagnosticCollector<JavaFileObject>();
            System.out.println("Invalid source: " +
                    compile(compiler, manager, invalidDiagnostics, target, invalid));
            System.out.println("Invalid has error: " +
                    invalidDiagnostics.getDiagnostics().stream()
                            .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR));
        } finally {
            try (var tree = Files.walk(target)) {
                for (Path path : tree.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
```

### Compile and Run

From the directory containing `StringSourceDemo.java`:

```bash
javac StringSourceDemo.java
java StringSourceDemo
```

Verified output on **JDK 24**:

```text
Source URI: string:///demo/Greeter.java
Valid source: true
Class file exists: true
Valid errors: 0
Invalid source: false
Invalid has error: true
```

### Reading the Output Step by Step

1. `Source URI` prints the virtual source identifier; **no `demo/Greeter.java` file exists on disk**.
2. `Valid source: true` means the compilation task for `demo.Greeter` succeeded.
3. `Class file exists: true` proves that the standard file manager **wrote `demo/Greeter.class` into the temporary directory**. The source is in a string, but the output is still a physical file.
4. `Valid errors: 0` shows there were no `ERROR`-kind diagnostics in the successful compilation.
5. `Invalid source: false` because the `Broken` source intentionally has a syntactically invalid `int value = ;` expression.
6. `Invalid has error: true` confirms the compiler emitted `Diagnostic.Kind.ERROR`; checking by `Kind` avoids depending on the exact wording or language of the message.

The program cleans up the temporary directory contents using `Files.walk(...)` in `finally`. In production, you can keep the output if it is an artifact to be published, but you must actively manage output naming and lifecycle.

### Why Use Each API?

- `ToolProvider.getSystemJavaCompiler()` obtains the system compiler, which can be `null` if the runtime does not include a suitable compiler.
- `getStandardFileManager(..., Locale.ROOT, StandardCharsets.UTF_8)` prepares a file manager for normal file input/output; the example uses `try-with-resources` to close it.
- `DiagnosticCollector<JavaFileObject>` collects errors and warnings in structured form for the application to display or analyze.
- `getTask(null, manager, diagnostics, options, null, List.of(unit))` describes **a single compilation pass** with one source unit stored in a string.
- `call()` **actually executes the compiler**; `Boolean.TRUE.equals(...)` interprets the result as a boolean.
- `--release 17` constrains the target language, APIs, and bytecode to Java 17 when supported by the compiler; `-proc:none` disables annotation processing in the example; `-d` sets the output directory.

In practice, a file manager can be reused across multiple **sequential** compilations to avoid unnecessary reinitialization. However, each pass should have its own collector/task identity, and you must not share one file manager concurrently without verifying thread safety support.

## 6. Multiple Source Units: Do Not Merge All Public Classes into One String

A `getTask(...)` call accepts `Iterable<? extends JavaFileObject> compilationUnits`, so you can pass multiple file objects, each with its own binary name and content:

```java
// Snippet inside a method that already has compiler, manager, and target.
JavaFileObject api = new StringSource(
        "sample.api.Converter",
        "package sample.api; public interface Converter {" +
        " String convert(String value); }");

JavaFileObject impl = new StringSource(
        "sample.impl.UpperConverter",
        "package sample.impl; public class UpperConverter" +
        " implements sample.api.Converter {" +
        " public String convert(String value) { return value.toUpperCase(); } }");

var messages = new DiagnosticCollector<JavaFileObject>();
boolean success = Boolean.TRUE.equals(
        compiler.getTask(
                null,
                manager,
                messages,
                List.of("--release", "17", "-proc:none",
                        "-d", target.toString()),
                null,
                List.of(api, impl))
        .call());
```

This is an **additional snippet**, reusing the `StringSource` class already explained; it is not a standalone `main` program. It illustrates that the compiler can process interrelated sources simultaneously in **a single compilation task**, instead of writing `.java` files and compiling each class separately.

Do not take a string containing multiple differently named `public class` declarations and assign an arbitrary `URI`: Java's filename and public top-level type rules still apply. A compilation unit may contain non-public top-level types according to Java semantics, but must obey naming and source structure requirements.

## 7. Virtual URIs Help Report Errors to the Right Open Document

When the compiler emits diagnostics, `Diagnostic<? extends JavaFileObject>` usually contains the source accessible via `getSource()`. With `StringSource`, that is the object carrying the URI we assigned.

Example error handling inside a method that already has `DiagnosticCollector<JavaFileObject> messages`:

```java
for (Diagnostic<? extends JavaFileObject> diagnostic
        : messages.getDiagnostics()) {
    if (diagnostic.getKind() != Diagnostic.Kind.ERROR) {
        continue;
    }

    JavaFileObject source = diagnostic.getSource();
    String sourceId = source == null
            ? "<unknown>"
            : source.toUri().toString();

    System.out.printf(
            "%s:%d:%d: %s%n",
            sourceId,
            diagnostic.getLineNumber(),
            diagnostic.getColumnNumber(),
            diagnostic.getMessage(Locale.ROOT));
}
```

This is an **illustrative snippet to place inside a method**; to use it, include the required imports such as `javax.tools.Diagnostic`, `javax.tools.JavaFileObject`, and `java.util.Locale`.

An IDE or grading tool can map `string:///demo/Greeter.java` to the corresponding source tab, then use the line and column to highlight the error location. `getLineNumber()` and `getColumnNumber()` can return `Diagnostic.NOPOS` when the compiler has no coordinates; `getSource()` can also be `null`. These cases must be handled.

**Do not treat verbatim error messages as a stable protocol:** wording and details may differ across JDK versions or compilers. Use `getKind()`, source, and position for structured handling; `getMessage(Locale)` is the human-readable description.

Because the URI is only a virtual name, you do not need to and should not try `Files.readString(Path.of(source.toUri()))` for the `string` scheme. To read the source back, call `getCharContent(...)` or use internal memory managed by the application.

## 8. "In-Memory Source" Does Not Mean "Fully In-Memory Compilation"

This is the most important distinction in this topic.

| Approach | Where is `.java` source stored? | Where is `.class` bytecode stored? | Components needing customization |
| --- | --- | --- | --- |
| Regular file compilation | Disk | Disk | Use standard file manager |
| **Source string + standard file manager** | **RAM as `String`** | Usually **disk** when `-d` is configured | `StringSource` / `SimpleJavaFileObject` for input |
| Source string + custom output file manager | **RAM** | **RAM** (e.g. `byte[]`) | Source `JavaFileObject` **and** output `JavaFileManager` |
| Source string + RAM output + class loader | **RAM** | **RAM** | Add custom class loading mechanism if execution is actually needed |

`SimpleJavaFileObject` used for source only performs the job of "feeding source code from a `String` to the compiler." It **does not promise** that the output stays in memory. The full example in Section 5 proves this difference with `Files.exists(...Greeter.class)`.

If you need to capture bytecode `byte[]` directly without creating `.class` files, you can:

1. Use `ForwardingJavaFileManager<StandardJavaFileManager>` to wrap the standard file manager.
2. Override `getJavaFileForOutput(...)` and return a `JavaFileObject` of kind `Kind.CLASS`.
3. On that output object, override `openOutputStream()` to write into a `ByteArrayOutputStream`.
4. Store the bytes keyed by the **class binary name** in a map managed by the application; handle inner/anonymous classes as well when they appear.
5. If you need to run the generated class, create a class loader with an appropriate policy to `defineClass` from that bytecode. This step is independent of JSR 199.

You do not need to implement an output manager if the problem only requires validating source code syntax, saving compiled results to files, or producing standard build artifacts.

## 9. Modern Shortcut: `SimpleJavaFileObject.forSource(...)` on JDK 23+

**Starting in Java 23**, `SimpleJavaFileObject` includes a static factory method:

```java
JavaFileObject source = SimpleJavaFileObject.forSource(
        URI.create("string:///demo/Greeter.java"),
        "package demo; public class Greeter {}");
```

This is a **JDK 23+ specific API snippet**, omitted from the Java 17 example above. To use it, import `java.net.URI`, `javax.tools.JavaFileObject`, and `javax.tools.SimpleJavaFileObject`.

This factory creates a `Kind.SOURCE` `JavaFileObject` with the `URI` and `String` content you provide. It solves the common case of representing source code as a string **without writing a custom subclass just to override `getCharContent(...)`**.

Comparison:

| Criterion | Custom `StringSource extends SimpleJavaFileObject` | `SimpleJavaFileObject.forSource(...)` |
| --- | --- | --- |
| Goal | Represent source code as `JavaFileObject` | Same goal |
| JDK | Runs on JDK 17+ and earlier JDKs with `SimpleJavaFileObject` | **JDK 23+ only** |
| How content is supplied | Override `getCharContent(...)` | Pass `String content` to the factory |
| Additional customization | Can override extra methods when truly needed | Suitable for simple string sources |
| Automatically writes `.class` to memory? | No | No |

Both approaches remain **valid today**. If running on JDK 23+ and you only need a string-backed source, `forSource(...)` is concise and idiomatic for the newer API. If the application maintains a Java 17/21 baseline or needs custom behavior, subclassing `SimpleJavaFileObject` remains the right approach as documented by the Java Compiler API.

**Do not use `forSource(...)` in code that must compile on JDK 17/21:** the method does not exist in those releases, so compilation will fail.

## 10. Character Encoding, Immutability, and Data Lifecycle

### 10.1. Why Does `getCharContent(boolean)` Almost Always Return the `String` Directly?

A `String` is already a Java character sequence. When the compiler retrieves `CharSequence`, there is no step decoding bytes from a source file; the `ignoreEncodingErrors` parameter in this method does not force you to simulate UTF-8 errors if you never received raw bytes.

If the source comes from an uploaded file or network stream, **the bytes -> String conversion step** happens before creating `StringSource`. At that step, the application must explicitly choose the charset and handle invalid encodings. Decoding bytes wrongly into a String and then handing it to the compiler cannot be fixed solely inside `getCharContent(...)`.

### 10.2. Do Not Mutate the Source During Compilation

By keeping `private final String code`, a compilation unit reads the exact same content across calls to `getCharContent(...)` by the compiler. Do not use a shared `StringBuilder` that could be modified from another thread to return a `CharSequence`: changing content mid-compilation produces hard-to-reproduce errors.

If a user edits a document in an IDE, create a new `StringSource` for the new snapshot. A compilation task operates on a fixed set of source snapshots; do not rely on "updating the inner String" mid-compilation.

### 10.3. A URI Is Not File Access Permission

`string:///demo/Greeter.java` does not grant filesystem permissions. This URI is primarily an identifier and naming hint used in diagnostics and class name matching. If an application has multiple tabs/documents with the same class name, it must manage mapping per request or context; do not assume URIs are globally unique across the system.

### 10.4. Managing Memory Limits

Using strings avoids temporary source files, but the compiler still consumes memory for parse trees, symbol tables, and bytecode. Many large sources, high concurrency, or retaining `DiagnosticCollector`/`JavaFileObject` instances too long can put pressure on the heap. Limit source size, number of compilation units, and concurrency according to product requirements.

## 11. Integration Design for Long-Term Maintainability

One way to structure this in a backend or IDE:

```text
CompileRequest
  - sourceUnits: [{binaryName, content}]
  - targetRelease: 17
  - dependencies: list of approved classpath/module-path entries

CompileService
  - verify runtime compiler availability
  - create JavaFileObject from each source String
  - select file manager, output, and options
  - invoke compilation task
  - normalize diagnostics

CompileResult
  - success
  - diagnostics: [{sourceId, line, column, kind, message}]
  - artifacts or output location info
```

This is an **illustrative application design**, not built-in classes in the Java Compiler API.

A single compilation pass can include multiple source units; pass a `List<JavaFileObject>` to one task when they must be checked together. Do not use a single virtual URI like "Source.java" for every file and expect diagnostics to pinpoint which document failed.

Across multiple sessions, each request should have its own source names and output, its own collector, and clear file manager lifecycle management. If sources depend on external libraries, configure `--class-path`/`--module-path` instead of assuming the compiler always sees every dependency running inside the service host.

When using the Java Module System, the API lives in the standard module `java.compiler`, while the system compiler is usually provided by `jdk.compiler`. A named-module application may need `requires java.compiler;`; a trimmed runtime image might lack the compiler, in which case `ToolProvider.getSystemJavaCompiler()` returns `null`.

## 12. Security When Accepting User-Supplied Source

**Compiling does not automatically run `main()`**, but that does not mean compiling arbitrary code can be treated as completely safe.

- `-proc:none` in the example intentionally disables unnecessary annotation processing. If arbitrary annotation processors/plugins are enabled, code can **execute during compilation**.
- Huge or crafted source code can consume excessive CPU, RAM, or disk space. Enforce resource and request rate limits.
- Do not accept arbitrary compiler options, processor paths, classpaths, or output paths from users and pass them straight into a task in a privileged environment.
- If you need to **execute** user-provided bytecode, use an isolated process/container with appropriate permissions and limits. **Loading arbitrary classes into the server JVM** just because compilation succeeded is a risky design.
- Use isolated temporary output per request and delete it within the proper ownership scope. If one thread writes output files colliding with another thread, results and diagnostics become unreliable.
- Choose `--release` compatible with the deployed JDK compiler. Do not confuse compiling for target Java 17 with the host runtime actually running Java 17.

`SimpleJavaFileObject` helps represent input; it **does not provide a sandbox** and is not responsible for protecting the runtime.

## 13. Common Errors and Fixes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `getCharContent(...)` throws `UnsupportedOperationException` | Created `SimpleJavaFileObject` without overriding source content. | Subclass and override `getCharContent(...)`, or on JDK 23+ use `forSource(...)`. |
| Compiler reports wrong file/class name | `.java` URI does not match the public top-level type. | Set matching binary name, package, URI, and `Kind.SOURCE`. |
| `getTask(...)` rejects compilation units | Passed `Kind.CLASS`/another kind in the source list. | Every unit representing Java source must have `Kind.SOURCE`. |
| Compiler cannot find source dependencies | Missing classpath/module path or compilation units. | Pass all required sources and appropriate `--class-path`/`--module-path`. |
| `getSystemJavaCompiler()` is `null` | Runtime image lacks the compiler. | Use a JDK image containing `jdk.compiler` or deploy an appropriate compiler. |
| Code compiles, but `Greeter.class` is not at the expected disk path | File manager/output options differ from expectations. | Check `-d` and output location; output may be in RAM if using a custom file manager. |
| Assumed `StringSource` guarantees output is in RAM | Only replaced the **Java source input**. | Add a custom output file manager if you need `byte[]` in memory. |
| Diagnostic points to the wrong source tab | Reused identical URIs or assigned source IDs inconsistently. | Assign URI/identity based on full name and request context. |
| `forSource(...)` fails to compile on JDK 17/21 | This API was added in JDK 23. | Use the subclass approach as in the main example on JDK 17/21. |
| Results depend on message language | Parsed `getMessage()` text for a specific locale. | Prefer `Kind`, source, and line/column; treat message as descriptive text. |

## 14. Self-Check Questions

**Question 1.** `SimpleJavaFileObject` already has a constructor taking a URI and `Kind.SOURCE`. Is that enough for the compiler to read a String source?

**Answer:** No. With a custom subclass, you must override `getCharContent(...)` to return the content. The base class's default implementation throws `UnsupportedOperationException`.

**Question 2.** Does creating `new StringSource("demo.Greeter", code)` create a `demo/Greeter.java` file in the project directory?

**Answer:** No. `string:///demo/Greeter.java` is a virtual identifier URI. The source resides in the `String` variable returned by `getCharContent(...)`.

**Question 3.** If compilation succeeds, does that mean `.class` is also in RAM?

**Answer:** No. You must check the `JavaFileManager` and output options. The standard file manager with `-d` writes `.class` files to a directory; keeping classes in RAM requires a custom output file manager.

**Question 4.** When does compilation actually happen?

**Answer:** `compiler.getTask(...)` creates the `CompilationTask`; calling `task.call()` actually runs the task.

**Question 5.** Why should the URI and package/public class be consistent?

**Answer:** The compiler uses the compilation unit name to check file/class naming rules and support diagnostics. Inconsistency can cause errors or mis-map errors back to source documents.

**Question 6.** To create a `JavaFileObject` from a `String` on JDK 24 without subclassing, what should you use?

**Answer:** `SimpleJavaFileObject.forSource(URI, String)`, added in JDK 23. If the code must run on JDK 17/21, use the `StringSource` class as in the hands-on lesson.

## Applicable Official Documentation

- [Java SE 26 — `SimpleJavaFileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html): constructor, `getCharContent(...)`, `isNameCompatible(...)`, and `forSource(...)` (since Java 23).
- [Java SE 26 — `JavaCompiler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaCompiler.html): official example representing source in a String, `getTask(...)`, diagnostics, and file manager.
- [Java SE 26 — `JavaFileObject`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/JavaFileObject.html): `Kind` contract and compilation unit abstraction.
- [Java SE 26 — `ToolProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ToolProvider.html): system compiler lookup.
- [Java SE 26 — `ForwardingJavaFileManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/tools/ForwardingJavaFileManager.html): foundation for extending the output manager when bytecode needs to be stored in RAM.

**Key takeaway:** When Java code exists only in a string, turn it into a `JavaFileObject` of kind `SOURCE` with a virtual URI and `getCharContent(...)`. `SimpleJavaFileObject` is the clean, current base class; `forSource(...)` is the shortcut from JDK 23 onward. For **fully in-RAM compilation**, you must also control **where the compiler writes `.class` files**, because in-memory source **does not automatically mean in-memory output**.
