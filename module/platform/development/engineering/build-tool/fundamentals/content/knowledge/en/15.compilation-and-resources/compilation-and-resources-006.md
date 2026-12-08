# Annotation Processing and Generated Source Code in Builds

In Java, not every `.java` file has to be written by hand by a developer. During compilation, the compiler can run **annotation processors** to inspect annotations and type information, then generate additional source code, resources, or metadata for the application. The compiler continues processing those generated files within the same build.

This mechanism is used in many libraries and frameworks, such as MapStruct generating mapper implementations, Dagger generating code for dependency injection, AutoService generating service provider metadata, and Lombok participating in annotation processing to support more concise source code. When a build succeeds on one machine yet fails to generate code or cannot find generated classes on another, the cause usually lies in processor declaration, classpath, JDK version, or output directory configuration.

This article explains annotation processing in Java, the processing lifecycle, how source code is generated, how to configure Maven and Gradle, and how to inspect generated code in a build.

## 1. What Is Annotation Processing?

An annotation is metadata attached to a declaration such as a class, method, field, parameter, or package. For example:

```java
@Deprecated
public void oldMethod() {
    // ...
}
```

An annotation processor is a component that runs during compilation and can inspect annotations and the program model to perform actions. Common actions include:

- Generating additional `.java` files for the compiler to compile alongside the project.
- Generating resources or metadata into the output directory.
- Validating rules and reporting errors/warnings if source code is invalid.
- Generating registries, adapters, mappers, factories, or implementations based on developer declarations.

Standard Java annotation processing is defined by the `javax.annotation.processing` and `javax.lang.model` APIs, part of the Java Compiler API. This mechanism is commonly referred to as JSR 269.

Crucial point: an annotation processor runs **at build/compile time**. It is not part of processing annotations via reflection while the application is running. A processor can generate classes that the application uses later, yet the processor itself usually does not need to be included in the application's runtime.

## 2. Why Does a Build Need to Generate Source Code?

Certain boilerplate tasks can be generated automatically from structured declarations, reducing repetitive code and keeping related parts synchronized.

For example, a developer declares:

```java
@GenerateGreeting
public class Customer {
}
```

The processor can generate `CustomerGreeting.java`:

```java
public final class CustomerGreeting {
    public static String message() {
        return "Hello from Customer";
    }
}
```

The compiler then compiles both `Customer.java` and `CustomerGreeting.java` into `.class` files. Developers can call the generated class as part of the application.

Real-world use cases:

| Task | Example using annotation processing |
|---|---|
| Mapping between data types | MapStruct generates implementations of mapper interfaces |
| Dependency injection | Dagger generates factories and component implementations |
| Service registration | AutoService generates `META-INF/services/...` files |
| API or convention validation | Processor checks annotations and emits diagnostics at compile time |
| Generating adapters/boilerplate | Processor creates builders, metadata, or helper classes from declarations |

Not every tool with the word "annotation" is an annotation processor. Some frameworks read annotations via reflection at runtime; some plugins analyze bytecode after compilation; some tools use compiler plugins or custom source transformations. Check a library's actual mechanism before deciding how to configure dependencies.

## 3. Annotations, Retention, and Processors

An annotation can be declared as follows:

```java
package com.example.codegen;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface GenerateGreeting {
}
```

Three notable elements:

- `@Target(ElementType.TYPE)` restricts the annotation to type declarations such as classes, interfaces, enums, or records.
- `@Retention(RetentionPolicy.SOURCE)` keeps the annotation in source code for the compiler/processor to read, without storing it in bytecode.
- `@interface` declares an annotation type.

### 3.1. Three Retention Policies

| Retention | Where does the annotation exist? | Common purpose |
|---|---|---|
| `SOURCE` | Source code and compile model; discarded from class files | Annotations used only for builds, code generation, or compile-time checks |
| `CLASS` | Stored in class files, not required via runtime reflection | Metadata for bytecode tools or processors at appropriate stages |
| `RUNTIME` | Stored in class files and readable via reflection | Frameworks needing to inspect annotations while the application runs |

An annotation processor can process `SOURCE` annotations because the processor runs while the compiler is still analyzing source code. There is no need to set retention to `RUNTIME` just so a processor can see the annotation.

If the same annotation is both used for code generation in the build and needed by a framework at runtime, `RUNTIME` can be chosen. However, weigh the actual purpose and do not retain metadata longer than needed.

## 4. The Annotation Processing Lifecycle

Annotation processing occurs in one or more **rounds**. The compiler locates configured processors, initializes them, and invokes `process` with the annotation set and relevant elements in the current round.

General flow:

```text
Initial source code
       |
       v
Compiler finds and initializes processors
       |
       v
Round 1: processor reads annotations/model
       |
       +----> generates .java / resources
       |              |
       |              v
       |       Compiler receives new sources
       |              |
       +--------------+
       |
       v
Subsequent round if new sources exist
       |
       v
Final round: processingOver() = true
       |
       v
Compiler finishes compiling and produces .class files
```

A processor can generate additional sources. Those new sources are fed into subsequent rounds for other processors or the compiler to handle. The process finishes when no new sources remain to process and the compiler enters the final round.

### 4.1. `process` and `RoundEnvironment`

A processor typically extends `AbstractProcessor` and implements the method:

```java
boolean process(
    Set<? extends TypeElement> annotations,
    RoundEnvironment roundEnv
)
```

Where:

- `annotations` are the annotation types the processor is interested in during this round.
- `roundEnv` provides the annotated elements and round state.
- `roundEnv.getElementsAnnotatedWith(...)` finds elements carrying an annotation.
- `roundEnv.processingOver()` indicates whether the final round has been reached.
- `roundEnv.errorRaised()` indicates whether errors were emitted in previous rounds.

Processors can create files via `Filer`, emit messages via `Messager`, and query types/packages via `Elements` and `Types` through `ProcessingEnvironment`.

### 4.2. Return Value of `process`

If a processor returns `true`, it indicates that the annotation types in that round have been claimed/consumed by the processor. If it returns `false`, other processors can still process those annotation types.

This is useful when multiple processors care about an annotation or annotations operate in a coordinated processor ecosystem. Do not return `true` arbitrarily if the processor did not actually handle the annotation.

### 4.3. Avoiding Duplicate File Generation

Within a single compilation, `Filer` does not permit creating the same output file multiple times. If a processor tries to recreate a qualified name already created during compilation, the compiler may throw `FilerException` or a corresponding error.

Processors should:

- Generate files with stable, unique names.
- Validate input elements before creating outputs.
- Avoid recreating files in subsequent rounds once already handled.
- Handle cases where an annotation is applied to multiple elements.
- Emit clear diagnostics when inputs conflict or are invalid.

## 5. Writing a Simple Annotation Processor

To illustrate, let us build a processor that reads `@GenerateGreeting` on a class and generates a class with the `Greeting` suffix.

Example module structure:

```text
greeting-annotations/
└── src/main/java/com/example/codegen/
    └── GenerateGreeting.java

greeting-processor/
└── src/main/java/com/example/codegen/
    └── GreetingProcessor.java

app/
└── src/main/java/com/example/app/
    └── Customer.java
```

In a real project, the annotation API and processor are typically split into separate artifacts/modules so consumers only depend on the annotation at compile time and place the processor on the processor path. The layout above clarifies each part's responsibility.

### 5.1. Annotation Type

File `GenerateGreeting.java`:

```java
package com.example.codegen;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface GenerateGreeting {
}
```

### 5.2. Processor Implementation

File `GreetingProcessor.java`:

```java
package com.example.codegen;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;

import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.FilerException;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.PackageElement;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("com.example.codegen.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_21)
public final class GreetingProcessor extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return true;
        }

        for (Element element : roundEnv.getElementsAnnotatedWith(GenerateGreeting.class)) {
            if (element.getKind() != ElementKind.CLASS) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateGreeting can only be used on a class",
                        element);
                continue;
            }

            TypeElement type = (TypeElement) element;
            PackageElement pkg = processingEnv.getElementUtils().getPackageOf(type);
            String packageName = pkg.isUnnamed()
                    ? ""
                    : pkg.getQualifiedName().toString();

            String generatedSimpleName = type.getSimpleName() + "Greeting";
            String qualifiedName = packageName.isEmpty()
                    ? generatedSimpleName
                    : packageName + "." + generatedSimpleName;

            try {
                JavaFileObject sourceFile = processingEnv.getFiler()
                        .createSourceFile(qualifiedName, type);

                try (Writer writer = sourceFile.openWriter()) {
                    if (!packageName.isEmpty()) {
                        writer.write("package " + packageName + ";\n\n");
                    }

                    writer.write("public final class " + generatedSimpleName + " {\n");
                    writer.write("    private " + generatedSimpleName + "() {}\n");
                    writer.write("    public static String message() {\n");
                    writer.write("        return \"Hello from "
                            + type.getSimpleName() + "\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }
            } catch (FilerException ex) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Source already created or duplicated: " + qualifiedName,
                        element);
            } catch (IOException ex) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Unable to create source " + qualifiedName + ": " + ex.getMessage(),
                        element);
            }
        }

        return true;
    }
}
```

This is an introductory example. Production processors need thorough handling of string escaping, nested types, package names, multiple element kinds, generic types, and name collisions. Do not concatenate user data directly into source code without escaping special characters.

### 5.3. Registering the Processor for Compiler Discovery

With the traditional service discovery mechanism, add the file:

```text
META-INF/services/javax.annotation.processing.Processor
```

The file contains fully qualified processor names, one per line:

```text
com.example.codegen.GreetingProcessor
```

This file must be packaged inside the processor JAR. If the build tool configures processors explicitly by class name or processor path, automatic discovery may not be strictly needed, yet service registration remains a common convention when distributing processors.

For Java modules with `module-info.java`, the processor module can register the service using a `provides` declaration:

```java
module com.example.greeting.processor {
    requires java.compiler;
    provides javax.annotation.processing.Processor
        with com.example.codegen.GreetingProcessor;
}
```

When distributing a processor as a module, ensure the module path and module descriptor match how the build tool launches the compiler/processor.

### 5.4. Using the Annotation in an Application

File `Customer.java`:

```java
package com.example.app;

import com.example.codegen.GenerateGreeting;

@GenerateGreeting
public class Customer {
}
```

After annotation processing, the compiler receives the generated `CustomerGreeting.java` source in package `com.example.app`. The application can invoke that class:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println(CustomerGreeting.message());
    }
}
```

If the processor does not run, `CustomerGreeting` is not created and compilation reports a missing symbol. If the source is created but not compiled, or the output directory is not included in the source set, the application can still lack the class at runtime.

## 6. Using `javac` Directly with an Annotation Processor

The compiler provides options to specify processors and where generated sources are stored:

| Option | Meaning |
|---|---|
| `-processorpath` or `--processor-path` | Where to find annotation processors and their dependencies |
| `-processor` | Explicitly specifies processor names to run |
| `-s <dir>` | Directory to store generated sources |
| `-d <dir>` | Directory to store class files |
| `-proc:none` | Disables annotation processing |
| `-proc:only` | Runs only annotation processing without normal compilation |
| `-proc:full` | Requests both annotation processing and full compilation |
| `--processor-module-path` | Where to find processors packaged as modules |

Example on Linux/macOS:

```bash
javac \
  -cp greeting-annotations.jar \
  -processorpath "greeting-processor.jar:greeting-annotations.jar" \
  -processor com.example.codegen.GreetingProcessor \
  -s build/generated-sources \
  -d build/classes \
  src/main/java/com/example/app/Customer.java \
  src/main/java/com/example/app/Main.java
```

On Windows, the separator between classpath/processor path entries is `;`:

```bat
javac -cp greeting-annotations.jar -processorpath "greeting-processor.jar;greeting-annotations.jar" -processor com.example.codegen.GreetingProcessor -s build\generated-sources -d build\classes src\main\java\com\example\app\Customer.java src\main\java\com\example\app\Main.java
```

In this command:

- `-cp` supplies the annotation API so the compiler understands `@GenerateGreeting`.
- `-processorpath` supplies the processor and dependencies needed by the processor when running.
- `-processor` specifies the exact processor.
- `-s` selects the generated source output directory.
- `-d` selects the class output directory.

The compile classpath and processor path have distinct responsibilities. Placing a processor on the application's runtime classpath is not the standard way to configure annotation processing.

## 7. Maven: Configuring Annotation Processors

With Maven, annotation processors are typically configured in the Maven Compiler Plugin. Separating the annotation API and processor into distinct artifacts keeps application dependencies clear.

Example POM:

```xml
<dependencies>
    <!-- Annotation type used by application source code -->
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>greeting-annotations</artifactId>
        <version>1.0.0</version>
        <scope>provided</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>21</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>greeting-processor</artifactId>
                        <version>1.0.0</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Here:

- `greeting-annotations` is on the compile classpath so source code can import the annotation.
- `greeting-processor` is supplied to the compiler as an annotation processor.
- The processor path is managed separately from the application's runtime dependencies.
- The Maven Compiler Plugin invokes the compiler and integrates generated sources into compilation.

The default generated source path typically resides under `target/generated-sources/annotations`. The compiler plugin manages the annotation processing source output; do not manually add the same directory multiple times or commit generated files into Git.

### 7.1. Specifying Explicit Processors

When you need to control which processors run, the Maven Compiler Plugin supports processor configuration according to the corresponding plugin/JDK version. You can use `<annotationProcessors>` to list processor names when the project needs an explicit list.

Example configuration:

```xml
<configuration>
    <annotationProcessors>
        <annotationProcessor>com.example.codegen.GreetingProcessor</annotationProcessor>
    </annotationProcessors>
    <annotationProcessorPaths>
        <path>
            <groupId>com.example</groupId>
            <artifactId>greeting-processor</artifactId>
            <version>1.0.0</version>
        </path>
    </annotationProcessorPaths>
</configuration>
```

Declaring only the processor path without the annotation API on the compile classpath can prevent application source code from importing the annotation. Conversely, declaring only the annotation API does not guarantee the processor is discovered and run.

### 7.2. Verifying the Maven Build

Run compilation with verbose logging:

```bash
./mvnw -X clean compile
```

Observe the compiler arguments, processor path, and processor messages. You can inspect the directories:

```text
target/
├── classes/
│   └── ...
└── generated-sources/
    └── annotations/
        └── ...
```

If the generated sources directory is empty, check whether the processor is configured, whether the annotation appears on source elements, whether the processor claims the right annotation, and whether the compiler actually runs processing.

## 8. Gradle: `annotationProcessor` and Generated Sources

The Gradle Java plugin provides a dedicated configuration for annotation processors. Do not declare a processor as an `implementation` dependency simply because it is used during compilation.

Kotlin DSL example:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    compileOnly("com.example:greeting-annotations:1.0.0")
    annotationProcessor("com.example:greeting-processor:1.0.0")

    testCompileOnly("com.example:greeting-annotations:1.0.0")
    testAnnotationProcessor("com.example:greeting-processor:1.0.0")
}
```

With Groovy DSL:

```groovy
dependencies {
    compileOnly 'com.example:greeting-annotations:1.0.0'
    annotationProcessor 'com.example:greeting-processor:1.0.0'

    testCompileOnly 'com.example:greeting-annotations:1.0.0'
    testAnnotationProcessor 'com.example:greeting-processor:1.0.0'
}
```

`annotationProcessor` is for processors running when compiling main sources. `testAnnotationProcessor` is for processors running when compiling test sources. If an annotation is only used in main sources, test configurations are unnecessary unless tests also use that annotation.

### 8.1. Default Generated Source Directories

With the Java plugin, Gradle typically places annotation-processing-generated sources in directories such as:

```text
build/generated/sources/annotationProcessor/java/main/
build/generated/sources/annotationProcessor/java/test/
```

These sources are wired into the corresponding compilation tasks. When running `compileJava`, Gradle prepares the processor path, executes the compiler, and collects generated sources. You do not need to manually add generated source directories to `sourceSets` when using the Java plugin's standard annotation processing.

When the `clean` task deletes `build/`, generated sources are regenerated on the next build. Therefore, do not hand-edit or commit files inside generated output directories.

### 8.2. Distinguishing Annotation Processors from Custom Source-Generating Tasks

Not all code generation uses JSR 269. A Gradle plugin may register a dedicated task to generate `.java` files from an OpenAPI schema, Protocol Buffers, a grammar, or configuration files.

With a custom task, declare the task's output and wire it into the source set/compile task using Gradle APIs. General example:

```kotlin
val generatedApiDir = layout.buildDirectory.dir("generated/sources/api/main")

val generateApi by tasks.registering {
    outputs.dir(generatedApiDir)

    doLast {
        // Invoke generator and write sources into generatedApiDir.get().asFile
    }
}

sourceSets.main {
    java.srcDir(generatedApiDir)
}

tasks.named<JavaCompile>("compileJava") {
    dependsOn(generateApi)
}
```

This only illustrates connecting task outputs to a source set; an actual generator task must accurately declare inputs/outputs and generate files before compilation. Annotation processors are coordinated by the Gradle Java plugin via `annotationProcessor`; custom generator tasks have their own lifecycle and task dependencies.

## 9. Annotation Processor Path Differs from Compile Classpath and Runtime Classpath

Three dependency environments must be distinguished:

| Path | Required components | Who uses it? |
|---|---|---|
| Compile classpath | Annotation APIs, libraries referenced by source code | Java compiler when compiling application sources |
| Processor path | Annotation processors and the processors' own dependencies | Compiler host when running processors |
| Runtime classpath/module path | Application classes and libraries needed when executing the application | Application JVM |

For example, an application using MapStruct:

- Annotation APIs such as `org.mapstruct.Mapper` must be on the compile classpath.
- The MapStruct processor must be on the annotation processor path.
- Generated mapper implementations become application classes.
- The processor itself usually does not need to be on the runtime classpath after compilation.

Putting a processor in `implementation` can push it into the runtime dependency graph/packaging unnecessarily. Declaring only the processor in `annotationProcessor` while forgetting the annotation API can prevent source code from compiling because the annotation type cannot be found.

## 10. Modern JDKs and Activating Annotation Processing

Do not rely on the assumption that the compiler always automatically runs every processor found on the classpath. With modern JDKs, especially starting from JDK 23, running annotation processors must be explicitly configured via compiler/build tool mechanisms; projects should specify the processor path or processors to run rather than relying on implicit discovery.

Explicit activation methods at the `javac` level include:

- Specifying processors with `-processor`.
- Providing `--processor-path` or `--processor-module-path`.
- Selecting an appropriate annotation processing mode with `-proc` when needed.

Maven Compiler Plugin and the Gradle Java plugin provide dedicated configurations to pass the processor path. Declaring `annotationProcessor` in Gradle or `annotationProcessorPaths` in Maven makes build intent explicit and reduces reliance on compiler scanning of the compile classpath.

When upgrading the JDK and a processor stops running, check compiler options and build tool/plugin versions. Do not jump to the conclusion that source annotations are wrong if generated sources suddenly stop appearing after changing JDKs.

## 11. Annotation Processors and Common Tools

Several libraries use annotation processing in different ways:

### MapStruct

MapStruct reads mapper interfaces and mapping annotations to generate Java implementations at compile time. The application's compile classpath needs the MapStruct API; the processor is declared on the annotation processor path.

Conceptual example:

```java
@Mapper
public interface CustomerMapper {
    CustomerDto toDto(Customer customer);
}
```

The processor generates an implementation of `CustomerMapper`, avoiding manual mapper code. If the processor does not run, the application may report missing implementations or fail when a framework looks up beans.

### Dagger

Dagger uses annotation processing to generate factories and component implementations from annotations such as `@Component`, `@Module`, and `@Inject`. Generated code is part of the compile output; the application's runtime dependencies are the required API/runtime components, not the processor used to generate code.

### AutoService

AutoService can generate `META-INF/services` metadata from the `@AutoService` annotation. If the processor does not run or resources are not included in the JAR, `ServiceLoader` may fail to find the provider even when the implementation class is compiled.

### Lombok

Lombok uses annotation processing and integrates deeply with the compiler to support constructs such as getters, setters, constructors, or builders. Because Lombok's operation involves compiler- and IDE-specific details, configure plugin/processor versions compatible with the JDK and IDE in use. In projects, Lombok is typically declared as compile-only and on the annotation processor path per Lombok's version documentation.

## 12. Incremental Annotation Processing

Build tools can optimize by processing only affected sources instead of recompiling the entire project. Annotation processors must follow the build tool's incremental contract so Gradle knows each input's impact on generated outputs.

Gradle categorizes processors into common types:

- **Isolating**: each output is generated from a single input type; changing one type only requires regenerating its corresponding output.
- **Aggregating**: outputs depend on a collection of multiple inputs; changing one input may affect aggregated outputs.
- **Dynamic**: the processor declares its behavior type via Gradle's supported mechanism and can decide at processing runtime.

A processor can declare its incremental type in a JAR metadata file:

```text
META-INF/gradle/incremental.annotation.processors
```

The content lists the processor name and corresponding type, for example:

```text
com.example.codegen.GreetingProcessor,isolating
```

Only declare `isolating` if the processor genuinely satisfies isolating rules. If an output aggregates across multiple sources yet is misdeclared, Gradle may skip needed inputs or produce inaccurate results during incremental builds. If a processor does not support incremental processing, the build still runs, though Gradle may have to reprocess more broadly.

### 12.1. Rules for Designing Incremental-Friendly Processors

- Tie generated outputs to explicit inputs.
- Pass originating elements into `Filer.createSourceFile`/`createResource` where appropriate.
- Do not arbitrarily read files outside the source model without declaring dependencies.
- Avoid global outputs when the processor can generate per-type outputs.
- If generating an aggregated registry, classify the processor as aggregating.
- Do not write files outside output locations managed by the build tool.

Incremental processing is a technical contract, not an arbitrary speed label. If a processor has side effects or reads undeclared data, caching and incremental builds can yield incorrect results.

## 13. Where Do Generated Sources Live and Should They Be Committed?

Generated sources typically reside in build output, separate from human-maintained sources.

| Tool | Typical directory |
|---|---|
| Maven Compiler Plugin | `target/generated-sources/annotations/` |
| Gradle Java plugin, main | `build/generated/sources/annotationProcessor/java/main/` |
| Gradle Java plugin, test | `build/generated/sources/annotationProcessor/java/test/` |
| Custom generator task | Usually under `build/generated/...` or `target/generated-sources/...` per configuration |

Typically, generated sources are not committed because:

- Files can be regenerated from sources, annotations, and processor versions.
- Generated code can be verbose and noisy in code reviews.
- Committing generated files can lead to drift between outputs and the current processor.
- A clean build must be able to regenerate outputs when properly configured.

Some projects intentionally commit generated code because consumers do not run generators or release workflows require specific source artifacts. That is a project decision requiring a clear rationale and a way to verify outputs stay synchronized. For standard annotation processing, let the build tool manage generated directories and ignore them in `.gitignore` via appropriate `build/` or `target/` ignore rules.

Do not hand-edit files in generated directories. To change behavior, edit annotations, source inputs, the processor, or build configuration. Manual edits will be overwritten on clean/rebuild and will not reproduce in CI.

## 14. Investigating and Debugging When Code Is Not Generated

When a generated class does not appear, trace from inputs to outputs:

### Step 1 — Is the annotation on the source element?

Verify the annotation import is correct, the target is valid, and the annotation is placed on the element kind the processor searches for. If a processor only supports `ElementKind.CLASS` while the annotation is on an interface, the processor may skip it or emit an error.

### Step 2 — Is the processor on the processor path?

With Gradle, check `annotationProcessor`/`testAnnotationProcessor` dependencies. With Maven, check `annotationProcessorPaths` and the Maven Compiler Plugin version. With `javac`, check `-processorpath` or `--processor-path`.

### Step 3 — Is the processor discovered/activated?

Check the processor name, `META-INF/services/javax.annotation.processing.Processor` service registration, module descriptor if present, and compiler options. If the build tool configures processors explicitly, verify the class name has the exact package.

### Step 4 — Did the processor emit diagnostics?

Use `Messager` to emit `NOTE`, `WARNING`, or `ERROR` messages. `ERROR` can fail compilation; inspect compiler logs for the first reported message rather than looking only at the final error.

### Step 5 — Are generated sources written to the right directory?

Check `javac`'s `-s`, Maven's `target/generated-sources/annotations`, or Gradle's `build/generated/sources/annotationProcessor/...`. If files land in a directory not managed by the compile task, the compiler may not compile them.

### Step 6 — Are there conflicts or duplicate file creations?

If multiple processors generate the same qualified name, or a processor runs across multiple rounds and recreates a file, `FilerException` may occur. Check output names, originating elements, and deduplication logic.

### Step 7 — Are the JDK and processor versions compatible?

A processor may depend on internal compiler APIs or assumptions about compiler internals. After upgrading the JDK, check processor and build plugin versions. Using standard `javax.lang.model`/`javax.annotation.processing` APIs is generally more resilient than accessing compiler internals.

## 15. Useful Commands and Locations When Investigating

### Maven

```bash
# Re-run clean compile and show verbose logs
./mvnw -X clean compile

# View project dependency graph
./mvnw dependency:tree

# List generated source outputs after compilation
```

Manual inspection:

```text
target/generated-sources/annotations/
target/classes/
```

`target/generated-sources/annotations` shows whether the processor created sources; `target/classes` shows whether generated sources were compiled into classes.

### Gradle

```bash
# Compile main sources with detailed logs
./gradlew clean compileJava --info

# View resolved processor dependencies
./gradlew dependencies --configuration annotationProcessor

# View test processors
./gradlew dependencies --configuration testAnnotationProcessor
```

Inspect:

```text
build/generated/sources/annotationProcessor/java/main/
build/classes/java/main/
```

If a processor is only declared for main while annotations appear in `src/test/java`, declare `testAnnotationProcessor` accordingly.

### `javac`

You can enable annotation processing details with appropriate compiler options, such as `-XprintRounds` and `-XprintProcessorInfo` on supporting JDKs. They help observe which processors are invoked and which rounds take place.

For example:

```bash
javac \
  -XprintRounds \
  -XprintProcessorInfo \
  -processorpath processor.jar \
  -processor com.example.codegen.GreetingProcessor \
  -s build/generated-sources \
  -d build/classes \
  src/main/java/com/example/app/Customer.java
```

## 16. Common Errors and How to Fix Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| `cannot find symbol` for expected generated class | Processor did not run or generated source output was not compiled | Check processor path, annotations, generated source directory |
| `package ... does not exist` for annotation | Annotation API missing from compile classpath | Declare annotation artifact in appropriate compile/compileOnly scope |
| Processor not found | Missing processor path, wrong class name, or missing service registration | Check `annotationProcessorPaths`, Gradle `annotationProcessor`, service file/module descriptor |
| Generated sources missing on newer JDK | Processor discovery/activation changed or unclear compiler options | Configure processors explicitly and update build plugins/processors |
| `FilerException: Attempt to recreate a file` | Multiple attempts to create the same output in one compilation | Avoid duplicate creation, pick unique names, control rounds |
| `NoClassDefFoundError` when processor runs | Processor's own dependency missing on processor path | Declare transitive dependencies / complete processor path |
| `UnsupportedClassVersionError` loading processor | Processor built with JDK newer than compiler-running JDK | Use a processor compatible with the build's JDK |
| IDE shows errors while CLI build succeeds | IDE has not synced annotation processor configuration | Reload Gradle/Maven project, enable annotation processing if required by IDE |
| CLI build succeeds while CI generates no code | CI uses different JDK, wrapper, or settings; processor dependency fails to resolve | Compare JDK, wrapper, repositories, and processor path |
| Generated files exist but runtime app lacks classes | Sources not compiled/packaged or files outside outputs | Check `target/classes`, `build/classes`, and final artifact |
| Generated resources missing from JAR | Processor wrote resources to wrong output location or packaging skipped them | Use `Filer` and verify resource output/packaging tasks |

## 17. Impact of IDE and CI

IDEs may provide separate annotation processing integration to display generated code in the editor. Some IDEs automatically sync the processor path from Maven/Gradle; some require enabling annotation processing or refreshing the project.

If the IDE shows red errors while `./mvnw compile` or `./gradlew compileJava` succeeds, check whether the IDE properly imported the build model. Conversely, if the IDE works while CI fails, do not rely on a processor manually configured in the IDE; ensure the build file explicitly declares the annotation API, processor dependencies, and appropriate JDK.

CI should build from a clean state or controlled workspace to confirm generated sources are genuinely produced from inputs. If a build only succeeds when stale generated files remain in the workspace, the workflow may rely on undeclared outputs or accidentally committed generated sources.

## 18. Security and Reliability of Annotation Processors

An annotation processor is code executed on the build machine. A processor can read sources/models, create files, and execute logic inside the build process. Therefore, processor dependencies must be treated as build-time dependencies affecting the software supply chain.

Good practices:

- Only use processors from trusted sources and controlled versions.
- Declare a separate processor path; avoid placing all runtime libraries onto the processor path.
- Pin processor and build plugin versions per project policy.
- Review dependency changes when upgrading processors.
- Do not let processors write arbitrary files outside build outputs without clear justification.
- Do not put secrets into sources or annotation parameters for processors to print in logs.
- Ensure generated sources are reproducible from commits and locked/controlled dependencies.

Because processors run in CI, a malicious or compromised processor can affect the build environment and artifacts. Dependency review, repository policies, and version controls apply just as importantly to processors as to application dependencies.

## 19. General Flow from Annotation to Artifact

A build using annotation processing can be visualized as follows:

```text
Source code + Annotation API
             |
             v
Build tool resolves processor dependencies
             |
             v
Compiler launches annotation processor
             |
             v
Processor reads elements/model and annotations
             |
             v
Filer generates sources/resources into build output
             |
             v
Compiler compiles initial sources + generated sources
             |
             v
Class files + resources
             |
             v
Packaging task creates JAR/WAR
```

The processor is a build-time component; generated sources and classes are build outputs; runtime only needs the properly packaged or distributed classes/resources. If runtime requires a processor to generate code at application startup, that is a different architecture and no longer standard compile-time JSR 269 annotation processing.

## 20. Things to Remember

- Annotation processing is a compile-time mechanism under JSR 269, not runtime annotation reflection.
- Processors read annotations/models and can generate Java sources, resources, or metadata.
- The compiler processes generated sources in subsequent rounds and compiles them into classes.
- The annotation API is needed on the compile classpath; the processor and its dependencies are needed on the processor path; runtime only needs outputs actually used by the application.
- Maven configures processors via the Maven Compiler Plugin, typically through `annotationProcessorPaths`; Gradle uses `annotationProcessor` and `testAnnotationProcessor`.
- Generated sources typically live in `target/generated-sources/annotations` or `build/generated/sources/annotationProcessor/...`.
- Do not hand-edit generated sources and generally do not commit build output directories.
- Processors must avoid duplicate file generation and should declare accurate incremental behavior for Gradle build optimization.
- When upgrading JDKs, verify processor discovery/activation, processor compatibility, and build plugin versions.
- Always inspect generated sources, compiled classes, and the final artifact to identify whether a failure lies in processing, compilation, or packaging.

When a class expected to be generated fails to appear, trace step by step: is the annotation in source code, is the processor resolved and activated, did the processor create files in the right directory, did the compiler compile those files, and did packaging include the class in the artifact? This tracing approach separates processor configuration errors from compile or packaging errors while keeping builds reproducible across developer machines and CI.
