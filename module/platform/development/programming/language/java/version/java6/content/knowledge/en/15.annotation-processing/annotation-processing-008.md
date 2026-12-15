# Filer and Generating Source, Class, or Resource Files in Java Annotation Processing

`javax.annotation.processing.Filer` is Java's standard API for **creating output files during an annotation processing run**. An annotation processor can use `Filer` to generate `.java` source code, write `.class` bytecode directly, or create resources such as `.txt`, `.json`, and metadata files. Those files are managed by the compiler environment rather than choosing paths arbitrarily and calling `Files.write(...)`.

The API resides in the standard `java.compiler` module, has existed since Java 6, and **remains supported in modern Java**. When learning or building new tools, keep in mind a key `javac` change starting in **JDK 23**: annotation processing no longer runs automatically unless the user explicitly configures or requests it. Accordingly, the example below specifies the processor via `-processor`, compatible with Java 17+.

**Focus of this lesson:** choosing properly among `createSourceFile`, `createClassFile`, and `createResource`; writing and closing outputs properly; managing processing *rounds*; and avoiding duplicate-file `FilerException` errors.

## 1. Role of Filer in Annotation Processing

Typical processing flow:

```text
Source code
    |
    +-- @GenerateGreeting on demo.Demo
    |
    v
javac + annotation processor
    |
    +-- RoundEnvironment: find annotated elements
    |
    +-- ProcessingEnvironment.getFiler()
            |
            +-- createSourceFile("demo.generated.HelloGenerated")
            |         -> .java, compiler processes in next round
            |
            +-- createClassFile("some.package.Type")
            |         -> valid .class, processor writes bytecode itself
            |
            +-- createResource(CLASS_OUTPUT, "demo.generated", "message.txt")
                      -> resource in build output
    |
    v
Compiler compiles original sources + generated sources
    |
    v
Application uses generated classes and resources
```

Involved components:

| Component | Responsibility |
| --- | --- |
| `Processor` / `AbstractProcessor` | Annotation processing logic, invoked by `javac` across rounds. |
| `ProcessingEnvironment` | Provides `Filer`, `Messager`, utilities, and compiler options to the processor. |
| `RoundEnvironment` | Exposes elements to process in the current round, final-round status, and prior-round error status. |
| `Filer` | Creates outputs tracked and managed by the compiler. |
| `JavaFileObject` | Represents a generated Java source or class file; supports `openWriter()` or `openOutputStream()` as appropriate. |
| `FileObject` | Represents an arbitrary resource, such as `message.txt`. |
| `Element` | Source element causing output generation, passed as `originatingElements`. |
| `Messager` | Reports processor errors/warnings to the compiler diagnostics system. |

Obtain `Filer` via `processingEnv.getFiler()` inside an initialized processor—never call `new Filer()`. `Filer` is an interface; output locations, duplicate detection, and file opening are implemented by the compiler/file manager.

## 2. Distinguishing the Three File-Creation Methods

| API | Output | When to Use |
| --- | --- | --- |
| `createSourceFile(name, originatingElements...)` | A `JavaFileObject` for writing **Java source `.java`** | Generate models, adapters, mappers, builders, or Java code for the compiler to compile. |
| `createClassFile(name, originatingElements...)` | A `JavaFileObject` for writing a **class file `.class`** | Processor already produces **valid bytecode** and wants to emit classes directly without a source generator. |
| `createResource(location, pkg, relativeName, originatingElements...)` | A `FileObject` for writing an **arbitrary resource** | Generate data or config files such as `META-INF/services/...` or `message.txt`. |

In addition to the three creation methods, `Filer` offers `getResource(location, pkg, relativeName)` to read an accessible resource from an appropriate location; do not confuse it with writing methods.

### 2.1. `createSourceFile`

Signature:

```java
JavaFileObject createSourceFile(
        CharSequence name, Element... originatingElements) throws IOException;
```

`name` is the canonical/fully qualified name of the type being declared, such as `"demo.generated.HelloGenerated"`, **not** `"demo/generated/HelloGenerated.java"` or a path ending in `.java`. The compiler places the file in the appropriate source-output location. In simple setups without `-s`, `javac` may place generated sources under the class output directory; never hardcode physical paths.

Write the source using `JavaFileObject.openWriter()` inside `try-with-resources` and close immediately. The source must be valid Java and declare a package and class matching the requested name.

```java
JavaFileObject source = filer.createSourceFile(
        "demo.generated.HelloGenerated", annotatedElement);

try (Writer writer = source.openWriter()) {
    writer.write("""
            package demo.generated;
            public final class HelloGenerated {
                private HelloGenerated() {}
                public static String message() {
                    return "Hello from Filer";
                }
            }
            """);
}
```

This is a **code snippet inside a processor**, assuming `filer`, `annotatedElement`, and imports for `JavaFileObject` and `Writer`. The newly created source is examined by the compiler in the **next round**; afterward, when compilation completes, the compiler generates `HelloGenerated.class` from it.

### 2.2. `createClassFile`

Signature:

```java
JavaFileObject createClassFile(
        CharSequence name, Element... originatingElements) throws IOException;
```

`name` is the binary name of the type, such as `"demo.generated.BytecodeType"`, **not** a `.class` file path. The processor must write **valid class-file bytes**:

```java
// Illustrative code snippet inside a processor.
// validClassBytes must be generated beforehand by a valid bytecode generator.
JavaFileObject classFile = filer.createClassFile(
        "demo.generated.BytecodeType", annotatedElement);
try (OutputStream stream = classFile.openOutputStream()) {
    stream.write(validClassBytes);
}
```

This snippet **does not run standalone**: `validClassBytes` must be a `byte[]` holding a class file conforming to the target JVM version/format, and `filer` and `annotatedElement` must be available. Bytes can be produced with a bytecode library (such as ASM or Byte Buddy targeting your Java version) or the **Class-File API `java.lang.classfile` in JDK 24+** when targeting newer toolchains. Never write Java source text to `openOutputStream()` with a `.class` name.

**Rule:** if you simply want to generate a normal Java class, `createSourceFile` is simpler and easier to test. To let the compiler translate `.java` into `.class`, **do not also call `createClassFile` for the same type name**. Attempting to create both a source file and a class file for the same name in one processing run can throw `FilerException`.

### 2.3. `createResource`

Signature:

```java
FileObject createResource(
        JavaFileManager.Location location,
        CharSequence pkg,
        CharSequence relativeName,
        Element... originatingElements) throws IOException;
```

Example writing a resource alongside class files:

```java
FileObject resource = filer.createResource(
        StandardLocation.CLASS_OUTPUT,
        "demo.generated",
        "message.txt",
        annotatedElement);

try (Writer writer = resource.openWriter()) {
    writer.write("resource from Filer\n");
}
```

- `StandardLocation.CLASS_OUTPUT`: writes the resource into the class output area, suitable for resources that must be **packaged into a JAR or loaded at runtime**.
- `StandardLocation.SOURCE_OUTPUT`: suitable for resources placed alongside generated sources, when the toolchain configures that location.
- `pkg` is a package name such as `"demo.generated"`, using `.` rather than `/`. An empty string can be used for the unnamed package when appropriate.
- `relativeName` is a relative path such as `"message.txt"` or `"META-INF/services/com.example.Service"` when `pkg` is empty—**never an absolute path or one containing `..` segments**.
- This resource is not treated as a new source or class for subsequent processing rounds, even if its suffix happens to be `.java` or `.class`.

Never use `createResource` to bypass `createSourceFile` when you expect the compiler to recognize a new Java source. Using the proper creation method keeps compiler output tracking clean.

## 3. Complete Example: One Annotation, Processor Generating Both Java Source and Runtime Resource

This example runs on **JDK 17 or newer**, verified end-to-end on JDK 24. We define `@GenerateGreeting`; when encountered, the processor generates:

- `demo.generated.HelloGenerated.java` — new Java source;
- `demo.generated.HelloGenerated.class` — class file compiled by `javac` **from the new source**;
- `demo/generated/message.txt` — resource written directly via `Filer.createResource`.

`demo.App` invokes the method on the generated class and reads the resource. All files below are self-contained with no frameworks or non-JDK dependencies.

### 3.1. Project Layout

```text
filer-demo/
  src/
    processor/
      example/
        GreetingProcessor.java
    app/
      demo/
        GenerateGreeting.java
        Demo.java
        App.java
  build/                     (created during compilation)
    processor/
    classes/
```

### 3.2. Writing the Processor

**File `src/processor/example/GreetingProcessor.java`**

```java
package example;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.FileObject;
import javax.tools.JavaFileObject;
import javax.tools.StandardLocation;

@SupportedAnnotationTypes("demo.GenerateGreeting")
public final class GreetingProcessor extends AbstractProcessor {
    private boolean generated;

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment roundEnv) {
        if (roundEnv.processingOver() || annotations.isEmpty() || generated) {
            return false;
        }
        TypeElement marker = processingEnv.getElementUtils()
                .getTypeElement("demo.GenerateGreeting");
        if (marker == null) {
            return false;
        }
        var annotated = roundEnv.getElementsAnnotatedWith(marker);
        if (annotated.isEmpty()) {
            return false;
        }
        Element origin = annotated.iterator().next();
        generated = true;
        try {
            JavaFileObject source = processingEnv.getFiler()
                    .createSourceFile("demo.generated.HelloGenerated", origin);
            try (Writer writer = source.openWriter()) {
                writer.write("""
                        package demo.generated;
                        public final class HelloGenerated {
                            private HelloGenerated() {}
                            public static String message() {
                                return "Hello from Filer";
                            }
                        }
                        """);
            }
            FileObject resource = processingEnv.getFiler()
                    .createResource(StandardLocation.CLASS_OUTPUT,
                            "demo.generated", "message.txt", origin);
            try (Writer writer = resource.openWriter()) {
                writer.write("resource from Filer\n");
            }
        } catch (IOException e) {
            processingEnv.getMessager().printMessage(Diagnostic.Kind.ERROR,
                    "Filer failed: " + e.getMessage(), origin);
        }
        return true;
    }
}
```

**How the code works:**

1. `@SupportedAnnotationTypes("demo.GenerateGreeting")` declares the annotation recognized by the processor. The processor does not need to import that annotation class to be compiled before the application.
2. `AbstractProcessor` provides `processingEnv` once initialized by the compiler. `getSupportedSourceVersion()` returns the version supported by the compiler runtime, avoiding hardcoding a low Java release in newer environments.
3. `process(...)` may be called multiple times. `roundEnv.processingOver()` detects the final round, and `generated` prevents the example from generating the same output twice.
4. `getElementsAnnotatedWith(marker)` retrieves elements carrying the annotation. In this example there is only one element (`Demo`); `iterator().next()` supplies the `originatingElement`.
5. `createSourceFile` creates the source class with fully qualified name `demo.generated.HelloGenerated`; `try-with-resources` closes the `Writer` so the compiler sees the complete content.
6. `createResource` creates `message.txt` in `CLASS_OUTPUT`; when packaging a JAR, this resource must be packaged alongside the classes.
7. If creating or writing the file fails, `Messager` emits a compiler `ERROR` attached to `origin`. Merely calling `printStackTrace` or swallowing `IOException` makes build failures hard to diagnose.
8. Returning `true` in the handled branch informs the framework that the processor claimed the annotation, preventing other processors from handling the same annotation in that round.

**Intentional limitation:** this processor targets a **single fixed generated type and resource**. If multiple classes annotated with `@GenerateGreeting` need distinct artifacts, a single fixed output name cannot be shared. Derive names from each element, generate unique outputs, track generated names, and specify accurate originating elements.

### 3.3. Application-Side Annotation

**File `src/app/demo/GenerateGreeting.java`**

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {}
```

`RetentionPolicy.SOURCE` is sufficient for a compile-time task: the compiler sees the annotation for the processor to inspect, while runtime has no need to retain this metadata. Do not switch to runtime retention unless the application needs reflection to read the annotation while running.

### 3.4. Annotated Class

**File `src/app/demo/Demo.java`**

```java
package demo;

@GenerateGreeting
public final class Demo {}
```

The processor locates `Demo` and uses that element as the origin for the generated outputs.

### 3.5. Application Reading Generated Outputs

**File `src/app/demo/App.java`**

```java
package demo;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class App {
    public static void main(String[] args) throws Exception {
        System.out.println(demo.generated.HelloGenerated.message());
        try (InputStream input = App.class.getClassLoader()
                .getResourceAsStream("demo/generated/message.txt")) {
            if (input == null) {
                throw new IllegalStateException("Resource missing");
            }
            System.out.println(new String(input.readAllBytes(),
                    StandardCharsets.UTF_8).trim());
        }
    }
}
```

Even though `HelloGenerated.java` does not exist when application compilation starts, the processor creates it in the first round, and the compiler picks it up in the next round and compiles it alongside the application. That is why `App.java` can reference the newly generated class **within the same `javac` invocation**.

### 3.6. Compiling and Running

Inside `filer-demo`, using Bash (Linux/macOS):

```bash
mkdir -p build/processor build/classes
javac --release 17 -d build/processor src/processor/example/GreetingProcessor.java
javac --release 17 -processorpath build/processor -processor example.GreetingProcessor -d build/classes src/app/demo/GenerateGreeting.java src/app/demo/Demo.java src/app/demo/App.java
java -cp build/classes demo.App
```

On PowerShell (Windows), use the equivalent commands:

```powershell
New-Item -ItemType Directory -Force build/processor,build/classes | Out-Null
javac --release 17 -d build/processor src/processor/example/GreetingProcessor.java
javac --release 17 -processorpath build/processor -processor example.GreetingProcessor -d build/classes src/app/demo/GenerateGreeting.java src/app/demo/Demo.java src/app/demo/App.java
java -cp build/classes demo.App
```

**Stdout of the `java` command — verified on JDK 24:**

```text
Hello from Filer
resource from Filer
```

Inspect the output directory after compilation:

```text
build/
  processor/
    example/GreetingProcessor.class
  classes/
    demo/
      GenerateGreeting.class
      Demo.class
      App.class
      generated/
        HelloGenerated.java
        HelloGenerated.class
        message.txt
```

The exact path of `HelloGenerated.java` may differ when `-s` specifies the generated source output; this test run omitted `-s`, so `javac` placed the generated source under `build/classes`. `HelloGenerated.class` is compiled by the compiler from the `.java` file written by the processor, **not** created via `Filer.createClassFile`.

## 4. Why Must the Processor Be Compiled First?

`javac` must load the **annotation processor class** in order to invoke `process(...)`. If that class exists only as uncompiled source and is absent from the processor path, the compiler has no processor ready to run. Hence the example splits compilation into two steps:

1. `javac --release 17 -d build/processor ...GreetingProcessor.java` builds the processor class.
2. `javac ... -processorpath build/processor -processor example.GreetingProcessor ...` loads that processor, runs processing rounds, and compiles the application.

Starting in **JDK 23**, `javac` does not automatically run annotation processors merely because they happen to be on the classpath without explicit processing configuration. Using `-processor` (while also setting the processor path) as above is controllable and better for security. You can also enable `-proc:full` or configure a project processor path/module path, but **avoid unintentionally executing arbitrary unvetted processors**. `-proc:none` disables processing; `-proc:only` runs processing without performing normal class compilation.

To discover processors via Java SPI instead of an explicit class name, the processor JAR typically includes:

```text
META-INF/services/javax.annotation.processing.Processor
```

containing one line:

```text
example.GreetingProcessor
```

With this mechanism, you still must configure the processor search path and processing on `javac` or in your build tool. A service registration file **does not eliminate the need for explicit configuration on JDK 23+**. The main example uses `-processor` and therefore **does not need** this descriptor.

In Maven/Gradle projects, declare processors in a dedicated **annotation processor dependency** configuration, pinning the toolchain and processor version instead of mixing processor dependencies into the application's runtime dependencies.

## 5. Annotation Processing Occurs Across Multiple Rounds

A processor does not run only once. When it generates source or class files, the compiler feeds those new types into the next processing round.

Example:

```text
Round 1:
  Root elements: Demo (@GenerateGreeting)
  Processor -> HelloGenerated.java + message.txt

Round 2:
  Compiler sees HelloGenerated as a new source
  Processor is called again even if no new @GenerateGreeting exists

Final round:
  roundEnv.processingOver() == true
  No further processing round for newly generated sources/classes
```

### Rules to Remember

- `roundEnv.processingOver()` indicates the final round; **do not generate sources or classes expecting the compiler to process them in a round after the final round**.
- `roundEnv.errorRaised()` reports that an error was emitted in a prior round; this lets processors avoid emitting further invalid outputs.
- A processor may be called in subsequent rounds even when `annotations.isEmpty()`. Never assume `process` runs only when annotations are present.
- If every round creates the same file, the second attempt triggers `FilerException`. The `generated` flag in the example guards the single fixed output case.
- For multi-file code generators, track a distinct set/list of generated output names rather than a single boolean shared across elements.
- Sources and classes created via `createSourceFile` or `createClassFile` are registered appropriately by the processing environment; resources created via `createResource` **do not trigger a processing round simply by having a `.java`-like name**.
- Never replace `Filer` with `Files.writeString(Path.of("build/..."))` when the compiler and build tools need to track processor-generated artifacts.

Each compilation invocation has its own processing lifecycle. Processor state only needs to be managed within that processor session; never rely on static global caches assuming there will never be multiple compilation tasks or class loaders.

## 6. File Creation Rules and `FilerException`

Under the `Filer` contract, **a pathname can be created only once within a single annotation processing run**. This applies both when two processors contend for the same output name and when one processor calls `createSourceFile` repeatedly across rounds.

Common causes of `FilerException`:

1. Calling `createSourceFile("demo.Generated")` twice during a single processing run.
2. Attempting to create both `.java` and `.class` for the **same type name** within the same invocation.
3. Attempting to overwrite a type already supplied among the compilation invocation's input source/class files.
4. Passing an invalid type name or resource path.
5. The target module for the generated file cannot be determined or is not writable when running in a modular environment.

An easily misunderstood detail: `Filer` may overwrite an output **left over from an earlier build** when creating that file *for the first time in a new invocation*, depending on the file manager. This **does not permit a processor to intentionally overwrite developer-maintained sources or files not created by the processor**. Never use `Filer` as a tool to edit user files. Always generate artifacts into build-tool-managed output areas.

### Why Must `Writer`/`OutputStream` Be Closed?

When calling `createSourceFile` or `createResource`, the processor receives a handle for writing content. Failing to close the stream may leave the output incomplete, prevent the compiler from seeing the source in time, or break the build. Use:

```java
try (Writer writer = file.openWriter()) {
    writer.write(content);
}
```

This is an **illustrative snippet**, assuming `file` and `content` already exist in the processor. Never open both `openWriter()` and `openOutputStream()` on the same output, and never open multiple handles to overwrite uncontrollably.

### Report Errors Rather Than Hiding Them

`FilerException` is a subtype of `IOException`. A processor can catch it separately to give a clear diagnostic:

```java
try {
    // createSourceFile or createResource ...
} catch (javax.annotation.processing.FilerException e) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR, "Duplicate generated output: " + e.getMessage());
} catch (IOException e) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR, "I/O generating output: " + e.getMessage());
}
```

This is an **illustrative snippet**, not a standalone method; real code should log contextual filenames, the offending annotation/element, and handle each case properly. Never silently ignore duplicates if they indicate a generator bug: outputs could be missing or corrupt.

## 7. `originatingElements` and Incremental Builds

All three output creation methods accept the varargs parameter `Element... originatingElements`.

```java
JavaFileObject source = filer.createSourceFile(
        "demo.generated.HelloGenerated", origin);
FileObject resource = filer.createResource(
        StandardLocation.CLASS_OUTPUT,
        "demo.generated",
        "message.txt",
        origin);
```

Here `origin` is the `Element` for `demo.Demo` that carried the annotation and **caused the output to be generated**. This metadata helps incremental build systems map which sources correspond to which artifacts, deciding when to rerun processors or clean outputs when inputs change.

- Pass the exact originating element(s), rather than blindly passing unrelated elements.
- Multiple elements may be passed when an aggregated artifact depends on multiple sources; keep build tool incremental-processing limits in mind.
- `originatingElements` is **provenance metadata**, not file contents, filesystem permissions, or an automatic guarantee that every build tool performs incremental builds accurately.
- For outputs generated from a global registry or many inputs, build tool documentation may require classifying the processor as *aggregating* rather than *isolating*; that declaration belongs to the build system, not raw `Filer`.
- Even if a build tool ignores provenance metadata, generated source correctness remains unaffected.

## 8. What Resources Should Be Generated via `createResource`?

In addition to `message.txt`, `createResource` can generate:

| Resource Type | Example | Notes |
| --- | --- | --- |
| Metadata | `META-INF/services/com.example.Service` | Generate only when your tool actually needs a Java SPI descriptor; avoid registering non-existent classes. |
| Configuration | `META-INF/mytool/index.json` | Define format and version compatibility. |
| Schema | `schema/generated.json` | Use valid serialization/escaping; avoid unescaped manual JSON concatenation. |
| Catalog | `generated/known-types.txt` | Avoid content dependent on non-deterministic iteration order. |
| Runtime resource | `demo/generated/message.txt` | Choose `CLASS_OUTPUT` so it can be packaged with class files. |

**Two questions for choosing a location:**

1. Must the resource be loaded at runtime via a class loader? Usually choose `CLASS_OUTPUT`.
2. Is the resource only for source-generation inspection or developers? Consider `SOURCE_OUTPUT` and build tool conventions; keep runtime artifacts distinct from source artifacts.

`createResource` does not generate new types, so naming a resource `"Example.java"` will not cause the compiler to compile it. To create Java sources, call `createSourceFile`; to write valid class files, call `createClassFile`.

Once packaged into a JAR, you can inspect the resource with `jar tf app.jar` or read it via `ClassLoader.getResourceAsStream(...)`. Under JPMS, resources inside modules are also subject to module encapsulation/access rules; the example's classloader lookup illustrates **classpath** behavior only.

## 9. How Do Source Output and Class Output Differ?

- **`SOURCE_OUTPUT`** holds generated Java sources or resources accompanying generated sources; `javac -s <directory>` specifies where annotation-processor-created sources go.
- **`CLASS_OUTPUT`** holds `.class` files and resources that belong alongside compiled classes; `javac -d <directory>` specifies the class output directory.
- In multi-module/JPMS projects, outputs can be organized per module. `Filer` supports module-prefixed type names where appropriate, but **do not force all modules to write arbitrarily into one package/output path**. Review the module-location contract before supporting modular processors.
- Never determine the actual output path by assuming every environment uses `build/classes` or `target/classes`. Let `Filer` and the build tool manage placement.
- Write `createSourceFile` with a valid type name; the compiler manages output paths and rounds.
- Write `createClassFile` with properly formatted bytes; the compiler does not convert Java source text into bytecode merely because the output is a class file.

Example adjusting output directories when running `javac`:

```bash
javac --release 17 -processorpath build/processor -processor example.GreetingProcessor -s build/generated-sources -d build/classes src/app/demo/GenerateGreeting.java src/app/demo/Demo.java src/app/demo/App.java
```

**This command requires creating `build/generated-sources` beforehand** (or ensuring the toolchain creates it) and having the compiled processor class from Section 3. With `-s`, `HelloGenerated.java` lands in `build/generated-sources/demo/generated/`, while `HelloGenerated.class` and `message.txt` remain under `CLASS_OUTPUT`.

## 10. Safety and Reliability in Code Generation

An annotation processor **is executable code running during the build**. Never treat processors from untrusted dependencies as "read-only data." Follow these practices:

1. Configure only **vetted processors** in the compiler/build tool; keep processor dependencies separate from runtime dependencies.
2. Pass `-processor` or explicit processor paths/module paths; starting in JDK 23+, `javac` does not run processors automatically without processing configuration.
3. Write outputs only to `Filer`-managed locations; **never modify** user-authored code, local configs, or files outside build outputs.
4. Generate valid type and resource names; if names derive from annotation parameters, validate and sanitize them before creating files.
5. Properly escape Java literals, Unicode, JSON, XML, or other generated formats. Use tested builders/templates instead of ad-hoc string concatenation.
6. Keep codegen **deterministic**: identical inputs and configuration should yield identical outputs. Never embed timestamps, locale-dependent formatting, hash iteration order, or randomness into files needlessly.
7. Report invalid annotation elements via `Messager` so developers can fix them promptly; never swallow exceptions.
8. Test with **clean builds**, **incremental builds**, and multiple rounds; verify stale outputs do not persist when annotations are removed.
9. Close file handles, bound generated source/resource volume, and avoid infinite recursion generating new annotated types every round.
10. Verify generated code compiles under the exact target Java release/toolchain, not just that the processor itself compiles.

## 11. Common Mistakes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `javac` skips processor on JDK 23+ | Missing explicit annotation processing configuration. | Pass `-processor` with processor path as shown, or configure the build tool properly. |
| `Annotation processor not found` | Processor class not compiled, wrong `-processor` name, or missing processor path. | Verify `GreetingProcessor.class` and `-processorpath`. |
| `FilerException: Attempt to recreate a file` | Created the same file name across rounds/processors, or collided with an input type. | Ensure unique output names; track state to avoid recreating in one invocation. |
| `cannot find symbol: HelloGenerated` | Processor did not run, generated source was not closed, or wrong package/name. | Check rounds, `Messager` logs, source output, and `javac` flags. |
| `resource missing` at runtime | Resource not packaged into class output/JAR or wrong lookup path. | Inspect `CLASS_OUTPUT`, `jar tf`, and classpath/module resource accessibility. |
| `.java` exists but `.class` is missing | Generated Java source is invalid or compilation failed. | Read compiler diagnostics; emit valid package, class name, and Java syntax. |
| Corrupt `.class` file | Called `createClassFile` but wrote source text or wrong bytecode version/format. | Emit bytes via a target-compatible classfile API/library; test with `javap` and the JVM. |
| `createResource` rejected | Invalid relative name, unwritable output location, or duplicate file. | Use valid `relativeName`, standard location, and create once. |
| Incremental build fails to update output | Missing/wrong originating elements or non-deterministic generator. | Pass the triggering `Element`; configure build tool and test incremental runs. |
| Two processors generate the same metadata | Both write the same pathname, causing `FilerException`. | Coordinate resource ownership or use build-tool-managed merging. |
| Processor tries to create files in final round | No subsequent round remains to process new sources. | Generate early while input annotations are processed; guard with `processingOver()`. |
| Code generator alters user files | Called `Files.write` arbitrarily outside output folders. | Use `Filer`; never overwrite files not owned by the generator. |

## 12. Extension Exercises

**Exercise A — change resource contents.** In the Section 3 processor, change `writer.write("resource from Filer\n")` to different text, clean outputs, and recompile. Predict stdout from `App`; explain why the runtime reads the resource from `CLASS_OUTPUT`.

**Exercise B — per-element source generation.** Instead of a single `HelloGenerated`, annotate two classes and generate a unique type name derived from `Element.getSimpleName()`. Pass each class as `originatingElements` for its corresponding output. Write a test compiling both in one task and verify no `FilerException` occurs.

**Exercise C — observe duplicate-output errors.** Remove the `generated` guard and intentionally recreate the same source/resource across rounds. Observe the compiler diagnostics (do not ship that behavior to production), then restore the guard. Never edit user source files to "work around" duplicates.

**Exercise D — separate output roots.** Add `-s build/generated-sources` and verify that the `.java` source goes to the new directory while `.class` and the resource go to class output. Package a JAR and inspect the resource using `jar tf`.

**Exercise E — processor does not auto-run.** On JDK 23+, try compiling without explicit processing configuration and compare with `-processor`. Focus on policy and safety rather than assuming an annotation's presence in source causes the compiler to run codegen automatically.

## 13. Knowledge Check Questions

**Question 1.** When creating Java source `demo.generated.HelloGenerated`, can you call `createSourceFile("demo/generated/HelloGenerated.java")`?

**Answer:** No, that violates the naming contract. `createSourceFile` expects a canonical fully qualified type name, so use `"demo.generated.HelloGenerated"`; the compiler determines the `.java` file path.

**Question 2.** Why did the example not call `createClassFile` to produce `HelloGenerated.class`?

**Answer:** `createSourceFile` generated `HelloGenerated.java`, and the compiler automatically compiles that generated source into a class file. `createClassFile` is only for cases where the processor already produces valid bytecode directly.

**Question 3.** Does calling `createResource(CLASS_OUTPUT, "demo.generated", "message.txt")` trigger another processing round?

**Answer:** Not on account of the resource. Regular resources are not registered as new sources or classes for annotation analysis; only new sources or classes created via `Filer` participate in subsequent rounds.

**Question 4.** What does `FilerException` typically indicate?

**Answer:** Usually an attempt to recreate a pathname or type already created within the same annotation processing invocation, or an invalid name/output. Investigate the collision or invalid input instead of swallowing the exception.

**Question 5.** Why should you pass `originatingElements`?

**Answer:** To associate the output with the element(s) that triggered it, supplying dependency metadata to incremental build systems; it does not by itself guarantee every build tool exploits that metadata.

**Question 6.** Why must processors be declared explicitly on JDK 23+?

**Answer:** Because `javac` no longer runs annotation processors by default merely because they appear on the classpath without explicit processing configuration. Configure `-processor`, processor path/module path, or the appropriate `-proc` mode.

## 14. Official Documentation and Further Study

- [Filer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Filer.html): rules for creating sources, classes, and resources, duplicate restrictions, and `originatingElements`.
- [FilerException — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/FilerException.html): exception for file generation violations.
- [AbstractProcessor — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): base class for custom processors.
- [RoundEnvironment — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): rounds and element annotations.
- [ProcessingEnvironment — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html): obtaining `Filer`, `Messager`, and `Elements`/`Types` utilities.
- [The javac Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-processor`, `--processor-path`, `-proc`, `-s`, and `-d`.
- [JDK 23 Release Notes — annotation processing default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): requirement for explicit annotation processing configuration.

**Remember:** `Filer` is the compiler-managed gateway for creating artifacts during annotation processing. Use **`createSourceFile`** when generating Java source for `javac` to compile, **`createClassFile`** when you genuinely have valid bytecode, and **`createResource`** to write non-type data. Attach accurate originating elements, avoid duplicate creation within a run, handle rounds and `FilerException`, and configure processors explicitly on modern JDKs.
