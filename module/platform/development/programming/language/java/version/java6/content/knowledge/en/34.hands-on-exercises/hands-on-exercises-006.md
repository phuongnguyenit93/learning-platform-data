# In-Memory Compilation of Generated Code and Positional Error Reporting (Java 17+)

## 1. Practice Goals

When an application generates Java code from templates, data models, DSLs, metadata, or configuration, it does not necessarily have to write every `.java` and `.class` file to disk. The **Java Compiler API** (`javax.tools`) lets you pass **Java source held in a `String`**, capture compiled class outputs as `byte[]` in RAM, and collect compilation errors as `Diagnostic` objects carrying **source, line, column, and character offsets**. This lesson combines all three steps into a compilable, runnable example.

Specific objectives:

1. Create a `JavaFileObject` of kind `SOURCE` from a generated `String`.
2. Obtain a `JavaCompiler` via `ToolProvider.getSystemJavaCompiler()` and create a `CompilationTask` targeting `--release 17`.
3. Write a `ForwardingJavaFileManager` overriding `getJavaFileForOutput` to capture **all class files** into `ByteArrayOutputStream`s instead of the default output directory.
4. Use `DiagnosticCollector<JavaFileObject>`, filter `Diagnostic.Kind.ERROR`, and display accurate source names, 1-based line/column numbers, and 0-based offsets.
5. Understand when `getSource()==null` or `getPosition()==Diagnostic.NOPOS`, avoiding negative array indices.
6. Understand why one source can emit multiple class files, and why a failed compile may still produce **partial outputs** that must never be used.
7. Optionally load generated classes with a `ClassLoader` **when the source is fully trusted and controlled by you**, distinguishing compilation from execution.
8. Manage compiler resources, dependency classpaths, annotation processing, and security boundaries.

**Current knowledge:** these APIs reside in the `java.compiler` module and exist on Java 17, 21, and **Java 25** when the runtime includes a compiler provider (typically `jdk.compiler`). Compiler internal packages, removed APIs, and the historical JavaScript scripting engine are not used. `--release 17` and `-proc:none` are used in the example.

**Important scope note:** "In memory" here refers to **program-generated source and generated class bytes**, not that the Java compiler reads zero files, modules, or JAR dependencies from disk. The main example `InMemoryCompileDemo.java` is still compiled from disk with `javac` like a normal Java program; only `demo.Greeting`/`demo.Greeting$Helper` inside it are compiled and retained purely inside the memory manager.

## 2. Architecture from Java String to Compilation Result

```text
Generated Java String
        |
        v
SourceFile extends SimpleJavaFileObject
  Kind.SOURCE
  URI mem:///demo/Greeting.java
  getCharContent() --> source String
        |
        v
JavaCompiler.getTask(...)
        |
        +---------------------------+
        |                           |
        v                           v
DiagnosticCollector       MemoryManager extends
  ERROR/WARNING/NOTE      ForwardingJavaFileManager
  source URI              CLASS_OUTPUT + Kind.CLASS
  line/column                       |
  position/start/end                v
        |                 ClassFile.openOutputStream()
        |                 ByteArrayOutputStream
        v                           |
Positional error UI                 v
                           Map<String, byte[]>
                           "demo.Greeting"
                           "demo.Greeting$Helper"
                                     |
                        Trusted source only
                                     v
                                ClassLoader
```

There are **two independent result sets**: diagnostics for the user (which may also appear on successful builds) and class bytes (published only if the task succeeds). Never treat `task.call()==false` as "an error without location," and never assume a non-empty bytecode map means compilation succeeded.

### 2.1. Which API Does What?

| API | Role | Notes |
| --- | --- | --- |
| `ToolProvider.getSystemJavaCompiler()` | Locates the runtime's compiler. | May return `null` when no provider is present in the runtime image. |
| `JavaCompiler.getTask(...)` | Creates a compilation task. | `call()` executes it; a task cannot be reused for a second compile. |
| `SimpleJavaFileObject` | Base class for custom source and class file objects. | Source overrides `getCharContent`; class output overrides `openOutputStream`. |
| `JavaFileObject.Kind.SOURCE` | Logical Java source kind. | URI ends with `.java` matching package/binary name. |
| `JavaFileObject.Kind.CLASS` | Compiled class kind. | Output ends with `.class`; binary name may contain `$`. |
| `StandardJavaFileManager` | Standard file manager: classpath, modules, file resources. | Close after the task; may hold caches/file handles. |
| `ForwardingJavaFileManager` | Delegates by default, selectively overrides. | Avoids reimplementing full classpath/module resolution. |
| `StandardLocation.CLASS_OUTPUT` | Logical location for class outputs. | Intercept this location in the memory manager. |
| `DiagnosticCollector` | Collects diagnostics. | `DiagnosticListener` implementation convenient for UI/linting. |
| `Diagnostic` | Kind, source, message, code, line, column, offsets. | Not every diagnostic carries a position. |
| `ClassLoader.defineClass` | Defines a class from bytes when execution is actually needed. | Not a security sandbox. |

`JavaCompiler` lives in `java.compiler`; the JDK compiler implementation/service is normally supplied by `jdk.compiler`. When running on a minimal runtime (such as a `jlink` image stripped of the compiler), detect `null` and report an explicit error.

## 3. Creating a Source JavaFileObject Purely from a String

This is the source class used in the complete program:

```java
static final class SourceFile extends SimpleJavaFileObject {
    private final String text;

    SourceFile(String binaryName, String text) {
        super(URI.create("mem:///" + binaryName.replace('.', '/')
                + Kind.SOURCE.extension), Kind.SOURCE);
        this.text = text;
    }

    @Override
    public CharSequence getCharContent(boolean ignoreEncodingErrors) {
        return text;
    }
}
```

**Snippet**, requires `java.net.URI` and `javax.tools.SimpleJavaFileObject`. For binary name `demo.Greeting`, the URI is `mem:///demo/Greeting.java`. This is a **logical URI**, not a physical `/demo/Greeting.java` file on disk.

Key points:
- `getCharContent` returns the source `CharSequence`, here a Java `String`.
- `ignoreEncodingErrors` relates to decoding bytes from a file object; an in-memory `String` requires no UTF-8 decoding.
- URIs must be distinct across compilation units and match the public top-level class/package.
- Never call `StandardJavaFileManager.getJavaFileObjectsFromFiles` and claim sources are diskless: that API describes real file paths.
- When generating multiple top-level classes, create a list of `SourceFile` instances and pass them to `getTask`.

**Pitfall:** you cannot pass a source `String` directly to `JavaCompiler.getTask` instead of a `JavaFileObject`. The compiler requires sources wrapped in `Iterable<? extends JavaFileObject>`.

## 4. Storing Class Files in RAM

### 4.1. `ClassFile` Backed by `ByteArrayOutputStream`

```java
static final class ClassFile extends SimpleJavaFileObject {
    private final ByteArrayOutputStream bytes = new ByteArrayOutputStream();

    ClassFile(String binaryName, Kind kind) {
        super(URI.create("mem:///" + binaryName.replace('.', '/')
                + kind.extension), kind);
    }

    @Override
    public OutputStream openOutputStream() {
        return bytes;
    }

    byte[] toBytes() {
        return bytes.toByteArray();
    }
}
```

**Snippet**, requires `java.io.ByteArrayOutputStream`/`OutputStream`, `java.net.URI`, and `SimpleJavaFileObject`. When the compiler writes class bytes, it calls `openOutputStream()`. `ByteArrayOutputStream.toByteArray()` returns a safe copy to store in the result.

### 4.2. `MemoryManager` Extending `ForwardingJavaFileManager`

```java
static final class MemoryManager
        extends ForwardingJavaFileManager<StandardJavaFileManager> {
    private final Map<String, ClassFile> compiled = new TreeMap<>();

    MemoryManager(StandardJavaFileManager delegate) {
        super(delegate);
    }

    @Override
    public JavaFileObject getJavaFileForOutput(
            JavaFileManager.Location location,
            String binaryName,
            JavaFileObject.Kind kind,
            FileObject sibling) throws IOException {
        if (location == StandardLocation.CLASS_OUTPUT
                && kind == JavaFileObject.Kind.CLASS) {
            ClassFile file = new ClassFile(binaryName, kind);
            compiled.put(binaryName, file);
            return file;
        }
        return super.getJavaFileForOutput(location, binaryName, kind, sibling);
    }

    Map<String, byte[]> getClassBytes() {
        Map<String, byte[]> result = new TreeMap<>();
        compiled.forEach((name, file) -> result.put(name, file.toBytes()));
        return result;
    }
}
```

**Snippet:** requires `javax.tools.*`, `java.util.Map`/`TreeMap`, and `java.io.IOException`. Use **a map keyed by binary name**, because one source file can produce multiple class outputs such as `Outer`, `Outer$Nested`, or others.

`ForwardingJavaFileManager` delegates unoverridden calls to `StandardJavaFileManager`. This is the right pattern for a baseline implementation, avoiding reimplementing classpath and module lookups. However, it **does not yet** intercept every possible output kind: annotation processors generating source files may use `SOURCE_OUTPUT`, and resource outputs may use `getFileForOutput`. This lesson uses `-proc:none` to disable unintended annotation processors; if processors are enabled, you must extend the manager to keep all outputs in memory.

### 4.3. Why Can Output Bytes Exist Even When a Task Fails?

Compiling multiple source units is a multi-phase pipeline. A compiler may emit some class bytes before detecting an error in another source. Therefore:
- `MemoryManager.getClassBytes()` reflects **bytes written so far**, not a substitute for `CompilationTask.call()`.
- When `call()==false`, **discard all generated classes**; never publish or invoke them.
- Never assume `failed compile ⇒ empty map` is a contract. The specific syntax error in our demo produces an empty map, yet that is merely an observed outcome.

## 5. Collecting Diagnostics and Rendering Locations

### 5.1. `DiagnosticCollector` and `Diagnostic.Kind`

```java
DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();
JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
if (compiler == null) {
    throw new IllegalStateException("JDK compiler provider required");
}
```

**Snippet**; the complete code also closes the manager. `DiagnosticCollector` gathers `Diagnostic<? extends JavaFileObject>` emitted by the compiler. `Diagnostic.Kind` includes:
- `ERROR` — compilation error.
- `WARNING` — warning.
- `MANDATORY_WARNING` — mandatory warning.
- `NOTE` — note.
- `OTHER` — other kind.

Having diagnostics `> 0` **does not mean compilation failed**. A successful compilation task may still emit `WARNING` or `NOTE`. Always check `Boolean.TRUE.equals(task.call())` alongside your warning policy (enable `-Werror` explicitly if warnings should fail the build).

### 5.2. Line, Column, Character Offset: Two Numbering Conventions

| API | Meaning | Convention |
| --- | --- | --- |
| `getSource()` | `JavaFileObject` associated with diagnostic. | May be `null`. |
| `getLineNumber()` | Line number in source. | **1-based**; `NOPOS` if unavailable. |
| `getColumnNumber()` | Column on the line. | **1-based**; `NOPOS` if unavailable. |
| `getPosition()` | Character offset from start of entire source. | **0-based**; `NOPOS` if unavailable. |
| `getStartPosition()` | Start of error span. | 0-based offset; `NOPOS` if unavailable. |
| `getEndPosition()` | End of error span per compiler. | 0-based offset; `NOPOS` if unavailable. |
| `getKind()` | Severity/category. | Use `Diagnostic.Kind` enum. |
| `getCode()` | Compiler diagnostic identifier. | Implementation-dependent, may be `null`. |
| `getMessage(Locale)` | Localized message. | Text may vary by JDK/provider/locale. |

Valid positions per the Javadoc satisfy `start <= position <= end`. `Diagnostic.NOPOS` is the sentinel for **no position available**; never use it as an array index. For global errors, invalid compiler options, or diagnostics not tied to a source file, `getSource()==null` and `NOPOS` line/column are normal.

**Character offsets are not UTF-8 byte offsets.** In Java, `String` uses UTF-16 `char` code units. If source contains emojis, supplementary characters, or tabs, map carefully to visual editor columns. CRLF and newline normalization also affect offsets from the start of the source.

### 5.3. Syntax Error Example

```java
package demo;
public class Broken {
    public int twice() {
        return 1 + ;
    }
}
```

In the program, the line above has exactly **8 spaces** before `return`; `;` is at line 4, column 20. On the verified OpenJDK 24 run, `getPosition()==80`, and start/end are also 80. Never assume all compilers select the exact same token or caret: different compiler providers or JDK releases may report different spans or messages.

**For a UI**, keep the exact original source unchanged when mapping diagnostics:
1. Verify `getSource()` matches the compilation unit being rendered.
2. Verify `line>=1`/`column>=1` and not `NOPOS`.
3. Extract `lines[line-1]`.
4. With ASCII spaces as in this example, place `column-1` spaces before `^`.
5. With tabs/Unicode/graphemes, convert character positions to visual columns instead of naively repeating spaces.
6. Escape source and messages before HTML rendering to prevent XSS.
7. When positions are absent, display a task-level general error.

### 5.4. Never Parse Errors by Message Text

`getMessage(Locale.ENGLISH)` is useful for human display, but wording can change across compilers, JDKs, and locales. `getCode()` is also implementation-dependent. Never write application logic asserting specific English phrases inside messages. In verified stdout, the demo prints `diagnosticMessagePresent=true` instead of asserting brittle message text.

## 6. Complete Java 17+ Program: InMemoryCompileDemo.java

### 6.1. Test Plan

The program runs **two compilation tasks**:
- **Positive:** Java source `demo.Greeting` with a nested helper; the compiler emits **two class binaries** into the map; the loader loads only *code controlled by the demo itself* to invoke `Greeting.hello("Java 17")`.
- **Negative:** `demo.Broken` containing `return 1 + ;`; the compiler returns `false` and emits `Diagnostic.Kind.ERROR` with source URI, line/column, and offsets.

Options used are `List.of("--release","17","-proc:none")` and `Locale.ENGLISH`. `--release` pins Java language/API/bytecode targets, while `-proc:none` disables annotation processing for this test (not a security sandbox). The code uses only the JDK standard library; no Maven/Gradle needed.

### 6.2. Complete Source Code

Save `InMemoryCompileDemo.java` in UTF-8:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.lang.reflect.Method;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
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

public final class InMemoryCompileDemo {

    static final class SourceFile extends SimpleJavaFileObject {
        private final String text;

        SourceFile(String binaryName, String text) {
            super(URI.create("mem:///" + binaryName.replace('.', '/')
                    + Kind.SOURCE.extension), Kind.SOURCE);
            this.text = text;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }
    }

    static final class ClassFile extends SimpleJavaFileObject {
        private final ByteArrayOutputStream bytes = new ByteArrayOutputStream();

        ClassFile(String binaryName, Kind kind) {
            super(URI.create("mem:///" + binaryName.replace('.', '/')
                    + kind.extension), kind);
        }

        @Override
        public OutputStream openOutputStream() {
            return bytes;
        }

        byte[] toBytes() {
            return bytes.toByteArray();
        }
    }

    static final class MemoryManager
            extends ForwardingJavaFileManager<StandardJavaFileManager> {
        private final Map<String, ClassFile> compiled = new TreeMap<>();

        MemoryManager(StandardJavaFileManager delegate) {
            super(delegate);
        }

        @Override
        public JavaFileObject getJavaFileForOutput(
                JavaFileManager.Location location,
                String binaryName,
                JavaFileObject.Kind kind,
                FileObject sibling) throws IOException {
            if (location == StandardLocation.CLASS_OUTPUT
                    && kind == JavaFileObject.Kind.CLASS) {
                ClassFile file = new ClassFile(binaryName, kind);
                compiled.put(binaryName, file);
                return file;
            }
            return super.getJavaFileForOutput(
                    location, binaryName, kind, sibling);
        }

        Map<String, byte[]> getClassBytes() {
            Map<String, byte[]> result = new TreeMap<>();
            compiled.forEach((name, file) -> result.put(name, file.toBytes()));
            return result;
        }
    }

    record CompileResult(boolean success,
            Map<String, byte[]> classes,
            List<Diagnostic<? extends JavaFileObject>> diagnostics) {}

    static CompileResult compile(String binaryName, String text)
            throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "This example requires a full JDK with compiler");
        }
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        try (StandardJavaFileManager standard =
                     compiler.getStandardFileManager(
                         diagnostics, Locale.ENGLISH,
                         StandardCharsets.UTF_8)) {
            MemoryManager manager = new MemoryManager(standard);
            JavaCompiler.CompilationTask task = compiler.getTask(
                    null,
                    manager,
                    diagnostics,
                    List.of("--release", "17", "-proc:none"),
                    null,
                    List.of(new SourceFile(binaryName, text)));
            boolean successful = Boolean.TRUE.equals(task.call());
            return new CompileResult(
                    successful,
                    manager.getClassBytes(),
                    List.copyOf(diagnostics.getDiagnostics()));
        }
    }

    static final class MemoryClassLoader extends ClassLoader {
        private final Map<String, byte[]> binaries;

        MemoryClassLoader(ClassLoader parent, Map<String, byte[]> binaries) {
            super(parent);
            this.binaries = Map.copyOf(binaries);
        }

        @Override
        protected Class<?> findClass(String binaryName)
                throws ClassNotFoundException {
            byte[] code = binaries.get(binaryName);
            if (code == null) {
                throw new ClassNotFoundException(binaryName);
            }
            return defineClass(binaryName, code, 0, code.length);
        }
    }

    static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        String good = "package demo;\n"
                + "public final class Greeting {\n"
                + "  public static String hello(String who) {\n"
                + "    return Helper.message(who);\n"
                + "  }\n"
                + "  private static final class Helper {\n"
                + "    static String message(String name) { return \"Xin chao, \" + name; }\n"
                + "  }\n"
                + "}\n";

        CompileResult ok = compile("demo.Greeting", good);
        check(ok.success(), "good compilation");
        check(ok.classes().keySet().equals(
                java.util.Set.of("demo.Greeting", "demo.Greeting$Helper")),
                "class output capture");
        boolean hasError = ok.diagnostics().stream()
                .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR);
        check(!hasError, "unexpected diagnostic");

        ClassLoader loader = new MemoryClassLoader(
                InMemoryCompileDemo.class.getClassLoader(), ok.classes());
        Class<?> type = Class.forName("demo.Greeting", true, loader);
        Method method = type.getMethod("hello", String.class);
        String greeting = (String) method.invoke(null, "Java 17");
        check(greeting.equals("Xin chao, Java 17"),
                "compiled method response");

        System.out.println("goodSuccess=" + ok.success());
        System.out.println("goodClasses=" + ok.classes().keySet());
        System.out.println("goodClassCount=" + ok.classes().size());
        System.out.println("goodErrorCount=" +
                ok.diagnostics().stream().filter(
                    d -> d.getKind() == Diagnostic.Kind.ERROR).count());
        System.out.println("goodGreeting=" + greeting);

        String bad = "package demo;\n"
                + "public class Broken {\n"
                + "    public int twice() {\n"
                + "        return 1 + ;\n"
                + "    }\n"
                + "}\n";

        CompileResult fail = compile("demo.Broken", bad);
        List<Diagnostic<? extends JavaFileObject>> errors =
                fail.diagnostics().stream().filter(
                    d -> d.getKind() == Diagnostic.Kind.ERROR).toList();
        check(!fail.success(), "invalid source compiled");
        check(errors.size() == 1, "expected 1 syntax diagnostic");
        check(fail.classes().isEmpty(), "bad code created class file");
        Diagnostic<? extends JavaFileObject> error = errors.get(0);

        check(error.getLineNumber() == 4, "error line");
        check(error.getColumnNumber() == 20, "error column");
        check(error.getSource() != null, "source absent");
        check(error.getPosition() >= 0, "offset unavailable");
        check(error.getStartPosition() <= error.getPosition(), "start/position");
        check(error.getEndPosition() >= error.getPosition(), "end/position");
        check(!error.getMessage(Locale.ENGLISH).isBlank(), "message absent");

        String[] badLines = bad.split("\\R", -1);
        String offendingLine = badLines[(int) error.getLineNumber() - 1];
        int caretOffset = (int) error.getColumnNumber() - 1;

        System.out.println("badSuccess=" + fail.success());
        System.out.println("badClassCount=" + fail.classes().size());
        System.out.println("diagnosticCount=" + errors.size());
        System.out.println("diagnosticKind=" + error.getKind());
        System.out.println("diagnosticFile=" + error.getSource().toUri());
        System.out.println("diagnosticLine=" + error.getLineNumber());
        System.out.println("diagnosticColumn=" + error.getColumnNumber());
        System.out.println("diagnosticPosition=" + error.getPosition());
        System.out.println("diagnosticStart=" + error.getStartPosition());
        System.out.println("diagnosticEnd=" + error.getEndPosition());
        System.out.println("sourceLine=" + offendingLine.trim());
        System.out.println("caret=" + " ".repeat(caretOffset) + "^");
        System.out.println("diagnosticMessagePresent=" +
                !error.getMessage(Locale.ENGLISH).isBlank());
    }
}
```

**This is a standalone Java file, not pseudocode.** The helper classes are nested types of `InMemoryCompileDemo`; the `demo.Greeting` source is generated at runtime from a `String`. The unused `ArrayList` import can be removed without affecting compilation.

### 6.3. Compile and Run

```bash
javac --release 17 -encoding UTF-8 InMemoryCompileDemo.java
java InMemoryCompileDemo
```

Compiling `InMemoryCompileDemo.java` to a `.class` file on disk is normal in order to run the demo itself. **Both `.class` files in package `demo` generated at runtime are intercepted by `JavaFileManager` into memory.** A single compilation unit emits two class binaries due to the nested helper.

### 6.4. Verified Actual Stdout

Run on **OpenJDK 24**, compiled with `javac --release 17 -encoding UTF-8`; exact **18 lines of stdout**:

```text
goodSuccess=true
goodClasses=[demo.Greeting, demo.Greeting$Helper]
goodClassCount=2
goodErrorCount=0
goodGreeting=Xin chao, Java 17
badSuccess=false
badClassCount=0
diagnosticCount=1
diagnosticKind=ERROR
diagnosticFile=mem:///demo/Broken.java
diagnosticLine=4
diagnosticColumn=20
diagnosticPosition=80
diagnosticStart=80
diagnosticEnd=80
sourceLine=return 1 + ;
caret=                   ^
diagnosticMessagePresent=true
```

Explanation:
- `goodSuccess=true`, `goodClassCount=2`: the compiler accepted the source `String` and wrote two class files into RAM.
- `goodGreeting=...`: the class loader only runs **source owned by the example**; this is an explicit action and never happens automatically during `task.call()`.
- `badSuccess=false`, `diagnosticCount=1`: invalid source is rejected by the compiler with `ERROR`.
- `diagnosticFile` is the URI of the in-memory `JavaFileObject`.
- `diagnosticLine=4`, `diagnosticColumn=20`: 1-based human-readable position.
- `diagnosticPosition=80`, start/end=80: 0-based character offset in the source `String`.
- `caret=...^` works directly only because the example uses ASCII spaces.
- `diagnosticMessagePresent=true` avoids depending on changeable English error wording.

**Portability:** some compiler/JDK versions may pick slightly different spans or diagnostic counts. Asserting column 20 and `ERROR` count = 1 is intentionally verified for this fixture on the tested compiler; in general-purpose systems, do not require every compiler/JDK to emit identical messages, error codes, or token spans.

## 7. Multiple Compilation Units, Classpath, and Modules

### 7.1. Compiling Multiple Source Files Together

`JavaCompiler.getTask` accepts `Iterable<? extends JavaFileObject>`, not just one source. You can pass:

```java
List<JavaFileObject> units = List.of(
        new SourceFile("demo.Model", modelSource),
        new SourceFile("demo.Mapper", mapperSource),
        new SourceFile("demo.Service", serviceSource));

JavaCompiler.CompilationTask task = compiler.getTask(
        null, manager, diagnostics,
        List.of("--release", "17", "-proc:none"),
        null, units);
boolean success = Boolean.TRUE.equals(task.call());
```

**Non-standalone snippet:** `modelSource`/`mapperSource`/`serviceSource` are pre-built `String`s, and `compiler`/`manager`/`diagnostics` are already initialized. Compiling in one task lets the compiler resolve cross-references between compilation units. `MemoryManager` must store all outputs instead of overwriting the map on the second class.

### 7.2. Dependencies and Compiler Options

- `--release 17` restricts syntax, standard APIs, and classfile target to Java 17.
- `-classpath` supplies classpath dependencies if generated sources reference external libraries outside the JDK.
- `--module-path` supports named modules/JPMS when building a proper module graph.
- `-proc:none` disables annotation processors in the demo.
- `-Xlint` and `-Werror` can enforce explicit warning policies if supported by the compiler.

`--release` does not make classpath dependencies compatible, resolve conflicting external JAR versions, or provide security isolation. Pin compiler options by build environment rather than accepting raw flags from user requests unchecked.

If you later compile **subsequent** source referencing class bytes emitted by an earlier in-memory compile, the demo manager is not enough: you must also implement input lookup in `JavaFileManager` (such as `getJavaFileForInput`, `list`, `inferBinaryName`, `contains`, or appropriate location handling), or export class bytes as controlled dependency artifacts.

### 7.3. Reusing the File Manager

Per the `JavaCompiler` Javadoc, `StandardJavaFileManager` can be reused to leverage JAR/file caches. However, in multi-tenant or concurrent jobs:
- Ensure proper close lifecycles and never share a mutable non-thread-safe manager.
- Isolate diagnostics and output maps per task.
- Define a refresh policy if classpath JARs change.
- Never retain unbounded caches, byte arrays, or class loaders.
- Create a fresh task per compilation; never call `call()` twice on the same `CompilationTask`.

## 8. Annotation Processing and the Two Meanings of "Generated Code"

"Generated code" sometimes refers to source `String`s constructed by the application, and sometimes to **annotation processors** running inside the compiler, such as a `javax.annotation.processing.Processor` generating sources via `Filer`. Both are valid, yet they follow **different pipelines**:

| Scenario | Where is source created? | What does the file manager need? |
| --- | --- | --- |
| Application creates `String` and invokes compiler | Runtime application; passed via `getCharContent`. | `SOURCE` input and `CLASS_OUTPUT` output. |
| Annotation processor emits source in compile rounds | Inside `javac`, processor calls `Filer`. | Must also support `SOURCE_OUTPUT`, generated source/resources, class lookup, and multiple rounds. |

The lesson passes `-proc:none` so unintended annotation processors do not run; thus intercepting only class outputs meets the goal. If processors are enabled, **you cannot guarantee all generated files remain in RAM** with the current manager; you must extend the callbacks/output kinds and test thoroughly.

**Security:** an annotation processor executes inside the compilation process with the process's permissions. If sources or classpaths come from untrusted parties, never load unverified processors or plugins. Turning on `-proc:none` is not a complete sandbox, since the compiler and any class-loaded code have other attack surfaces.

## 9. Managing Diagnostics in a Real UI/Editor

A UI/IDE should never extract line/column numbers by parsing `Diagnostic#getMessage`. Normalize into a DTO:

```text
sourceUri
kind
lineNumber       (1-based or NOPOS)
columnNumber     (1-based or NOPOS)
position         (0-based or NOPOS)
startPosition    (0-based or NOPOS)
endPosition      (0-based or NOPOS)
code             (compiler-specific, may be null)
message          (localized, for display)
```

**This is a schema description**, not a JSON literal. Use only the exact source sent to the compiler when rendering context; a `mem:///...` URI is not an HTTP address you can click or download over the network.

### 9.1. UTF-16, CRLF, Tabs, and Unicode

- Java `String` is indexed by UTF-16 code units; an emoji can occupy two `char`s.
- UTF-8 bytes do not share the same offsets; never index a UTF-8 `byte[]` with `getPosition()`.
- `getColumnNumber` is assigned by the compiler in source coordinates, whereas UIs compute visual columns using tab width and grapheme clusters.
- `\r\n` vs `\n` changes offsets and line counts; do not normalize line endings after compiling and then apply old offsets.
- When highlighting spans, verify the compiler/provider's end-offset convention and bounds-check before calling `substring`.
- On `NOPOS`, treat the diagnostic as global instead of indexing with negative numbers.

### 9.2. Messages and Localization

You can pass `Locale.forLanguageTag("vi-VN")` to `getMessage(...)`, but a compiler provider is **not required** to supply Vietnamese translations; it may return English or version-specific wording. Never treat diagnostic codes or messages as a stable public protocol. For machine-readable classification, prefer `Diagnostic.Kind`, source positions, and your own domain logic.

## 10. ClassLoader Is Not a Sandbox

`MemoryClassLoader` calls `defineClass(binaryName,byte[],...)`. That enables end-to-end testing **on self-authored source**, yet must never be used to execute arbitrary user-submitted Java code:
- Class initialization, static initializers, and invoked methods execute real code.
- That code can read files, access networks, spawn threads, exhaust CPU/heap, load native libraries, etc., with the process's privileges.
- Parent-first delegation can load a same-named class from the parent, causing version conflicts.
- Class unloading depends on garbage collection of the class loader and all references; clearing `byte[]` from a `Map` **does not immediately unload classes from the JVM**.
- Java 17+ provides no general-purpose sandbox via `ClassLoader` or legacy `SecurityManager`.

For untrusted source, **only compile and return diagnostics**, without executing. If execution is mandatory, isolate it at the OS/process/container/VM level with minimal filesystem/network privileges, CPU/memory quotas, timeouts, process termination, and auditing. Never treat an import regex allowlist or `--release` as a security boundary.

### 10.1. Resource Limits

Production services should bound source length, compilation unit count, class output count, concurrent jobs, heap, CPU/wall-clock time, file handles, and cached class TTLs. `CompilationTask.call()` has no safe forced timeout/cancellation contract; if strict deadlines are required on untrusted input, isolate compilation in a killable subprocess.

### 10.2. Closing File Managers and Releasing Buffers

The sample uses:

```java
try (StandardJavaFileManager standard =
        compiler.getStandardFileManager(
            diagnostics, Locale.ENGLISH, StandardCharsets.UTF_8)) {
    MemoryManager manager = new MemoryManager(standard);
    // Create and run task, copy class bytes once task finishes.
}
```

**Snippet:** once the task ends, closing the standard manager avoids leaking JAR handles/caches. In complex systems, ownership and close semantics of the wrapper and delegate must stay consistent; never reuse a closed manager for subsequent tasks.

Class byte arrays and diagnostics should also have bounded lifetimes; do not cache per tenant forever. If compilation only reports errors, drop references to class loaders so GC can reclaim them.

## 11. Common Errors and Diagnostics

| Error / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `getSystemJavaCompiler()==null` | Runtime lacks `jdk.compiler`/provider. | Use a full JDK or custom image containing the compiler. |
| `class ... is public, should be declared in a file named ...` | Mismatched logical URI / binary name. | Match `mem:///demo/Greeting.java` to `demo.Greeting`. |
| `cannot find symbol` | Missing sibling source or dependency. | Add compilation units, classpath, or modulepath. |
| `call()==false` yet no file-bound `ERROR` | Global diagnostic or invalid config/options. | Handle `Kind` and `NOPOS`; do not assume all errors have a file. |
| `getColumnNumber()==NOPOS` | No suitable source position. | Show as general error; do not index lines. |
| Misaligned UI caret on emoji/tabs | Confused byte/char/visual columns. | Map offsets strictly against the compiled source. |
| Only `Greeting.class` captured | Manager stored a single output instead of per-binary-name map. | Map by binary name, preserving nested/synthetic classes. |
| `.class` files still written to disk | Default output manager used or output kinds missed. | Intercept `CLASS_OUTPUT`; check processors/resources. |
| Bytecode present despite failed compile | Partial outputs emitted before error. | Discard when `result=false`; never load. |
| `ClassNotFoundException` on invoke | Class loader cannot find `binaryName` in map. | Check map keys and parent delegation. |
| `NoClassDefFoundError` | Missing nested class or runtime dependency. | Retain all generated binaries and proper classpath. |
| `LinkageError` when recompiling same name | Class identity or loader conflict. | Create a fresh class loader; manage versions. |
| `OutOfMemoryError` after many jobs | Retaining byte arrays/classloaders/diagnostics unboundedly. | Bounded caches, TTLs, quotas. |
| Warnings treated as failures | Counting diagnostics instead of checking `call()`. | Check compiler return value and `Kind`. |
| Different error wording on another machine | Different provider/JDK/locale. | Do not parse message text; write portable tests. |
| Processor writes files outside RAM | `SOURCE_OUTPUT`/resources not intercepted. | Disable processors or build full memory manager. |
| "In-memory compile" still hits disk | Compiler delegates JDK/classpath reads to `StandardJavaFileManager`. | Distinguish in-memory generated I/O from fully diskless runtime. |
| ClassLoader runs dangerous code | Untrusted source executed. | Compile only; if running, isolate at OS level. |

**Quick debug checklist:** verify JDK compiler → source URI/package/public name → compiler options → classpath/modulepath → manager intercepting `CLASS_OUTPUT` → `call()` Boolean → diagnostic kinds/source/positions → discard partial outputs → optional classload/run only for trusted sources.

## 12. Test Matrix

| Case | Input | Expected Verification |
| --- | --- | --- |
| Valid source `String` | `demo.Greeting`. | `call()==true`, class bytes present. |
| Nested helper | `Greeting.Helper`. | `demo.Greeting$Helper` present in `Map`. |
| Trusted execution | Call `hello("Java 17")`. | `Xin chao, Java 17`. |
| Syntax error | `return 1 + ;`. | `ERROR`, source URI, line/column. |
| Semantic error | Reference undeclared variable. | `ERROR`; message varies by provider. |
| Two source files | Model + Mapper. | Cross-unit type resolution succeeds. |
| Warning only | `-Xlint` case. | `Kind.WARNING`; compile can still succeed. |
| `NOPOS` | Diagnostic without source position. | UI does not crash. |
| UTF-16/emoji | Unicode before error. | Caret accounts for code units/visual columns. |
| CRLF | Windows line endings. | Positions match exact source. |
| Multiple outputs | Inner/multiple classes. | Map does not overwrite; all files kept. |
| Partial output failure | One source fails after another. | Zero bytes published. |
| Annotation processor | `-proc:none`. | Processor does not execute. |
| Multi-tenant loads | Two versions of same binary name. | ClassLoader isolation and cache lifecycle. |
| Missing compiler | Custom runtime image. | Clear error message, no `NullPointerException`. |
| Security test | External input / oversized AST. | Resource isolation, no execution. |
| Compatibility | JDK 17/21/25. | APIs work; diagnostic formatting has fallbacks. |

## 13. Extension Exercises

1. **Multiple source files:** Generate `demo.User` and `demo.UserMapper`, pass both to `getTask`, and assert both class outputs exist.
2. **Semantic error:** Use `return unknownValue;` to trigger name-resolution failure. Capture `Kind.ERROR`, line/column/offset without asserting verbatim wording.
3. **Diagnostics DTO:** Map each diagnostic to a record with `sourceUri`, `kind`, `line`, `column`, `start`, `end`, `message`; handle `NOPOS` or render global errors.
4. **Unicode tests:** Insert emojis, tabs, and CRLF before an error position and compare compiler offsets with editor visual columns.
5. **Warning policy:** Enable `-Xlint`, display warnings separately; if fail-on-warning is required, configure `-Werror` after testing with the compiler.
6. **Cache:** Cache outputs keyed by hash of source/options/dependencies with memory bounds and tenant isolation.
7. **Compile only:** Remove `MemoryClassLoader` completely and return diagnostics and artifacts only — suited for a code-validation service.
8. **In-memory dependency:** Extend the manager so the compiler can resolve class bytes from an earlier compile via proper input lookup methods.
9. **JPMS:** Create a module with `requires java.compiler;` and verify the runtime has a compiler provider.
10. **Annotation processing:** Test a trusted processor generating source, implement in-memory `SOURCE_OUTPUT`/resource handling, and observe rounds.
11. **Resource limits:** Run the compiler inside an isolated worker process with memory/time limits and cleanup.
12. **Portability:** Run tests on Java 17, 21, and 25; assert `ERROR`/location semantics rather than hardcoded localized messages.

## 14. FAQ

**1. Can you compile a Java `String` without creating `.java` on disk?** Yes. Use `SimpleJavaFileObject.Kind.SOURCE` and return the `String` from `getCharContent`.

**2. Why is a custom `JavaFileManager` needed?** So `getJavaFileForOutput(CLASS_OUTPUT, ..., Kind.CLASS)` returns an output stream writing bytes into RAM instead of the default disk output.

**3. Is `DiagnosticCollector` alone enough to stop `.class` files from hitting disk?** No; it only receives diagnostics, while `JavaFileManager` controls class output destination.

**4. Does every JRE include `JavaCompiler`?** Not guaranteed. `ToolProvider.getSystemJavaCompiler` can return `null` when the provider is absent; a full JDK is usually needed.

**5. Does `--release 17` make generated source safe to execute?** No. It governs language/API/bytecode compatibility, not sandboxing.

**6. What does `$` in `Greeting$Helper` mean?** It is the binary name of the nested class, which normally produces its own class output.

**7. When compilation fails but the memory manager has bytes, can they be used?** No; those may be partial artifacts. Publish only after a successful task.

**8. Are `getLineNumber`/`getColumnNumber` 0-based or 1-based?** **1-based**; `getPosition` is a **0-based** character offset.

**9. Is `getPosition` a UTF-8 byte count?** No, it is a character offset in the source; Java `String` uses UTF-16 code units.

**10. What should you do when `getSource` is `null` or `NOPOS`?** Display a general diagnostic without computing carets or array slices from negative values.

**11. Can you parse `getMessage(Locale)` verbatim to classify errors?** Unstable; rely on `Diagnostic.Kind` and positions, keeping messages for human reading.

**12. Can you immediately load generated classes upon compile success?** Technically yes, yet **never load untrusted code**. `ClassLoader` is not a security sandbox.

**13. Why does the example pass `-proc:none`?** To avoid running annotation processors; enabling processors requires trust and managing additional file outputs.

**14. Does `JavaCompiler` load bytecode into a `ClassLoader` automatically?** No. Class bytes are file manager outputs; class loading is a separate, optional step.

**15. Why does the compiler still touch disk when sources and class outputs are in RAM?** Because `StandardJavaFileManager` reads JDK modules, classpath entries, and JAR resources.

**16. Are these APIs still supported in Java 25?** Yes, `javax.tools` `JavaCompiler`, `Diagnostic`, and file managers are current documented APIs.

**17. Should one `StandardJavaFileManager` be shared concurrently across threads?** Requires explicit synchronization and lifecycle design; do not assume thread safety across workloads or providers.

**18. Are line/column and spans guaranteed identical across all JDKs?** No. Numbering conventions match, while parser anchor choices, diagnostic counts, and wording can differ.

## 15. Safe Implementation Checklist

- [ ] JDK/compiler provider available; handle `getSystemJavaCompiler()==null` explicitly.
- [ ] Every generated compilation unit has a matching logical URI, package, and public class name.
- [ ] `SourceFile` returns verbatim source from `String` via `getCharContent`.
- [ ] `MemoryManager` intercepts `StandardLocation.CLASS_OUTPUT`/`Kind.CLASS` for all binary names.
- [ ] Byte streams are snapshotted/copied with memory limits.
- [ ] `getTask` receives correct sources, options, file manager, and diagnostic listener.
- [ ] `CompilationTask.call()` is called once and its Boolean success checked before publishing.
- [ ] Diagnostics are collected by `Kind`; handle `null` source and `NOPOS` lines/columns/positions.
- [ ] UI treats lines/columns as 1-based and offsets as 0-based; handles Unicode/CRLF/tabs and HTML escaping.
- [ ] Never depend on implementation-specific messages or codes as a protocol.
- [ ] Pass `-proc:none` if processors are unneeded; if enabled, enforce trust and extend the file manager.
- [ ] Compiler options, classpath, and modulepath are controlled by the system.
- [ ] Never load/run untrusted generated code; use OS-level isolation if execution is required.
- [ ] Enforce quotas, concurrency controls, cancellation strategy, bounded caches, and cleanup.
- [ ] Close file managers properly after compilation, avoiding leaked JAR handles or class loaders.
- [ ] Test on Java 17/21/25 and your actual compiler/runtime provider.

## 16. Official Documentation

- [Java SE 17 — JavaCompiler](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaCompiler.html): `getTask`, `StandardJavaFileManager`, diagnostics.
- [Java SE 25 — JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): current API.
- [Java SE 17 — ToolProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/ToolProvider.html): `getSystemJavaCompiler`.
- [Java SE 17 — SimpleJavaFileObject](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html): in-memory source/output.
- [Java SE 17 — JavaFileObject](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaFileObject.html): source/class file kinds.
- [Java SE 17 — ForwardingJavaFileManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/ForwardingJavaFileManager.html): output interception.
- [Java SE 17 — StandardJavaFileManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/StandardJavaFileManager.html): delegate, resources, lifecycle.
- [Java SE 17 — Diagnostic](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/Diagnostic.html): 1-based lines/columns, 0-based positions, `NOPOS`, messages.
- [Java SE 25 — Diagnostic](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/Diagnostic.html): continuing contract.
- [Java SE 17 — DiagnosticCollector](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/DiagnosticCollector.html): collecting diagnostics.
- [Java SE 17 — JavaFileManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaFileManager.html): standard locations and file abstractions.
- [Java SE 17 — StandardLocation](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/StandardLocation.html): `CLASS_OUTPUT`, `SOURCE_OUTPUT`.
- [Java SE 17 — ClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): defining classes from bytes.
