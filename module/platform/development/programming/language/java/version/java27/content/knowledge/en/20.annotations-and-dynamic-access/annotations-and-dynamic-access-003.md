# Annotation processing and explicit processor configuration at build time

**Annotation processing** is a mechanism for extending Java compilation: an *annotation processor* reads declarations and annotations as a language model, validates rules, or generates additional source code/resources. In Java 27, the standard mechanism remains the APIs in `javax.annotation.processing` and `javax.lang.model` from the `java.compiler` module (commonly called **JSR 269** or *pluggable annotation processing*).

Practical examples include generating mappers, utility source code, framework metadata, constraint checks, or helper classes based on object structure. Processors run **during the build**, not as logic automatically executed by the application at runtime.

A critical point for current Java: **starting in JDK 23, `javac` no longer automatically executes processors merely by scanning the classpath without explicit annotation processing configuration**. Consequently, a project migrating to JDK 27 may compile without generated code if it still relies on previous implicit discovery. Modern configurations must declare **which processors are permitted to run** and **where to obtain them**.

Goals after this lesson:

- Distinguish compile-time annotation processing from runtime reflection.
- Understand the multi-round process (*rounds*) and the `Processor`, `RoundEnvironment`, `Filer`, and `Messager` APIs.
- Create a minimal annotation and processor to generate a new class.
- Configure processors explicitly with `javac`, Gradle, and Maven.
- Recognize JDK 23+ differences regarding processor execution permissions and common configuration errors.
- Design reproducible, testable builds and avoid running unselected processors.

## 1. Annotations are metadata; processors are the tools that process them

Declaring an annotation produces no processing unless a tool or library reads and interprets that annotation.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateMeta {}
```

`@Target(TYPE)` allows attaching it to eligible type declarations. `@Retention(SOURCE)` indicates the annotation is only needed in source code for compile-time processing; it does not need to be stored in class files for runtime reflection.

```java
@GenerateMeta
public class Customer {}
```

With the code above, the compiler can still compile `Customer` without generating any additional classes if no processor is configured to do so.

### Compile-time processing vs. runtime reflection

| Aspect | Annotation processing | Reflection |
|---|---|---|
| Timing | During compilation/build | While the program is running |
| Primary APIs | `javax.annotation.processing`, `javax.lang.model` | `java.lang.reflect` |
| Data processed | `Element`, `TypeMirror`, annotations in the compiler model | `Class`, `Method`, `Field` of classes available at runtime |
| Common purposes | Code generation, metadata generation, compile errors | Dynamic member discovery/invocation, runtime wiring |
| Requires RUNTIME retention? | Not required | Reading annotations at runtime requires `RUNTIME` |
| Runs automatically when annotation appears? | No: requires a processor and configuration | No: requires code/program to actively use reflection |

The package name `javax.annotation.processing` **remains accurate in Java 27**; it is not an obsolete API that needs changing to `jakarta.annotation.processing`. Do not confuse it with application-level annotations from Jakarta libraries. The Java Language Model API processes source structure without requiring application classes to be loaded via `Class.forName`.

### Retention and target should match the intent

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.SOURCE)
public @interface ValidateAtCompileTime {}
```

- `SOURCE`: the compiler sees the annotation in source code; usually sufficient for code-generating processors.
- `CLASS`: stored in class files but not returned by default via runtime reflection.
- `RUNTIME`: stored in class files and readable via runtime reflection.

Do not choose `RUNTIME` just because you are using an annotation processor. If the application does not read the annotation at runtime, `SOURCE` usually expresses the requirement more accurately. Conversely, if a runtime framework needs to read the annotation, `SOURCE` will not satisfy that requirement.

## 2. Why does Java 27 require explicit processor configuration?

Before JDK 23, `javac` could automatically discover and run processors on the classpath by default. This was a source of risk: an accidental or untrusted library containing a processor registration could cause **processor code to execute in the build environment**, with the privileges of the build process.

From **JDK 23**, without options enabling or configuring annotation processing, `javac` **does not perform annotation processing**. This is a change in compiler default policy, **not the removal of JSR 269**. Processors remain fully supported when explicitly enabled.

Common ways to express intent:

| `javac` option | Meaning |
|---|---|
| `-processor com.example.MyProcessor` | Selects the exact processor to run; does not use discovery to pick other processors |
| `--processor-path path` or `-processorpath path` | Specifies a dedicated classpath for finding and loading processors; configuring the path also enables processing under current policy |
| `--processor-module-path path` | Specifies the module path for finding modular processors |
| `-proc:full` | Requests both annotation processing and compilation |
| `-proc:only` | Runs only annotation processing, without the subsequent regular class compilation phase |
| `-proc:none` | Compiles without running processors |
| `-s directory` | Specifies the output directory for generated Java sources |
| `-d directory` | Specifies the output directory for class files |

**Recommendation:** select **specific processors** and place them on a **dedicated processor path**. Simply adding `-proc:full` to revert to unrestricted scanning of the entire classpath can inadvertently run unintended processors; this is not the preferred configuration for security-controlled builds.

An explicit configuration example, assuming you have JARs for annotations and the processor:

```shell
javac --release 27 \
  --class-path lib/meta-annotations.jar \
  --processor-path lib/meta-processor.jar:lib/meta-annotations.jar \
  -processor demo.processor.GenerateMetaProcessor \
  -s build/generated \
  -d build/classes \
  src/main/java/demo/app/Customer.java
```

This command is a **template for Unix-like shells**, assuming the JARs and output directories are already prepared. On Windows, the path separator for multiple classpath/processor-path entries is typically a semicolon `;` instead of a colon `:`; shell line-continuation syntax also differs. Build tools are a more convenient choice for managing cross-platform paths and dependencies.

`--class-path` and `--processor-path` serve two different roles: application code needs to know the **annotation type**, while the compiler needs to load and execute the **processor implementation**. When a processor depends on the annotation API or its own helper libraries, those dependencies must also be on the processor path.

### Recognizing when a legacy configuration has broken

Suppose source code calls `CustomerMeta.originType()`, where `CustomerMeta` must be generated by a processor. If the build fails to enable the processor, you will easily encounter errors like:

```text
error: cannot find symbol
  symbol:   variable CustomerMeta
```

This can be a **symptom** of missing annotation processing, not necessarily an import error. Check whether the processor is declared, loadable, actually runs, and generates sources in the right place.

## 3. JSR 269 architecture and the multi-round cycle

Annotation processing is not merely reading annotations and creating files once. It can occur across multiple **rounds**:

```mermaid
flowchart TD
    A["javac receives initial source code"] --> B["Identify annotations and configured processors"]
    B --> C["Round: Processor.process(...)"]
    C --> D{"Filer creates new source/class?"}
    D -- "Yes" --> E["javac feeds new files into the next round"]
    E --> C
    D -- "No / finished" --> F["Final round: processingOver()"]
    F --> G["Compile classes if full requested"]
```

A processor may be invoked multiple times within the same `javac` session, including the final round. Therefore, do not rely on the assumption that `process()` always runs only once.

Key components:

- `Processor`: the annotation processor interface. In practice, processors usually extend `AbstractProcessor`.
- `@SupportedAnnotationTypes`: declares the annotation names supported by the processor.
- `getSupportedSourceVersion()` or `@SupportedSourceVersion`: reports the supported language version.
- `RoundEnvironment`: accesses elements annotated in the current round and checks `processingOver()`.
- `ProcessingEnvironment`: provides `Filer`, `Messager`, `Elements`, `Types`, and options.
- `Element` / `TypeElement`: models Java language declarations, not runtime `Class` objects.
- `Filer`: generates source files, class files, or resources following the compiler protocol.
- `Messager`: reports positioned errors/warnings directly during compilation.

Decision table:

| Need | Use |
|---|---|
| Find classes annotated with `@GenerateMeta` | `roundEnv.getElementsAnnotatedWith(...)` |
| Determine package and type names | `processingEnv.getElementUtils()` |
| Inspect types of parameters/methods | `javax.lang.model.type.TypeMirror` and `processingEnv.getTypeUtils()` |
| Generate a new Java file | `processingEnv.getFiler().createSourceFile(...)` |
| Report an error tied to a declaration | `processingEnv.getMessager().printMessage(ERROR, ..., element)` |
| Check if rounds are ending | `roundEnv.processingOver()` |
| Receive options passed by the build | `processingEnv.getOptions()` |

When `process(...)` returns `true`, the processor **claims** the annotation types assigned to it in that round; subsequent processors will not be asked to handle claimed annotations per tool rules. If it returns `false`, they can still be processed by other processors. This is not a “success/failure” indicator for file generation.

## 4. Example: building a processor that generates a metadata class

Let us design a `@GenerateMeta` annotation. When attached to class `Customer`, the processor creates class `CustomerMeta` in the **same package**:

```text
demo.app.Customer.java       -- @GenerateMeta
             |
             |  annotation processing
             v
demo.app.CustomerMeta.java   -- generated by Filer
             |
             v
demo.app.CustomerMeta.class  -- compiled by javac
```

To avoid circular dependencies, divide the project or artifacts into three parts:

```text
meta-annotations/    # Contains public annotation types
meta-processor/      # Contains processor, depends on meta-annotations
app/                 # Contains source using the annotation
```

The processor JAR must be compiled and available **before** the compiler compiles the `app` module that needs it. Do not rely on the compiler simultaneously compiling the processor source for the first time and then auto-discovering and running that same processor in the same compile task.

### 4.1. Annotation API

File `meta-annotations/src/main/java/demo/annotations/GenerateMeta.java`:

```java
package demo.annotations;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateMeta {}
```

In this example, we only allow attaching the annotation to **top-level classes/records**. The processor will validate this condition and report a clear error if the annotation is used outside the supported scope.

### 4.2. Processor implementation

File `meta-processor/src/main/java/demo/processor/GenerateMetaProcessor.java`:

```java
package demo.processor;

import demo.annotations.GenerateMeta;
import java.io.IOException;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.NestingKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.annotations.GenerateMeta")
public final class GenerateMetaProcessor extends AbstractProcessor {

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment roundEnv
    ) {
        if (roundEnv.processingOver()) {
            return true;
        }

        for (Element element :
                roundEnv.getElementsAnnotatedWith(GenerateMeta.class)) {

            if (!(element instanceof TypeElement type)
                    || type.getNestingKind() != NestingKind.TOP_LEVEL) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "@GenerateMeta only supports top-level types",
                    element
                );
                continue;
            }

            String packageName = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();

            if (packageName.isEmpty()) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "Type must be placed in a named package",
                    type
                );
                continue;
            }

            String generatedName = type.getSimpleName() + "Meta";
            String qualifiedName = packageName + "." + generatedName;

            try {
                var file = processingEnv.getFiler()
                        .createSourceFile(qualifiedName, type);

                try (var writer = file.openWriter()) {
                    writer.write("package " + packageName + ";\n\n");
                    writer.write("public final class " + generatedName + " {\n");
                    writer.write("    private " + generatedName + "() {}\n");
                    writer.write(
                        "    public static String originType() {\n"
                    );
                    writer.write(
                        "        return \"" + type.getQualifiedName() + "\";\n"
                    );
                    writer.write("    }\n");
                    writer.write("}\n");
                }
            } catch (IOException exception) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "Could not generate " + qualifiedName
                        + ": " + exception.getMessage(),
                    type
                );
            }
        }

        return true;
    }
}
```

In this snippet:

1. `@SupportedAnnotationTypes` declares which annotations the processor is eligible to handle.
2. `getSupportedSourceVersion()` returns the language version fully supported by the current processor environment. For processors published across multiple JDKs, you must still verify compatibility of generated code and target toolchains.
3. `RoundEnvironment` provides `Element` instances already parsed by the compiler, without requiring application classes to be loaded.
4. `createSourceFile(qualifiedName, type)` creates Java source in the output area managed by the compiler/build tool; the `type` argument is the **originating element** helping the build tool track input–output relationships.
5. `Messager` reports errors against the exact offending declaration; an `ERROR` message causes compilation to fail.
6. `return true` claims the annotations handled by the processor.

The processor intentionally creates only **one file per top-level type**. For more complex processors, design output naming rules, resolve conflicts, and avoid recreating the same file across rounds.

### 4.3. Source code using the annotation

File `app/src/main/java/demo/app/Customer.java`:

```java
package demo.app;

import demo.annotations.GenerateMeta;

@GenerateMeta
public class Customer {}
```

File `app/src/main/java/demo/app/App.java`:

```java
package demo.app;

public class App {
    public static void main(String[] args) {
        System.out.println(CustomerMeta.originType());
    }
}
```

When the processor is properly enabled, the compiler generates code equivalent to:

```java
package demo.app;

public final class CustomerMeta {
    private CustomerMeta() {}

    public static String originType() {
        return "demo.app.Customer";
    }
}
```

Output when running `App` after successful compilation:

```text
demo.app.Customer
```

This is an example of **compile-time source generation**. The processor does not modify `Customer.java` and does not need `Customer` to be loaded via reflection when the application runs.

## 5. Registering a processor so the compiler can find it

There are two common ways for `javac` to locate a processor implementation.

### Approach A: Specify the class name with -processor

```shell
-processor demo.processor.GenerateMetaProcessor
```

This is the most explicit way: the compiler loads the **exact class** specified from the appropriate processor path/classpath without needing to scan all service providers to pick a processor.

### Approach B: Use ServiceLoader metadata on the processor path

When using a classpath processor and wanting to support discovery, package the resource:

`meta-processor/src/main/resources/META-INF/services/javax.annotation.processing.Processor`

with exact content:

```text
demo.processor.GenerateMetaProcessor
```

This resource must be **inside the processor's JAR** at path `META-INF/services/javax.annotation.processing.Processor`. The file contains fully qualified names of implementation classes, one per line.

When the build actively declares a processor path, `javac` can use service-provider discovery to find processors within that authorized scope. If you only put a JAR with service metadata on the application classpath **without any annotation processing configuration**, do not expect Java 27 `javac` to automatically run the processor.

### Processors in a named module

If you choose to build the processor JAR as a **named module**, you can declare the service provider in the processor module's `module-info.java`:

```java
module demo.processor {
    requires java.compiler;
    requires demo.annotations;

    provides javax.annotation.processing.Processor
        with demo.processor.GenerateMetaProcessor;
}
```

The example assumes `demo.annotations` is a separate named module with appropriate exports. In a modular setup, use `--processor-module-path` instead of the classpath processor path according to the artifact design. Do not place a processor JAR on both kinds of paths assuming discovery will automatically pick the right place.

The `META-INF/services` and `provides ... with ...` approaches solve the same service-registration goal but belong to **two different packaging/discovery mechanisms**. Choose the one matching whether the processor is a classpath JAR or a named module.

## 6. Explicit javac configuration

In a JDK 27 environment, assume two artifacts have been built:

```text
lib/meta-annotations.jar    # Contains demo.annotations.GenerateMeta
lib/meta-processor.jar      # Contains demo.processor.GenerateMetaProcessor
```

Sample `javac` command on Unix-like shells:

```shell
javac --release 27 \
  --class-path lib/meta-annotations.jar \
  --processor-path lib/meta-processor.jar:lib/meta-annotations.jar \
  -processor demo.processor.GenerateMetaProcessor \
  -s build/generated \
  -d build/classes \
  app/src/main/java/demo/app/Customer.java \
  app/src/main/java/demo/app/App.java
```

Prepare `build/generated` and `build/classes` beforehand if your toolchain requires it. In this example, `meta-processor.jar` must be built before `app` and have access to the dependencies needed to instantiate the processor.

- `--release 27`: compiles source against Java 27 language/APIs, provided the active compiler supports that release.
- `--class-path`: provides the annotation API to `Customer.java`.
- `--processor-path`: provides the processor and dependencies needed by the processor.
- `-processor`: selects which processor runs, avoiding arbitrary discovery.
- `-s`: destination for generated `CustomerMeta.java`.
- `-d`: destination for compiled class files, including generated classes.

`--release` does not automatically enable annotation processing, and `--processor-path` does not replace dependencies the application needs on the compile classpath.

With Maven or Gradle, let the tool manage generated source outputs and compiled source sets rather than writing manual `javac` scripts per module.

### Enabling, disabling, and processing-only modes

```shell
javac -proc:none ...
javac -proc:only -processor demo.processor.GenerateMetaProcessor ...
javac -proc:full -processor demo.processor.GenerateMetaProcessor ...
```

- `-proc:none`: does not generate `CustomerMeta` via the processor; if `App.java` depends on this class, compilation will fail.
- `-proc:only`: runs the processor to obtain generated artifacts without requiring regular application class compilation as in full mode.
- `-proc:full`: processes annotations and then performs full compilation.

**Do not use** `-proc:full` alone as a long-term solution merely to activate any processor that happens to be on the classpath. Combining explicit names + a dedicated path aids auditing and reduces supply-chain risk.

## 7. Gradle Kotlin DSL configuration

Gradle has a dedicated `annotationProcessor` dependency configuration for the `main` source set's processors. Example `app/build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

dependencies {
    // SOURCE annotations are only needed when compiling the application.
    compileOnly("demo:meta-annotations:1.0.0")

    // The processor is placed on a separate annotation processor path.
    annotationProcessor("demo:meta-processor:1.0.0")
}

tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.addAll(
        listOf("-processor", "demo.processor.GenerateMetaProcessor")
    )
}
```

The coordinates `demo:...:1.0.0` are **just placeholders** for artifacts you build and publish to a repository. The processor artifact should properly declare its own `meta-annotations` dependency so the processor's runtime classloader can load the annotation type.

Separating `compileOnly` and `annotationProcessor` clearly expresses two needs:

- **Compiled code** needs visibility of `GenerateMeta`.
- **The compiler** needs to load `GenerateMetaProcessor` code to run it.

Passing `-processor` restricts the list of processor classes executed. If you intentionally have multiple processors, the argument after `-processor` is a comma-separated list of fully qualified names without spaces.

In Gradle, generated sources properly created via `Filer` are managed as part of the compile task. A common output directory for the `main` source set is `build/generated/sources/annotationProcessor/java/main/`; avoid hardcoding this path as an input to another compile task if Gradle already manages it automatically.

### Annotation processing in tests

If **test code** also uses annotations with their own source generation, configure the test source set separately:

```kotlin
dependencies {
    testCompileOnly("demo:meta-annotations:1.0.0")
    testAnnotationProcessor("demo:meta-processor:1.0.0")
}

tasks.named<JavaCompile>("compileTestJava") {
    options.compilerArgs.addAll(
        listOf("-processor", "demo.processor.GenerateMetaProcessor")
    )
}
```

Do not automatically apply the `-processor` flag to **every** `JavaCompile` task if some tasks do not have the corresponding processor on their processor path. Distinguishing `compileJava` and `compileTestJava` prevents “processor not found” errors.

Gradle supports **incremental annotation processing**, though processors must follow specific rules. A processor generating one separate output per top-level input type and declaring originating elements properly supports incremental processing more easily than a processor aggregating all classes into one combined file. Even so, do not claim the example processor is recognized as incremental by Gradle without providing the metadata and testing per Gradle documentation.

## 8. Maven 3 and Maven Compiler Plugin 3.x configuration

With **Maven 3 + Maven Compiler Plugin 3.x**, use `annotationProcessorPaths` to create a dedicated processor path. To list exact classes permitted to run, you can also declare `annotationProcessors`.

Configuration snippet in `app/pom.xml` (demo artifacts must exist in an appropriate repository):

```xml
<project>
  <!-- Standard pom.xml elements: modelVersion, groupId, artifactId... -->

  <properties>
    <maven.compiler.release>27</maven.compiler.release>
  </properties>

  <dependencies>
    <dependency>
      <groupId>demo</groupId>
      <artifactId>meta-annotations</artifactId>
      <version>1.0.0</version>
      <scope>provided</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
        <configuration>
          <annotationProcessorPaths>
            <path>
              <groupId>demo</groupId>
              <artifactId>meta-processor</artifactId>
              <version>1.0.0</version>
            </path>
          </annotationProcessorPaths>
          <annotationProcessors>
            <annotationProcessor>
              demo.processor.GenerateMetaProcessor
            </annotationProcessor>
          </annotationProcessors>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

This is a **configuration fragment**, not a standalone runnable POM without required fields and repositories. The illustrated compiler plugin version is from the 3.x branch supporting this configuration; when applying it, pin a version actually compatible with your project's Maven/JDK environment.

- `maven.compiler.release` sets `--release` for the compiler.
- `annotationProcessorPaths` provides dependencies dedicated to processors.
- `annotationProcessors` lists processor classes that must be selected.
- `scope=provided` puts the annotation API on the compile classpath without automatically bundling it into runtime dependencies like normal `compile` scope.

If an annotation still needs to be read via reflection at runtime, review retention and dependency scope; `provided` or `compileOnly` is not suitable for every annotation library.

## 9. Maven 4 and Maven Compiler Plugin 4.x configuration

Maven 4 together with Maven Compiler Plugin 4.x introduces declaring processors via **dependency type**. Current plugin documentation recommends using `processor`, `classpath-processor`, or `modular-processor` instead of `annotationProcessorPaths` in Maven 4.x configurations.

For example, if the processor is a JAR on the classpath:

```xml
<dependencies>
  <dependency>
    <groupId>demo</groupId>
    <artifactId>meta-annotations</artifactId>
    <version>1.0.0</version>
    <scope>provided</scope>
  </dependency>

  <dependency>
    <groupId>demo</groupId>
    <artifactId>meta-processor</artifactId>
    <version>1.0.0</version>
    <type>classpath-processor</type>
  </dependency>
</dependencies>
```

Combined with a compatible Maven Compiler Plugin **4.x** configuration, the `classpath-processor` dependency indicates the artifact should be placed on the processor classpath. If the processor is a named module, `modular-processor` expresses the module path choice accurately. The generic `processor` type lets the plugin infer where to place the artifact, though if you know the packaging style, explicit declaration is usually easier to control.

**Do not mix** Maven 4/plugin 4.x recommendations with syntax suited only for Maven 3/plugin 3.x without checking version support. Both approaches aim to explicitly identify which processors are included in the build.

## 10. Generated source locations and build reproducibility

A build with annotation processing typically generates new source files inside an output area:

```text
app/
  src/main/java/demo/app/Customer.java
  src/main/java/demo/app/App.java
  build/generated/.../demo/app/CustomerMeta.java
  build/classes/.../demo/app/CustomerMeta.class
```

The `build/` paths above are Gradle examples; Maven typically uses `target/generated-sources/annotations` and `target/classes`.

Principles:

1. **Place generated files in build output areas**, never overwriting developer-maintained sources.
2. **Generate code deterministically** for the same inputs and processor version; avoid inserting random timestamps, unstable iteration orders, or varying IDs into generated source unless strictly required.
3. **Do not create the same file multiple times across rounds**. `Filer` can throw `FilerException` when an output name is created more than once.
4. **Attach originating elements** when generating files so build tools can associate outputs with inputs.
5. **Declare dependencies and processor versions explicitly** so CI and local machines reproduce results.
6. **Avoid committing generated sources** if the build can regenerate them from processors and inputs; exceptions must be clearly regulated to avoid both committing and generating the same class.
7. **Do not modify existing source files from a processor**, as JSR 269/`Filer` is designed for generating new artifacts.

Common error example: a processor generates `demo.app.CustomerMeta` once in the first round, then tries `createSourceFile` with the same name in a subsequent round. The build can hit `FilerException`. Do not work around this by writing directly to the file system and bypassing `Filer`; fix the round logic and output naming rules.

## 11. What can a processor do and what should it not do?

Tasks suited to annotation processing:

- Verify that a type has required methods or annotations and emit specific compilation errors.
- Generate helper classes, mappers, metadata, or adapters based on source structure.
- Generate compile-time resources per build contracts.
- Standardize checks at compile time rather than waiting until runtime to discover issues.

Things you should not assume or do:

- **Do not** expect it to run automatically just because an annotation exists.
- **Do not** use reflection to load application classes currently being compiled; many classes do not yet exist as bytecode.
- **Do not** modify user-written Java sources outside the output area managed by `Filer`.
- **Do not** download plugins or execute network/arbitrary commands from a processor without justification, security controls, and a build contract.
- **Do not** use unstable compiler-internal APIs when `javax.lang.model` suffices; internal APIs can depend on JDK versions and break compatibility or incremental builds.

A processor loads and runs its own code inside the compiler/build tool JVM. Therefore, **processor dependencies belong to trusted executable code**, unlike using a library purely as compile-classpath data. Pin versions, verify release sources, audit transitive dependencies, and prevent unknown processors from being unintentionally activated.

## 12. Error handling and accurate diagnostics

`Messager` provides the standard way to report errors/warnings during the build:

```java
processingEnv.getMessager().printMessage(
    Diagnostic.Kind.ERROR,
    "@GenerateMeta can only be placed on top-level types",
    element
);
```

When using the overload taking an `Element`, the compiler can link the diagnostic to the offending declaration. Common levels include `ERROR`, `WARNING`, `MANDATORY_WARNING`, and `NOTE`.

Do not use `System.out.println` as the sole channel for reporting processor configuration issues. Emitting `ERROR` via `Messager` is the clear way to fail the build instead of silently generating incomplete code.

### Where should errors be reported?

- Annotation placed on an unsupported type: report `ERROR` on the annotated element.
- Required type or member missing: report `ERROR` tied to the problematic source element.
- Suboptimal but valid configuration: may report `WARNING`.
- Diagnostic info: `NOTE`, though avoid flooding normal build logs.

For public processor libraries, document these constraints so users know how to fix source structure rather than blindly altering compilation order.

## 13. Debugging annotation processing in javac

When generated types do not appear, start with deterministic checks:

```shell
javac -XprintRounds -XprintProcessorInfo \
  --processor-path lib/meta-processor.jar:lib/meta-annotations.jar \
  -processor demo.processor.GenerateMetaProcessor \
  ...
```

- `-XprintRounds` prints information about processing rounds.
- `-XprintProcessorInfo` prints which processors are asked to process which annotations.
- `-s` lets you inspect where generated sources are placed.
- `-proc:only` can be useful when inspecting generation output separately before normal compilation.

`-X` flags are for diagnostics; do not treat their output format as a stable API for applications to depend on.

### Checklist when generated code is missing

| Symptom | Check |
|---|---|
| JDK 27 compiles without generating source | Have you declared a processor or processor path? |
| `Annotation processor ... not found` | Does the JAR have the right class, dependencies, and paths? |
| Processor is on compile classpath but does not run | Is there a separate `annotationProcessor`/processor dependency configuration? |
| Processor is called but sees no elements | Do `@SupportedAnnotationTypes` and the applied annotation share the exact qualified name? |
| `UnsupportedClassVersionError` | Is the JDK running the compiler new enough for the processor's bytecode? |
| `NoClassDefFoundError` when loading processor | Does the processor path include all required dependencies? |
| `FilerException` | Are you trying to create the same qualified name across rounds or colliding with existing sources? |
| IDE reports errors while CLI build succeeds | Does the IDE use the right toolchain, build model, and annotation processing settings? |
| Incremental build succeeds, clean build fails | Are you accidentally relying on generated sources left over from a prior build? |
| Works locally but fails in CI | Are processor versions, toolchains, and dependency repositories pinned? |

If you need to quickly confirm that a processor is genuinely running, try a **clean build** on a sample project and verify generated sources appear in the build tool's output. Do not rely on leftover generated directories from an earlier build.

## 14. Compiler runtime, target release, and module path

An easily confused distinction is between the **JDK running the compiler** and the **target release of output sources/classes**.

Example:

```shell
javac --release 27 \
  --processor-path ... \
  -processor demo.processor.GenerateMetaProcessor \
  ...
```

- The processor is loaded and executed inside the build tool/compiler runtime environment.
- `--release 27` governs the target Java language features and APIs permitted for application code.
- `SourceVersion.latestSupported()` returns the latest language version fully supported by the current processing environment; it does not replace checking compatibility with the target `--release`.
- If the processor was compiled to bytecode newer than the JVM running the build tool, it may fail to load.
- If generated source uses APIs unavailable in the target release, compilation will fail even if the processor itself ran successfully.

With JPMS, distinguish three areas:

| Area | What does it contain? |
|---|---|
| Application module path/classpath | Types and dependencies needed by the code being compiled |
| Processor classpath/module path | Processor implementation and dependencies for annotation processing |
| Compiler output | Generated source and class files |

Not every processor needs to be a named module; most projects can use classpath processors with service registration or `-processor`. Only use `--processor-module-path` when artifacts and module configurations are specifically designed for it.

## 15. Build risks and implementation principles

| Risk | Consequence | Recommendation |
|---|---|---|
| Relying on legacy JDK default classpath scanning | Java 27 does not run the processor as expected | Declare processors explicitly |
| Merely enabling `-proc:full` on a broad classpath | Unexpected processors can be executed | Use `-processor` and a dedicated processor path |
| Putting processor in `implementation` instead of processor config | Processor may not run | `annotationProcessor` (Gradle) or processor dependency (Maven) |
| Processor uses reflection to inspect classes being compiled | Runtime classes missing or wrong | Use `Element`/`TypeMirror` |
| Generating duplicate qualified names | `FilerException` | Manage rounds and output naming |
| Creating files outside `Filer` | Build tool cannot track; poor cleanup/incremental support | Use `Filer` |
| Omitting originating elements | Hard to tell which inputs changed | Pass originating elements when creating outputs |
| Hand-editing generated code | Changes overwritten on next build | Edit the annotation or processor instead |
| Mixing old and new generated sources | Non-reproducible builds | Run clean builds when investigating |
| Not pinning processor versions and toolchains | Discrepancies between CI and local | Pin versions, use lockfiles, verify artifacts |
| Processor executes untrusted code | Risk of data leakage or code execution in build | Use only vetted processors |

Explicit configuration not only gets builds working again on Java 27, it also documents clear **trust boundaries** for code executed during compilation. Well-managed builds clearly specify which artifact is the source annotation API, which artifact is the processor implementation, and which processor classes are permitted to execute.

## 16. Practice exercises

**Exercise 1 — Properly enabling a processor.** A project has a JAR `meta-processor.jar` containing `demo.processor.GenerateMetaProcessor`. Write `javac` flags to run this exact processor, outputting generated Java sources to `generated/` and classes to `classes/`. Explain why `--class-path meta-processor.jar` alone is not a reliable configuration on Java 27.

**Exercise 2 — SOURCE annotations.** Why is `@Retention(SOURCE)` still appropriate when a processor only needs to generate code at compile time? When is `RUNTIME` needed?

**Exercise 3 — Two rounds.** A processor generates `AHelper.java` in the first round. Why might the compiler invoke a subsequent round? What behavior must the processor avoid to prevent `FilerException`?

**Exercise 4 — Gradle build.** Write two separate dependencies for an annotation API and a processor using `compileOnly` and `annotationProcessor`. Why not just put both in `implementation`?

**Exercise 5 — Maven build.** Distinguish declaring `annotationProcessorPaths` in Maven Compiler Plugin 3.x from dependency type `classpath-processor` in Maven Compiler Plugin 4.x.

**Exercise 6 — Handling invalid targets.** If `@GenerateMeta` is placed on a nested type in the lesson example, what should the processor do? Why is using `Messager` better than merely printing a log line?

**Exercise 7 — Build security.** A transitive dependency includes processor service metadata. Why shouldn't you enable full classpath scanning just to “fix” missing generated sources?

### Suggested answers

1. Use `--processor-path ... -processor demo.processor.GenerateMetaProcessor -s generated -d classes`; add the annotation API to the compile classpath when source code uses the annotation. JDK 23+ does not activate processors merely because a JAR appears on the classpath.
2. `SOURCE` suffices for compile-time checks/generation. `RUNTIME` is needed when runtime code/frameworks must read the annotation via reflection.
3. The compiler feeds newly generated sources into the next round; do not recreate the same qualified name within a single processing session.
4. `compileOnly("demo:meta-annotations:1.0.0")` and `annotationProcessor("demo:meta-processor:1.0.0")`; `implementation` does not designate a separate processor path.
5. Maven 3/plugin 3.x uses `annotationProcessorPaths`; Maven 4/plugin 4.x uses processor dependency types, allowing distinction between classpath and module path.
6. Report `Diagnostic.Kind.ERROR` attached to the invalid `Element`; compilation will fail with a diagnostic at the exact site.
7. Processors are code executing in the build environment; select trusted processors rather than running every service accidentally discovered.

## 17. Summary

JSR 269 annotation processing remains a **current mechanism in Java 27** for compile-time validation and code generation. Annotation types describe metadata; processors perform the work. With `AbstractProcessor`, `RoundEnvironment`, `Filer`, `Messager`, and `javax.lang.model`, a processor can generate new sources and report diagnostics without using reflection to load application classes.

Principles to remember:

1. **Enable processors explicitly on JDK 23+**; do not rely on automatic classpath scanning as in older versions.
2. **Separate the annotation API and processor implementation** into distinct responsibility dependencies, and choose the right processor path.
3. **Restrict which processors run** via explicit class names or managed dependencies.
4. **Generate outputs via `Filer` and respect rounds**; never overwrite user-authored sources.
5. **Pin versions and verify toolchains** so clean builds in CI and locally yield consistent results.
6. **Set trust boundaries for builds**: processors are granted execution privileges, so govern them as dependencies capable of running code.

## References

- [Java SE 27 — The javac Command: Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html#annotation-processing): `-processor`, `--processor-path`, `--processor-module-path`, `-proc`, rounds, and service discovery.
- [Oracle JDK 23 Release Notes — Annotation processing disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): default policy change when upgrading to JDK 23.
- [Inside Java — JDK 23 Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/): explanation of the change and enabling options.
- [Java SE 27 API — Processor](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html): processor contract and multi-round process.
- [Java SE 27 API — AbstractProcessor](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html): base class for implementing processors.
- [Java SE 27 API — Filer](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html): generating sources/resources, originating elements, and output naming restrictions.
- [Java SE 27 API — RoundEnvironment](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): elements in a round.
- [Java SE 27 API — SourceVersion](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/SourceVersion.html): source versions and `latestSupported()`.
- [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): Maven 3/4 configuration and processor dependencies.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `annotationProcessor`, generated sources, and incremental processing.
