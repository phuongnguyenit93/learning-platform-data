# Roles of -processor, --processor-path, and --processor-module-path

An annotation processor is a program that runs at compile time to read annotations and the type model of source code, then validate or generate additional source/class files. Starting in JDK 23, javac no longer automatically scans the classpath and runs every processor found when the user has not configured annotation processing. This change helps prevent a dependency from inadvertently introducing executable code into the build process.

When configuring a processor, three things must be separated: **which processor to run**, **where to put the processor and its dependencies**, and **where to put libraries needed by the source code**. These three questions correspond to the `-processor`, `--processor-path`, `--processor-module-path` options and the classpath/module path used for sources.

The annotation processing APIs in javax.annotation.processing and javax.lang.model are stable APIs of the java.compiler module. This article uses JDK 27 javac behavior and current Maven/Gradle configurations; no preview or incubator features are needed.

## 1. What does an annotation processor do?

A processor receives information about source code via ProcessingEnvironment, RoundEnvironment, and the models in javax.lang.model. It can:

- Validate annotations and declaration structures.
- Report errors or warnings at specific source locations.
- Generate additional source files for javac to compile in the same build pass.
- Generate resources or metadata for frameworks and build tools.

For example, a processor can read the @GenerateBuilder annotation on class Customer and generate CustomerBuilder.java. Generated source can reference types in the project and therefore still requires the application's compile classpath or module path.

### Processing rounds

Annotation processing proceeds across multiple rounds:

1. javac reads the initial sources and identifies annotations that appear.
2. The processor is instantiated and receives ProcessingEnvironment.
3. javac calls process(...) for the matching annotation processors.
4. If a processor generates new source, javac feeds that source into the next round.
5. Previously invoked processors may continue receiving subsequent rounds, including the final round with no new annotations.
6. When no new sources remain, the processor receives a final round with processingOver() equal to true.
7. With `-proc:full` mode, javac compiles the original sources together with the generated sources.

A processor typically extends AbstractProcessor and declares supported annotations using @SupportedAnnotationTypes. The processor needs a public no-argument constructor so the compiler can instantiate it according to the standard protocol.

## 2. Why did JDK 23 require enabling annotation processing explicitly?

Before JDK 23, javac could automatically scan the classpath for service providers of javax.annotation.processing.Processor and run the discovered processors even when the compile command had no annotation processing options.

Starting in JDK 23, annotation processing only runs when explicitly configured, such as:

- `-processor` to specify processor classes.
- `--processor-path` to specify where to locate processors on the classpath.
- `--processor-module-path` to specify where to locate modular processors.
- `-proc:full` or `-proc:only` to explicitly enable processing.

Without these configuration options, javac compiles by default without running annotation processors. This is a security change documented in JDK-8321314 and the JDK 23 Release Notes.

| Policy | Behavior |
|---|---|
| -proc:none | Compile only, do not run processors |
| -proc:only | Run annotation processing, do not compile sources after processing |
| -proc:full | Run annotation processing and compile sources |
| No processing option | JDK 23+ does not automatically scan and run processors |

Do not rely on the automatic classpath scanning behavior of JDK 22 and earlier. Builds that need annotation processing must declare processors or processor paths explicitly.

### Why is this change important?

An annotation processor is Java code executed inside the compilation process. If an ordinary library on the compile classpath contains a processor, automatically scanning and running all processors can cause unexpected code to execute on a build machine or CI.

Therefore:

- Declare only the processors truly needed.
- Place processors on a dedicated processor path.
- Lock versions and verify the origin of processor dependencies.
- Do not enable `-proc:full` across the entire classpath without controlling which processors are discovered.

## 3. Distinguishing the compile classpath and the processor path

javac processes sources in a compilation environment, whereas annotation processors are loaded and run in the compiler's runtime environment. The two environments are related but are not a single classpath.

| Option | Used for | What is typically placed there |
|---|---|---|
| --class-path / -classpath / -cp | Resolving types referenced by sources and generated sources | Annotation API, application libraries, compile dependencies |
| --module-path / -p | Resolving modules required by source modules | Application modules and library modules |
| --processor-path / -processorpath | Loading classpath-based processors | Processor JARs and the processor's runtime libraries |
| --processor-module-path | Loading named-module processors | Processor modules and their dependency modules |
| -processor | Selecting the exact processor classes to run | Fully qualified names of one or more processors |

**The compile classpath is not the processor path.** Putting a processor JAR on `--class-path` only makes that JAR available when javac resolves source types. It is not an explicit configuration to run the processor on JDK 23+.

Conversely, placing a processor JAR on `--processor-path` does not automatically make annotation types in that JAR available to source code. If source declares or references an annotation, the annotation type must be present on the appropriate compile classpath or module path.

The processor path also needs to contain dependencies that the processor's implementation requires at runtime. For example, if the processor uses a template engine library, that library must be placed together with the processor on the processor path.

### A separation example

Suppose a project has:

    lib/
      domain-annotations.jar
      domain-api.jar
    tools/
      entity-processor.jar
      template-engine.jar

- domain-annotations.jar contains @GenerateEntity used by source, so it belongs on the compile classpath.
- domain-api.jar contains application types referenced by source, so it belongs on the compile classpath.
- entity-processor.jar contains GenerateEntityProcessor, so it belongs on the processor path.
- template-engine.jar is a runtime dependency of the processor, so it also belongs on the processor path.

There is no need to place the processor JAR on the application's runtime classpath simply because it was used at compile time. Processors are normally not packaged with the application.

## 4. Role of -processor

The `-processor` option accepts one or more fully qualified class names of annotation processors:

    javac -processor com.example.EntityProcessor source.java

Multiple processors can be specified, separated by commas:

    javac -processor com.example.EntityProcessor,com.example.DtoProcessor source.java

When `-processor` is used, javac bypasses the default discovery process and runs the specified list of processors. This ensures the build explicitly defines which processors are permitted to execute.

This option only selects processors; it does not provide runtime dependencies for the processor. If the processor is not on the default classpath, combine it with the appropriate `--processor-path` or `--processor-module-path`.

Example selecting a processor from a separate processor path:

    javac --release 27 ^
      --class-path "lib/domain-annotations.jar;lib/domain-api.jar" ^
      --processor-path "tools/entity-processor.jar;tools/template-engine.jar" ^
      -processor com.example.EntityProcessor ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/example/Customer.java

The example above uses Windows cmd.exe line continuation `^` and semicolon path separators. In PowerShell, you can run the command on one line or use PowerShell's own line continuation character. On Linux or macOS, use colons and write it as:

    javac --release 27 \
      --class-path "lib/domain-annotations.jar:lib/domain-api.jar" \
      --processor-path "tools/entity-processor.jar:tools/template-engine.jar" \
      -processor com.example.EntityProcessor \
      -s build/generated-sources \
      -d build/classes \
      src/main/java/com/example/Customer.java

In this command:

- `--release 27` selects the target Java API and syntax for the source.
- `--class-path` provides annotation types and libraries referenced by the source.
- `--processor-path` provides the processor along with its runtime dependencies.
- `-processor` selects strictly EntityProcessor without running other discovered processors.
- `-s` specifies the directory for generated sources.
- `-d` specifies the output directory for class files.

If the processor is packaged according to the service provider standard and you want to discover all allowed processors on the processor path, you can omit `-processor`. Javac then looks for the service descriptor file in the JARs on the processor path.

## 5. Role of --processor-path

`--processor-path` specifies the classpath used to locate and load annotation processors that are not packaged as modules. The compatible short name is `-processorpath`; in new configurations prefer the long form `--processor-path`.

If no processor path is specified, javac uses the user classpath as the place to look for processors when annotation processing is enabled. This is a compatibility fallback, not a good configuration for modern builds because processors could be discovered from application dependencies.

Classpath-style processors are typically discovered via a service provider file:

    META-INF/services/javax.annotation.processing.Processor

The file contents are the fully qualified names of processors, one name per line:

    com.example.EntityProcessor
    com.example.DtoProcessor

The processor JAR must contain this file for service discovery to find the processor when `-processor` is not used. If `-processor` is used to specify the class directly, the service descriptor file is not required to select that processor.

### When to use processor path?

Use `--processor-path` when:

- The processor is an ordinary JAR library, not a named module.
- The processor or its dependencies are not Java modules.
- You want to separate compile-time executable code from libraries needed by the application source.
- You want to restrict the set of discovered processors using a separate path.

Do not place the entire compile classpath onto the processor path just so the processor can see annotations. Source annotations are analyzed via the compiler model; only dependencies that the processor implementation directly needs should be placed on the processor path.

## 6. Role of --processor-module-path

`--processor-module-path` specifies a module path dedicated to annotation processors packaged as Java modules. This path is for processors and their module dependencies; it does not replace `--module-path` used to resolve application source modules.

A processor module needs to declare its service provider in `module-info.java`. Example:

    module com.example.entity.processor {
        requires java.compiler;

        provides javax.annotation.processing.Processor
            with com.example.entity.processor.EntityProcessor;
    }

The `EntityProcessor` class implements `javax.annotation.processing.Processor` or extends `AbstractProcessor` and has a public no-argument constructor. For service providers declared with `provides`, the implementation package does not need to be exported solely for ServiceLoader to discover the processor.

Suppose the application source is a named module and the processor is also a named module:

    javac --release 27 ^
      --module-path "lib/application-modules" ^
      --processor-module-path "tools/processor-modules" ^
      -proc:full ^
      -s build/generated-sources ^
      -d build/classes ^
      --module-source-path src/modules ^
      -m com.example.application

On Linux/macOS, replace the separator in each path list with a colon.

| Path | Contents |
|---|---|
| --module-path | Modules required by the application source, e.g., annotation API module |
| --processor-module-path | Modules containing processors and processor module dependencies |
| --module-source-path | Source directory structure of the modules being compiled |

If a processor module depends on a separate annotation module, that module must be resolved as required by the processor. If the application source also uses that annotation type, the annotation module must still be declared on the compilation environment's module path.

### Choosing processor path or processor module path?

| Characteristic | --processor-path | --processor-module-path |
|---|---|---|
| Packaging style | Ordinary JAR/classpath | Named module or module resolved on the module path |
| Common discovery mechanism | META-INF/services/javax.annotation.processing.Processor | provides ... with ... in module-info.java |
| Processor dependencies | Same processor classpath | Modules resolved on the processor module path |
| javac configuration | Suitable for non-modularized processors | Suitable for processors with a module descriptor |

Do not use the application's `--module-path` in place of `--processor-module-path`. The two options serve different purposes even though both use the module mechanism.

## 7. Choosing the processing mode with -proc

The `-proc` modes control whether javac runs processors and whether it compiles sources after processing.

| Option | Behavior | Use case |
|---|---|---|
| -proc:none | Disables annotation processing | Builds that need no processors or must suppress processor discovery |
| -proc:only | Runs processors only, does not compile sources | Separate code generation pipeline followed by another compile step |
| -proc:full | Runs processors then compiles sources | Wants to explicitly request both processing and compilation |

When `-processor`, `--processor-path`, or `--processor-module-path` is already specified, javac has received an explicit annotation processing configuration. `-proc:full` can be used to make the processing and compilation intent obvious in scripts, but it should not replace explicitly specifying which processors are allowed to run.

Do not use `-proc:full` alone on a broad classpath if the build has many uncontrolled dependencies. In that case javac can discover and run processors registered on the classpath. Prefer a dedicated processor path and an explicit processor list.

## 8. Current Maven configuration

### Maven 3 with Maven Compiler Plugin 3.x

With Maven 3 and Compiler Plugin 3.x, use `annotationProcessorPaths` to declare the processor classpath and `annotationProcessors` to restrict which processor classes run. The example below uses Compiler Plugin 3.16.0:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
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
                            com.example.processor.EntityProcessor
                        </annotationProcessor>
                    </annotationProcessors>
                    <annotationProcessorPaths>
                        <path>
                            <groupId>com.example</groupId>
                            <artifactId>entity-processor</artifactId>
                            <version>1.0.0</version>
                        </path>
                    </annotationProcessorPaths>
                </configuration>
            </plugin>
        </plugins>
    </build>

Here:

- `domain-annotations` is in compile dependencies because the source needs to use the annotations.
- `entity-processor` is in `annotationProcessorPaths` so javac loads the processor along with its runtime dependencies.
- `annotationProcessors` defines the list of processor class names and passes the corresponding option to javac.
- `release` 27 specifies the Java API/source target, independent of the processor's version.

If the processor JAR contains both the annotation types and the processor implementation, you may need to declare that artifact in both compile dependencies (usually scope `provided`) and `annotationProcessorPaths`. Do not assume the processor path automatically makes annotation types available for source compilation.

### Maven 4 with Maven Compiler Plugin 4.x

Maven Compiler Plugin 4.x currently has a beta branch in the current documentation. Plugin 4.x introduces dedicated dependency types to distinguish the processor classpath and processor module path:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>entity-processor</artifactId>
            <version>1.0.0</version>
            <type>classpath-processor</type>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

If the processor is packaged as a module, replace the type with:

    <type>modular-processor</type>

Maven 4 also has the `processor` type so the plugin infers whether to place it on the classpath or module path. The Maven documentation notes that this inference is not guaranteed to always be right. When the packaging style is known, use `classpath-processor` or `modular-processor` to specify it accurately.

In Maven Compiler Plugin 4.x, `annotationProcessorPaths` is deprecated and replaced by processor dependency types. With Maven 3 and Compiler Plugin 3.x, `annotationProcessorPaths` remains the supported configuration. Do not mix configurations intended for the two major plugin versions without checking the corresponding documentation.

## 9. Current Gradle configuration

The Gradle Java Plugin provides the `annotationProcessor` configuration to declare processors for the main source set. For the test source set, use `testAnnotationProcessor`.

Kotlin DSL example:

    plugins {
        java
    }

    dependencies {
        // Annotation types referenced by source code
        compileOnly("com.example:domain-annotations:1.0.0")

        // Processor executed when compiling sources
        annotationProcessor("com.example:entity-processor:1.0.0")

        // Separate processor for test sources, if any
        testAnnotationProcessor("com.example:test-processor:1.0.0")
    }

    tasks.withType<JavaCompile>().configureEach {
        options.release.set(27)
        options.compilerArgs.add("-Aentity.mode=strict")
    }

Groovy DSL example:

    plugins {
        id 'java'
    }

    dependencies {
        compileOnly 'com.example:domain-annotations:1.0.0'
        annotationProcessor 'com.example:entity-processor:1.0.0'
        testAnnotationProcessor 'com.example:test-processor:1.0.0'
    }

    tasks.withType(JavaCompile).configureEach {
        options.release = 27
        options.compilerArgs.add('-Aentity.mode=strict')
    }

Gradle maps `annotationProcessor` onto the annotation processor path of `JavaCompile`; `compileClasspath` remains a separate path for sources. If a single artifact contains both the annotation API and the processor, declare that artifact in both `compileOnly` and `annotationProcessor` when sources need to reference the annotations.

The Gradle Java Plugin currently documents `annotationProcessorPath` as a classpath for loading and discovering processors. Do not confuse it with the processor module path. If a project needs a named-module processor, javac still has `--processor-module-path`; you need to configure `JavaCompile` separately with `compilerArgumentProvider` or an appropriate task, while declaring the processor modules as task inputs for accurate dependency tracking and build caching. For typical configurations, a classpath processor via `annotationProcessor` is the direct and built-in Gradle approach.

If a project has `module-info.java` and uses a classpath-style processor (for example, a processor that does not yet support running as a named module), check how Gradle infers the module path. The Java Library Plugin documentation notes that some processors require the compile classpath instead of the module path; in that case you can set `java.modularity.inferModulePath = false` for the project or the relevant compile task. Only disable inference when required by the processor, because this setting also affects how Gradle places source dependencies on the classpath/module path.

## 10. Configuring processor options

Processors can receive custom parameters via `-Akey=value`. javac does not interpret these options and passes them to the processor.

Example:

    javac --processor-path tools/entity-processor.jar ^
      -processor com.example.EntityProcessor ^
      -Aentity.package=com.example.generated ^
      -Aentity.nullability=nonnull ^
      -proc:full ^
      src/main/java/com/example/Customer.java

This multiline command uses Windows cmd.exe line continuation `^`; in PowerShell, run it on one line or use PowerShell's line continuation character.

Inside the processor, the option can be read with:

    processingEnv.getOptions().get("entity.package");

The processor should declare supported options via `@SupportedOptions` or `getSupportedOptions()`. Option names should not collide with javac options or other processors in the same build.

## 11. Checking which processor actually ran

When a configuration does not behave as expected, use javac's diagnostic options:

    javac -XprintProcessorInfo -XprintRounds ...

- `-XprintProcessorInfo` prints information about invoked processors and the annotations they process.
- `-XprintRounds` prints information about processing rounds.
- `-Xlint:processing` warns about certain issues during annotation processing.

Also verify:

- The processor JAR has `META-INF/services/javax.annotation.processing.Processor` if using classpath discovery.
- The class name in `-processor` is the exact fully qualified name and the class actually resides on the processor path.
- The processor's runtime dependencies are completely present on the processor path.
- Annotation types used by the source are present on the compile classpath or module path.
- The processor supports the project's source version and annotation types.
- Generated sources reside in an output directory managed by the build tool.

If the processor generates files but those sources do not get compiled, check `-proc:only` mode, the `-s` directory, the target module, and the subsequent compile configuration. `-proc:only` intentionally skips compilation after processing.

## 12. Common configuration errors

| Symptom | Common cause | How to fix |
|---|---|---|
| JDK 23+ generates no code even though processor JAR is in dependencies | Only compile classpath is set, no explicit annotation processing configuration | Declare processor path or processor name |
| No processor claimed / processor not invoked | Missing service descriptor, wrong processor name, or annotation not in supported types | Check META-INF/services, -processor, and supported annotations |
| ClassNotFoundException when instantiating processor | Missing runtime dependency on the processor path | Add the processor's dependencies to the proper processor path |
| Source cannot find annotation type | Annotation API is only on the processor path | Add the annotation API to the compile classpath/module path |
| Processor runs unexpectedly | Using -proc:full with a broad classpath or fallback discovery | Use a dedicated processor path and -processor to select the list |
| Processor module is not discovered | Using --module-path instead of --processor-module-path or missing provides in module-info | Place the processor on the processor module path and declare the service provider |
| Build tool behaves differently from direct javac | Plugin has not passed the proper processor path or processor list | Inspect compiler arguments and Maven/Gradle configuration |
| Processor runs but generated source does not compile | Using -proc:only or wrong generated source/module output | Use -proc:full or configure the next compile phase |

## 13. Build safety and reproducibility

An annotation processor executes Java code during the build. Its permissions can equal those of the build process, including reading files in the workspace, accessing environment variables, and depending on the CI environment, accessing networks or credentials.

For safe and reproducible builds:

1. Declare processors explicitly rather than running every processor discovered.
2. Separate processors from the compile classpath with a dedicated processor path.
3. Pin versions and inspect the processor's dependency tree.
4. Restrict allowed repositories and artifact sources.
5. Avoid using processors of unknown origin in CI builds that have secrets.
6. Record processor options and the JDK/toolchain used to produce outputs.
7. Do not let processors depend on file order or external build state if stable incremental builds are desired.

Separating the processor path also helps build tools recognize processors separately and apply better compile avoidance and incremental compilation.

## 14. Recommended configuration workflow

1. Identify the annotation types needed by the source and place them on the compile classpath or module path.
2. Determine whether the processor is a classpath JAR or a named module.
3. Place the processor and its runtime dependencies on `--processor-path` or `--processor-module-path` respectively.
4. Use `-processor` to select the processor class list when you want exact restriction.
5. Choose `-proc:full` if you need processing and compilation, or `-proc:only` if you only want to generate sources in a separate step.
6. Use `-s` to manage generated sources and `-d` for class output.
7. Configure Maven `annotationProcessorPaths`/`annotationProcessors` or Gradle `annotationProcessor`.
8. Run with `-XprintProcessorInfo` and `-XprintRounds` when diagnosing.
9. Verify generated sources and compile outputs on the target JDK.
10. Pin versions and review processor dependencies as part of the build supply chain.

## 15. Option summary

| Goal | Configuration |
|---|---|
| Run exactly one processor class | -processor com.example.MyProcessor |
| Load a regular processor JAR | --processor-path path |
| Load a named-module processor | --processor-module-path path |
| Run processing and compile sources | -proc:full |
| Generate sources/resources only with processor | -proc:only |
| Disable processors completely | -proc:none |
| Declare processor for Maven 3 | annotationProcessorPaths and annotationProcessors |
| Declare processor for Maven 4 Compiler Plugin 4.x | dependency type classpath-processor or modular-processor |
| Declare processor for Gradle Java Plugin | annotationProcessor or testAnnotationProcessor |

## 16. Version status and compatibility

- The Annotation Processing API in javax.annotation.processing and javax.lang.model is a stable API belonging to the java.compiler module.
- JDK 23 changed javac's default: it does not automatically discover and run processors without explicit configuration.
- JDK 27 supports `-processor`, `--processor-path`, `--processor-module-path`, `-proc:none`, `-proc:only`, and `-proc:full`.
- `--processor-path` has the alias `-processorpath`; the long form is preferred in new configurations.
- Maven Compiler Plugin 3.x supports `annotationProcessorPaths` and `annotationProcessors`; the current documentation for the 3.x branch is 3.16.0.
- Maven Compiler Plugin 4.x uses dependency types `processor`, `classpath-processor`, and `modular-processor`; current documentation is still labeled beta.
- Gradle Java Plugin 9.9.3 provides classpath-based `annotationProcessorPath` along with `annotationProcessor` and `testAnnotationProcessor` configurations.

No preview flags or incubator modules are needed for these annotation processing configurations. Check the documentation for the exact compiler plugin and Gradle version you are using because how processor dependencies are expressed in build tools can differ.

## 17. References

1. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — -processor, --processor-path, --processor-module-path, -proc, and annotation processing rounds.
2. [Oracle JDK 23 Release Notes — Annotation processing in javac disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — default change starting in JDK 23 (JDK-8321314).
3. [Oracle Java SE 27 — Processor API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html) — processor lifecycle, init, process, and service-style discovery.
4. [Oracle Java SE 27 — AbstractProcessor](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html) — base class for processor implementations.
5. [Oracle Java SE 27 — ProcessingEnvironment](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html) — filer, messager, options, and model utilities.
6. [Apache Maven Compiler Plugin 3.16.0 — compile goal](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — annotationProcessorPaths and annotationProcessors.
7. [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — processor dependency types and classpath/module path selection.
8. [Gradle 9.9.3 — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — dependency configurations for compileClasspath and annotationProcessor.
9. [Gradle 9.9.3 — CompileOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html) — annotationProcessorPath and compilerArgs.
