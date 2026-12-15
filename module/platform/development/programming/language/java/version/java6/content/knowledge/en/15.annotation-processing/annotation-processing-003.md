# Processor, AbstractProcessor, and the Annotation Processing Lifecycle

## Learning Objectives

Annotation processing is a Java compiler mechanism that enables analyzing annotated declarations, validating rules, and generating source files or resources **at compile time**. An annotation does not execute code on its own; the compiler must be configured to locate and invoke the appropriate annotation processor.

After this lesson, you will be able to:

1. Distinguish **javax.annotation.processing.Processor** from **AbstractProcessor**, along with the roles of **ProcessingEnvironment**, **RoundEnvironment**, **Filer**, **Messager**, and the **javax.lang.model** model.
2. Explain the lifecycle **initialization (init) → round-based processing (process) → final round**.
3. Understand **@SupportedAnnotationTypes**, **@SupportedSourceVersion**, and the **true/false** return value of **process(...)**.
4. Create a Java 17+ processor that validates an annotation on a top-level class, generates a Java file via **Filer.createSourceFile(...)**, and lets the compiler compile the generated file.
5. Configure the processor path, compile classpath, generated-source output, and class output; observe rounds and diagnose errors.
6. Design a processor that avoids duplicate file creation, stops properly at the final round, and produces reproducible results.

**Scope:** Uses only APIs and `javac` options still supported in modern Java. Examples were verified on JDK 24 with **--release 17** and can be executed on JDK 17 or newer. Legacy unsupported annotation processing tools are not used.

## 1. Where Does a Processor Run?

Suppose an application has a class:

~~~java
@GenerateGreeting
public final class Hello {
    // ...
}
~~~

A processor can detect **@GenerateGreeting** and generate **HelloGenerated.java** while `javac` is compiling. The generated source can be compiled alongside the original source and referenced by the application within the same task.

~~~text
.java source + annotation
           │
           ▼
          javac
           │
           ├── identify configured processor
           ├── instantiate processor, call init(...)
           ├── first round: call process(...) on annotated declarations
           │       └── Filer creates HelloGenerated.java
           ├── next round: analyze new source
           ├── final round: processingOver() == true
           └── compile original source + generated source
                       │
                       ▼
                 .class files
~~~

A processor operates on the **compiler's declaration model** without needing to execute the classes being compiled. It typically works with **Element**, **TypeElement**, **ExecutableElement**, **VariableElement**, and **TypeMirror**. This differs from runtime reflection: a newly authored source class has not yet been compiled into a JVM class for **Class.forName(...)**.

Annotation processing is well suited for generating mappers or adapters, registering metadata, or checking static rules from annotations. It does not by itself perform dependency injection, package JARs, or sandbox generated code.

## 2. The Processor Interface and AbstractProcessor

### 2.1. Processor Defines the Contract with the Compiler

**javax.annotation.processing.Processor** is the interface called by the compiler tool to determine what a processor supports, how it is initialized, and how it executes a round.

| Method | Role |
| --- | --- |
| **init(ProcessingEnvironment)** | Receives the processing environment when the compiler initializes the processor |
| **getSupportedAnnotationTypes()** | Declares the fully qualified names of annotations the processor wants to handle |
| **getSupportedSourceVersion()** | Declares the latest Java source version the processor supports |
| **getSupportedOptions()** | Declares option names accepted from the compiler, such as **-Akey=value** |
| **process(Set<? extends TypeElement>, RoundEnvironment)** | Processes annotations for a single round and indicates whether they are claimed |
| **getCompletions(...)** | Allows providing completion suggestions for annotation values to tools; usually does not need customization |

Tools may instantiate a processor via a **public no-argument constructor**. Therefore, processors packaged for `javac` to locate and instantiate should provide one.

### 2.2. AbstractProcessor Reduces Boilerplate

**javax.annotation.processing.AbstractProcessor** pre-implements most of these methods:

- **init(...)** stores the environment in the protected field **processingEnv** and prevents initializing the same instance multiple times.
- **getSupportedAnnotationTypes()**, **getSupportedSourceVersion()**, and **getSupportedOptions()** read the metadata annotations on the processor class.
- **getCompletions(...)** provides a default implementation.
- **process(...)** remains abstract and must be implemented.

Accordingly, a typical processor should **extend AbstractProcessor** and implement its logic in **process(...)**, overriding **init(...)** when state initialization is needed.

Sample metadata:

~~~java
// Illustrative code snippet, not a standalone program.
@SupportedAnnotationTypes("demo.annotations.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GreetingProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment round) {
        // ...
        return true;
    }
}
~~~

**@SupportedAnnotationTypes** takes the fully qualified name of the supported annotation; in the sample, that is **demo.annotations.GenerateGreeting**, not the `Hello` class name or the processor name. **@SupportedSourceVersion(RELEASE_17)** matches the example compiled with **--release 17**. If a processor is released to support higher source versions, it must be tested and have its declaration or override updated accordingly.

**Modern note:** The packages **javax.annotation.processing** and **javax.lang.model** remain standard APIs in the **java.compiler** module. The **javax** prefix in these packages remains correct; do not change it to another package prefix.

## 3. Processing Lifecycle: init → Multiple Rounds → Completion

### 3.1. When Does init(ProcessingEnvironment) Run?

Once the compiler identifies and instantiates the processor, it calls **init(...)** before delivering annotations to process. With `AbstractProcessor`, you must call **super.init(environment)** if overriding:

~~~java
// Illustrative snippet inside GreetingProcessor.
private Messager messager;

@Override
public synchronized void init(ProcessingEnvironment environment) {
    super.init(environment);
    messager = environment.getMessager();
}
~~~

**init is called once per processor instance**, not per round. Do not access **processingEnv** inside the constructor because the compiler has not supplied the environment yet.

Instance state can persist across rounds of the same task; never store global state in a static mutable field and inadvertently leak data from one compilation to another.

### 3.2. process(...) Takes Two Arguments

Signature:

~~~java
public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment roundEnv)
~~~

**annotations** is the set of annotations assigned to the processor in the current round. It is not all annotations across the entire project.

**roundEnv** exposes the declarations belonging to the round being processed and the round's status:

| Method | Meaning |
| --- | --- |
| **getElementsAnnotatedWith(MyAnnotation.class)** | Set of declarations annotated with the corresponding annotation within this round's scope |
| **getRootElements()** | Root elements corresponding to the input compilation units of the round |
| **processingOver()** | Final round reached; types generated in this round will have no subsequent round for processing |
| **errorRaised()** | An error was reported in a **previous round** (not the error flag for the current round) |

A processor should check for the final round before generating files:

~~~java
// Illustrative snippet.
@Override
public boolean process(
        Set<? extends TypeElement> annotations, RoundEnvironment round) {
    if (round.processingOver()) {
        return true;
    }
    // Analyze elements in the current round and generate output as needed.
    return true;
}
~~~

Once a processor has been invoked in a round, the tool continues invoking it in subsequent rounds, even when no matching annotations remain. **annotations** may be empty; the code must handle that case.

### 3.3. How Are Rounds Created?

A processor creates new sources via **Filer.createSourceFile(...)**. The compiler scans the newly generated sources in the next round and continues until no new sources remain to process. Finally, a **final round** runs with **processingOver() == true**.

~~~text
Round 1: Hello.java (with @GenerateGreeting)
           └── creates HelloGenerated.java
Round 2: HelloGenerated.java (no annotations to process)
           └── creates no new source
Round 3: final round
           └── processingOver() == true
~~~

This is a concrete example observed on OpenJDK 24; **the number of rounds is not fixed**. If generated sources introduce additional matching annotations, or if multiple processors generate sources sequentially, more rounds may occur. Never tie business logic to the assumption that "round 2 is always the final round."

If a processor continually emits new sources across rounds, the compiler may perform unexpected work. Design stable outputs and a clear termination condition.

### 3.4. Does process(...) Return true or false?

The boolean return value is a **decision to claim annotations**, not "compilation succeeded":

| Value | Meaning |
| --- | --- |
| **true** | The processor claims the annotations passed to it in the round; other processors will not subsequently be asked to handle those annotations by the dispatch mechanism |
| **false** | The processor does not claim them; other processors may still receive those annotations |

A processor responsible for **generating code** for a dedicated annotation typically returns **true**. A processor that only **inspects or observes** and wants other processors to continue handling the annotations may return **false**.

Be careful when supporting all annotations with **"*"**: always returning **true** from a catch-all processor can claim every annotation and inadvertently block other processors.

**Do not use false to report compilation errors.** When encountering an invalid declaration, use **Messager** with **Diagnostic.Kind.ERROR** and the corresponding **Element** location.

## 4. What Does ProcessingEnvironment Provide?

**ProcessingEnvironment** is the gateway to compile-time utilities:

| API | Used For |
| --- | --- |
| **getFiler()** | Creating source, class, or resource files as compilation output |
| **getMessager()** | Emitting NOTE/WARNING/ERROR messages attached to source declarations |
| **getElementUtils()** | Looking up classes/packages and inspecting **Element** structures |
| **getTypeUtils()** | Analyzing type relationships, assignability, and **TypeMirror** |
| **getOptions()** | Reading processor options (e.g., **-Ademo.strict=true**) |
| **getSourceVersion()** | Inspecting the source version of the processing environment |
| **getLocale()** | Inspecting the current locale if present |

**javax.lang.model** describes the program being compiled:

- **Element** describes declarations such as packages, types, methods, fields, and parameters.
- **TypeElement** describes a named type and its structure.
- **ElementKind** distinguishes CLASS, INTERFACE, METHOD, RECORD, and so on.
- **NestingKind** distinguishes TOP_LEVEL, MEMBER, LOCAL, and ANONYMOUS.
- **TypeMirror** represents compiler types; use **Types** for comparisons instead of relying on reflection.

In the example, the processor allows the annotation only on a **top-level class**. It checks both **ElementKind.CLASS** and **NestingKind.TOP_LEVEL** before generating source.

## 5. Filer and File Generation Rules

The standard tool for generating sources is **processingEnv.getFiler()**:

~~~java
// Illustrative snippet: type is the source TypeElement.
JavaFileObject generated = processingEnv.getFiler()
        .createSourceFile("demo.app.HelloGenerated", type);
try (Writer writer = generated.openWriter()) {
    writer.write("package demo.app;\n");
    writer.write("public final class HelloGenerated {}\n");
}
~~~

**createSourceFile(...)** accepts a **fully qualified type name**, not a physical file path. With the standard file manager and **-s build/generated**, the compiler writes the file to **build/generated/demo/app/HelloGenerated.java**.

The **originating element** is **type** passed at the end of `createSourceFile`; it represents the declaration from which the generated artifact originates, aiding build tools and incremental processing.

Rules to remember:

1. **Each name/path may be created once per processing run.** Attempting to recreate the same type/file can throw **FilerException**, a subclass of **IOException**.
2. Do not create a generated file whose identity collides with an input source passed to the compiler. Initial inputs are treated as belonging to **round 0**.
3. Output names must be stable and sufficiently unique per type. With multiple processors, establish ownership rules so names do not collide.
4. Close the **Writer/OutputStream** after writing content. On I/O failure, emit `Diagnostic.ERROR` or fail the task explicitly.
5. **Do not generate sources in the final round** expecting the compiler to feed them into a new processing round.
6. Avoid letting every round regenerate a fixed output: process only relevant elements and track generated names.

**-s** is the directory for processor-generated sources; **-d** is the destination for class output. Other resources created via **Filer.createResource(...)** have their own types and locations.

## 6. Complete Java 17+ Example: Processor Generating HelloGenerated

The example contains **3 hand-written source files**. When the compiler processes class **Hello**, the processor generates **HelloGenerated.java**, and `javac` compiles both. No libraries outside the JDK are used.

### 6.1. Structure Before Running

~~~text
annotation-demo/
└── src/
    └── demo/
        ├── annotations/GenerateGreeting.java
        ├── processor/GreetingProcessor.java
        └── app/Hello.java
~~~

Create the files at their corresponding paths, then run commands from the **annotation-demo** directory.

### 6.2. Defining the Annotation

**src/demo/annotations/GenerateGreeting.java**

~~~java
package demo.annotations;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {}
~~~

**@Retention(SOURCE)** is suitable when the goal is compile-time processing only, with no need to retain the annotation for runtime reflection. **@Target(TYPE)** allows several type kinds; the processor enforces stricter validation, accepting only top-level classes.

### 6.3. Writing the Processor

**src/demo/processor/GreetingProcessor.java**

~~~java
package demo.processor;

import demo.annotations.GenerateGreeting;
import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.Messager;
import javax.annotation.processing.ProcessingEnvironment;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.NestingKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.annotations.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GreetingProcessor extends AbstractProcessor {
    private Messager messager;

    public GreetingProcessor() {}

    @Override
    public synchronized void init(ProcessingEnvironment environment) {
        super.init(environment);
        messager = environment.getMessager();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations, RoundEnvironment round) {
        if (round.processingOver()) {
            return true;
        }

        for (Element element : round.getElementsAnnotatedWith(
                GenerateGreeting.class)) {
            if (element.getKind() != ElementKind.CLASS
                    || ((TypeElement) element).getNestingKind()
                    != NestingKind.TOP_LEVEL) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "@GenerateGreeting requires a top-level class", element);
                continue;
            }

            TypeElement type = (TypeElement) element;
            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String generatedName = type.getSimpleName() + "Generated";
            String fullName = pkg.isEmpty()
                    ? generatedName : pkg + "." + generatedName;

            try {
                JavaFileObject output = processingEnv.getFiler()
                        .createSourceFile(fullName, type);
                try (Writer writer = output.openWriter()) {
                    if (!pkg.isEmpty()) {
                        writer.write("package " + pkg + ";\n\n");
                    }
                    writer.write("public final class " + generatedName + " {\n");
                    writer.write("    private " + generatedName + "() {}\n");
                    writer.write("    public static String message() {\n");
                    writer.write("        return \"Hello, generated!\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }
            } catch (IOException error) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Cannot create " + fullName + ": " + error.getMessage(),
                        element);
            }
        }
        return true;
    }
}
~~~

Code breakdown:

- The **public** constructor allows tools to instantiate the processor.
- **init(...)** calls `super` and stores **Messager**; **processingEnv** is used inside `process` to obtain **Elements** and **Filer**.
- **processingOver()** is checked before generating output, preventing code generation in the final round.
- **getElementsAnnotatedWith(GenerateGreeting.class)** inspects only matching declarations in the current round.
- The processor emits **ERROR** when the annotation is not placed on a top-level class.
- The output name is derived from the source class's package and simple name: **demo.app.Hello** → **demo.app.HelloGenerated**.
- **createSourceFile(fullName, type)** attaches the originating element and creates the source file; `try-with-resources` guarantees the `Writer` is closed.
- **return true** claims the **GenerateGreeting** annotation after handling it, which does not mean the task necessarily succeeded.

### 6.4. Writing the Class That Uses Generated Code

**src/demo/app/Hello.java**

~~~java
package demo.app;

import demo.annotations.GenerateGreeting;

@GenerateGreeting
public final class Hello {
    public static void main(String[] args) {
        System.out.println(HelloGenerated.message());
    }
}
~~~

When authoring the file, **HelloGenerated** does not exist yet. The compiler resolves it only when the processor runs successfully and the generated source is included in the same task.

### 6.5. Compiling and Running (Bash/Linux/macOS)

From the **annotation-demo** root directory, using JDK 17+:

~~~bash
mkdir -p build/processor build/classes build/generated

javac -encoding UTF-8 --release 17 -d build/processor \
  src/demo/annotations/GenerateGreeting.java \
  src/demo/processor/GreetingProcessor.java

javac -encoding UTF-8 --release 17 \
  -cp build/processor \
  -processorpath build/processor \
  -processor demo.processor.GreetingProcessor \
  -s build/generated \
  -d build/classes \
  src/demo/app/Hello.java

java -cp "build/classes:build/processor" demo.app.Hello
~~~

**Stdout from the final `java` command:**

~~~text
Hello, generated!
~~~

When there are no errors or warnings and diagnostic flags are not enabled, **javac** commands normally print nothing on success.

### 6.6. Equivalent Commands on Windows PowerShell

The Windows classpath separator is **;**, and `javac` commands can be written on a single line:

~~~powershell
New-Item -ItemType Directory -Force build/processor,build/classes,build/generated | Out-Null
javac -encoding UTF-8 --release 17 -d build/processor src/demo/annotations/GenerateGreeting.java src/demo/processor/GreetingProcessor.java
javac -encoding UTF-8 --release 17 -cp build/processor -processorpath build/processor -processor demo.processor.GreetingProcessor -s build/generated -d build/classes src/demo/app/Hello.java
java -cp "build/classes;build/processor" demo.app.Hello
~~~

**Stdout:** still **Hello, generated!**.

### 6.7. Generated Files

After running:

~~~text
build/
├── processor/
│   └── demo/
│       ├── annotations/GenerateGreeting.class
│       └── processor/GreetingProcessor.class
├── generated/
│   └── demo/app/HelloGenerated.java
└── classes/
    └── demo/app/
        ├── Hello.class
        └── HelloGenerated.class
~~~

Contents of **HelloGenerated.java**:

~~~java
package demo.app;

public final class HelloGenerated {
    private HelloGenerated() {}
    public static String message() {
        return "Hello, generated!";
    }
}
~~~

**Verified output:** the example was compiled and run with OpenJDK 24.0.2 and **--release 17**. Both **HelloGenerated.java** and **HelloGenerated.class** were created; stdout was exactly **Hello, generated!**.

Note the path organization:

- **build/processor** holds the processor and annotation classes. **-processorpath** loads the processor and its dependencies.
- **-cp build/processor** lets **Hello.java** resolve the annotation import.
- **-s build/generated** stores Java sources generated by the processor via `Filer`.
- **-d build/classes** stores bytecode for application classes, including generated classes.
- **java -cp** sets the runtime classpath. Runtime resources depend on compiled code; the processor path and runtime classpath are separate concepts.

## 7. Observing Rounds with -XprintRounds

Rerun the application compilation step with **-XprintRounds**:

~~~bash
javac -encoding UTF-8 --release 17 \
  -XprintRounds \
  -cp build/processor \
  -processorpath build/processor \
  -processor demo.processor.GreetingProcessor \
  -s build/generated -d build/classes \
  src/demo/app/Hello.java
~~~

OpenJDK 24.0.2 displays round information as follows (spacing/formatting may depend on the JDK):

~~~text
Round 1:
    input files: {demo.app.Hello}
    annotations: [demo.annotations.GenerateGreeting]
    last round: false
Round 2:
    input files: {demo.app.HelloGenerated}
    annotations: []
    last round: false
Round 3:
    input files: {}
    annotations: []
    last round: true
~~~

This is **diagnostic output from `javac`**, not stdout from the `Hello` program. Interpretation:

1. **Round 1**: class **Hello** bears the annotation; the processor generates **HelloGenerated.java**.
2. **Round 2**: the newly created source is inspected; no matching annotations are present, so the processor creates no further files.
3. **Round 3**: final round; **processingOver() == true**, and the processor generates no more source.
4. After processing, `javac` compiles the sources as configured, producing **.class** files.

**-XprintProcessorInfo** is also useful when you need to see which processors ran and which annotations they claimed. Do not treat this text as fixed business output because its format depends on the tool/JDK.

## 8. Enabling Processors on Modern JDKs

### 8.1. Explicit Configuration

The example command uses **-processor demo.processor.GreetingProcessor**: `javac` knows the exact processor to invoke even without a service descriptor.

Key options:

| Option | Meaning |
| --- | --- |
| **-processor p.Name** | Specify the processors to run |
| **-processorpath / --processor-path** | Location to search for processor classes and dependencies |
| **--processor-module-path** | Location to search for processors packaged as named modules |
| **-classpath / -cp** | Location to search for dependencies of sources being compiled |
| **-s dir** | Destination for generated sources |
| **-d dir** | Destination for bytecode |
| **-proc:full** | Run annotation processing and compilation |
| **-proc:only** | Run processing only without normal bytecode compilation afterward |
| **-proc:none** | Disable annotation processing |
| **--release 17** | Target source/API and bytecode compatible with Java 17 |
| **-XprintRounds**, **-XprintProcessorInfo** | Print diagnostic details |

**Do not rely on implicit activation.** Modern JDKs require explicit processing configuration; having a processor JAR happen to sit on the classpath does not mean the processor will run. Declare **-processor**, the processor path, or the corresponding build tool annotation processing configuration. This is especially important when migrating from older JDKs to JDK 23 and later.

### 8.2. Discovering Processors via Service Descriptor

If you do not want to pass **-processor** manually, service provider registration remains supported. The provider JAR contains the resource:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

Contents:

~~~text
demo.processor.GreetingProcessor
~~~

When annotation processing is configured and the processor path contains this JAR, `javac` can discover the corresponding processor. Ensure the descriptor remains inside the final artifact and is not lost during packaging or shading. When using **named modules**, you can declare **provides javax.annotation.processing.Processor with ...** and place the processor on the appropriate module path.

This lesson's example uses an **explicit `-processor`**, so it does not need to create this descriptor to run.

### 8.3. The JavaCompiler API Can Also Invoke Processors

In applications using **javax.tools.JavaCompiler**, you can pass options to **CompilationTask** or call **CompilationTask.setProcessors(...)** to supply **Processor instances** before invoking **call()**.

Illustrative options **snippet, not a standalone program**:

~~~java
List<String> options = List.of(
        "--release", "17",
        "-processorpath", "build/processor",
        "-processor", "demo.processor.GreetingProcessor",
        "-s", "build/generated",
        "-d", "build/classes");
~~~

Treat processor loading and source classpath resolution as two distinct scopes: the processor runs in the tool environment; sources are checked in the compilation environment. **-processorpath** does not automatically substitute for **-cp** when sources import types from the annotation API.

## 9. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **cannot find symbol: HelloGenerated** | Processor did not run, did not match annotation, or failed to generate source | Check **-processor**, **@SupportedAnnotationTypes**, processor path, and generated directory |
| **Annotation processor '...' not found** | Wrong full class name, missing class/JAR, or missing dependency on processor path | Check package, constructor, artifact location, and dependencies |
| Processor stops running after upgrading to a newer JDK | Relied on implicit processing activation from earlier JDKs | Configure processing and processor dependencies explicitly |
| **Attempt to recreate a file for type ...** | Two rounds/processors tried to create the same type within one processing run | Control generated names and ownership; avoid duplicate creation |
| **FilerException** | Duplicate input source/generated type or file path | Ensure each generated name is created only once |
| Processor is called but creates no source | No annotated element in the round, or it is the final round | Check **-XprintRounds**, annotation matching, and **processingOver()** |
| Annotation placed on invalid declaration kind | Validation condition not satisfied | Emit `Diagnostic.Kind.ERROR` attached to the element instead of crashing |
| Processor throws exception | Bug in processor code or compile-time dependency | Inspect stack trace/root cause; unit-test the processor separately |
| Generated `.java` exists but `.class` is missing | Compilation failed or **-proc:only** is active | Read compiler diagnostics; check **-d** and **-proc** |
| Processor runs repeatedly and output collides | Rounds not distinguished or static output name | Generate only for new elements; track generated names |
| Works in IDE but fails in CI | Differing JDK/processor path/classpath/flags | Pin configuration in the build and test via CLI |
| **Supported source version ... less than -source ...** | Processor declares a lower supported source version than `javac` uses | Update and test the processor before raising the supported version |

### Reporting Errors in the Right Place with Messager

When an annotation is misplaced or a requirement is unmet, use `Diagnostic.ERROR`:

~~~java
// Illustrative code snippet; requires messager and Element element.
messager.printMessage(
        Diagnostic.Kind.ERROR,
        "Annotation requires a top-level class",
        element);
~~~

An error attached to an element allows `javac` to display the error at the source location. **roundEnv.errorRaised()** in a subsequent round indicates that an ERROR occurred in the previous round.

If `Filer` throws an `IOException`, catch it and report **Diagnostic.Kind.ERROR**. Do not swallow the exception and report a false build success; likewise, do not use **return false** as a substitute for diagnostics.

### File Collision Errors: Never Assume Retrying Will Work

`Filer` tracks type names and paths within the scope of a single processing run. Multiple attempts to create the same name can throw `FilerException`, even across two different processors. Never blindly retry to overwrite. Check:

- Does the generated class name include the proper package and remain sufficiently unique?
- Are multiple source classes generating the same generated class name?
- Is the processor repeating previous output generation in a later round?
- Is another processor creating the same type?
- Are you attempting to create a file colliding with an initial input?

If a processor needs a summary source aggregated from multiple annotated elements, define a strategy to collect inputs and create the artifact **once** with the appropriate originating elements.

## 10. Designing Processors in Real Projects

### 10.1. Separating Phases

A processor can be structured into:

~~~text
RoundEnvironment
      │
      ▼
collect annotated elements
      │
      ▼
validate (Element/TypeMirror)
      │
      ▼
build intermediate model
      │
      ▼
render deterministic source text
      │
      ▼
Filer.createSourceFile(...)
      │
      ▼
Messager emits ERROR/WARNING if needed
~~~

Once the logic becomes complex, extract validation and rendering functions so they can be tested independently. **process(...)** acts as the orchestrator.

### 10.2. Lifecycle and Data

- A processor may be invoked across multiple rounds in one compilation, so per-compilation state should live in instance fields initialized in **init(...)**.
- Avoid static mutable state shared across multiple compilations or build tasks.
- Do not depend on **Set** iteration order or unguaranteed execution order among processors.
- Only emit valid artifacts; avoid leaving incomplete generated output when `javac` has already reported errors.
- Pass corresponding originating elements to `Filer` so incremental build tools understand relevant inputs.
- Use deterministic generated names so identical inputs yield identical outputs; test repeated builds to avoid stale or incorrect generated code.

### 10.3. Java Compatibility

The processor's **@SupportedSourceVersion** and the compiled source's **--release** are related but not identical. The processor is Java code **executed inside the JVM running `javac`**; application sources are checked against **--release**. If the processor was compiled for Java 21 while CI only has JDK 17, changing only the application's **--release** will not make the processor loadable.

When sources are compiled as **named modules (JPMS)**, you must verify the module path, package/module ownership of generated types, and appropriate output locations. This example intentionally uses the classpath to focus on the basic lifecycle.

### 10.4. Security

An annotation processor executes code inside the **build environment** and may have access to read sources, the filesystem, or the network according to the process's permissions. An untrusted processor can cause damage before the application is ever released.

Therefore, vet processor JAR sources, dependencies, and versions; restrict CI permissions and network access by policy; never print secrets into diagnostics; and bound output sizes and generation rounds.

**Explicit processor selection** aids auditing, but does not create a sandbox. Do not treat generated source as inherently trustworthy simply because it was produced inside the compiler.

## 11. Meaningful Testing

| Test Case | Expected Behavior |
| --- | --- |
| Annotated top-level class | Generated source and compiled class exist; application can invoke it |
| No annotations | No unexpected types generated outside contract |
| Annotation on an interface | `Diagnostic.ERROR` attached to the exact element |
| Annotation on a nested class | `Diagnostic.ERROR` emitted |
| Two differently named classes in the same package | Unique generated names, no output collision |
| Two processors creating the same qualified name | Compiler reports a `Filer` conflict |
| **-proc:none** | Processor does not run; if a consumer uses the generated type, compilation fails |
| **-proc:only** | Processing can generate `.java`, but normal `.class` compilation does not run |
| Processor missing from processor path | Compiler reports a processor loading error |
| Rebuilding identical source | Generated code and diagnostics are deterministic and independent of previous outputs |

You can use the **JavaCompiler API** and **DiagnosticCollector** to construct targeted compilation tests and verify generated contents and errors. For real projects, also add tests compiling against the **packaged processor artifact**, because discovery and path configuration can differ between IDE and CI runs.

## 12. Exercises

1. Create two top-level classes in different packages, both annotated with **@GenerateGreeting**. Verify that two generated classes are created in their respective packages.
2. Apply the annotation to a nested class and an interface; observe the error messages and explain why the processor generates no code.
3. Enable both **-XprintRounds** and **-XprintProcessorInfo**. Explain when the annotation set is empty and why the processor can still be invoked.
4. Try changing **return true** to **return false** and add an observer processor; observe the claiming mechanism.
5. Intentionally make two annotated types generate the same qualified name and identify the cause of `FilerException`.
6. Test **-proc:only** and **-proc:none** separately, comparing the generated source and class files produced.
7. Write a compilation test confirming that **HelloGenerated.java** is generated, **HelloGenerated.class** appears upon successful compilation, and the program prints exactly **Hello, generated!**.

## Takeaways

**Processor** is the contract; **AbstractProcessor** simplifies implementation; **ProcessingEnvironment** supplies `Filer`, `Messager`, and source-model utilities. **init(...)** runs once per processor instance, while **process(...)** may run across multiple rounds; **processingOver()** marks the final round. Returning **true** only claims annotations, whereas errors should be reported via **Diagnostic.ERROR**. Generated sources must have unique names, follow `Filer`'s contract, and processors must be configured explicitly in modern JDKs.

**Official references for verification:**

- [Processor — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [AbstractProcessor — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html)
- [RoundEnvironment — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html)
- [ProcessingEnvironment — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html)
- [Filer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/Filer.html)
- [javac and annotation processing — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
