# JSR 269 and Compile-Time Code Generation and Validation

## 1. What Is JSR 269 and What Problem Does It Solve?

**JSR 269 (Pluggable Annotation Processing API)** is the standard Java SE mechanism that enables compiler tools to invoke **annotation processors** to inspect a source code model, validate rules, and generate additional source, class, or resource files directly during compilation. This API continues to be used in modern Java, even when the topic label in the learning path is Java 6.

Two core use cases:

- **Code generation:** From a class annotated with `@GenerateGreeting("Xin chao")`, a processor generates `GreeterGenerated.java` containing a `message()` method. The Java compiler proceeds to compile the new file into `GreeterGenerated.class` in the same compilation invocation.
- **Compile-time validation:** If an annotation value is blank, the processor emits `Diagnostic.Kind.ERROR`, causing compilation to fail with a message attached to the invalid declaration. Errors are caught during the build instead of waiting until runtime.

The primary APIs remain in the Java SE–supported `javax` namespace:

| Package | Key Types | Role |
| --- | --- | --- |
| `javax.annotation.processing` | `Processor`, `AbstractProcessor`, `ProcessingEnvironment`, `RoundEnvironment`, `Filer`, `Messager` | Processor protocol, multiple processing rounds, file generation, and diagnostic reporting. |
| `javax.lang.model.element` | `Element`, `TypeElement`, `ExecutableElement`, `VariableElement`, `ElementKind` | Represent class, method, and field declarations in source code. |
| `javax.lang.model.type` | `TypeMirror` | Represent Java types, including classes currently being compiled. |
| `javax.lang.model.util` | `Elements`, `Types` | Look up elements, compare types, and check type relationships. |
| `javax.tools` | `JavaFileObject`, `Diagnostic`, `JavaCompiler` | File abstractions and compiler integration. |

**Note:** Java SE uses `javax.annotation.processing`, not `jakarta.annotation.processing`. Do not rename the JSR 269 namespace simply because some Jakarta EE libraries migrated to `jakarta.*`.

This lesson uses **Java 17+**, provides a runnable program, explains processing rounds, processor implementation, file generation, and error reporting, along with configuration matching `javac` changes introduced in JDK 23.

## 2. Where Does Annotation Processing Fit in Compilation?

```text
Initial .java
 └─ Greeter.java: @GenerateGreeting("Xin chao")
             │
             ▼
        javac / compiler
             │
             ├─ parse declarations, build Element / TypeMirror
             └─ select and invoke GreetingProcessor.process(...)
                    │
                    ├─ validate annotation data
                    │     └─ invalid -> Messager ERROR -> compilation fails
                    │
                    └─ valid -> Filer.createSourceFile(...)
                                   └─ GreeterGenerated.java
                                         │
                                         ▼
                                  next processing round
                                         │
                                         ▼
                                 compile original source
                                 and generated source
                                         │
                                         ▼
                                      .class
```

A processor does not need to launch the application, does not execute `main()`, and does not use runtime reflection to inspect uncompiled classes. It reads the **compile-time model** provided by the compiler.

### Distinguishing Four Commonly Confused Activities

1. **Annotation metadata:** `@interface` defines data attached to code; an annotation itself does not generate files or report errors.
2. **JSR 269 processor:** Java code selected and executed by the compiler tool during compilation; it can generate *new files* and emit diagnostics.
3. **Runtime reflection:** Reads annotations after a class has been loaded, and can only see annotations with an appropriate retention such as `RUNTIME`.
4. **AST/bytecode rewriting:** Modifies the structure of existing source or bytecode using compiler extensions or bytecode tools; this is not a standard capability of `Filer`/JSR 269.

Under its public contract, JSR 269 **does not allow a processor to arbitrarily modify existing source files**. A portable code generator should generate new classes, adapters, mappers, validators, or resources through `Filer`.

## 3. Current JDK Policy: Annotation Processing Must Be Configured Explicitly

Starting in **JDK 23**, `javac` no longer runs all processors on the classpath by default just because they happen to be present without explicit annotation processing configuration. This mechanism helps reduce accidental processor execution during builds. Explicit configuration options include:

- `-processor demo.processor.GreetingProcessor`: specifies a concrete processor class.
- `--processor-path path` (or `-processorpath path`): specifies where to locate processors.
- `--processor-module-path path`: specifies where to locate processors deployed as JPMS modules.
- `-proc:full`: requires annotation processing followed by compilation; `-proc:only`: runs processing only; `-proc:none`: disables processing.

Reliable example compatible with JDK 17+:

```bash
javac --release 17 -cp build/processor \
  --processor-path build/processor \
  -processor demo.processor.GreetingProcessor \
  -s build/generated -d build/classes \
  app/demo/app/Greeter.java app/demo/app/Main.java
```

`-processor` eliminates reliance on auto-discovery ordering and rules. `--processor-path` holds the processor classes and their dependencies. `-cp` lets application sources see the annotation API. `-s` specifies the output directory for generated sources, and `-d` specifies the output directory for compiled classes.

For build tools such as Gradle or Maven, you must intentionally configure the processor dependency/path and processor selection. Do not rely on implicit classpath scanning from legacy workflows prior to JDK 23.

## 4. Key Components of the API

### 4.1. `Processor` and `AbstractProcessor`

`Processor` is the interface defining the lifecycle: the framework instantiates the processor, calls `init(ProcessingEnvironment)`, inspects the metadata supported by the processor, and calls `process(Set<? extends TypeElement>, RoundEnvironment)`. `AbstractProcessor` is the convenience base class that should be used for typical processors.

```java
@SupportedAnnotationTypes("demo.api.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GreetingProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {
        // Inspect annotated elements, validate, and generate files.
        return true;
    }
}
```

This snippet is a **processor skeleton**; the example in Section 6 provides full imports and implementation.

`@SupportedAnnotationTypes` declares the **fully qualified name** of the annotation to be processed. `@SupportedSourceVersion(RELEASE_17)` matches the example's `--release 17` compilation target. If a project supports other Java language versions, you must review the source version declared by the processor; do not inadvertently use syntax newer than the target.

Returning `true` from `process(...)` means the processor **claims** the requested annotation types so that other processors are not subsequently asked to process those same types during processor discovery. `true` **does not mean the overall compilation succeeded**; a `Messager.ERROR` diagnostic will still fail the compilation.

### 4.2. `ProcessingEnvironment`

`AbstractProcessor` holds `protected processingEnv` after `init(...)`. From it you invoke:

| API | Purpose |
| --- | --- |
| `processingEnv.getFiler()` | Create new source, class, or resource files. |
| `processingEnv.getMessager()` | Emit errors, warnings, or notes attached to source elements. |
| `processingEnv.getElementUtils()` | Look up packages, types, symbols, and element metadata. |
| `processingEnv.getTypeUtils()` | Compare types, check assignability, and compute erasure on `TypeMirror`. |
| `processingEnv.getOptions()` | Read options passed via `-Akey=value`. |
| `processingEnv.getSourceVersion()` | Inspect the source version of the processing environment. |

### 4.3. `RoundEnvironment`

`roundEnv.getElementsAnnotatedWith(GenerateGreeting.class)` returns the elements bearing the target annotation in the current round. `roundEnv.getRootElements()` returns the root elements included in that round. `processingOver()` signals the **final round**; `errorRaised()` indicates an error raised in the previous round according to the API contract.

A processor may be invoked **multiple times in a single `javac` invocation**; therefore, code must not assume `process` runs only once.

### 4.4. `Element` and `TypeMirror` Instead of Reflection

Example:

```java
if (element.getKind() == ElementKind.CLASS) {
    TypeElement type = (TypeElement) element;
    String simpleName = type.getSimpleName().toString();
    String pkg = processingEnv.getElementUtils()
            .getPackageOf(type).getQualifiedName().toString();
}
```

This is an **illustrative snippet inside a processor**; `element` is already obtained from `RoundEnvironment`. `TypeElement` is not `Class<?>`, because a class currently being compiled may not yet have bytecode to load.

To inspect fields or methods, iterate over `type.getEnclosedElements()`, classify by `ElementKind`, and cast to `VariableElement` or `ExecutableElement`. For Java types and generics, use `TypeMirror` and `Types`. Avoid comparing types via `toString()` or calling `Class.forName` on user source classes.

## 5. Processing Rounds and File Generation Rules

Annotation processing executes in **rounds**:

1. **Initial round:** the compiler analyzes the input sources, finds annotations, and invokes matching processors.
2. **Processor generates source:** for example, `Filer.createSourceFile("demo.app.GreeterGenerated", origin)`; the processor writes the content and closes the `Writer`.
3. **Subsequent round:** generated sources participate in further analysis; processors may be invoked again. New annotations in generated sources can be processed in later rounds.
4. **Final round:** `roundEnv.processingOver() == true`; the processor may summarize or finalize diagnostics, but should not generate new files.
5. **Compilation:** unless `-proc:only` is specified and no errors occurred, the compiler produces class files from both original and generated sources.

Handling the final round in code:

```java
@Override
public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment roundEnv) {

    if (roundEnv.processingOver()) {
        return true;
    }
    for (Element e :
            roundEnv.getElementsAnnotatedWith(GenerateGreeting.class)) {
        // Generate new source from actual elements in the current round.
    }
    return true;
}
```

Do not call `createSourceFile` unconditionally in every round. `Filer` detects attempts to create the **same output path/name** multiple times within a single compilation invocation and may throw `FilerException`.

### Why Must You Use `Filer` and Close the `Writer`?

`Filer` registers outputs with the compiler so generated sources can be processed in the next round. If processor code writes files directly into `src/main/java` using `Files.writeString`, the compiler and build tools will not necessarily track those files as valid generated sources, and you risk accidentally modifying developer-authored code.

`Filer` supports:

- `createSourceFile(name, originatingElements...)`: a new Java source file.
- `createClassFile(name, originatingElements...)`: a new class file.
- `createResource(location, pkg, relativeName, originatingElements...)`: other resource files.
- `getResource(location, pkg, relativeName)`: read a resource from an appropriate location.

**Originating elements** record the relationship between original sources and outputs, which helps build tools and incremental compilation. `createSourceFile` takes a **fully qualified name**, such as `demo.app.GreeterGenerated`, not a file path like `demo/app/GreeterGenerated.java`.

`Filer` is not designed to overwrite original source files or recreate the same generated file multiple times. If two annotations require generating the same binary name, report an error or use non-colliding names rather than swallowing `FilerException`.

## 6. Runnable Example: Generating Source and Validating Annotations in JDK 17+

The example consists of four initial Java files: an annotation, a processor, an annotated class, and a main class. It generates `GreeterGenerated.java`, compiles that class, and runs `message()`. The processor also validates invalid input.

### 6.1. Directory Structure

```text
jsr269-demo/
├── src/
│   └── demo/
│       ├── api/
│       │   └── GenerateGreeting.java
│       └── processor/
│           └── GreetingProcessor.java
├── app/
│   └── demo/
│       └── app/
│           ├── Greeter.java
│           └── Main.java
├── bad/
│   └── demo/
│       └── app/
│           └── Bad.java
└── build/
    ├── processor/       # annotation and processor classes
    ├── classes/         # application class files
    └── generated/       # Java sources created by Filer
```

### 6.2. `src/demo/api/GenerateGreeting.java`

```java
package demo.api;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {
    String value();
}
```

`@Target(TYPE)` allows the annotation on corresponding type declarations; the processor adds a further check requiring it **to be a class**. `@Retention(SOURCE)` is appropriate because the annotation only needs to be read at compile time, with no runtime reflection required. `value()` enables the syntax `@GenerateGreeting("Xin chao")`.

### 6.3. `src/demo/processor/GreetingProcessor.java`

```java
package demo.processor;

import demo.api.GenerateGreeting;
import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.api.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GreetingProcessor extends AbstractProcessor {
    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment roundEnv) {
        if (roundEnv.processingOver()) {
            return true;
        }
        for (Element element :
                roundEnv.getElementsAnnotatedWith(GenerateGreeting.class)) {
            if (element.getKind() != ElementKind.CLASS) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateGreeting requires a class", element);
                continue;
            }
            TypeElement type = (TypeElement) element;
            String value = type.getAnnotation(GenerateGreeting.class).value();
            if (value.isBlank()) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Greeting text must not be blank", element);
                continue;
            }

            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String simpleName = type.getSimpleName() + "Generated";
            String binaryName = pkg.isEmpty()
                    ? simpleName : pkg + "." + simpleName;

            try {
                JavaFileObject output = processingEnv.getFiler()
                        .createSourceFile(binaryName, type);
                try (Writer writer = output.openWriter()) {
                    if (!pkg.isEmpty()) {
                        writer.write("package " + pkg + ";\n");
                    }
                    writer.write("public final class " + simpleName + " {\n");
                    writer.write("  private " + simpleName + "() {}\n");
                    writer.write("  public static String message() {\n");
                    writer.write("    return \"" + escape(value) + "\";\n");
                    writer.write("  }\n}\n");
                }
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Cannot create " + binaryName + ": " + e.getMessage(),
                        element);
            }
        }
        return true;
    }

    private static String escape(String value) {
        return value.replace("\\", "\\\\")
                    .replace("\"", "\\\"")
                    .replace("\n", "\\n")
                    .replace("\r", "\\r")
                    .replace("\t", "\\t");
    }
}
```

**Processing flow breakdown:**

1. `@SupportedAnnotationTypes` registers the exact fully qualified annotation name; `@SupportedSourceVersion(RELEASE_17)` is consistent with `--release 17`.
2. `getElementsAnnotatedWith` finds annotated elements in each round.
3. `ElementKind.CLASS` rejects interfaces and invalid declaration kinds; `value.isBlank()` rejects empty or whitespace-only strings.
4. `Messager.printMessage(ERROR, ..., element)` emits a compiler diagnostic at the location the user can fix.
5. `getPackageOf` and `getSimpleName` construct `demo.app.GreeterGenerated`; `Filer.createSourceFile` creates the new file linked to originating element `type`.
6. `try (Writer ...)` ensures the generated file is closed so the compiler can process it in subsequent rounds.
7. `return true` claims the annotation type; emitting `ERROR` still causes the entire compilation to fail.

`escape` in this example handles backslashes, quotes, newlines, carriage returns, and tabs. For a production code generator accepting arbitrary input, a more general Java string literal encoder (covering all control characters and special Unicode cases) should be used and tested separately.

The demo's naming rule targets **non-colliding top-level class names**. For nested classes, overloaded names, and shared outputs, a unique naming policy is needed; the current processor will report an error if `Filer` rejects duplicate output.

### 6.4. `app/demo/app/Greeter.java`

```java
package demo.app;
import demo.api.GenerateGreeting;

@GenerateGreeting("Xin chao")
public final class Greeter {}
```

### 6.5. `app/demo/app/Main.java`

```java
package demo.app;

public final class Main {
    public static void main(String[] args) {
        System.out.println(GreeterGenerated.message());
    }
}
```

Even though `GreeterGenerated.java` does not exist initially, `javac` can compile `Main` within the same invocation: the processor generates the source in one round, and then the compiler analyzes and compiles the generated source.

### 6.6. Compiling and Running on Linux/macOS

Run from the `jsr269-demo` directory:

```bash
mkdir -p build/processor build/classes build/generated

javac --release 17 -d build/processor \
  src/demo/api/GenerateGreeting.java \
  src/demo/processor/GreetingProcessor.java

javac --release 17 \
  -cp build/processor \
  --processor-path build/processor \
  -processor demo.processor.GreetingProcessor \
  -s build/generated \
  -d build/classes \
  app/demo/app/Greeter.java \
  app/demo/app/Main.java

java -cp build/classes demo.app.Main
```

### 6.7. Compiling and Running on Windows PowerShell

Line-continuation syntax is not needed; enter the following commands separately:

```powershell
New-Item -ItemType Directory -Force build/processor,build/classes,build/generated | Out-Null
javac --release 17 -d build/processor src/demo/api/GenerateGreeting.java src/demo/processor/GreetingProcessor.java
javac --release 17 -cp build/processor --processor-path build/processor -processor demo.processor.GreetingProcessor -s build/generated -d build/classes app/demo/app/Greeter.java app/demo/app/Main.java
java -cp build/classes demo.app.Main
```

**Stdout from the application:**

```text
Xin chao
```

After successful compilation, you will have these files:

```text
build/generated/demo/app/GreeterGenerated.java
build/classes/demo/app/Greeter.class
build/classes/demo/app/GreeterGenerated.class
build/classes/demo/app/Main.class
```

**Corresponding generated source content:**

```java
package demo.app;
public final class GreeterGenerated {
  private GreeterGenerated() {}
  public static String message() {
    return "Xin chao";
  }
}
```

`-s build/generated` is where `Filer` writes **generated Java source**, while `-d build/classes` is where the compiler writes **class files**. There is no need to invoke `javac` a third time to compile `GreeterGenerated.java`; the compiler feeds the generated source into subsequent steps of the second invocation.

Separating the processor build step from the application build step ensures the processor implementation already exists when `javac` needs to load and execute it. Using `-processor` and `--processor-path` ensures consistent behavior across JDK 17, 21, 23, and newer releases.

## 7. Negative Test Case: Invalid Annotations Must Fail the Build

Create `bad/demo/app/Bad.java`:

```java
package demo.app;
import demo.api.GenerateGreeting;

@GenerateGreeting("   ")
public final class Bad {}
```

After building the processor in Section 6, run:

```bash
mkdir -p build/bad build/bad-generated
javac --release 17 \
  -cp build/processor \
  --processor-path build/processor \
  -processor demo.processor.GreetingProcessor \
  -s build/bad-generated -d build/bad \
  bad/demo/app/Bad.java
```

On PowerShell, create the corresponding directories and run this `javac` command **on a single line**, keeping all arguments unchanged.

**Result:** `javac` exits with a non-zero status and outputs a diagnostic containing:

```text
error: Greeting text must not be blank
```

With the fixture tested on OpenJDK 24, the compiler reported `1 error` and exit code `1`. Printed paths and line/column numbers also depend on file locations; do not treat the entire stderr text as a fixed expected output. Tests should verify build failure and the message or `Diagnostic.Kind.ERROR`.

If the annotation is placed on an interface, the processor will also report an error reading `@GenerateGreeting requires a class`. This mechanism helps catch violations directly in the IDE or CI rather than waiting until the class runs.

## 8. `Messager` and Validation Design

`Messager` is the proper JSR 269 channel for reporting diagnostics:

```java
processingEnv.getMessager().printMessage(
        Diagnostic.Kind.ERROR,
        "Greeting text must not be blank",
        element);
```

Differences among severity levels:

| Kind | Usage |
| --- | --- |
| `ERROR` | Mandatory constraint violation; compilation fails. |
| `WARNING` | Warning where compilation can still succeed. |
| `MANDATORY_WARNING` | Mandatory warning as required by the tool. |
| `NOTE` | Informational note supporting debugging/build logs. |

Prefer the overload accepting an `Element` so the compiler attaches the error location to the source. When a specific position inside an annotation is needed, overloads accepting `AnnotationMirror` and `AnnotationValue` are available.

Using `System.out.println` to report errors only prints text and **does not alter the build outcome**. Use `Messager.ERROR` when you want to reject invalid code.

### Inspecting Types, Modifiers, and Enclosed Elements

`Element` provides `getKind()` and `getModifiers()`. For a method:

```java
if (element.getKind() == ElementKind.METHOD) {
    ExecutableElement method = (ExecutableElement) element;
    boolean isPrivate =
            method.getModifiers().contains(Modifier.PRIVATE);
    boolean noArguments = method.getParameters().isEmpty();
}
```

This is an **illustrative snippet** requiring imports for `ExecutableElement` and `Modifier`; it is not a standalone file. `TypeElement.getEnclosedElements()` lets you iterate over fields, methods, and nested types. When checking subtypes, use `Types.isAssignable(...)` or `Types.isSubtype(...)` on `TypeMirror` instead of comparing type names as strings.

An annotation with a `Class<?>` member can be read via `AnnotationMirror` and `TypeMirror`. Attempting to retrieve the class value via reflection proxy can throw `MirroredTypeException` because the target class is not yet loaded; this is why the compiler's type model API is useful.

## 9. `Filer`, Source Output, and Collision Errors

`Filer.createSourceFile(binaryName, originatingElements...)` is the entry point for creating new Java sources. For `demo.app.GreeterGenerated`, `Filer` writes the file according to `-s`; closing the writer submits the new source to the next round.

Key pitfalls:

- **Duplicate output name:** Two annotated types requesting the same binary name, or code recreating a file across two rounds, can cause `FilerException`.
- **Collision with input source:** `Filer` enforces restrictions against overwriting input source or class files.
- **Forgetting to close the writer:** the source may not be considered complete, leading to improper processing in the next round.
- **Writing directly into the user's source tree:** breaks ownership, makes builds non-reproducible, and risks corrupting developer files.
- **Syntactically invalid source:** generated files must still comply with the source version used by the compiler; processors are not exempt from Java syntax errors.
- **Unescaped generated Java strings:** quotes, backslashes, and control characters can prevent the generated file from compiling.

For a processor that generates a single file from multiple annotated elements, collect and sort the data by a stable key and then **create the file exactly once**. Do not rely on the iteration order of a `Set` or `HashMap`.

## 10. `-proc` Options, Processor Path, and Service Registration

### Options to Know

| Option | Meaning |
| --- | --- |
| `-processor a.b.MyProcessor` | Select specific processor implementations. |
| `--processor-path path` | Provide the classpath used to load processors. |
| `--processor-module-path path` | Provide the processor module path in the JPMS model. |
| `-proc:none` | Do not run annotation processors. |
| `-proc:only` | Process annotations without performing normal class compilation. |
| `-proc:full` | Run annotation processing followed by compilation. |
| `-s dir` | Output directory for generated Java sources. |
| `-d dir` | Output directory for class files. |
| `--release 17` | Target source, API, and bytecode level for the compiler. |
| `-Akey=value` | Processor-specific options read via `processingEnv.getOptions()`. |

If you want to distribute a processor in a JAR and allow build tools to discover it via `ServiceLoader`, add the resource:

```text
META-INF/services/javax.annotation.processing.Processor
```

With the content:

```text
demo.processor.GreetingProcessor
```

This file must be packaged alongside the processor implementation. However, **discoverability of a processor does not mean the compiler will automatically run it**: starting in JDK 23, processing must be requested explicitly. The demo uses `-processor`, so it does not require a service file.

When packaging a processor as a JPMS module, you can declare the service provider using `provides javax.annotation.processing.Processor with ...` and configure `--processor-module-path`. Do not conflate the processor module path with the application module path.

### Gradle and Maven

In Gradle, the module containing the annotation API is typically separated from the module implementing the processor:

```groovy
dependencies {
    compileOnly project(":greeting-annotations")
    annotationProcessor project(":greeting-processor")
}
```

This is only a **dependency configuration sketch**; a real project needs to declare subprojects, processor dependencies, service registration, or compiler arguments to specify the processor. Maven can configure processor paths/dependencies and processor names through its compiler plugin. The essential principle to maintain is that **the processor is selected explicitly** and its version is managed as a build dependency.

## 11. Source Version, Lifecycle, and Reproducibility

`@SupportedSourceVersion(SourceVersion.RELEASE_17)` informs the compiler that the processor supports Java 17 source; the example uses `--release 17` for consistency. If a real build uses source 21 or 25 while the processor still declares support only for 17, `javac` may warn that the supported source version is lower than the target. When designing a multi-version processor, consider overriding `getSupportedSourceVersion()` and testing across all declared targets; do not assume generated code is valid for every Java release.

A single processor instance is typically reused across rounds within **one compilation run**. Do not assume a new processor object is instantiated per round. If maintaining state to build an index or registry, track which round supplies data and which round is final. Across multiple builds, never store results in `static` fields and treat them as a canonical source of truth.

**Reproducible builds** require:

- Same sources/annotations/options → same generated files.
- Deterministic generation order, independent of arbitrary iteration order.
- Collision-free naming conventions for outputs.
- A single owner for each output file.
- Generated sources placed in an output directory managed by the build tool.
- Tests verifying behavior when sources change or annotations are removed so builds do not use stale generated artifacts.

`Filer` tracks files within the current compilation, but does not replace a full incremental build system. Maven and Gradle determine caching, incremental recompilation, and cleanup according to plugin/task semantics.

## 12. Security and Execution Privileges of Processors

An annotation processor **is Java code executed inside the build process**, capable of reading resources, accessing the network, or performing operations allowed to the JVM/compiler process. `-proc:none` or the JDK 23 policy reduces **accidental execution**, but it is not a sandbox for a selected processor.

Only include trusted processors; pin versions; review dependencies and build agent permissions; and avoid running untrusted processors on confidential sources or projects. Do not assume user-provided annotation input is safe to interpolate verbatim into Java source generated by a processor.

## 13. Comprehensive Testing in CI

| Test | Expected Behavior |
| --- | --- |
| `@GenerateGreeting("Xin chao")` | Generated `GreeterGenerated.java` exists, compiled class exists, `message()` returns the exact text. |
| `@GenerateGreeting("   ")` | `javac` fails with `Diagnostic.Kind.ERROR`. |
| Annotation placed on an interface | Error `requires a class` is emitted. |
| Multiple annotated classes | Generates exactly one unique output per class without name collisions. |
| Generated file recreated in same invocation | Processor must prevent duplication and must not ignore `FilerException`. |
| Annotation `String` containing `"`, `\`, tab, newline | Generated source remains valid Java after escaping. |
| Changing processor path | Only the configured processor is executed. |
| Building on JDK 23+ | Does not rely on default classpath annotation processing. |
| Multiple rounds | Generated file is recognized and compiled properly by the compiler. |
| Wrong class type or missing dependency | Clear diagnostic explaining the cause; build fails. |

For programmatic testing via `JavaCompiler` and `DiagnosticCollector`, you can check:

```java
boolean success = Boolean.TRUE.equals(task.call());
boolean hasError = diagnostics.getDiagnostics().stream()
        .anyMatch(d -> d.getKind() == Diagnostic.Kind.ERROR);
```

This is an **illustrative snippet** using pre-initialized `task` and `diagnostics`, not a standalone program. Projects should assert `success` for positive cases and `!success && hasError` for negative cases; do not hardcode the full diagnostic text since JDK versions, locales, or file paths may vary.

To observe rounds while debugging, `javac` provides `-XprintRounds` and `-XprintProcessorInfo`. Do not rely on debug logs from these options as a stable contract across JDK versions.

## 14. Common Mistakes to Avoid

1. **Defining only `@interface` and expecting code generation.** Annotations require a loaded and executed processor to take effect.
2. **Forgetting to configure processing on JDK 23+.** Use `-processor`, processor path, or `-proc` as designed.
3. **Compiling the processor alongside sources that require it.** Build the processor artifact before compiling the application.
4. **Using runtime reflection for sources currently being compiled.** Read `Element` and `TypeMirror` instead of calling `Class.forName`.
5. **Forgetting `processingOver()`.** Do not generate files in the final round; remember a processor can run across multiple rounds.
6. **Returning `true` and assuming everything is valid.** `true` only claims annotations; an `ERROR` diagnostic still fails the build.
7. **Swallowing `IOException`/`FilerException`.** Report errors attached to the originating element; avoid producing incomplete artifacts.
8. **Writing source directly into `src/main/java`.** Use `Filer` so build tools track generated sources.
9. **Failing to close the writer.** Use `try-with-resources` to ensure the generated file is finalized.
10. **Naming outputs by simple name without collision handling.** For nested classes or multiple origins, use a clear naming policy.
11. **Confusing `@Retention(SOURCE)` with unprocessable annotations.** Processors run at compile time, so `SOURCE` annotations are still visible.
12. **Using `TypeMirror.toString()` for type comparisons.** Use `Types.isSameType`, `isAssignable`, or the appropriate API.
13. **Generating code without escaping.** Test special characters before writing string literals into Java files.
14. **Assuming generated classes exist before `javac` runs.** They are created during rounds, so the processor must be configured for the compiler to see them.
15. **Ignoring origins and determinism of generated files.** Passing originating elements, stable sorting, and tests keep builds maintainable.
16. **Assuming processors are sandboxed by the compiler.** Processors execute arbitrary code during the build, so trust and dependencies must be managed.

## 15. Self-Check Questions

**1. When does annotation processing run?**  
During compilation. It does not need to launch `main` and does not use runtime reflection on loaded bytecode.

**2. Can `Filer.createSourceFile` modify original source files?**  
No. It creates **new** source files registered with the compiler, enforcing rules against collisions.

**3. Are sources generated in one round compiled within the same `javac` invocation?**  
Yes, provided the task is configured for normal processing and compilation rather than `-proc:only`.

**4. What does `roundEnv.processingOver()` help with?**  
Identifying the final round so you avoid creating new source or class files when no subsequent processing round remains.

**5. If `process(...)` returns `true` and emits an `ERROR`, what happens to the build?**  
The build fails. Returning `true` only means the annotation types are claimed.

**6. Is `@Retention(SOURCE)` sufficient for a processor?**  
Yes. Annotations are processed by the compiler from source and do not need to be retained at runtime.

**7. Why use `TypeElement` instead of `Class<?>`?**  
A class being compiled may not yet be loadable; `TypeElement` provides the appropriate compile-time source and type model.

**8. On JDK 23+, does merely placing a processor JAR on the classpath guarantee it will run?**  
No. Explicit processor configuration is required.

**9. Why pass `type` into `createSourceFile(binaryName, type)`?**  
To record the originating element, which aids output management and incremental builds.

**10. Given valid sources, who produces `GreeterGenerated.class`?**  
The processor generates `GreeterGenerated.java`, and the **Java compiler** compiles that source into `.class`.

## Currently Applicable Official API References

- [Java SE 26 — `javax.annotation.processing`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/package-summary.html).
- [Java SE 26 — `Processor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Processor.html), [`AbstractProcessor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html).
- [Java SE 26 — `ProcessingEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html), [`RoundEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html).
- [Java SE 26 — `Filer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Filer.html), [`Messager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Messager.html).
- [Java SE 26 — `Element`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Element.html), [`TypeMirror`](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html).
- [Java SE 26 — `javac` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html), including `-processor`, `--processor-path`, `-proc`, `-s`, and `-d`.
- [Oracle JDK 23 Release Notes — annotation processing disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html), confirming the requirement for explicit configuration starting in JDK 23.

JSR 269 remains the standard path for **generating new Java sources and catching contract violations at compile time**. A well-built processor uses the `Element`/`TypeMirror` model, creates outputs via `Filer`, reports errors via `Messager`, handles rounds properly, and is configured explicitly to work reliably across supported JDK releases.
