# Explicit Annotation Processor Configuration

Annotation processors are programs that run during Java compilation to inspect annotations and the program model, enforce rules, or generate additional source or resource files for the compiler. Libraries such as MapStruct, Hibernate Processor, Dagger, and Lombok can use annotation processing to generate code or validate source structure. Starting in JDK 23, `javac` no longer automatically discovers and runs processors on the classpath by default. Projects must explicitly request annotation processing; the safer approach is to declare both which processors are allowed to run and the path containing them.

This change still applies in JDK 26. It is a compiler default change for security reasons, not a Java language preview feature. When upgrading the JDK, if a project previously relied on implicit processor discovery, generated source files may silently vanish and the build may report missing classes or methods. You must configure processors in your build tool and verify both main sources and test sources.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role and lifecycle of an annotation processor in `javac`.
- Understand the JDK 23 change that disables automatic annotation processing without explicit configuration.
- Distinguish between compile classpath, processor classpath, and processor module path.
- Choose `-processor`, `--processor-path`, `--processor-module-path`, `-proc:full`, `-proc:only`, and `-proc:none` appropriately.
- Configure processors in Maven 3, Maven 4, and Gradle.
- Separate the annotation API used to compile source code from the processor implementation.
- Restrict which processors are allowed to run to reduce supply-chain risk.
- Inspect generated sources, processing round order, and JDK/compiler compatibility.
- Avoid legacy configurations that unintentionally execute every processor found on the classpath.

## 1. What Does Annotation Processing Do?

An annotation processor is an implementation of `javax.annotation.processing.Processor`. The compiler invokes processors across annotation processing rounds while compiling source code. A processor can read:

- Annotations attached to classes, methods, fields, parameters, packages, or other elements.
- Data types, modifiers, method signatures, generic types, and relationships between elements via `javax.lang.model`.
- Annotations on sources/classes in the compilation environment.

A processor can validate rules and emit diagnostics, or generate new source/resource files through `Filer`. Generated sources are fed into subsequent rounds and ultimately compiled by `javac` alongside the original sources, unless running in processing-only mode.

For example, MapStruct reads an interface annotated with `@Mapper` and generates an implementation class. Hibernate Processor can generate a JPA metamodel from entities. A validation-only processor might generate no files at all and simply emit compile errors when annotations are misused.

Annotation processing happens at compile time. The processor implementation is not a required runtime dependency for the application, unless the runtime library itself is also used by the application. Therefore, distinguish the artifact containing annotations/APIs from the artifact containing the processor.

### Processors Do Not Directly Modify Existing Source Code

The annotation processing API primarily lets you inspect the program model and create new files via `Filer`; it is not a macro system that can arbitrarily transform the AST of existing source files. A processor can generate new classes, resources, or helper files that the original code then references. If you need to alter source code before compilation in other ways, that requires a separate build plugin, compiler plugin, or source-generation task.

### Processing Rounds Lifecycle

Simplified workflow:

```text
Source files + annotations
          │
          ▼
     javac locates Processor
          │
          ▼
   Call process() for current round
          │
          ├── Diagnostic: warning / error
          │
          └── Filer creates new source/resource
                         │
                         ▼
                   Next round
                         │
              No new sources generated
                         │
                         ▼
         Final round for processor completion
                         │
                         ▼
          javac compiles original sources
               and generated sources
```

A processor may be invoked multiple times. It must manage state across rounds and avoid regenerating the same file, which causes a `FilerException`. A processor must declare the annotation types it cares about, typically via `@SupportedAnnotationTypes` or `getSupportedAnnotationTypes()`.

## 2. Default Change Since JDK 23

Before JDK 23, `javac` searched the classpath for service providers by default and ran any annotation processors found, even if the user passed no annotation processing options. This meant any dependency added to the classpath could bring along a processor and execute its code during the build.

Starting with JDK 23, annotation processing runs only when explicitly requested via configuration, such as:

- Specifying processor class names with `-processor`.
- Specifying where to find processors with `--processor-path` or `--processor-module-path`.
- Explicitly enabling a mode with `-proc:full` or `-proc:only`.

Without such configuration, `javac` compiles sources without running processors. This is the default in JDK 23, 24, 25, and 26; it is not a change unique to JDK 26.

**Impact when upgrading the JDK:** a project might still find the annotation library on the compile classpath yet no longer generate implementation classes. Failures commonly surface as `cannot find symbol`, missing generated implementations/metamodels, or compile-time checks silently no longer running. If a processor only validates without generating code, the build might even succeed while skipping validation.

The security goal is to prevent hidden or unintended processor execution simply because a dependency appears on the classpath. Declare both where processors live and the list of processors allowed to run, then pin dependency versions.

## 3. Distinguishing Classpath Paths

There are three path groups to distinguish:

| Path | What It Contains | Used For |
|---|---|---|
| Compile classpath (`-classpath`/`--class-path`) | Annotations/APIs and libraries referenced by source code | Type-checking source code by `javac` |
| Processor classpath (`--processor-path`) | Processor JARs and processor dependencies | Loading and running processors in the compiler runtime |
| Processor module path (`--processor-module-path`) | Modules containing processors and module dependencies | Loading processors packaged under JPMS |

`javac` runs processors in the compiler's runtime environment. The types analyzed by the processor belong to the source compilation environment. These two environments are related but distinct. Dependencies needed to run the processor belong on the processor path; the annotation API referenced by your source code belongs on the compile classpath or module path.

For example, with MapStruct:

- `org.mapstruct:mapstruct` contains the annotations/APIs imported by source code such as `@Mapper`.
- `org.mapstruct:mapstruct-processor` contains the processor that generates implementations.

In Maven/Gradle, the annotation API is usually declared as `provided`/`compileOnly`, while the processor goes in `annotationProcessorPaths`/`annotationProcessor`. Do not put the processor on the application's runtime classpath unless the application has a specific runtime need for that artifact.

### Processor Classpath vs. Module Path

For processors packaged as classpath JARs, use `--processor-path`. `javac` discovers processors via the service provider file:

```text
META-INF/services/javax.annotation.processing.Processor
```

This file lists fully qualified processor class names, one per line.

For processors packaged as named modules, use `--processor-module-path`. A processor module must declare the service provider using `provides javax.annotation.processing.Processor with ...` and typically needs `requires java.compiler;` to access the annotation processing API. Do not confuse the application's `--module-path` with the compiler's `--processor-module-path`.

## 4. Essential `javac` Options

| Option | Effect | Notes |
|---|---|---|
| `-processor A,B` | Specifies the processor class names to run | Bypasses default discovery; suitable for allowlisting |
| `--processor-path path` | Where to search for classpath processors | If `-processor` is omitted, any processor discovered on this path may run |
| `--processor-module-path path` | Where to search for modular processors | Used for processors packaged as JPMS modules |
| `-proc:full` | Runs annotation processing and then compiles sources | Not an allowlist; may discover processors on default paths |
| `-proc:only` | Runs annotation processing only without compiling sources afterward | Useful for pipelines that separate code generation |
| `-proc:none` | Disables annotation processing | Useful when no processors are needed or to check plain sources |
| `-s directory` | Directory where generated sources are written | Helps inspect and manage generated source files |
| `-Akey=value` | Passes a custom option to processors | The processor must support the given key |
| `-XprintProcessorInfo` | Prints invoked processors and handled annotations | Useful for diagnostics |
| `-XprintRounds` | Prints details for each processing round | Useful when processors generate code across multiple rounds |
| `-Xlint:processing` | Enables warnings related to annotation processing | Helps detect unclaimed annotations |

`-processor` and `--processor-path` solve two different problems. The path determines what code can be loaded; the `-processor` list determines which processor classes are permitted to be invoked. If you specify only the path without specifying classes, `javac` can still discover and run all registered processors on that path.

### Direct `javac` Invocation Example

```bash
javac \
  --release 26 \
  -classpath lib/mapstruct.jar \
  --processor-path processors/mapstruct-processor.jar:processors/dependency.jar \
  -processor org.mapstruct.ap.MappingProcessor \
  -s build/generated/sources/annotations \
  -d build/classes \
  src/main/java/example/CarMapper.java
```

This uses POSIX shell syntax for illustration; the path separator is `:` on Linux/macOS and `;` on Windows. The processor path must include all dependencies required by the processor. If the processor is supplied via the module path, replace `--processor-path` with `--processor-module-path`.

`--release 26` controls the target language/API and bytecode of the source code; it does not enable or disable annotation processing on its own. Processor implementations still execute inside the compiler runtime of the JDK running `javac`.

### Why Not Just Add `-proc:full`?

`-proc:full` enables both processing and compilation, but by itself it does not restrict which processors run. Without an explicit processor list and a dedicated path, the compiler may discover processors on the classpath. That restores legacy behavior while defeating the goal of controlling execution.

Use `-proc:full` only when you control the processor path and accept discovery within that path. For security-sensitive builds, prefer declaring specific processors via `-processor` alongside an isolated path.

## 5. Configuring Maven 3 and Maven Compiler Plugin 3.x

With Maven 3 and Compiler Plugin 3.x, use `annotationProcessorPaths` to separate processors from the compile classpath, and `annotationProcessors` to declare the processor classes to run. The example below illustrates MapStruct; replace the version property with a version vetted and pinned by your project.

```xml
<properties>
    <maven.compiler.release>26</maven.compiler.release>
    <mapstruct.version>1.6.3</mapstruct.version>
    <maven-compiler-plugin.version>3.14.1</maven-compiler-plugin.version>
</properties>

<dependencies>
    <!-- Annotation API used by source code -->
    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct</artifactId>
        <version>${mapstruct.version}</version>
        <scope>provided</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>${maven-compiler-plugin.version}</version>
            <configuration>
                <release>26</release>
                <annotationProcessors>
                    <annotationProcessor>
                        org.mapstruct.ap.MappingProcessor
                    </annotationProcessor>
                </annotationProcessors>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.mapstruct</groupId>
                        <artifactId>mapstruct-processor</artifactId>
                        <version>${mapstruct.version}</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Key points to understand:

- `mapstruct` is the annotation/API on the compile classpath.
- `mapstruct-processor` is the code loaded and executed during the compile phase.
- `annotationProcessorPaths` restricts where the compiler looks for processors.
- `annotationProcessors` allowlists `org.mapstruct.ap.MappingProcessor`.
- Annotation API and processor versions must be compatible; typically they should share the same version.

Do not copy example versions without verifying compatibility with your JDK/compiler and project dependency policy. Maven Compiler Plugin 3.x may require updates to support newer options or JDKs; check the documentation for the exact plugin version your build uses.

### When Are Processors Needed for Test Sources?

Maven Compiler Plugin has separate executions for `compile` and `testCompile`. If test sources use their own annotation processor or require a processor to generate test helpers, configure the appropriate processors on the `default-testCompile` execution or in the configuration applied to test compilation. Do not assume test configuration automatically mirrors main sources in every custom lifecycle.

## 6. Configuring Maven 4 and Compiler Plugin 4.x

Maven Compiler Plugin 4.x shifts to declaring processors as dependencies with dedicated types. This explicitly models processors as build-time components and lets you choose where they are placed:

- `processor`: lets the plugin infer classpath or module path.
- `classpath-processor`: places the processor on the processor classpath.
- `modular-processor`: places the processor on the processor module path.

Example:

```xml
<properties>
    <maven.compiler.release>26</maven.compiler.release>
    <mapstruct.version>1.6.3</mapstruct.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct</artifactId>
        <version>${mapstruct.version}</version>
        <scope>provided</scope>
    </dependency>

    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct-processor</artifactId>
        <version>${mapstruct.version}</version>
        <type>classpath-processor</type>
    </dependency>
</dependencies>
```

`classpath-processor` suits processors packaged for the classpath. If a processor is a named module designed for the module path, use `modular-processor`. Avoid letting the plugin guess when you already know the packaging format.

In Compiler Plugin 4.x, the legacy `annotationProcessorPaths` configuration is deprecated and planned for removal in a future version. With Maven 4 and Compiler Plugin 4.x, prefer the new dependency types per the plugin documentation. Do not mix Maven 3/plugin 3.x and Maven 4/plugin 4.x syntax without checking versions.

If you need to restrict execution to a specific processor class when an artifact provides multiple processors, check how your plugin version supports configuring the processor list; declaring only the dependency path may not restrict to a single class if the artifact registers multiple service providers.

## 7. Configuring Gradle

The Gradle Java plugin provides dedicated configurations:

- `annotationProcessor`: processors for main sources.
- `testAnnotationProcessor`: processors for test sources.
- `<sourceSet>AnnotationProcessor`: processors for a custom source set.

Do not declare a processor in `implementation` hoping the compiler will run it automatically. Separate the annotation API from the processor implementation.

Kotlin DSL example with MapStruct:

```kotlin
val mapstructVersion = "1.6.3"

dependencies {
    compileOnly("org.mapstruct:mapstruct:$mapstructVersion")
    annotationProcessor("org.mapstruct:mapstruct-processor:$mapstructVersion")

    testCompileOnly("org.mapstruct:mapstruct:$mapstructVersion")
    testAnnotationProcessor("org.mapstruct:mapstruct-processor:$mapstructVersion")
}
```

Gradle places dependencies in `annotationProcessor` onto the processor path of the corresponding compile task. This explicit configuration enables processing on JDK 23+ without relying on scanning the application compile classpath.

If the processor path contains multiple processors and you only want to run a specific class, pass `-processor` to the `JavaCompile` task:

```kotlin
import org.gradle.api.tasks.compile.JavaCompile

tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.addAll(
        listOf("-processor", "org.mapstruct.ap.MappingProcessor")
    )
}
```

If test sources also need processor allowlisting, configure `compileTestJava` separately with the appropriate processor classes. Do not apply the same global `-processor` argument if main and test sources use different processors.

Groovy DSL example:

```groovy
dependencies {
    compileOnly 'org.mapstruct:mapstruct:1.6.3'
    annotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'

    testCompileOnly 'org.mapstruct:mapstruct:1.6.3'
    testAnnotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'
}

tasks.named('compileJava', JavaCompile) {
    options.compilerArgs.addAll([
        '-processor',
        'org.mapstruct.ap.MappingProcessor'
    ])
}
```

For custom source sets, declare processors in the matching configuration, such as `integrationTestAnnotationProcessor`. Gradle keeps a separate processor path per source set; do not leak test processors onto the main runtime classpath.

## 8. Dependency Management and Security Risks

An annotation processor is executable code that runs during the build. It typically runs with the privileges of the developer or CI account performing compilation. There is no default sandbox restricting a processor to read-only source access: a malicious or compromised processor can read files accessible to the user, inspect environment variables, open network connections, or spawn other processes.

Therefore, processors must be treated as executable build tools, not harmless annotation libraries.

Recommended practices:

1. **Allowlist processors:** Declare the exact processors allowed to run instead of enabling broad discovery across a large classpath.
2. **Isolate the processor path:** Include only the processor and required build-time dependencies in the processor configuration.
3. **Pin versions:** Avoid dynamic versions or `latest.release`; lock versions of processors and their transitive dependencies.
4. **Verify sources:** Use trusted repositories and inspect maintainers, release notes, and checksums/signatures per organizational policy.
5. **Control transitive dependencies:** Processors can pull in many libraries; audit the dependency tree, exclusions, and version conflicts.
6. **Restrict CI permissions:** Provide build jobs only the minimum required secrets; avoid exposing production credentials during compilation unless necessary.
7. **Isolate untrusted builds:** Pull requests from forks or untrusted sources should not receive high-privilege secrets.
8. **Monitor generated output:** Inspect generated sources/resources for unexpected code, absolute paths, credentials, or anomalous content.

Do not treat `--processor-path` as a sandbox. It only specifies where the compiler looks for processors; processors still execute inside the compiler JVM with the build process's privileges.

### Dependency Trees and Version Verification

With Maven, inspect the dependency tree to see what the processor pulls in:

```bash
mvn dependency:tree
mvn help:effective-pom
```

With Gradle, inspect the dedicated processor configurations:

```bash
./gradlew dependencies --configuration annotationProcessor
./gradlew dependencies --configuration testAnnotationProcessor
```

In CI, enable your build tool's dependency locking/verification if adopted by your organization. When updating a processor, review both the dependency graph diff and the generated source diff rather than checking only whether the build passes.

## 9. Configuring Processors in Modular Projects

When application source code uses JPMS, processors can also be packaged as separate modules. Distinguish:

- Application module path: contains modules that the compiled source depends on.
- Processor module path: contains modules providing `Processor` implementations and their dependencies.

A processor module can declare:

```java
module com.example.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
            with com.example.processor.ModelProcessor;
}
```

Then `javac` uses:

```bash
javac \
  --release 26 \
  --module-path libs/application-modules \
  --processor-module-path libs/processor-modules \
  -processor com.example.processor.ModelProcessor \
  -d build/modules \
  --module-source-path src/main/java \
  -m com.example.application
```

This illustrates a multi-module project; adjust `--module-source-path`, module names, and module dependencies to match your actual layout. If a processor is not a named module, place it on the processor classpath rather than forcing a classpath JAR onto the module path.

## 10. Generated Sources and Output Directories

Processors should create files using `Filer` rather than writing directly to build directories with `FileOutputStream` or arbitrary file system APIs. `Filer` lets the compiler and build tool track which files were generated during compilation, avoids overwriting handwritten sources, and supports incremental compilation.

To inspect generated code:

- `javac`: use `-s generated-sources`.
- Maven Compiler Plugin: configure the generated sources directory via the plugin's API if you need to override the default.
- Gradle: use `options.generatedSourceOutputDirectory` on `JavaCompile` if custom output is needed; by default, Gradle manages a task-specific output directory.

Do not commit generated sources when project policy expects build-time generation, unless the repository intentionally tracks generated code for artifacts or review workflows. Do not point generator output into `src/main/java` unless the build tool manages cleanup and regeneration; stale generated sources can mask the fact that a processor is no longer running.

If a processor reads resources such as schema or config files, declare those resources as inputs to the compile task in Gradle. Otherwise, incremental builds or the build cache may miss resource changes and reuse stale outputs.

## 11. Incremental Annotation Processing in Gradle

Gradle classifies incremental processors into main categories:

- **Isolating:** Each generated file depends on a single annotated element and information reachable from that element. The processor must report the exact originating element for each generated file.
- **Aggregating:** Output aggregates information from multiple non-independent annotated elements, such as a registry listing all annotated services.
- **Dynamic:** The processor declares dynamic metadata and determines its category at runtime via supported options.

To opt into Gradle incremental processing, processors must declare metadata in:

```text
META-INF/gradle/incremental.annotation.processors
```

Example content:

```text
com.example.processor.EntityProcessor,isolating
com.example.processor.RegistryProcessor,aggregating
```

Never declare `isolating` if the processor actually depends on a global set of elements. Incorrect metadata can cause Gradle to reprocess only a subset of sources and produce incorrect or stale outputs. If a processor does not support incremental processing, Gradle may have to recompile more broadly.

Key constraints include:

- Processors must generate files through `Filer`.
- Processors must not write arbitrary files outside compiler-managed outputs.
- Isolating processors must identify the exact originating element for every generated file.
- Processors using compiler-specific APIs such as `com.sun.source.util.Trees` may not satisfy Gradle's incremental processing model without appropriate fallbacks.

Inspect Gradle's `--info` log to identify which processors disable incremental compilation or trigger full recompilation.

## 12. Verifying and Diagnosing Annotation Processing

When generated code disappears or build behavior changes after a JDK upgrade, check in order:

1. Confirm which JDK actually runs the compiler using `javac -version` or the Maven/Gradle toolchain.
2. Verify that the compiler is requesting annotation processing.
3. Verify that the processor classpath/module path contains the right artifacts and transitive dependencies.
4. Check that the processor class name is allowlisted and the service descriptor is valid.
5. Enable `-XprintProcessorInfo` and `-XprintRounds` to see which processors run and how many rounds occur.
6. Enable `-Xlint:processing` to find unclaimed annotations.
7. Check whether the generated sources directory contains fresh files or leftovers from an earlier build.
8. Verify processor compatibility with the active JDK and compiler.

Diagnostic `javac` example:

```bash
javac \
  --release 26 \
  --processor-path processors/my-processor.jar \
  -processor com.example.MyProcessor \
  -XprintProcessorInfo \
  -XprintRounds \
  -Xlint:processing \
  -s build/generated \
  -d build/classes \
  src/main/java/example/Example.java
```

In Maven, run `mvn -X compile` to inspect compiler arguments passed by the plugin. In Gradle, run `./gradlew compileJava --info` to inspect task and processor behavior. Never paste full debug output containing internal paths or sensitive environment variables into public issues.

### Common Symptoms

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Missing generated classes after upgrading to JDK 23+ | Processors no longer run automatically by default | Explicitly declare the processor path and processor classes |
| Annotations compile but no validation occurs | Processor only validates without generating code; processing is disabled | Verify the processor runs with `-XprintProcessorInfo` |
| `NoSuchMethodError` inside processor | Processor or dependency incompatible with compiler/JDK | Update the processor and align its dependencies |
| `ClassNotFoundException` loading processor | Missing processor dependency on processor path | Add the missing dependency to the processor configuration |
| `FilerException: Attempt to recreate a file` | Processor generates the same file name twice in a compile/round | Fix round logic and check whether the file was already created |
| Annotations go unclaimed | Processor does not support that annotation or package name is wrong | Check `@SupportedAnnotationTypes` and enable `-Xlint:processing` |
| Gradle build produces stale output | Processor does not declare inputs or has wrong incremental category | Declare inputs and correct incremental metadata; clean outputs if needed |
| Unexpected processor runs in CI | Broad classpath discovery or unrestricted `-proc:full` | Use an isolated processor path and allowlist processor classes |
| Maven and Gradle behave differently | Different processor paths, JDK toolchains, or plugin versions | Compare effective POM, compiler args, and dependency configurations |

## 13. Annotation Processors vs. Compiler Plugins and Runtime Annotations

| Mechanism | Timing | Role |
|---|---|---|
| Annotation processor | Compile time | Inspects annotations/model, validates, and generates sources/resources |
| Compiler plugin (`javac -Xplugin`) | Inside compiler | Extends compiler behavior via plugin APIs; not synonymous with annotation processors |
| Runtime reflection | While application runs | Reads runtime annotations/metadata and executes application logic |
| Build plugin (Maven/Gradle) | During build lifecycle | Performs tasks such as source generation, resource copying, packaging, or checks |

An annotation may be used by a compile-time processor, runtime reflection, or both, depending on its `RetentionPolicy`. Processors do not require `RUNTIME` retention; `SOURCE` and `CLASS` annotations can also be read by processors in the compilation environment.

If a library uses annotations for code generation, the annotation API may be needed on the compile classpath while the processor is not needed at runtime. If the application uses reflection to read annotations at runtime, the annotation needs an appropriate retention policy and the annotation artifact must be on the runtime classpath.

## 14. Practice Exercise

A project uses MapStruct to generate mapper implementations. It worked on JDK 21, but after switching the compiler to JDK 26, the build fails with missing implementation classes.

**Requirements:**

1. Split the annotation API and processor artifact into two separate dependencies.
2. Run `javac` directly with `--processor-path` and `-processor` to generate the implementation.
3. Configure Maven 3 Compiler Plugin 3.x with `annotationProcessorPaths` and `annotationProcessors`.
4. Configure Maven 4 Compiler Plugin 4.x using the `classpath-processor` dependency type.
5. Configure Gradle using `annotationProcessor` and `testAnnotationProcessor`.
6. Enable `-XprintProcessorInfo`, `-XprintRounds`, and `-Xlint:processing` to confirm the processor runs.
7. Remove the processor declaration temporarily and observe the difference on JDK 26.
8. Test `-proc:none` to confirm processing is disabled.
9. Verify generated sources are placed in the build directory, separate from handwritten sources.
10. Inspect the processor dependency tree and evaluate the risk of a transitive dependency registering another processor.

**Expected Outcomes:**

- Learners can explain the JDK 23 default change and its security rationale.
- Processors are explicitly declared without relying on compile-classpath discovery.
- Annotation APIs are not confused with processor implementations.
- Maven and Gradle place processors on the proper paths.
- Builds are reproducible through version pinning and transitive dependency control.
- Generated sources are managed by the build tool and inspectable when needed.
- `--enable-preview` is not needed for annotation processing; it is a long-established stable compiler mechanism.

## References

- [The `javac` Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-processor`, `--processor-path`, `--processor-module-path`, `-proc`, and processing rounds lifecycle.
- [JDK 23 Release Notes — Annotation processing in javac disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): rationale and default behavior change since JDK 23.
- [Apache Maven Compiler Plugin — Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): Maven 3 and Maven 4 configuration and why enabling `proc` alone is insufficient.
- [Apache Maven Compiler Plugin — compile goal](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html): `annotationProcessors`, processor paths, `proc`, and compiler options.
- [Gradle Java Plugin — Dependency management](https://docs.gradle.org/current/userguide/java_plugin.html): `annotationProcessor`, `testAnnotationProcessor`, and source-set processor configurations.
- [Gradle CompileOptions API](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html): `annotationProcessorPath`, compiler args, and generated source output.
- [Gradle Java Library Plugin — Declaring an annotation processor](https://docs.gradle.org/current/userguide/java_library_plugin.html): separating annotation APIs from processor dependencies.
- [Java SE 26 `javax.annotation.processing` package](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/annotation/processing/package-summary.html): standard API for writing annotation processors.
