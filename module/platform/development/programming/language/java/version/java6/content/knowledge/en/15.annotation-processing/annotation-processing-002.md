# Distinguishing Annotation Processors from Runtime Reflection in Java

## 1. Two Metadata-Reading Mechanisms Operating at Different Phases

Java provides two common ways to inspect annotations and class structural information, but **they do not operate in the same phase**:

- **Annotation processing** uses the `javax.annotation.processing` and `javax.lang.model` APIs **during compilation**. The compiler (`javac`) supplies a model of program elements; the processor can validate constraints, emit diagnostics, or generate additional sources or resources for the compiler to handle in subsequent rounds.
- **Runtime reflection** uses `Class<?>`, `Method`, `Field`, `Constructor`, and methods such as `getAnnotation(...)` **while the application is running**. Reflection inspects classes already loaded into the JVM, reads metadata retained at runtime, and can invoke methods or instantiate objects when permitted.

Both remain **supported APIs in modern Java**. The package name `javax.annotation.processing` **remains valid** in current Java SE; do not change it to `jakarta.annotation.processing`.

| Question | Annotation processor | Runtime reflection |
| --- | --- | --- |
| When does it run? | During a compilation task when annotation processing is enabled | While the JVM is running the application |
| Primary objects worked with | `Element`, `TypeElement`, `TypeMirror`, `AnnotationMirror`, `RoundEnvironment` | `Class<?>`, `Method`, `Field`, `Constructor`, `Annotation` |
| How is information obtained? | The compiler provides the source/type model via `ProcessingEnvironment` | Reflection inspects metadata of classes loaded by a class loader |
| Must the analyzed class itself be loaded into the application JVM? | **No**; the processor analyzes the compile-time model | **Yes**; the corresponding `Class` must exist at runtime |
| Can it process `RetentionPolicy.SOURCE` annotations? | **Yes**, when the annotation is visible to the compiler | **No** via reflection on `Class`, because the annotation does not exist in `.class` |
| Can it generate Java source code? | **Yes** via `Filer.createSourceFile(...)` | Reflection is not a standard mechanism for creating source during compilation |
| Typical uses? | Code generation, contract validation, creating adapters/registries, compile-time warnings | Dependency injection/runtime discovery, serialization metadata, runtime routing, dynamic method invocation |
| Where are errors handled? | Typically via `Messager`/`Diagnostic.Kind.ERROR` and compilation outcome | In running code: exceptions, metadata checks, access or invocation errors |

**Core takeaway:** the word "annotation" does not imply that reading it must happen at runtime. A processor runs **at compile time**, whereas reflection runs **after a class has been loaded**. The two mechanisms can complement each other, but neither replaces the other.

## 2. Retention Determines How Long an Annotation Survives

`@Retention` controls how annotations are stored in artifacts:

| `RetentionPolicy` | In source | In `.class` | Standard reflection at runtime? | Can a processor read it during source compilation? |
| --- | --- | --- | --- | --- |
| `SOURCE` | Yes | No | No | Yes |
| `CLASS` | Yes | Yes | No (not among runtime-visible annotations) | Yes |
| `RUNTIME` | Yes | Yes | Yes | Yes |

If `@Retention` is omitted, the default retention is `CLASS`, **not `RUNTIME`**. When you want to read an annotation with `Class.getAnnotation(...)` or `getDeclaredAnnotation(...)` at runtime, declare `@Retention(RetentionPolicy.RUNTIME)`.

Conversely, an annotation used solely as compiler input for code generation can safely choose `SOURCE`, avoiding unnecessary metadata in the final bytecode. **An annotation does not need `RUNTIME` retention to be handled by an annotation processor**: processors can observe annotations in the compile-time model, including `SOURCE`.

`@Target` is a separate rule: it restricts where an annotation may be placed, such as `TYPE`, `METHOD`, or `FIELD`. It does not dictate whether the annotation is processed at compile time or runtime.

## 3. Practical Diagram: The Same Class Observed in Two Phases

~~~text
Source code: Customer.java
   @Label("ready")          // SOURCE retention
   @RuntimeLabel("runtime") // RUNTIME retention
            |
            v
      javac + LabelProcessor (compile time)
            |
            +--> RoundEnvironment -> Element/TypeElement
            |          |
            |          +--> reads @Label("ready")
            |
            +--> Filer generates CustomerLabelInfo.java
            |
            v
       Customer.class + CustomerLabelInfo.class
            |
            v
      JVM loads and runs Main
            |
            +--> CustomerLabelInfo.LENGTH == 5
            +--> Customer.class.getAnnotation(Label.class) == null
            +--> Customer.class.getAnnotation(RuntimeLabel.class).value() == "runtime"
~~~

Two easily confused points from the diagram:

1. **The processor reads `@Label`** and uses its value to generate code, even though `@Label` is absent at runtime.
2. **Reflection reads `@RuntimeLabel`** because this annotation is marked `RUNTIME`; no annotation processor is needed to read it.

## 4. Java 17+ Example: Processor Generates a Class, Reflection Reads a Runtime Annotation

This complete example uses **Java SE APIs** with no external libraries. We explicitly specify the processor using `-processor` so it works on both Java 17 and newer JDKs, including **JDK 23 and later**.

Source layout:

~~~text
annotation-demo/
└── src/
    └── demo/
        ├── annotations/
        │   ├── Label.java
        │   └── RuntimeLabel.java
        ├── processor/
        │   └── LabelProcessor.java
        └── app/
            ├── Customer.java
            └── Main.java
~~~

In the commands below, `out` holds compiled classes, while `generated` holds sources created by the processor. **Do not include `Main.java` in the initial processor compilation phase**: `CustomerLabelInfo` has not been generated yet at that point.

### 4.1. Compile-Time-Only Annotation

File `src/demo/annotations/Label.java`:

~~~java
package demo.annotations;

import java.lang.annotation.*;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface Label {
    String value();
}
~~~

`SOURCE` is an intentional choice. This annotation is present in source code for the processor to inspect; after compilation, runtime reflection will not see `@Label` on `Customer.class`.

### 4.2. Annotation for Runtime Reflection

File `src/demo/annotations/RuntimeLabel.java`:

~~~java
package demo.annotations;

import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RuntimeLabel {
    String value();
}
~~~

`RUNTIME` stores the annotation in the class file in a way that reflection APIs can access. Both annotations share the same `value()` attribute shape, yet **differ in retention policy**.

### 4.3. Writing a Processor Based on the Compile-Time Model

File `src/demo/processor/LabelProcessor.java`:

~~~java
package demo.processor;

import demo.annotations.Label;
import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.*;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.*;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.annotations.Label")
public final class LabelProcessor extends AbstractProcessor {
    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations,
                           RoundEnvironment round) {
        if (round.processingOver()) return true;

        for (Element element : round.getElementsAnnotatedWith(Label.class)) {
            if (!(element instanceof TypeElement target)) continue;

            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(target).getQualifiedName().toString();
            String name = target.getSimpleName() + "LabelInfo";
            String fqcn = pkg + "." + name;

            int length = target.getAnnotation(Label.class).value().length();
            try (Writer out = processingEnv.getFiler()
                    .createSourceFile(fqcn, target).openWriter()) {
                out.write("package " + pkg + ";\n"
                        + "public final class " + name + " {\n"
                        + "  private " + name + "() {}\n"
                        + "  public static final int LENGTH = " + length + ";\n"
                        + "}\n");
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR, e.getMessage(), target);
            }
        }
        return true;
    }
}
~~~

Four key parts:

- `@SupportedAnnotationTypes("demo.annotations.Label")` declares the **annotation type the processor wants to handle**; it does not run the processor at runtime. The name here is the annotation's fully qualified name.
- `process(..., RoundEnvironment round)` runs during **annotation processing rounds**. `round.getElementsAnnotatedWith(Label.class)` finds elements annotated with `@Label` in the current round. `round.processingOver()` indicates the final round; do not generate additional files in this round.
- `Element` and `TypeElement` belong to the **program model** supplied by the compiler. `processingEnv.getElementUtils()` looks up package and type metadata without loading `Customer` into an application JVM.
- `processingEnv.getFiler().createSourceFile(fqcn, target)` creates a new Java file. The compiler will continue processing the new file in subsequent rounds and compile it alongside the original source.

**Crucial detail:** the processor calls `target.getAnnotation(Label.class)`. That is a method on **`javax.lang.model.element.Element`**, which returns an annotation view from the **compile-time model**; it is **not equivalent** to runtime reflection's `Customer.class.getAnnotation(Label.class)`. Despite sharing the same name, the two receivers (`Element` vs. `Class<?>`) and data contexts differ. In the example, the processor reads `@Label("ready")` at compile time even though its retention is `SOURCE`.

This processor generates a class suffixed with `LabelInfo` and a constant `LENGTH` equal to the character count of the annotation value. For `"ready"`, that value is `5`; the example uses an integer to keep code generation simple and avoid string-escaping issues. The processor only handles types in a **named package** like `demo.app`; a production project needs additional validation for the default package, colliding class names, and complex inputs.

`process(...)` returns `true` to **claim** the annotations it handles, not to return "compilation succeeded". If processing encounters an error, `Messager` can emit `Diagnostic.Kind.ERROR` to fail compilation. Do not use the return value of `process` as a substitute for the diagnostics system.

### 4.4. Source Class Bearing Both Annotations

File `src/demo/app/Customer.java`:

~~~java
package demo.app;

import demo.annotations.Label;
import demo.annotations.RuntimeLabel;

@Label("ready")
@RuntimeLabel("runtime")
public final class Customer {}
~~~

`@Label` serves as input for the processor to generate `CustomerLabelInfo`; `@RuntimeLabel` is retained until runtime and will be read in `Main`.

### 4.5. Application Code Executed After Compilation

File `src/demo/app/Main.java`:

~~~java
package demo.app;

import demo.annotations.Label;
import demo.annotations.RuntimeLabel;

public final class Main {
    public static void main(String[] args) {
        System.out.println("generated-length=" + CustomerLabelInfo.LENGTH);
        System.out.println("source-retention-visible="
                + (Customer.class.getAnnotation(Label.class) != null));
        System.out.println("runtime-label="
                + Customer.class.getAnnotation(RuntimeLabel.class).value());
    }
}
~~~

`Main` accesses the **`CustomerLabelInfo` class, which did not exist in the initial source**; it compiles only because the processor generated the file during a compilation round. The two reflection lines never invoke the processor: they inspect the `Class<?>` of `Customer` in the running JVM.

## 5. Two-Phase Compilation and Execution

Run from a terminal inside the `annotation-demo` directory.

First, create the two output directories. On Linux/macOS (Bash):

~~~bash
mkdir -p out generated
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out, generated | Out-Null
~~~

**Phase 1 — compile the annotation types and the processor itself**, without running processors yet:

~~~bash
javac -encoding UTF-8 --release 17 -proc:none -d out src/demo/annotations/Label.java src/demo/annotations/RuntimeLabel.java src/demo/processor/LabelProcessor.java
~~~

This command creates `.class` files for both annotations and `LabelProcessor` inside `out`. `-proc:none` means "compile normally without running annotation processors." While the processor itself is not yet built, we do not want to accidentally trigger any other processor from the classpath.

**Phase 2 — run the processor while compiling application classes**:

~~~bash
javac -encoding UTF-8 --release 17 -cp out -processorpath out -processor demo.processor.LabelProcessor -s generated -d out src/demo/app/Customer.java src/demo/app/Main.java
~~~

Each option serves a distinct role:

| Option | Role |
| --- | --- |
| `--release 17` | Compile targeting Java SE 17 to verify compatibility of the example |
| `-cp out` | Make `Label`, `RuntimeLabel`, and types built in Phase 1 visible to compilation |
| `-processorpath out` | Put `LabelProcessor` and its required classes on the processor lookup path |
| `-processor demo.processor.LabelProcessor` | **Explicitly select and enable the processor**; avoid relying on default auto-discovery |
| `-s generated` | Destination for source files generated by the processor |
| `-d out` | Destination for `.class` files of the application and generated sources |

Both `javac` commands use only relative paths and work on either Bash or PowerShell. In production projects, the processor usually resides in a separate dependency artifact rather than sharing the same output directory; placing everything in `out` here keeps the example self-contained and easy to run.

**Phase 3 — run the application**, once the compiler has finished:

~~~bash
java -cp out demo.app.Main
~~~

**Exact standard output:**

~~~text
generated-length=5
source-retention-visible=false
runtime-label=runtime
~~~

The generated source file appears at `generated/demo/app/CustomerLabelInfo.java` with content equivalent to:

~~~java
package demo.app;

public final class CustomerLabelInfo {
  private CustomerLabelInfo() {}
  public static final int LENGTH = 5;
}
~~~

Bytecode for this class is compiled into `out/demo/app/CustomerLabelInfo.class` during the same Phase 2 compilation task. The value `5` comes from the **annotation processor at compile time**, not from `Main` reading `@Label` via reflection.

In a verification run on OpenJDK 24 with `--release 17`, the generated file appeared in the expected location and the program printed those exact three lines.

## 6. Processing Rounds and Processor Loading Conditions

### 6.1. How Is a Processor Executed?

A compilation cycle with annotation processing typically proceeds as follows:

1. `javac` obtains the processors configured for the compilation task.
2. Each processor receives a `ProcessingEnvironment` containing `Filer`, `Messager`, `Elements`, and `Types`.
3. `javac` calls `process(...)` with the `RoundEnvironment` for the current round.
4. The processor inspects annotated `Element`s, emits diagnostics, or generates sources via `Filer`.
5. If new sources were generated, the compiler inspects them in subsequent rounds.
6. The compiler invokes a final round with `processingOver() == true` to conclude processing.
7. When full compilation is enabled, the compiler generates class files for the appropriate sources; **the processor does not execute the newly compiled application itself**.

Every call into a processor happens as part of the **build/compile process**. A processor is Java code running inside the compiler environment, so **it can produce side effects during compilation** (reading files, writing files, or accessing services if the environment permits). Do not treat annotation processing as a "read-only, non-executable" step. The distinction is that a processor runs **build-tool code**, whereas runtime reflection operates on already-loaded application code and metadata.

### 6.2. Important Change Starting in JDK 23

On modern `javac` releases, you must **configure annotation processing explicitly**. Starting with **JDK 23**, `javac` no longer automatically scans the classpath and runs annotation processors merely because they happen to be present when no processing-related options are supplied.

Intentional ways to enable processing include:

- `-processor demo.processor.LabelProcessor` to select a specific processor (as in the example).
- `-processorpath <path>` or `--processor-path <path>` to declare the processor search path.
- `--processor-module-path <path>` when using processors on the module path.
- `-proc:full` to request annotation processing **and** compilation; `-proc:only` runs processing only without compiling afterward, and `-proc:none` disables processing.

**Best practice:** explicitly configure the processor and processor path in builds for consistent results and to avoid accidentally executing processors from unexpected dependencies. In the demo, Phase 2 specifies both `-processorpath` and `-processor`, so it does not depend on implicit default behavior of any JDK version.

You can package classpath processor auto-discovery via the resource `META-INF/services/javax.annotation.processing.Processor` containing the line `demo.processor.LabelProcessor`. However, this resource **only supports the discovery mechanism**—it does not mean every modern `javac` will enable processing automatically without configuration options. The example deliberately uses `-processor` to skip creating a service descriptor and guarantee consistent behavior.

### 6.3. Source Retention Does Not Cause Processors to Lose Data

If `@Label` is changed to `RUNTIME`, an enabled processor can still process it during compilation. Conversely, keeping `SOURCE` still lets the processor read it at compile time even though runtime reflection cannot see it.

`@Retention` controls **how far an annotation is preserved**; whether a processor runs depends on **compiler configuration and the annotation types supported by the processor**. Do not use retention to turn processors on or off.

### 6.4. Why Can't Reflection Replace a Processor to Generate `CustomerLabelInfo`?

At the moment `javac` compiles `Main`, the type name `CustomerLabelInfo` must be resolved by the compiler. Runtime reflection only runs **after** code has compiled and is executing, so it cannot retroactively supply a missing type to an earlier compilation.

Conversely, an annotation processor is unsuitable for answering questions like "what `@RuntimeLabel` annotation does the current object carry?" when the query occurs after deployment. That question belongs to runtime reflection or pre-compiled metadata.

## 7. Choosing the Right API to Avoid Confusion

| Goal | Appropriate Approach |
| --- | --- |
| Generate repositories, adapters, or helpers before runtime | Processor + `Filer` |
| Verify that fields/methods are annotated according to rules at compile time | Processor + `Element`/`TypeMirror` + `Messager` |
| Read names, types, and generic metadata in sources being compiled | `javax.lang.model` |
| Look up a `RUNTIME` annotation on an already-loaded class | `Class.getAnnotation(...)` or `getDeclaredAnnotation(...)` |
| List methods/fields of a class while the application is running | `Class.getDeclaredMethods()`, `getDeclaredFields()` |
| Select handlers by class/method annotations at runtime | Reflection reading `RUNTIME` annotations, then dispatching per contract |
| Ensure invalid annotations fail the build | Processor emitting `Diagnostic.Kind.ERROR` |
| Consume processor results in the application without reflecting on annotations | Generate types, constants, or resources and compile them |

**Carefully distinguishing the two `getAnnotation` calls:**

~~~java
// Inside an annotation processor, target is a TypeElement:
Label metadata = target.getAnnotation(Label.class);

// Inside a runtime application, Customer.class is a Class<?>:
Label runtimeMetadata = Customer.class.getAnnotation(Label.class);
~~~

These two lines are **illustrative snippets in different contexts**, not a standalone program. In this example, `metadata` in the compiler returns `"ready"`, whereas `runtimeMetadata` is `null` because `@Label` uses `RetentionPolicy.SOURCE`. On the compiler model, `Element.getAnnotation(...)` provides a data proxy for the annotation; it does not require a runtime `Class<Customer>` object.

When you need to read annotations without depending on the annotation class being loaded by the processor itself, you can use `Element.getAnnotationMirrors()`, `AnnotationMirror`, `AnnotationValue`, and `Elements.getElementValuesWithDefaults(...)`. This operates at the compiler's annotation model level, which is especially useful in general-purpose processors. The example uses `Element.getAnnotation(Label.class)` because the processor knows the annotation type ahead of time and has the corresponding dependency.

## 8. Testing and Debugging Both Mechanisms

### 8.1. Testing the Processor

Compile-time tests should verify at least:

1. **The processor is activated**: source `Customer` bears `@Label` and the compiler is invoked with `-processor demo.processor.LabelProcessor`.
2. **The generated source actually exists**: `generated/demo/app/CustomerLabelInfo.java` exists.
3. **The generated source compiles**: `out/demo/app/CustomerLabelInfo.class` exists.
4. **Generated content is accurate**: `LENGTH == 5` for `@Label("ready")`.
5. **Invalid inputs are reported properly**: when validation rules exist, the processor should emit `Diagnostic.Kind.ERROR` instead of only printing to `System.out`.
6. **Multiple rounds do not cause name collisions**: do not call `Filer.createSourceFile` multiple times for the same type in a single compilation task; doing so throws `FilerException`.

The demo creates a file from `Customer` in the round where it is annotated and creates no files in the `processingOver()` round. More complex processors must track generated names and handle multiple sources and rounds deterministically.

**Toggle test:** on a clean output directory, if you compile the application with `-proc:none` and without an existing `CustomerLabelInfo`, the reference `CustomerLabelInfo.LENGTH` in `Main` fails to resolve. This indicates **the processor did not generate the type**, not that "reflection failed to find the annotation." Do not reuse stale output directories for this test, because `CustomerLabelInfo.class` from an earlier build can mask the failure.

### 8.2. Testing Runtime Reflection

Runtime tests should verify:

~~~java
// Illustrative snippet inside a Java method:
boolean sourceVisible = Customer.class.getAnnotation(Label.class) != null;
boolean runtimeVisible = Customer.class.getAnnotation(RuntimeLabel.class) != null;
if (sourceVisible || !runtimeVisible) {
    throw new AssertionError("Unexpected retention behavior");
}
~~~

This tests **metadata present in the actual running class file**, independent of whether the processor was enabled. If `@RuntimeLabel` were changed to `SOURCE` or `CLASS`, standard reflection would no longer observe it.

Do not confuse `getAnnotation` with `getDeclaredAnnotation` when inspecting annotations on inherited classes: `getAnnotation` considers `@Inherited` annotations on superclasses, whereas `getDeclaredAnnotation` checks only directly declared annotations. Since `Customer` has no relevant inheritance hierarchy, both methods produce the same direct result here.

### 8.3. Troubleshooting Table

| Symptom | Likely Cause Category | What to Check |
| --- | --- | --- |
| Missing `CustomerLabelInfo.java` | Processor did not run, wrong `-processor`/`-processorpath`, mismatched supported annotation | Check the Phase 2 `javac` command, exact processor name, and `@SupportedAnnotationTypes` |
| Generated source exists but fails to compile | Invalid source written by processor or missing dependency for generated type | Inspect files in `generated` and compiler diagnostics |
| `FilerException` | Processor attempted to recreate the same file name within one compilation, or collided with existing input | Check FQN naming, outputs, and round handling |
| `Customer.class.getAnnotation(Label.class) == null` | **Expected** due to `SOURCE` retention | Do not try to "fix" this by re-enabling the processor |
| `Customer.class.getAnnotation(RuntimeLabel.class) == null` | Missing `RUNTIME` retention, wrong class inspected, or annotation placed improperly | Verify `@Retention`, `@Target`, and class/runtime classpath |
| Generated source has stale values | Incremental build/cache or leftover output | Clean test outputs; verify inputs and generated sources of current build |
| Processor fails when compiling on another machine | Different JDK, missing processor dependency, different toolchain | Pin toolchain, source release, and explicit processor configuration |

### 8.4. Which Test Suites Run Where?

- **Compile testing**: run `javac` (or the `JavaCompiler` API) with source fixtures and assert diagnostics, generated sources, and output classes.
- **Runtime tests**: run `Main` or standard JVM tests and assert behavior of compiled classes and runtime-visible annotations.
- **Integration tests**: run real builds in a CI environment using the same toolchain version; ensure the processor dependency is classified as a processor, not merely placed on the runtime classpath.

Do not test a processor solely by calling `Class.forName("demo.processor.LabelProcessor")` at runtime: having the processor class present does not prove `javac` activated it during compilation.

## 9. Limitations and Modern Design Considerations

- **Processors are build tools, not runtime plugins:** Java SE annotation processing (JSR 269) executes during compilation. If dynamic post-deployment configuration is needed, do not expect a processor to re-run inside a production JVM.
- **Reflection has runtime costs and constraints:** it requires retained metadata (`RUNTIME`), an appropriate class loader, and may encounter access restrictions across named modules. `Class.getAnnotation` reads metadata, whereas `Method.invoke` and `Field.set` are separate operations that can alter program behavior.
- **The compile-time model differs from runtime classes:** `TypeMirror` and `TypeElement` describe types/programs being processed by the compiler. Avoid converting every `TypeMirror` into `Class<?>` via `Class.forName`, as many types are uncompiled or absent from the current runtime.
- **Processors can throw errors or write files during compilation:** they are Java code executed by the compiler. Only allow processors from trusted sources, restrict processor paths, and use CI/build isolation when needed; do not treat compilation as "non-executing."
- **Do not modify input sources from a processor:** use `Filer` to create new files and `Messager` to report errors. Do not directly overwrite user source files or rely on non-standard `javac` compiler internals.
- **Consistency of generated code:** produce deterministic type names, avoid collisions, and do not assume arbitrary `Element` iteration order; account for incremental builds, recompilation, and dependencies among generated files.
- **Named modules:** Annotation processors use APIs from module `java.compiler`; `javac` lives in the JDK's `jdk.compiler` module. Processors can be configured via `--processor-module-path` when using JPMS. This example intentionally uses the classpath to focus on the difference between processing and reflection.
- **Avoid legacy unsupported compiler tools:** use `javax.annotation.processing`/`javax.lang.model` with modern `javac` rather than obsolete standalone `apt` tools.

## 10. Self-Check Questions

**Question 1.** Can a processor read an annotation declared with `@Retention(RetentionPolicy.SOURCE)`?

**Answer:** Yes, provided it is configured to run during compilation and the annotation exists in the compiler's source model. It is runtime reflection on `Class` that cannot see `SOURCE` annotations.

**Question 2.** Do `target.getAnnotation(Label.class)` in `LabelProcessor` and `Customer.class.getAnnotation(Label.class)` in `Main` mean the same thing?

**Answer:** No. The first invokes an API on `Element` from the compile-time model; the second invokes reflection on `Class` in the runtime JVM. With `SOURCE` retention, the results in the example are an annotation proxy (returning `"ready"`) and `null`, respectively.

**Question 3.** On JDK 23+, is placing a dependency containing a processor class on the classpath enough to guarantee the processor runs automatically without annotation processing configuration?

**Answer:** No. Explicit configuration is required, such as `-processor`, `-processorpath`, `--processor-module-path`, or `-proc:full`/`-proc:only` as appropriate. The example uses `-processor demo.processor.LabelProcessor`.

**Question 4.** Why can `Main` reference `CustomerLabelInfo` even though that file is absent from the original source code?

**Answer:** The processor generates `CustomerLabelInfo.java` using `Filer`; `javac` processes the generated source across compilation rounds and produces its class file. Runtime reflection did not create that class.

**Question 5.** If `RuntimeLabel` is changed to `RetentionPolicy.CLASS`, will `Customer.class.getAnnotation(RuntimeLabel.class)` still see the data?

**Answer:** No. `CLASS` retains the annotation in `.class` files, but does not expose it to standard Java reflection at runtime.

**Question 6.** Does returning `true` from `process(...)` mean the compiler build succeeded?

**Answer:** No. It indicates the annotation types were **claimed** by the processor; whether compilation succeeds depends on diagnostics and the overall compilation task.

**Practice exercise:** Add `@Label("important")` to a new class `Order` in `demo.app` so the processor generates `OrderLabelInfo.LENGTH`. Update `Main` to print the values of both `CustomerLabelInfo` and `OrderLabelInfo`. Then create a clean output directory, rerun Phase 2, and verify two separate generated sources with no `FilerException`.

## 11. Currently Applicable Official Documentation

- [Java SE 26 — javax.annotation.processing](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/package-summary.html): standard annotation processing interfaces and classes.
- [Java SE 26 — AbstractProcessor](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): `process`, `processingEnv`, supported types/version.
- [Java SE 26 — RoundEnvironment](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): `getElementsAnnotatedWith` and `processingOver`.
- [Java SE 26 — Element](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/element/Element.html): model of a program element.
- [Java SE 26 — AnnotatedConstruct](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/AnnotatedConstruct.html): `getAnnotation` in the compiler model.
- [Java SE 26 — java.lang.Class](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): runtime reflection and annotation queries.
- [Java SE 26 — javac command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-processor`, `-processorpath`, and `-proc:full`/`only`/`none`.
- [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): default change regarding annotation processing activation.
- [Java Language Specification — Annotation interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): annotation syntax and semantics.

**Remember:** a processor **reads the compile-time model and can generate new code**; reflection **reads classes and metadata when the application runs**. `@Retention` determines whether an annotation survives until runtime, **not whether a processor runs**.
