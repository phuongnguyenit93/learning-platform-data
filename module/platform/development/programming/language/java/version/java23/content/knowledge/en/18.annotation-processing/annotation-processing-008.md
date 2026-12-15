# Separating compile dependencies from processor dependencies

Annotation processing involves two groups of dependencies that are often mixed up: libraries that source code needs in order to compile and libraries used to execute annotation processors. They serve two different environments. If a processor is declared as an ordinary application dependency, processor libraries can leak into the runtime dependency graph, inflating artifact size and widening the attack surface.

The design should separate at least three roles:

1. **Annotation API**: annotation types that source code declares or references.
2. **Processor implementation and processor runtime dependencies**: code executed at compile time together with the libraries that the processor itself needs to run.
3. **Generated-code dependencies**: libraries referenced by generated sources and potentially needed when the application runs.

These three groups sometimes reside in the same JAR, yet their purpose and dependency placement remain distinct. This article uses current JDK 27 javac behavior, Maven Compiler Plugin, and Gradle Java Plugin; it uses only stable mechanisms, without needing preview or incubator APIs.

## 1. Three distinct dependency environments

Suppose an application uses the **@GenerateMapper** annotation. A processor reads this annotation and generates **CustomerMapper.java**. In that process, three kinds of libraries may exist:

- **mapping-annotations.jar** defines the GenerateMapper annotation.
- **mapping-processor.jar** contains GenerateMapperProcessor and uses template-engine.jar to generate sources.
- The generated source calls **mapping-runtime.jar** when the application executes.

Dependency diagram:

    SOURCE CODE
        |
        +---- annotation API ------------------+
        |                                      |
        +---- application compile libraries    |
                                               v
                                      COMPILE ENVIRONMENT
                                               |
                                               | javac reads symbols
                                               v
                                      ANNOTATION PROCESSOR
                                               ^
                                               |
        PROCESSOR PATH ------------------------+
        |                                      |
        +---- processor implementation        |
        +---- processor runtime dependencies  |
                                               |
                                               v
                                      GENERATED SOURCE
                                               |
                                               +---- compile dependencies
                                               |
                                               +---- generated-code runtime libraries
                                                        |
                                                        v
                                                APPLICATION RUNTIME

| Group | Purpose | Where to declare |
|---|---|---|
| Annotation API | Lets sources and generated sources reference annotation types | Compile classpath/module path |
| Application compile dependencies | Lets sources resolve the types they use | Compile classpath/module path |
| Processor implementation | Code loaded and invoked by javac | Processor path or processor module path |
| Processor runtime dependencies | Libraries used by the processor at execution time | Same processor path/module path |
| Generated-code runtime dependencies | Libraries called by application bytecode at runtime | Application runtime dependency graph |

Key point: **the processor path is not the application's runtime classpath**. Processors execute inside the compiler process. Libraries that serve only the processor do not need to be packaged with the application.

## 2. Annotation API is not synonymous with processor implementation

An annotation library typically contains annotation types and metadata:

    package com.example.mapping;

    import java.lang.annotation.ElementType;
    import java.lang.annotation.Retention;
    import java.lang.annotation.RetentionPolicy;
    import java.lang.annotation.Target;

    @Target(ElementType.TYPE)
    @Retention(RetentionPolicy.SOURCE)
    public @interface GenerateMapper {
    }

Source code using the annotation:

    @GenerateMapper
    public interface CustomerMapper {
        CustomerDto map(Customer source);
    }

The annotation API does not need to contain code generation logic. The processor implementation is the executable part:

    public final class GenerateMapperProcessor
            extends AbstractProcessor {
        // Read @GenerateMapper and generate CustomerMapperImpl.
    }

Splitting the two parts into two artifacts is usually good design:

    mapping-annotations
      └── @GenerateMapper

    mapping-processor
      ├── GenerateMapperProcessor
      └── dependency on mapping-annotations

The application only needs the annotation API to compile sources. The build declares the processor separately in the processor configuration.

### When does an annotation type need to be present at runtime?

Choose the scope based on how the application uses the annotation:

| Retention | Where does the annotation remain? | Dependency consideration |
|---|---|---|
| SOURCE | Exists only in source, stripped from the class file | Usually only needs a compile-time dependency |
| CLASS | Written into the class file, unavailable to ordinary runtime reflection | Usually does not need the runtime API if no runtime tool reads the metadata |
| RUNTIME | Can be read via reflection when the application runs | Needs the annotation type on the runtime classpath/module path if code or frameworks read annotations at runtime |

If an annotation appears in a library's public API and consumers need that type at compile time, the dependency must be published appropriately for the consumer's compile classpath. If the annotation is used only internally for code generation and does not require reflection, a compile-only scope is usually sufficient.

Do not assume every annotation is compile-only. Check retention, public signatures, reflection, and runtime frameworks before choosing a scope.

## 3. Processor implementation has its own runtime

An annotation processor implements **javax.annotation.processing.Processor** or extends **AbstractProcessor**. javac creates a processor instance and calls init(...) and process(...) inside the compiler process.

A processor may depend on other libraries:

    mapping-processor
      ├── mapping-annotations
      ├── template-engine
      ├── code-model
      └── processor-utils

These libraries must be present when the processor runs. If missing, the build can fail with ClassNotFoundException or NoClassDefFoundError even though the application source compiles normally.

JDK 27 javac distinguishes the compilation environment from the processor's runtime environment. `--class-path` and `--module-path` primarily determine where javac looks up types for sources. The processor implementation along with its runtime dependencies are loaded from `--processor-path` or `--processor-module-path`.

If no processor path is specified, javac uses the user classpath as the place to search for processors when annotation processing is enabled. That is a fallback, not a clean dependency separation.

## 4. Generated-code dependencies are the third group

A processor may use an internal library to create sources, while the generated source calls a different library at runtime.

Example:

    @GenerateMapper
    public interface CustomerMapper {
        CustomerDto map(Customer source);
    }

The processor generates:

    public final class CustomerMapperImpl implements CustomerMapper {
        public CustomerDto map(Customer source) {
            return MappingRuntime.copy(source, CustomerDto.class);
        }
    }

Here:

- **template-engine** is used only by the processor when generating files.
- **MappingRuntime** is called by CustomerMapperImpl bytecode when the application runs.
- Therefore template-engine belongs on the processor path; mapping-runtime belongs in the compile dependencies of the generated source and the runtime dependencies of the application unless packaged/shaded otherwise.

Do not put a runtime library for generated code onto the processor path and assume the source is already completely compiled. The processor path only handles loading the processor; it does not automatically add libraries to the application's compile classpath or runtime classpath.

## 5. JDK 23 and later: declare processors explicitly

Before JDK 23, javac could scan the user classpath by default and run discovered processors. Starting in JDK 23, annotation processing is disabled by default for security reasons. Processing runs only when explicitly configured, such as:

- **-processor** to select processors.
- **--processor-path** to specify the processor classpath.
- **--processor-module-path** to specify the processor module path.
- **-proc:full** or **-proc:only** to request processing explicitly.

**-proc:none** disables annotation processing. When using processors, declare the list of permitted processors and a dedicated path to avoid accidentally executing unwanted processors from compile dependencies.

Example:

    javac --release 27 ^
      --class-path "lib/mapping-annotations.jar;lib/domain-api.jar" ^
      --processor-path "tools/mapping-processor.jar;tools/template-engine.jar" ^
      -processor com.example.mapping.GenerateMapperProcessor ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/example/CustomerMapper.java

On Windows, the path list separator is a semicolon. The trailing `^` at the end of lines is Windows cmd.exe line continuation; PowerShell has its own line continuation syntax.

In the example:

- Annotation API and domain API are on the compile classpath.
- Processor and template engine are on the processor path.
- `-processor` restricts which processor runs.
- `-s` specifies generated source output.
- `-d` specifies class output.
- `--release 27` selects the application's Java API/source target; it does not turn the processor into an application runtime dependency.

## 6. Organizing dependencies with Maven 3 and Maven Compiler Plugin 3.x

With Maven 3, dependencies needed by sources are declared in the project's `dependencies` section. Processors and their dependencies are declared in `annotationProcessorPaths` of Maven Compiler Plugin.

Example using Maven Compiler Plugin 3.16.0:

    <dependencies>
        <!-- Source uses this annotation; not needed at runtime -->
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>

        <!-- Source and generated source reference these models -->
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-api</artifactId>
            <version>1.0.0</version>
        </dependency>

        <!-- Generated bytecode calls this library at runtime -->
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-runtime</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>27</release>
                    <annotationProcessors>
                        <annotationProcessor>
                            com.example.mapping.GenerateMapperProcessor
                        </annotationProcessor>
                    </annotationProcessors>
                    <annotationProcessorPaths>
                        <path>
                            <groupId>com.example</groupId>
                            <artifactId>mapping-processor</artifactId>
                            <version>1.0.0</version>
                        </path>
                    </annotationProcessorPaths>
                </configuration>
            </plugin>
        </plugins>
    </build>

In the configuration above:

- `mapping-annotations` has scope `provided`, so it is on the compile/test classpath without entering the application's runtime dependency graph.
- `domain-api` is a regular dependency because sources need it to compile and may need those types at runtime.
- `mapping-runtime` is a regular dependency because generated bytecode calls it during execution.
- `mapping-processor` resides only in the compiler plugin's processor path.
- Transitive dependencies of the processor are resolved by Maven Compiler Plugin for the processor path; they can be controlled further with exclusions when needed.

### Why not declare the processor as a compile dependency?

If `mapping-processor` is added to `dependencies` with the default `compile` scope, it becomes a compile and runtime dependency of the project. That can pull `template-engine` and processor support libraries into the runtime graph.

Instead, use `annotationProcessorPaths`. If the processor JAR also contains the annotation types, declare that artifact in both places:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-processor</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <configuration>
        <annotationProcessors>
            <annotationProcessor>
                com.example.mapping.GenerateMapperProcessor
            </annotationProcessor>
        </annotationProcessors>
        <annotationProcessorPaths>
            <path>
                <groupId>com.example</groupId>
                <artifactId>mapping-processor</artifactId>
                <version>1.0.0</version>
            </path>
        </annotationProcessorPaths>
    </configuration>

This is not a redundant declaration. The `provided` dependency serves source compilation; `annotationProcessorPaths` serves loading and running the processor. The two declarations have different purposes.

If annotations must remain at runtime for reflection or frameworks to read, do not use `provided` mechanically. Choose a runtime scope appropriate to the application's contract.

### Processor dependencies with transitive dependencies

Maven Compiler Plugin adds transitive dependencies of entries in `annotationProcessorPaths` onto the processor path. Therefore, if `mapping-processor` depends on `template-engine`, the plugin can resolve that library for the processor without adding `template-engine` to the application's ordinary dependencies.

If a transitive dependency is unnecessary or causes conflicts, configure exclusions directly in the path entry. Pin the processor's version and inspect the dependency graph of the processor itself.

## 7. Maven 4 and Maven Compiler Plugin 4.x

Maven Compiler Plugin 4.x uses dependency types to represent processor placement. The current documentation of the 4.x branch still states beta status; check the project's actual Maven and plugin versions before applying it.

Example classpath-style processor:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-api</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-runtime</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-processor</artifactId>
            <version>1.0.0</version>
            <type>classpath-processor</type>
        </dependency>
    </dependencies>

If the processor is packaged as a named module, use:

    <type>modular-processor</type>

Maven 4 also supports the `processor` type so the plugin infers classpath or module path. Maven documentation warns that this inference is not guaranteed to always be right. When you know how the processor is packaged, use `classpath-processor` or `modular-processor` to express it accurately.

With Maven Compiler Plugin 4.x, `annotationProcessorPaths` is deprecated and replaced by the dependency types mentioned above. Maven 3/Compiler Plugin 3.x and Maven 4/Compiler Plugin 4.x configurations should not be mixed.

## 8. Organizing dependencies with the Gradle Java Plugin

The Gradle Java Plugin has dedicated configurations for processors:

- **compileOnly**: dependencies needed when compiling sources but not needed on the runtime classpath.
- **implementation**: dependencies needed at compile and runtime but not exposed as part of the library's compile API.
- **api**: dependencies that are part of the API consumers need to compile against.
- **compileOnlyApi**: dependencies needed only for compilation that also need to be visible to consumers when compiling against the public API.
- **runtimeOnly**: dependencies needed only at runtime.
- **annotationProcessor**: processors used when compiling sources.

Kotlin DSL example:

    plugins {
        id("java-library")
    }

    dependencies {
        // Annotation used only in source and not read at runtime
        compileOnly("com.example:mapping-annotations:1.0.0")

        // Source and generated source reference these models
        implementation("com.example:domain-api:1.0.0")

        // Generated bytecode calls this library at runtime
        implementation("com.example:mapping-runtime:1.0.0")

        // Processor runs only in the compile task
        annotationProcessor("com.example:mapping-processor:1.0.0")
    }

Groovy DSL example:

    plugins {
        id 'java-library'
    }

    dependencies {
        compileOnly 'com.example:mapping-annotations:1.0.0'
        implementation 'com.example:domain-api:1.0.0'
        implementation 'com.example:mapping-runtime:1.0.0'
        annotationProcessor 'com.example:mapping-processor:1.0.0'
    }

Gradle resolves transitive dependencies of `annotationProcessor` onto a separate processor path. Processor dependencies are not added to `compileClasspath` or `runtimeClasspath` simply because they are declared in this configuration.

### A single artifact containing both annotations and processor

Many libraries publish the annotation API and processor in the same artifact. When sources need the annotations while the processor runs only at build time, declare the same artifact in both configurations:

    dependencies {
        compileOnly("org.projectlombok:lombok:1.18.44")
        annotationProcessor("org.projectlombok:lombok:1.18.44")
    }

`compileOnly` allows sources to resolve annotation types. `annotationProcessor` lets Gradle place the processor on the processor path. Declaring only one of the two can result in missing annotations or the processor not running.

If annotations are read via reflection at runtime, replace `compileOnly` with an appropriate runtime configuration, typically `implementation` or `api` depending on the public contract.

### Tests and custom source sets

Processors used for test sources should be declared separately:

    dependencies {
        testCompileOnly("com.example:test-annotations:1.0.0")
        testAnnotationProcessor("com.example:test-processor:1.0.0")
    }

For a custom source set named `integrationTest`, the Java Plugin creates the corresponding `integrationTestAnnotationProcessor` configuration. Do not put test processors into the main source set's processor configuration unless necessary.

### Named-module processors in Gradle

The standard Gradle Java Plugin provides `annotationProcessorPath` as a classpath. This is the common and direct approach for non-modularized processor JARs.

If a processor is packaged as a named module and requires `--processor-module-path`, compiler arguments and module paths must be configured explicitly for the `JavaCompile` task. Use `compilerArgumentProviders` or a dedicated task convention, and declare that configuration as a task input so Gradle tracks dependencies, caching, and incremental builds accurately. Do not merely add the `--processor-module-path` string while omitting the input path declaration, as the build cache may fail to detect when the processor changed.

## 9. Recommended module layout for large projects

For projects where multiple applications share annotations, splitting into separate modules/artifacts prevents pulling processors into runtime:

    mapping-annotations
      └── module: com.example.mapping.annotations
          └── @GenerateMapper

    mapping-processor
      └── module: com.example.mapping.processor
          ├── requires java.compiler
          ├── requires com.example.mapping.annotations
          └── provides Processor with GenerateMapperProcessor

    customer-service
      ├── compile dependency: mapping-annotations
      ├── processor dependency: mapping-processor
      └── runtime dependency: mapping-runtime

The processor module can declare the service provider:

    module com.example.mapping.processor {
        requires java.compiler;
        requires com.example.mapping.annotations;

        provides javax.annotation.processing.Processor
            with com.example.mapping.processor.GenerateMapperProcessor;
    }

Source modules using the annotation need to read the annotation module on the module path. The processor module along with its dependencies are placed on the processor module path. The two module paths serve distinct roles.

Separating artifacts also enables:

- Applications to use annotations without downloading processors.
- Build tools to explicitly control executable code.
- Upgrading processors independently of runtime libraries.
- Reducing the risk of version conflicts between compile-time and runtime dependencies.
- Easier application of dependency verification and allowlists for processors.

## 10. Dependency scope and annotation retention

Choose dependency scopes by examining sources, generated code, and runtime:

| Scenario | Maven | Gradle |
|---|---|---|
| Annotation needed only at compile time, not used at runtime | provided | compileOnly |
| Annotation is in the public API; consumers need it at compile and runtime | compile (default) | api |
| Annotation needed only for consumers to compile, not needed at runtime | Maven has no equivalent transitive compile-only scope; if consumers need this type, either publish a compile dependency or require consumers to declare it separately | compileOnlyApi |
| Processor implementation | annotationProcessorPaths | annotationProcessor |
| Processor runtime dependency | Transitive dependency in processor path | Transitive dependency in annotationProcessor |
| Generated code calls runtime helper | compile or appropriate scope | implementation or api depending on public contract |
| Library needed only at runtime | runtime | runtimeOnly |

Maven `provided` is present on the compile and test classpaths, but is absent from the normal runtime dependency graph and is not propagated as a transitive compile dependency to consumers. Gradle `compileOnly` is likewise omitted from the runtime classpath. These two scopes are suitable when annotations serve only compilation in the current project.

If a library exposes a public API containing annotation types in signatures or consumers need the annotation to compile sources, do not hide the annotation API behind an unpublished compile-only scope. Gradle Java Library provides `compileOnlyApi` for this case. Maven has no direct equivalent scope: `provided` does not propagate dependencies to consumers; using `compile` propagates the dependency for both compile and runtime, or requires consumers to declare the annotation API separately per the library contract.

## 11. Checking whether a processor leaked into the runtime artifact

Do not look only at the POM file or build script. Inspect the runtime dependency graph and the actual deployable artifact.

### Maven

Inspect the runtime dependency graph:

    mvn dependency:tree -Dscope=runtime

Inspect the effective POM to verify the processor path received by the compiler plugin:

    mvn help:effective-pom

`annotationProcessorPaths` is a plugin configuration, not a regular project runtime dependency. Therefore, inspect both the effective POM/plugin configuration and the runtime dependency tree; one command does not replace the other.

If using Spring Boot repackaging, Shade Plugin, or fat JAR tools, inspect the contents of the packaged artifact afterward. The Maven dependency graph shows resolved runtime dependencies, whereas artifact inspection confirms what was actually packaged.

### Gradle

Inspect the compile and runtime graphs separately:

    gradlew.bat dependencies --configuration compileClasspath
    gradlew.bat dependencies --configuration annotationProcessor
    gradlew.bat dependencies --configuration runtimeClasspath

Investigate why an artifact appears at runtime:

    gradlew.bat dependencyInsight --dependency mapping-processor --configuration runtimeClasspath

A processor should appear only in `annotationProcessor`. If it appears in `runtimeClasspath`, find the dependency mistakenly declared in `implementation`, `api`, or an unnecessary transitive dependency.

On Linux/macOS, use `./gradlew` instead of `gradlew.bat`.

## 12. Transitive dependencies and version conflicts

A processor may depend on utility, parser, template engine, or code model libraries. If those dependencies also appear in the application for another reason, versions on the processor path and runtime classpath may differ.

This is not necessarily an error: the two environments have different class loaders and purposes. However, verify:

- Does the processor accidentally generate sources that depend on implementation details of a processor dependency?
- Do generated sources reference a type that exists only on the processor path?
- Is the same library declared in both the runtime graph and the processor graph with incompatible versions?
- Does the processor write resources or generated sources whose format depends on the template engine version?
- Are there duplicate class names between processor dependencies and application dependencies?

Generated sources are compiled only against the application's compile classpath/module path. If generated sources reference a helper class from the processor, that helper must be moved to a separate runtime library and declared as an application dependency.

## 13. Build reproducibility

An annotation processor can affect the contents of generated sources and resources. The same source with different processor versions or processor options can produce different outputs.

For reproducible builds:

1. Pin the version of the processor and all processor runtime dependencies.
2. Lock the dependency graph using the Maven/Gradle mechanism in use.
3. Verify artifact checksums or signatures according to dependency verification policy.
4. Fix the JDK/toolchain used to run javac and processors.
5. Record the `-Akey=value` options passed to processors.
6. Avoid letting processors depend on system time, personal machine paths, nondeterministic file ordering, or external networks during builds.
7. Direct generated sources into output directories managed by the build tool.
8. Compare generated outputs between local builds and CI when upgrading processors.

`--release 27` specifies the application's source/API and class file target. It does not replace the JDK toolchain used to run javac, nor does it replace checking compatibility of the processor runtime. Processors must be compatible with the JDK running the compiler.

## 14. Build supply chain security

An annotation processor is executable code. At build time, a processor can read workspace files, access environment variables, and use the permissions of the build/CI process. If a processor or its dependencies are replaced by a malicious artifact, consequences can occur before the application is even packaged.

Measures to apply:

- Declare only processors the project genuinely needs.
- Use a dedicated processor path rather than allowing processor discovery from the entire compile classpath.
- Explicitly declare processor names whenever possible.
- Pin versions and verify artifact download sources.
- Do not use snapshot dependencies or dynamic versions in release builds without control.
- Restrict secrets and network access on build agents.
- Review processor version changes just as you would review build plugins or compiler plugins.
- Do not include processor implementations in runtime artifacts unless the application actually invokes them.

JDK 23 changed javac's default so it does not automatically run processors found on the classpath without explicit processing configuration. This is an additional layer of protection; it does not replace managing the provenance and privileges of declared processors.

## 15. Common design mistakes

| Incorrect declaration | Consequence | How to fix |
|---|---|---|
| Placing processor in Maven dependency scope compile | Processor and transitive dependencies leak into the runtime graph | Use annotationProcessorPaths in Maven 3 or processor dependency type in Maven 4 |
| Placing processor in Gradle implementation | Processor ends up on the compile/runtime dependency graph | Use annotationProcessor |
| Declaring annotation API only on the processor path | Sources cannot resolve annotation types | Add annotation API to the compile classpath/module path |
| Declaring processor artifact only in compileOnly | Sources see the annotation, but the processor is not run | Also declare it in annotationProcessor |
| Assuming a processor runtime dependency is also a generated-code dependency | Runtime lacks helpers called by generated bytecode | Separate the runtime helper into an application dependency |
| Putting the entire compile classpath onto the processor path | Can run unexpected processors and widen the attack surface | Use a separate processor path and allowlist |
| Using Maven 4 dependency type processor without knowing packaging kind | Plugin may guess classpath vs. module path wrongly | Specify classpath-processor or modular-processor |
| Using Gradle annotationProcessor expecting the processor to appear on compileClasspath | Confuses processor runtime with source compilation | Declare annotation API separately in compileOnly/api |
| Not inspecting the runtime dependency graph | Processor may be packaged unintentionally | Inspect runtimeClasspath or Maven runtime dependency tree |

## 16. Workflow for separating dependencies

1. List annotation types referenced by sources and generated sources.
2. Determine retention and whether the application reads annotations at runtime.
3. Identify the processor implementation and all libraries the processor needs at runtime.
4. Identify libraries referenced by generated sources or generated bytecode.
5. Place annotation APIs and application/generated-code dependencies on the compile classpath/module path.
6. Place processor implementations and processor runtime dependencies on the processor path/module path.
7. Configure Maven `annotationProcessorPaths`/processor dependency types or Gradle `annotationProcessor`.
8. Select processors explicitly per JDK 23+; avoid enabling processing across a broad classpath.
9. Inspect the runtime dependency graph to ensure processors do not appear unexpectedly.
10. Lock versions, verify artifacts, and test generated code on the target JDK/toolchain.

## 17. Current version status and mechanisms

| Component | Status |
|---|---|
| javax.annotation.processing and javax.lang.model | Stable APIs in module java.compiler |
| javac --processor-path and --processor-module-path | Stable options in JDK 27 |
| JDK 23+ processor discovery | Must enable annotation processing explicitly; do not rely on old default auto-discovery |
| Maven Compiler Plugin 3.x | Uses annotationProcessorPaths and annotationProcessors; examples here use 3.16.0 |
| Maven Compiler Plugin 4.x | Uses dependency types processor, classpath-processor, modular-processor; current docs remain on the beta branch |
| Gradle Java Plugin 9.9.3 | Uses annotationProcessor, testAnnotationProcessor, and classpath-style annotationProcessorPath |
| Preview/incubator APIs | Not needed for the dependency mechanisms in this article |

Do not use automatic processor declaration on the compile classpath as a modern build configuration. Use the build tool's dedicated processor configuration and consult the exact documentation for the installed plugin version.

## 18. References

1. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — distinguishing compilation environment and processor runtime, classpath, processor path, and processor module path.
2. [Oracle JDK 23 Release Notes — Annotation processing disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — JDK 23 default change, JDK-8321314.
3. [Apache Maven Compiler Plugin 3.16.0 — compile goal](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.16.0/compile-mojo.html) — annotationProcessorPaths, annotationProcessors, and processor path dependencies.
4. [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — dependency types processor, classpath-processor, modular-processor.
5. [Gradle 9.9.3 — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — dependency configurations for compile, runtime, and annotation processors.
6. [Gradle 9.9.3 — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — api, implementation, compileOnly, compileOnlyApi, and declaring annotation processors.
7. [Gradle 9.9.3 — CompileOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html) — annotationProcessorPath and compilerArgumentProviders.
8. [Java SE 27 — Processor API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html) — processor contract and processing lifecycle.
9. [Java SE 27 — RetentionPolicy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) — SOURCE, CLASS, and RUNTIME retention.
