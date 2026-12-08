# Separating the Annotation Processor Path from Application Libraries

In a Java project, there are libraries called by the application at runtime and libraries that participate only during compilation to generate or validate source code. These two groups serve different roles, so they should not share a single classpath without good reason.

Tools such as Lombok, MapStruct, Dagger, or a team's custom annotation processor execute during compilation. They read annotations and type information, and can generate additional Java code or report compile errors. The application generally does not need to carry those processors into runtime. Gradle provides a dedicated `annotationProcessor` configuration to place processors onto the **processor path**, separated from the application's **compile classpath** and **runtime classpath**.

Separating paths properly keeps the dependency graph clean, avoids accidentally packaging build tools into the product, reduces version conflicts, and makes troubleshooting code generation easier.

## 1. At Which Stage Does Annotation Processing Occur?

Annotation processing is part of Java compilation. The compiler can detect annotations on classes, methods, fields, parameters, or other source elements and invoke configured annotation processors.

A processor can:

- Read annotations and type information in the program.
- Validate annotation usage rules and report errors if source code is invalid.
- Generate additional `.java` files for the compiler to compile alongside the initial source code.
- Generate resources or metadata for subsequent build steps.
- Generate supporting code for dependency injection, mapping, serialization, or other frameworks.

For example, a class with an annotation:

```java
import lombok.Getter;

@Getter
public class Customer {
    private final String name;

    public Customer(String name) {
        this.name = name;
    }
}
```

Lombok participates in compilation so the compiler sees the accessors generated from the annotation. The processor is not a library that the application needs to call like an ordinary service at runtime.

Another example is MapStruct. The processor reads mapper interfaces and generates corresponding Java implementations:

```java
@Mapper
public interface CustomerMapper {
    CustomerDto toDto(Customer customer);
}
```

During the build, the processor creates the mapper implementation class for the compiler to compile. The application uses the generated implementation at runtime, but generally does not need to include the `mapstruct-processor` artifact itself at runtime.

## 2. Distinguishing Three Paths: Compile, Processor, and Runtime

A Java build typically needs to distinguish at least three classpath groups:

| Path | Who uses it? | What dependencies does it contain? | Is it packaged into the application? |
|---|---|---|---|
| Compile classpath | Java compiler when compiling sources | APIs and libraries referenced by source code | Depends on configuration; `implementation` usually includes runtime, `compileOnly` does not |
| Annotation processor path | Compiler when loading and running annotation processors | Processors and the processors' own dependencies | Does not automatically become a runtime dependency of the application |
| Runtime classpath | JVM when running the application or tests | Libraries required during execution | Typically included in the distribution package per the project's packaging method |

Simple diagram:

```mermaid
flowchart TD
    A[Java source files] --> B[Java compiler]
    C[Compile classpath] --> B
    D[Annotation processor path] --> E[Annotation processors]
    E --> B
    B --> F[Class files]
    E --> G[Generated source files]
    G --> B
    F --> H[Application artifact]
    I[Runtime dependencies] --> H
    H --> J[JVM runtime]
```

The compile classpath provides classes that source code references. The processor path provides code for annotation processing tools. The runtime classpath provides libraries required when running the application. An artifact can appear in multiple groups if it genuinely serves multiple roles, though you should not add a dependency to every configuration just "to be safe."

### Example of the Difference

Suppose a project uses a library `api-model` and a processor `model-generator`:

- Source code imports annotations or APIs from `api-model`, so that artifact is needed on the compile classpath.
- The compiler needs to run `model-generator`, so the processor is needed on the annotation processor path.
- If bytecode or the application calls `api-model` classes at runtime, that API is needed on the runtime classpath.
- The application does not call `model-generator`, so the processor generally does not need to be on the runtime classpath.

This is why separate configurations make sense: each dependency is declared according to its exact intended purpose.

## 3. Gradle Provides the `annotationProcessor` Configuration

When applying the Java Plugin, Gradle creates the `annotationProcessor` configuration for the main source set's annotation processors. Dependencies declared here are used to configure the processor path for the corresponding Java compilation tasks.

Groovy DSL example:

```groovy
plugins {
    id 'java'
}

dependencies {
    annotationProcessor 'com.example:code-generator:1.2.0'
}
```

Kotlin DSL example:

```kotlin
plugins {
    java
}

dependencies {
    annotationProcessor("com.example:code-generator:1.2.0")
}
```

Gradle uses dependencies from this configuration to set `annotationProcessorPath` for `JavaCompile`. Required transitive dependencies of the processor are also resolved via that configuration's dependency graph.

With the Java Plugin, the corresponding configuration for the test source set is `testAnnotationProcessor`. Additional source sets also receive their own annotation processor configurations named after the source set, such as `integrationTestAnnotationProcessor` if the project declares an `integrationTest` source set.

Do not create a custom `javac` task just to run processors. Use `compileJava`, `compileTestJava`, and the configurations provided by the Java Plugin, unless the project has a special compilation workflow.

## 4. Why Not Declare Processors in `implementation`?

`implementation` is for dependencies a project needs to compile and run its implementation. These dependencies can become part of the runtime dependency graph and published metadata depending on the component type.

An annotation processor, however, is a build-time tool. If a processor is declared only in `implementation`, several consequences can occur:

- The processor enters the runtime dependency graph even though the application does not need to run it.
- Released artifacts may pull in unnecessary build-time dependencies.
- The runtime classpath becomes larger and harder to control.
- Version conflicts may occur between processor dependencies and application libraries.
- Readers of the build script struggle to distinguish application APIs from code generation tools.

The standard correct configuration is:

```groovy
dependencies {
    implementation 'com.example:application-api:2.0.0'
    annotationProcessor 'com.example:code-generator:1.2.0'
}
```

If the processor needs a dedicated supporting library, declare that library in the processor's dependency graph (usually the processor artifact already declares its transitive dependencies). Do not place all processor dependencies into `implementation` merely so the compiler can load the processor.

## 5. Annotation Types and Annotation Processors Are Two Different Things

A common mistake is thinking that declaring `annotationProcessor` alone is enough for all annotations. In reality, you must distinguish:

1. **Annotation API:** the annotation types that source code imports and uses, such as `lombok.Getter` or `org.mapstruct.Mapper`.
2. **Annotation processor:** the code loaded by the compiler to process annotations, such as the Lombok processor or `mapstruct-processor`.

The annotation type must be on the compile classpath so the compiler resolves the annotation in source code. The processor must be on the processor path so the compiler loads and executes it.

Some libraries ship both the annotation API and processor in a single artifact; others split them into two separate artifacts.

| Library/tool | Annotation/API | Processor |
|---|---|---|
| Lombok | `org.projectlombok:lombok` | Same Lombok artifact additionally placed in `annotationProcessor` |
| MapStruct | `org.mapstruct:mapstruct` | `org.mapstruct:mapstruct-processor` |
| Dagger | `com.google.dagger:dagger` | `com.google.dagger:dagger-compiler` |
| Internal processor | Team-defined annotation API | Separate processor implementation artifact or combined artifact depending on design |

Configure both roles according to the library's design. Not every annotation API is needed at runtime; choosing `compileOnly` versus `implementation` depends on whether application classes or generated code reference that API at runtime.

## 6. Lombok Example: `compileOnly` Combined with `annotationProcessor`

Lombok is a common example because the same artifact serves as both the annotation API and the processor.

Groovy DSL:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.32'
    annotationProcessor 'org.projectlombok:lombok:1.18.32'

    testCompileOnly 'org.projectlombok:lombok:1.18.32'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.32'
}
```

Kotlin DSL:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    compileOnly("org.projectlombok:lombok:1.18.32")
    annotationProcessor("org.projectlombok:lombok:1.18.32")

    testCompileOnly("org.projectlombok:lombok:1.18.32")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.32")
}
```

The version in the example is illustrative; choose a version compatible with your project's JDK and Gradle.

- `compileOnly` lets the compiler find Lombok annotation types in main source code without automatically putting Lombok on the runtime classpath.
- `annotationProcessor` supplies Lombok to the compiler to process annotations in the main source set.
- `testCompileOnly` supplies annotation types if test code uses Lombok annotations.
- `testAnnotationProcessor` runs the processor when compiling test code.

If tests do not use Lombok annotations, the corresponding two test configurations may be unnecessary. Declare them per source set that actually uses the annotations.

Do not declare only:

```groovy
dependencies {
    implementation 'org.projectlombok:lombok:1.18.32'
}
```

That configuration puts Lombok in application dependencies without explicitly expressing the processor path. With modern Gradle, declare processors in their dedicated configuration.

## 7. MapStruct Example: API and Processor Split into Two Artifacts

MapStruct provides annotation APIs in the `mapstruct` artifact and the processor in `mapstruct-processor`.

Groovy DSL example:

```groovy
dependencies {
    implementation 'org.mapstruct:mapstruct:1.6.3'
    annotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'
}
```

Kotlin DSL example:

```kotlin
dependencies {
    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}
```

Source code can declare a mapper:

```java
import org.mapstruct.Mapper;

@Mapper
public interface CustomerMapper {
    CustomerDto toDto(Customer customer);
}
```

When `compileJava` runs, the processor reads `@Mapper` and generates an implementation. The `mapstruct` API library and `mapstruct-processor` should use compatible versions, usually the exact same release version.

In the example, `implementation` is chosen for the MapStruct API because generated code or the application may use runtime helpers such as `Mappers.getMapper(...)`. If the project only uses annotations during compilation and generated code does not reference the MapStruct runtime API, you can evaluate `compileOnly` based on the library's contract and how the application retrieves mappers. Do not change scopes mechanically if runtime truly needs classes from the API artifact.

If mappers reside in the test source set, the processor must be declared in `testAnnotationProcessor`; the annotation API must be on `testCompileClasspath` through an appropriate configuration.

## 8. Dagger Example: Separate Compiler Tool for Dependency Injection

Dagger also separates API and compiler. Annotation/utility APIs are provided by the `dagger` artifact, while the processor lives in `dagger-compiler`.

```kotlin
dependencies {
    implementation("com.google.dagger:dagger:2.51.1")
    annotationProcessor("com.google.dagger:dagger-compiler:2.51.1")
}
```

Source code can use annotations:

```java
@Module
public interface NetworkModule {
    @Binds
    HttpClient bindHttpClient(OkHttpClient implementation);
}
```

The processor analyzes the module and generates the required factory/component code. Generated code may reference Dagger APIs, so the API artifact is usually still needed at compile/runtime depending on how the application uses components. The compiler artifact does not need to be packaged just because it participated in code generation.

The Lombok, MapStruct, and Dagger examples illustrate a general rule: **place the annotation API in the configuration required by source/generated code; place the processor implementation in `annotationProcessor`.**

## 9. Annotation Processors for Test Code and Custom Source Sets

Processors are configured per source set. `annotationProcessor` serves the `main` source set by default; do not assume it automatically applies to other source sets.

If test sources use annotations requiring a processor, declare:

```groovy
dependencies {
    testCompileOnly 'org.projectlombok:lombok:1.18.32'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.32'
}
```

If a project has an `integrationTest` source set:

```groovy
sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'
        compileClasspath += sourceSets.main.output
        runtimeClasspath += output + compileClasspath
    }
}
```

The corresponding processor configuration is named after the source set, e.g., `integrationTestAnnotationProcessor`. Dependencies can be declared as:

```groovy
dependencies {
    integrationTestAnnotationProcessor 'com.example:code-generator:1.2.0'
}
```

At the same time, the annotation API must be on that source set's compile classpath if test/integration sources import the annotation. Dependency configurations for a source set must match the compile task it uses.

## 10. Processor Options and Compiler Configuration

A processor can accept configuration options from the compiler. Options are usually passed as `-Akey=value`.

Groovy DSL example:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += [
        '-Amapstruct.defaultComponentModel=spring',
        '-Amapstruct.unmappedTargetPolicy=ERROR'
    ]
}
```

Kotlin DSL:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf(
            "-Amapstruct.defaultComponentModel=spring",
            "-Amapstruct.unmappedTargetPolicy=ERROR"
        )
    )
}
```

Valid option names depend on the processor. The examples above are MapStruct options; other processors may define their own. Consult the processor's documentation rather than inventing option names arbitrarily.

For an internal processor, supported options can be declared in processor code via `@SupportedOptions` or by overriding the corresponding `AbstractProcessor` method. The compiler may warn if given an option not supported by any processor.

### Per-Task Configuration

If main and test require different options, configure specific tasks:

```groovy
tasks.named('compileJava', JavaCompile) {
    options.compilerArgs += ['-Acodegen.mode=production']
}

tasks.named('compileTestJava', JavaCompile) {
    options.compilerArgs += ['-Acodegen.mode=test']
}
```

Keep configuration centralized when all source sets share rules; configure specific tasks when genuine differences exist.

## 11. Where Generated Source Code Is Stored

Annotation processors can generate additional source files during compilation. Gradle manages this output alongside the `JavaCompile` task; with the Java Plugin, generated sources typically live under a build directory such as:

```text
build/
└── generated/
    └── sources/
        └── annotationProcessor/
            └── java/
                ├── main/
                └── test/
```

Exact paths may vary by Gradle version, source set, and task configuration. Inspect task outputs rather than hardcoding paths unless needed.

Generated source is build output, not source files edited directly by developers. Typically:

- Do not hand-edit generated sources; changes will be overwritten on the next build.
- Do not commit generated outputs unless the project workflow explicitly requires it.
- Do not place generated outputs in `src/main/java`.
- When diagnosing issues, inspect generated sources to see what the processor produced.

If a processor generates sources yet the compiler does not compile them, check the `JavaCompile` task, processor execution, generated source directory, and compiler logs. With the standard Gradle Java Plugin, outputs are managed by the corresponding compile task.

## 12. Automatic Processor Discovery and Explicit Processor Selection

Many annotation processors are automatically discovered via service registration in the JAR, typically at:

```text
META-INF/services/javax.annotation.processing.Processor
```

This file lists processor class names so the Java compiler can discover them when the JAR is on the processor path.

Usually you do not need to specify processor names manually. If there is a requirement to restrict which processors run, `javac` supports the `-processor` option to specify processor classes. However, use that only when needed and ensure the list does not accidentally exclude another processor required by the build.

Compiler options such as `-XprintRounds` and `-XprintProcessorInfo` can be used to observe annotation processing rounds and which processors are invoked (depending on JDK/compiler support):

```groovy
tasks.named('compileJava', JavaCompile) {
    options.compilerArgs += ['-XprintRounds', '-XprintProcessorInfo']
}
```

If a processor is not discovered, check:

- Is the processor dependency inside `annotationProcessor`?
- Does the artifact contain proper service registration?
- Is the processor compatible with the JDK/compiler in use?
- Is the processor disabled by `-proc:none`?
- Does the running source set/task have the corresponding processor configuration?
- Does the processor have conditions to run based on annotations or source kinds?

## 13. Disabling Annotation Processing When Needed

The Java compiler has the `-proc:none` option to skip running annotation processing. If this option is passed to `JavaCompile`, processors will not perform their work even when dependencies are present in the processor configuration.

For example:

```groovy
tasks.named('compileJava', JavaCompile) {
    options.compilerArgs += ['-proc:none']
}
```

Use this only when the project intentionally skips running annotation processors. If the project depends on Lombok, MapStruct, Dagger, or another code-generating processor, `-proc:none` can cause compilation to fail because generated code is not created or annotations are left unprocessed.

Do not add `-proc:none` as a workaround for processor warnings without understanding its impact. Identify whichever processor is unwanted and configure the processor path appropriately.

## 14. Annotation Processing and Incremental Builds

Annotation processors can affect incremental compilation. Gradle needs to know what kind of outputs a processor generates and which source scope it may affect.

Gradle supports incremental annotation processing for processors that declare an appropriate processing category, such as:

- **Isolating:** outputs for a source can be tied directly to that source without arbitrarily depending on all other sources.
- **Aggregating:** outputs may depend on multiple sources or the entire source set of a compilation.

Processors must supply incremental metadata via a Gradle-supported mechanism, typically through a metadata file in the JAR. If a processor does not declare or satisfy incremental conditions, Gradle may have to recompile more broadly or cannot use incremental annotation processing for that compilation.

Processor authors should declare the exact incremental processing category. Misdeclaration can cause Gradle to miss regenerating outputs or yield inconsistent results. Build users should use processor versions supporting incremental processing when possible and check logs if compilation repeatedly re-runs everything.

A well-behaved processor must also declare outputs and behavior properly so Gradle can manage the build cache and incremental work. Do not arbitrarily write files outside output directories managed by the compiler/task.

## 15. Impact on the Dependency Graph and Published Artifacts

Separating the processor path prevents build tools from being mistaken for application libraries.

For example, a Java library using Lombok can declare:

```groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.32'
    annotationProcessor 'org.projectlombok:lombok:1.18.32'
}
```

When publishing the library:

- Lombok should not appear as a runtime dependency merely because it was used to generate accessors.
- Consumers receive compiled classes and the library's public API.
- If the library's public API actually uses types from another library, that dependency must be exposed in the appropriate scope.
- The processor is only needed in the library's own build, unless consumers also have to run the processor on their own sources.

With MapStruct or Dagger, the API artifact may be needed at runtime if generated code or the application calls helper/runtime types. Inspect generated code and the library's contract to choose `implementation`, `api`, or `compileOnly` properly. The processor implementation stays in `annotationProcessor`.

Do not publish a processor as a consumer dependency if consumers do not need to run it. For processors developed for others to apply, clearly document how to declare `annotationProcessor` and the corresponding annotation API.

## 16. Diagnosing When Processors Do Not Run or Generated Code Is Missing

Common symptoms:

| Symptom | Possible cause | How to check |
|---|---|---|
| Compiler reports missing annotation type | Missing annotation API on compile classpath | Check `compileClasspath` or `testCompileClasspath` |
| Annotation is present but processor does not run | Missing `annotationProcessor`, wrong service registration, or incompatible processor | Check processor configuration and compiler logs |
| Main compile succeeds but test compile lacks generated types | `testAnnotationProcessor` not declared | Check test processor path |
| Processor class found but missing helper classes | Processor dependency graph missing required dependencies | View `annotationProcessor` dependency graph |
| Runtime missing classes after generated code is used | API/runtime dependency declared with wrong scope | Check `runtimeClasspath` and generated code |
| Processor does not see configuration options | Wrong `-Akey=value` or option placed on another task | Check `compilerArgs` and processor docs |
| Build repeatedly recompiles many sources | Processor lacks incremental support or has unsuitable metadata | Check compile logs and processor incremental support |
| Stale generated sources still appear | Stale build output or wrong task/configuration | Check generated output, task inputs, and run clean to regenerate if needed |

Useful commands:

```bash
./gradlew dependencies --configuration annotationProcessor
./gradlew dependencyInsight --dependency lombok --configuration annotationProcessor
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew compileJava --info
./gradlew compileTestJava --info
```

To inspect test processors, replace the configuration with `testAnnotationProcessor`. If using a custom source set, inspect the configuration corresponding to that source set.

When diagnosing, distinguish dependency resolution errors from processor execution errors. `Could not resolve` is usually a repository/version/credentials issue; compiler exceptions may indicate an incompatible processor, processor logic bug, or invalid source annotations.

## 17. Security and Reliability of Annotation Processors

An annotation processor is code executed on the build machine. It can read sources, access the filesystem within the process's scope, and produce outputs. Consequently, processors must be treated as build tools affecting the software supply chain.

Recommended practices:

- Use processors from trusted sources and controlled repositories.
- Lock or pin versions appropriately; avoid uncontrolled dynamic versions.
- Use dependency verification if the project has a checksum/signature policy.
- Review processor version changes just like plugin or compiler tool updates.
- Do not grant unnecessary credentials to builds running only compile/test.
- Do not let processors write sensitive data into generated sources or logs.
- Check JDK and Gradle compatibility before upgrading.
- For internal processors, test outputs, error handling, and incremental metadata.

Separating processors from runtime dependencies does more than trim the classpath; it clarifies which tools execute during the build and which libraries ship inside the application.

## 18. Annotation Processor Configuration Workflow for a Java Project

When adding a new processor, follow this sequence:

1. **Identify the library:** find the artifact providing annotations/API and the artifact implementing the processor.
2. **Identify source sets:** determine whether the processor serves `main`, `test`, or a separate source set.
3. **Declare the API:** place the annotation API on the compile classpath using `compileOnly`, `implementation`, or `api` depending on runtime/public API needs.
4. **Declare the processor:** place the processor implementation in `annotationProcessor`, `testAnnotationProcessor`, or the corresponding configuration.
5. **Align versions:** use compatible versions between API and processor; for paired library releases, usually pick the exact same version.
6. **Configure processor options:** add `-A...` only if required by the processor.
7. **Run the right compile task:** e.g., `compileJava` or `compileTestJava`.
8. **Verify output:** inspect generated sources/classes and processor logs.
9. **Verify runtime:** ensure generated code has all required API dependencies at runtime.
10. **Verify publication:** confirm the processor is not unintentionally published as a runtime dependency.

A combined configuration for Lombok and MapStruct can look like this:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    // Lombok: annotation API and processor in the same artifact.
    compileOnly("org.projectlombok:lombok:1.18.32")
    annotationProcessor("org.projectlombok:lombok:1.18.32")

    // MapStruct: API and processor are two separate artifacts.
    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")

    // If test sources also use Lombok.
    testCompileOnly("org.projectlombok:lombok:1.18.32")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.32")
}
```

This configuration shows API and processor placed in their proper roles. Real projects should select versions tested against their active JDK/Gradle and declare only the processors actually required for each source set.

## 19. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Annotation processors are runtime libraries | Processors are build-time tools; usually placed in `annotationProcessor`. |
| Declaring the processor in `implementation` is enough | `implementation` does not express the processor path; use a dedicated processor configuration. |
| `annotationProcessor` replaces the annotation API | Source code still requires annotation types on the compile classpath. |
| `compileOnly` runs the processor automatically | `compileOnly` only supplies classes to the compiler; processors must be configured separately. |
| Main processors automatically apply to tests | Tests have a separate `testAnnotationProcessor`. |
| Every annotation library must use `compileOnly` | Choose scope based on whether source/generated code needs that API at runtime or exposes it publicly. |
| Having generated sources means the processor output must be committed | Generated sources are typically reproducible build outputs, not primary sources. |
| Processor path can contain all application libraries | Processor path should only contain processors and dependencies required by the processors themselves. |
| If the compiler cannot find an annotation, bumping the processor version suffices | The annotation API may be missing from the compile classpath or the wrong source set is used. |
| Separating the processor path only reduces JAR size | It also isolates dependencies, manages resolution, improves security, and clarifies build-time roles. |

## 20. Principles to Remember

The annotation API consists of types imported by source code; the annotation processor is the tool loaded by the compiler to process those annotation types. The Gradle Java Plugin provides `annotationProcessor` for the main source set and `testAnnotationProcessor` for tests. The compile classpath supplies APIs for sources, the processor path supplies code executed during compilation, and the runtime classpath holds libraries needed when the application runs.

With Lombok, typically declare `compileOnly` alongside `annotationProcessor`; with MapStruct and Dagger, API and processor are separate artifacts, so declare them according to their respective roles. If generated code or the application requires the API at runtime, keep the API dependency in the appropriate runtime scope. When a processor fails to run, inspect source sets, processor configuration, annotation API, service registration, compiler options, and JDK compatibility. Separating paths cleanly keeps builds transparent, artifacts lean, and dependency graphs manageable.
