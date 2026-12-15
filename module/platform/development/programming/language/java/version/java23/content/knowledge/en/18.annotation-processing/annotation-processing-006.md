# Annotation processing

## Do not rely on automatic processor discovery on the default classpath

Starting in **JDK 23**, `javac` no longer automatically locates and runs every annotation processor on the compile classpath when the user provides no configuration. To run processors, the build must express intent explicitly by specifying processors, specifying a processor path/module path, or enabling annotation processing with `-proc:full` or `-proc:only`.

This change still applies in **JDK 27**. It is a compiler default change, not a preview feature. The goal is to avoid running unexpected processor code simply because a transitive dependency brings a processor onto the classpath. An annotation processor is Java code executed directly during the build, so it should be treated as a component capable of executing code in the build environment.

### 1. Behavior before and from JDK 23

Before JDK 23, `javac` searched for processors on the classpath by default and ran discovered processors if matching annotations were present. Consequently, a library added to the compile classpath could inadvertently bring along a processor and alter compilation output.

Starting in JDK 23, annotation processing runs only when explicitly configured or requested. Without an annotation-processing-related option, the compiler only compiles source code and does not automatically scan the classpath to run processors.

| Compiler version | Without annotation processing options | Behavior |
|---|---|---|
| JDK 22 and earlier | No processor configured | `javac` searches for processors on the classpath by default and can run them. |
| JDK 23 and later, including JDK 27 | No processor configured | Annotation processing is disabled by default; the compiler only compiles. |
| JDK 23 and later | With `--processor-path`, `--processor-module-path`, `-processor`, `-proc:full`, or `-proc:only` | Annotation processing is requested; the compiler locates processors according to the corresponding configuration. |

JDK 21 and 22 emitted warnings when detecting implicit default annotation processing usage, giving projects time to prepare. JDK 23 officially changed the default behavior. This change is documented in the JDK 23 Release Notes under `Annotation processing in javac disabled by default` (JDK-8321314).

### 2. `javac` options to distinguish

JDK 27 supports three main values for `-proc`:

| Option | Meaning |
|---|---|
| `-proc:none` | Do not run annotation processors; still compile source code normally. |
| `-proc:only` | Run annotation processing only, without performing the final compilation step. |
| `-proc:full` | Run annotation processing and then compile the original and generated source code. |

In JDK 23+, if no other option requests annotation processing, the default is no annotation processing. Options that request processing include:

- `--processor-path` or `-processorpath`: specifies the classpath used to locate processors; also requests enabling annotation processing.
- `--processor-module-path`: specifies the module path used to locate modular processors; also requests enabling annotation processing.
- `-processor`: specifies the fully qualified names of processors to run; skips the default discovery mechanism.
- `-proc:full` or `-proc:only`: enables annotation processing in the selected mode.
- `-proc:none`: disables annotation processing, even if the compile classpath contains processors.

A common point of confusion is that JDK 23+ **did not remove the ability to find processors on the classpath**. If annotation processing has been requested without `--processor-path`, `javac` still uses the user classpath as a fallback search path for processors. What changed is that the compiler no longer automatically requests annotation processing just because a processor is found there.

### 3. Matrix of discovery and processor search paths

| Configuration | Does annotation processing run? | Where processors are searched |
|---|---|---|
| No annotation processing option | No, from JDK 23+ | Does not automatically discover on the classpath. |
| `--processor-path build/processors` | Yes | Only on the specified processor path; discovery via service provider configuration. |
| `--processor-module-path build/processor-modules` | Yes | On the processor module path; module providers declared via `provides`. |
| `-processor com.acme.MyProcessor` | Yes | Runs the named processor; skips default discovery. |
| `-proc:full` or `-proc:only`, without processor path | Yes | The user classpath is used as the processor search path; service files are still used for discovery. |
| `-proc:none` | No | Does not search for and does not run processors. |

Therefore, merely adding `processor.jar` to `--class-path` and invoking `javac` on JDK 27 does not automatically run the processor. If you want to use the classpath as the processor search path in the legacy compatibility style, you must explicitly request it with `-proc:full` or `-proc:only`; however, that approach can discover and invoke any processor matching annotations found on the classpath, rather than limiting execution to the processor the project intends to use.

### 4. When is `META-INF/services` used?

When a processor is packaged on the classpath, `javac` uses the service provider lookup mechanism to discover implementations of `javax.annotation.processing.Processor`. Inside the processor's JAR, the following file is needed:

```text
META-INF/services/javax.annotation.processing.Processor
```

The file contents are the fully qualified names of each processor, one name per line:

```text
com.acme.processor.EntityMetamodelProcessor
com.acme.processor.ConfigurationProcessor
```

A JAR can contain one or more processors. If the service file is missing from the JAR, or if a class name inside the file is wrong, automatic discovery cannot find that implementation. When you need to bypass discovery and specify a processor directly, use `-processor`.

Example structure of a processor JAR:

```text
entity-processor.jar
|-- com/acme/processor/EntityMetamodelProcessor.class
|-- com/acme/processor/ConfigurationProcessor.class
`-- META-INF/services/
    `-- javax.annotation.processing.Processor
```

A processor needs a public no-argument constructor so the compiler can instantiate it according to the `javax.annotation.processing.Processor` contract. Typically, a processor extends `AbstractProcessor`, declares supported annotations, and implements `process(...)`.

For a named-module processor on `--processor-module-path`, the module declares the provider in `module-info.java` instead of relying on a classpath service file:

```java
module com.acme.entity.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
        with com.acme.processor.EntityMetamodelProcessor;
}
```

Do not confuse `META-INF/services/javax.annotation.processing.Processor` with a service file intended for the application runtime. This is metadata for the compiler to locate processors at compile time; the processor is not automatically placed onto the application's runtime classpath.

### 5. Distinguishing the compile classpath and the processor path

The two paths have different roles, even though both can contain JARs:

| Path | What is it used for? | Who uses it? |
|---|---|---|
| `--class-path` (`-cp`, `-classpath`) | Locates classes and annotation types referenced by the source code being compiled. | The source analysis/compilation environment of `javac`. |
| `--processor-path` (`-processorpath`) | Locates and loads processor classes and dependencies required for the processor to run. | The compiler's execution environment during annotation processing. |
| `--processor-module-path` | Locates processors packaged as modules. | The module environment used to load processors. |

`javac` distinguishes the compilation environment from the runtime environment of the compiler itself. A processor runs inside the `javac` process, so libraries that the processor needs to execute must be on the processor path or processor module path. Meanwhile, annotation types imported and used by the application source code must be on the source code's compile classpath/module path.

Example of a library with two parts:

- `acme-annotations.jar`: contains `@GenerateEntity`, which the application needs to compile source code.
- `acme-processor.jar`: contains `EntityMetamodelProcessor`, which the compiler needs to run annotation processing.

In this case, you can place the annotation API on the compile classpath and the processor on the processor path. If both parts reside in a single artifact, you should still declare that artifact in both configurations when the application needs both to import annotations and to run the processor.

Do not place a processor into `implementation` or the compile classpath and wait for JDK 23+ to run it automatically. Being present on the compile classpath only means the compiler can find types needed for compilation; it is no longer an implicit request to enable annotation processing.

### 6. `javac` example with explicit service discovery

Suppose `entity-processor.jar` has been built and contains `META-INF/services/javax.annotation.processing.Processor` as shown above. The following command instructs the compiler to search for processors on the specified path:

```bash
javac \
  --class-path "lib/acme-annotations.jar" \
  --processor-path "build/entity-processor.jar;lib/processor-runtime.jar" \
  -s build/generated-sources \
  -d build/classes \
  src/main/java/com/acme/App.java
```

In the example above:

- `--class-path` provides the annotation types referenced by `App.java`.
- `--processor-path` provides the processor JAR and runtime dependencies of the processor.
- `-s` specifies the directory receiving generated source files.
- `-d` specifies the directory receiving class files.
- Specifying `--processor-path` is already an explicit request to run annotation processing; there is no need to add `-proc:full` just to enable processing.

The example uses `;` as a path separator suitable for Windows. On Linux/macOS, replace `;` in the path lists with `:`.

The trailing `\` characters in those commands are Bash line-continuation syntax. In PowerShell, you can enter each command on a single line or use the backtick character for line continuation; keep `;` as the path separator on Windows.

If you want to specify the processor name instead of using service discovery:

```bash
javac \
  --class-path "lib/acme-annotations.jar" \
  --processor-path "build/entity-processor.jar;lib/processor-runtime.jar" \
  -processor com.acme.processor.EntityMetamodelProcessor \
  -s build/generated-sources \
  -d build/classes \
  src/main/java/com/acme/App.java
```

When `-processor` is used, `javac` runs the listed classes and skips default discovery. The processor must still be loadable from the processor path or an appropriate search path. This approach is useful when you want to lock down the exact processors allowed to run in the build.

### 7. Why should `-proc:full` not be used as a substitute for processor configuration?

`-proc:full` is still valid on JDK 27. It requests running annotation processing and then compiling. Without a separate processor path, the user classpath becomes the processor search path. Hence, it can restore behavior close to pre-JDK 23:

```bash
javac -proc:full \
  --class-path "lib/acme-annotations.jar;lib/third-party.jar" \
  -d build/classes \
  src/main/java/com/acme/App.java
```

This command can discover and invoke processors matching annotations on the classpath, including processors brought in via transitive dependencies that the development team did not intend to use. This is why JDK 23 changed the default.

Only use `-proc:full` when you genuinely want to allow discovery on the classpath and have audited every dependency on it. For builds with security or reproducibility requirements, declare specific processors via processor path/module path and/or `-processor`.

### 8. Maven configuration: distinguishing Compiler Plugin 3.x and 4.x

The default change comes from the JDK compiler; how processor dependencies are declared depends on the Maven Compiler Plugin version. Do not conflate the JDK version with the Maven version or plugin version.

#### Maven 3 with Maven Compiler Plugin 3.x

The 3.x plugin branch supports `<annotationProcessorPaths>` starting in version 3.5. Processor artifacts along with their dependencies can be declared here:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
    <configuration>
        <annotationProcessorPaths>
            <path>
                <groupId>com.acme</groupId>
                <artifactId>entity-processor</artifactId>
                <version>${acme.version}</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
```

If you want to run only specific processors by class name, plugin 3.x also supports `<annotationProcessors>`:

```xml
<configuration>
    <annotationProcessorPaths>
        <path>
            <groupId>com.acme</groupId>
            <artifactId>entity-processor</artifactId>
            <version>${acme.version}</version>
        </path>
    </annotationProcessorPaths>
    <annotationProcessors>
        <annotationProcessor>com.acme.processor.EntityMetamodelProcessor</annotationProcessor>
    </annotationProcessors>
</configuration>
```

`<annotationProcessorPaths>` specifies where the compiler looks for processors; if the JAR has a service descriptor, discovery can locate processors registered there. `<annotationProcessors>` specifies exact class names and skips default discovery.

Maven Compiler Plugin 3.x also has the `<proc>full</proc>` configuration or `maven.compiler.proc=full` property. This is a way to request annotation processing in the compiler, but without a separate list/path it can reopen discovery on the compile classpath. Use it only when that is the project's intent.

#### Maven 4 with Maven Compiler Plugin 4.x

The Maven Compiler Plugin 4.x branch moves to declaring processors as dependencies. The legacy `<annotationProcessorPaths>` configuration is marked deprecated and will be replaced:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>entity-processor</artifactId>
        <version>${acme.version}</version>
        <type>classpath-processor</type>
    </dependency>
</dependencies>
```

Related dependency types:

- `processor`: lets the plugin automatically determine the appropriate location for the processor.
- `classpath-processor`: places the processor on the processor classpath.
- `modular-processor`: places the processor on the processor module path.

Choose `classpath-processor` or `modular-processor` when the project wants to explicitly specify how the processor is loaded. Maven 4 and Compiler Plugin 4.x represent a new configuration branch; do not copy these dependency types into older Maven 3/plugin 3.x configurations. Conversely, do not start new configurations on plugin 4.x with the deprecated `<annotationProcessorPaths>`.

In the current documentation referenced for this article, Maven Compiler Plugin `4.0.0-beta-5` requires Maven `4.0.0-rc-6`; the 4.x plugin branch is still beta. If the project is using Maven 3, continue using a plugin 3.x version compatible with Maven 3 rather than prematurely adopting plugin 4.x dependency types.

### 9. Gradle configuration: using the `annotationProcessor` configuration

The Gradle Java Plugin separates the compile classpath and the annotation processor path. The `annotationProcessor` configuration is where processors are declared for the main source set; Gradle does not run a processor just because a dependency is present on the compile classpath.

Kotlin DSL example:

```kotlin
dependencies {
    // The application imports annotations, so it needs the annotation API at compile time.
    compileOnly("com.acme:entity-annotations:1.0")

    // The processor is only used in the compile task.
    annotationProcessor("com.acme:entity-processor:1.0")

    // Processor for the test source set, if tests also need annotation processing.
    testAnnotationProcessor("com.acme:entity-processor:1.0")
}
```

If the same artifact contains both the annotation API and the processor, you can declare that artifact in both `compileOnly` and `annotationProcessor`. If the artifact contains only the processor and sources do not import annotation types from it, only `annotationProcessor` is needed.

With Groovy DSL:

```groovy
dependencies {
    compileOnly 'com.acme:entity-annotations:1.0'
    annotationProcessor 'com.acme:entity-processor:1.0'
    testAnnotationProcessor 'com.acme:entity-processor:1.0'
}
```

`annotationProcessor` is a dependency configuration; `annotationProcessorPath` on the source set/`JavaCompile` task is the path passed by Gradle to the compiler. The names are similar, but one is used to declare dependencies while the other is the file collection/path used by the compile task.

Do not declare a processor via `implementation` or `compileOnly` expecting Gradle to automatically discover it from the compile classpath. Gradle separates the processor path to prevent processors from breaking compile avoidance benefits and to explicitly control code executed during compilation.

### 10. Diagnosing when a processor does not run

If annotations are present in source code but code is not generated, check in order:

1. **The JDK actually running the compiler:** identify the JDK of the Maven/Gradle toolchain or `javac` on `PATH`. `--release 23` only selects the target language/API level and bytecode; it does not restore the JDK 22 compiler default policy if the actual compiler is JDK 27.
2. **Whether annotation processing is requested:** from JDK 23, `--processor-path`, `--processor-module-path`, `-processor`, `-proc:full`, or `-proc:only` is required. Check whether `-proc:none` was inadvertently set.
3. **Whether the processor is on the right path:** the processor JAR must be on the processor path/module path passed by the build tool to the compiler; being on the compile classpath alone is insufficient.
4. **Whether the service descriptor is valid:** verify the JAR has `META-INF/services/javax.annotation.processing.Processor`, the file is non-empty, and the class name is exact.
5. **Whether the packaging style matches:** classpath processors use a service descriptor; named-module processors use `provides ... with ...` in `module-info.java` and the processor module path.
6. **Whether the processor supports the annotation/source version:** check `@SupportedAnnotationTypes`, `getSupportedAnnotationTypes()`, `@SupportedSourceVersion`, and `process(...)` logic.
7. **Whether processor dependencies are sufficient:** dependencies needed while the processor runs must be on the processor path, even if they are not needed by the application source code.

To observe processors and processing rounds, you can use:

```bash
javac \
  --processor-path build/entity-processor.jar \
  -XprintProcessorInfo \
  -XprintRounds \
  -d build/classes \
  src/main/java/com/acme/App.java
```

`-XprintProcessorInfo` displays invoked processors and the annotations they handle; `-XprintRounds` displays the annotation processing rounds. These are `javac` diagnostic tools, not a substitute for processor path configuration.

### 11. Explicit declaration makes builds secure and reproducible

Declaring processors explicitly provides several benefits:

- **Reduces unintended execution:** an ordinary runtime or compile-time library does not accidentally run a processor simply because it contains a service descriptor.
- **Dependency control:** the development team knows which processors run and which versions are allowed to run.
- **Build reproducibility:** the same processor path configuration and dependency versions ensure developer machines and CI use the same set of processors.
- **Separation of concerns:** annotation APIs serve source compilation, while processor artifacts serve code generation.
- **Easier troubleshooting:** you can identify which processor generated a source file, from which JAR, and via which configuration.

An annotation processor runs in the build environment with the permissions of the build process. An untrusted processor can read files, environment variables, or perform other actions permitted to the build account. Therefore, do not place processors of unknown origin onto the processor path; lock versions, verify provenance, and keep the list of permitted processors minimal.

### 12. Current state to remember

| Component | Current state/behavior |
|---|---|
| JDK 23+ `javac` | Does not run annotation processing automatically without explicit request/configuration. |
| JDK 27 `javac` | Supports `-proc:none`, `-proc:only`, `-proc:full`, `-processor`, `--processor-path`, `--processor-module-path`; service discovery is still used when the compiler is instructed to locate processors. |
| Classpath fallback | Still exists if annotation processing has been requested and no processor path is specified. Not automatic default behavior. |
| Maven 3 + Compiler Plugin 3.x | Uses `annotationProcessorPaths` and/or `annotationProcessors`. |
| Maven 4 + Compiler Plugin 4.x | Declares processors via dependency types `processor`, `classpath-processor`, or `modular-processor`; `annotationProcessorPaths` is deprecated. |
| Gradle Java Plugin | Declares processors in `annotationProcessor`/`testAnnotationProcessor`; compile classpath and processor path are separated. |

When upgrading the JDK, check the actual compiler JDK and build tool configuration. Do not infer that a processor will run just because it is present on the compile classpath.

### Official references

- [JDK 23 Release Notes — Annotation processing in javac disabled by default (JDK-8321314)](https://www.oracle.com/java/technologies/javase/23all-relnotes.html)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Processor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [Quality Outreach: JDK 23 Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/)
- [Apache Maven Compiler Plugin 3.16.0 — Annotation Processor Paths](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven Compiler Plugin 4.x — Annotation Processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html)
- [Apache Maven Compiler Plugin 4.x — compile goal](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html)
- [Gradle Java Library Plugin — Declaring an annotation processor](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_annotation_processor)
- [Gradle Java Plugin — Source sets and annotationProcessorPath](https://docs.gradle.org/current/userguide/java_plugin.html)
