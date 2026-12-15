# Distinguishing `-proc:none`, `-proc:only`, and `-proc:full`

`javac` has three modes controlling annotation processing: `-proc:none`, `-proc:only`, and `-proc:full`. The main difference lies in whether the compiler runs annotation processors and whether it compiles Java sources in that invocation.

Starting in JDK 23, `javac` changed its default policy for security reasons: the compiler no longer automatically scans the classpath to run annotation processors when the build does not explicitly configure annotation processing. On JDK 27, this rule still applies. This article uses JDK 27 `javac` behavior and separately distinguishes how Maven and Gradle configure the processor path.

## 1. Comparison table of the three modes

| Mode | Annotation processing | Compiles Java sources in the invocation | Typical result |
| --- | --- | --- | --- |
| `-proc:none` | Completely disabled | Yes | Creates `.class` from input sources; processors do not run and do not generate sources. |
| `-proc:only` | Runs | No | Processors run rounds and can generate sources/resources; input sources and generated sources are not compiled by `javac` in this invocation. |
| `-proc:full` | Runs | Yes, after processing rounds | Processors run first; then `javac` compiles input sources together with generated Java sources. |

In JDK 27, if `-proc` is not specified:

- If no option configures annotation processing, `javac` only compiles and does not run processors.
- If an option configuring annotation processing such as `-processor`, `--processor-path`, or `--processor-module-path` is present, annotation processing is requested and the compiler proceeds to compile, equivalent to the `-proc:full` flow.
- `-proc:only` is a special case: it only processes annotations and does not run the subsequent Java source compilation step.

Therefore, `-proc:full` is the explicit mode for both stages. It is no longer automatic behavior merely because a processor happens to be on the classpath.

## 2. Why did JDK 23 change the default?

Before JDK 23, `javac` could automatically locate processors on the classpath and run them during compilation, even when the user did not actively configure annotation processing. A library added to the classpath for another purpose could contain a processor registered via the service provider file:

```text
META-INF/services/javax.annotation.processing.Processor
```

When the compiler discovered a processor, it could load and execute the processor's code inside the build process. This made it possible for a build to run unexpected code simply because a dependency was added to the classpath.

Starting in JDK 23, annotation processing runs only when explicitly requested via a compiler option or corresponding build configuration. Without such configuration, `javac` only compiles sources. This change reduces the risk of unwanted processors running in a build and makes builds more predictable.

JDK 21 and 22 emitted notes when detecting that a project might be relying on implicit annotation processing behavior. `-proc:full` was added to explicitly express the request to run annotation processing alongside compilation; this option was also backported to some older JDK updates such as 17.0.11, 11.0.23, and Oracle JDK 8u411. Therefore, do not assume `-proc:full` only exists starting in JDK 23.

## 3. `-proc:none`: compile only, do not run processors

`-proc:none` instructs the compiler to skip annotation processing. `javac` still performs syntax parsing, type checking, and normal Java source compilation.

```bash
javac -proc:none -d out src/main/java/com/example/App.java
```

Result:

- Valid input sources are compiled into `.class` files in `out`.
- Processors are not discovered for execution and there are no processing rounds.
- Java sources created by processors do not exist in this build; if input sources depend on automatically generated types, compilation may fail because those types cannot be found.

Choose `-proc:none` when:

- The module does not use annotation processors.
- You want to verify that source code can compile independently without relying on code generation.
- A tool needs to compile sources while disabling processors on the classpath.
- You need to separate the source generation step from the compilation step in a build pipeline.

For example, if a project uses annotations to generate `OrderMapper`, but compilation is run with `-proc:none`, sources referencing `OrderMapper` will fail to compile unless the corresponding class/source has already been generated in another step.

## 4. `-proc:only`: process annotations only, do not compile sources

`-proc:only` instructs `javac` to run processors and stop after completing the processing rounds. The compiler does not execute the compilation step for the input sources and generated Java sources.

```bash
javac \
  -proc:only \
  --processor-path processors/build/processor.jar \
  -processor com.example.processor.MapperProcessor \
  -s build/generated/sources \
  -d build/processor-output \
  src/main/java/com/example/Order.java
```

In this example:

- `--processor-path` specifies where to locate the processor.
- `-processor` restricts which processor runs by fully qualified class name.
- `-s` specifies the directory for Java sources generated by the processor.
- `-d` is the class/resource output directory that the processor can use via `Filer`; it does not mean `javac` will compile sources in this invocation.

Important point: `-proc:only` does not mean "create no files at all." Processors can generate `.java` files, resources, and even class files directly via `Filer`. What is skipped is the compiler step that compiles input sources and generated Java sources into class files.

If a processor generates `OrderMapper.java`, that file is placed in the `-s` directory. To obtain `OrderMapper.class`, an additional compilation step must be run:

```bash
javac -proc:none \
  -d build/classes \
  src/main/java/com/example/Order.java \
  build/generated/sources/com/example/OrderMapper.java
```

In an actual build, ensure the subsequent compile step has a classpath/module path containing all required dependencies and runs after the processor has finished generating sources.

Choose `-proc:only` when you want to separate code generation into a distinct stage, inspect processor output before compiling, or build a pipeline with multiple independent compiler steps.

## 5. `-proc:full`: process annotations and then compile

`-proc:full` instructs `javac` to perform both stages:

1. Locate and run annotation processors on the provided sources/classes.
2. Repeat processing rounds if processors generate new sources.
3. After the final round, compile the original sources and all generated Java sources.

```bash
javac \
  -proc:full \
  --processor-path processors/build/processor.jar \
  -processor com.example.processor.MapperProcessor \
  -s build/generated/sources \
  -d build/classes \
  src/main/java/com/example/Order.java
```

Result:

- `Order.class` is produced from the input source.
- `OrderMapper.java` and other processor-generated sources are compiled into `.class` files in the same invocation.
- Resources created by processors are written to output locations according to the `Filer` API.

Choose `-proc:full` when input sources depend on code generated in the same compilation and you want the compiler to manage the entire annotation processing lifecycle.

## 6. Example processing flow with a source-generating processor

Suppose `MapperProcessor` reads the `@GenerateMapper` annotation on `Order` and generates `OrderMapper.java`.

```text
Order.java
   |
   |  @GenerateMapper
   v
javac + MapperProcessor
   |
   +-- processing round 1: detect @GenerateMapper
   |       |
   |       +-- generate OrderMapper.java
   |
   +-- processing round 2: process newly generated source
   |
   +-- final round: processor completes
   |
   +-- javac compile (only with -proc:full or AP+compile mode)
           |
           +-- Order.class
           +-- OrderMapper.class
```

With `-proc:only`, the flow stops before the final compile step. With `-proc:none`, the processing flow does not start and `MapperProcessor` does not generate `OrderMapper.java`.

## 7. Table of effects on compile outputs

| Output | `-proc:none` | `-proc:only` | `-proc:full` |
| --- | --- | --- | --- |
| `.class` from input Java sources compiled by javac | Yes | No | Yes |
| `.java` generated by processor via `Filer` | No | Possible | Possible |
| `.class` from processor-generated Java sources, compiled by javac | No | No | Yes |
| `.class` created directly by processor via `Filer` | No processor to create | Possible | Possible |
| Resources generated by processor | No processor to create | Possible | Possible |
| Processing rounds | No | Yes | Yes |

Do not infer that `-proc:only` will leave an empty output directory. Check which types of files the processor uses `Filer` to create, and whether the next compile step is configured separately.

## 8. JDK 27: when is annotation processing automatically enabled?

JDK 27 clearly describes the options that request annotation processing:

- `-processor`: directly specifies the processor names to run; this option bypasses the default discovery mechanism.
- `--processor-path` or `-processorpath`: specifies the classpath used to locate processors.
- `--processor-module-path`: specifies the module path used to locate processors.
- `-proc:only` or `-proc:full`: actively enables annotation processing.
- `-proc:none`: disables annotation processing.

If `-proc` is not specified, but at least one other option explicitly configures annotation processing, JDK 27 runs both processing and compilation. If no such option is present, the compiler only compiles sources.

For example, both commands below run annotation processing and compile:

```bash
# Explicitly specify both the mode and the processor allowed to run
javac -proc:full \
  --processor-path processors/mapper-processor.jar \
  -processor com.example.processor.MapperProcessor \
  -d out src/main/java/com/example/Order.java

# Processor configuration alone is enough to request AP; omitting -proc still compiles after AP
javac \
  --processor-path processors/mapper-processor.jar \
  -processor com.example.processor.MapperProcessor \
  -d out src/main/java/com/example/Order.java
```

Conversely, a command without processor options:

```bash
javac -d out src/main/java/com/example/Order.java
```

will compile sources without automatically scanning the classpath to run processors on JDK 23 and later.

## 9. Restricting discovery with `-processor`

If only `--processor-path` is provided, the compiler can discover every processor registered on that path via service provider files. This is useful when you want to use the discovery mechanism, but it does not guarantee that only the processor intended by the development team is executed.

When the required processor is known, specify both the path and the class name:

```bash
javac \
  --processor-path processors/mapper-processor.jar \
  -processor com.example.processor.MapperProcessor \
  -d out \
  src/main/java/com/example/Order.java
```

`-processor` bypasses default discovery and selects the named processors. If multiple processors need to run, list the class names separated by commas.

Do not use `-proc:full` alone on a large or untrusted classpath just to "make the build work like before." That command enables annotation processing without restricting which processors are discovered. Declare a dedicated processor path and a specific list of processors.

## 10. Security warning: an annotation processor is code executed in the build

An annotation processor is not merely a passive metadata parser. It is Java code running inside the compiler process and can perform actions allowed by the permissions of the build process, for example:

- Read sources, configuration files, environment variables, or other files the build account has permission to access.
- Write or modify files in the workspace and build directories.
- Open network connections, download data, or call external services if the environment allows it.
- Spawn other processes or consume CPU/memory.
- Generate sources, classes, or resources with unwanted contents.

JDK 23 changed the default to reduce accidental processor execution simply because a dependency appears on the classpath. However, once a build configures a processor path or enables `-proc:full`/`-proc:only`, the compiler still runs processor code according to that configuration.

Safe practices:

1. Declare only processors the project actually needs.
2. Pin dependency versions; verify release sources and checksums/signatures according to the organization's supply-chain policy.
3. Place processors on a dedicated processor path rather than mixing them into runtime dependencies.
4. Use `-processor` or `annotationProcessors` configuration to restrict which classes are permitted to run.
5. Review a processor as you would review a build plugin or code-execution tool.
6. Run builds in CI with minimal privileges, minimal secrets, and a controlled workspace.
7. Do not treat annotation processing as a sandbox. The `-proc:none` option is the reliable way to disable processors in that compilation.

## 11. Distinguishing the JDK version from the build tool version

Default behavior comes from the actual `javac` running, not solely from the `--release` value of the source code. For example, Maven or Gradle might use JDK 27 to compile sources with `--release 17`; the compiler still applies JDK 27's annotation processing policy.

Therefore, when investigating why a processor is not running, check all of:

- The JDK/toolchain actually executing the compiler.
- `--release` or the project's source/target version.
- The processor path and processor list passed by the build tool.
- Any `-proc` options added by the build tool to compiler arguments.
- The Maven Compiler Plugin version or Gradle wrapper version, not just the globally installed Maven/Gradle version.

## 12. Configuration with Maven 3 and Maven Compiler Plugin 3.x

With Maven 3 and Maven Compiler Plugin 3.x, configure processors via `<annotationProcessorPaths>` and restrict classes via `<annotationProcessors>`:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>3.13.0</version>
  <configuration>
    <annotationProcessorPaths>
      <path>
        <groupId>com.example</groupId>
        <artifactId>mapper-processor</artifactId>
        <version>1.4.0</version>
      </path>
    </annotationProcessorPaths>
    <annotationProcessors>
      <annotationProcessor>com.example.processor.MapperProcessor</annotationProcessor>
    </annotationProcessors>
  </configuration>
</plugin>
```

When Maven Compiler Plugin passes the processor path and processor class to JDK 23+ `javac`, those options already request annotation processing; by `javac` rules, the compiler proceeds to compile sources and generated sources unless another `proc` mode overrides it. If the effective configuration has `<proc>none</proc>`, the processor does not run; if it has `<proc>only</proc>`, the compile step is skipped. When a build behaves differently than expected, inspect the effective POM and actual compiler arguments rather than inferring solely from declared dependencies.

If you need to control the mode separately, plugin 3.x has the `<proc>` parameter and the `maven.compiler.proc` user property:

```xml
<configuration>
  <proc>only</proc>
</configuration>
```

Or set the property:

```xml
<properties>
  <maven.compiler.proc>full</maven.compiler.proc>
</properties>
```

`<proc>only</proc>` means Maven invokes the compiler in annotation-processing-only mode; that compile task does not produce classes from input sources. Use it only when the pipeline has a subsequent compile step. Avoid using `<proc>full</proc>` without restricting processors if the classpath might contain unintended processors.

## 13. Maven 4 and Maven Compiler Plugin 4.x

Maven 4 together with Maven Compiler Plugin 4.x supports declaring processors as dependencies with dedicated types. This approach gradually replaces the legacy `<annotationProcessorPaths>` configuration, which is now deprecated in plugin 4.x:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>mapper-processor</artifactId>
    <version>1.4.0</version>
    <type>classpath-processor</type>
  </dependency>
</dependencies>
```

Main types:

- `processor`: the plugin attempts to determine automatically whether the processor resides on the classpath or module path; the guess is not guaranteed to always be right.
- `classpath-processor`: places the processor on the processor classpath.
- `modular-processor`: places the processor on the processor module path.

When you know whether a processor is classpath-based or modular, use the specific type. This dependency declaration lets Maven manage the processor as a separate build dependency and avoids placing the processor into the application's runtime dependencies.

Maven 3 with Compiler Plugin 3.x and Maven 4 with Compiler Plugin 4.x are two distinct configurations. Do not copy `<annotationProcessorPaths>` from plugin 3.x into plugin 4.x as a new configuration; plugin 4.x has marked that parameter deprecated in favor of processor dependency types.

## 14. Configuration with the Gradle Java Plugin

Gradle separates processor dependencies from the compile classpath via the `annotationProcessor` configuration. For the test source set, use `testAnnotationProcessor`:

```kotlin
plugins {
    java
}

dependencies {
    implementation("com.example:mapper-api:1.4.0")
    annotationProcessor("com.example:mapper-processor:1.4.0")

    testAnnotationProcessor("com.example:test-processor:1.0.0")
}
```

In Groovy DSL:

```groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'com.example:mapper-api:1.4.0'
    annotationProcessor 'com.example:mapper-processor:1.4.0'
    testAnnotationProcessor 'com.example:test-processor:1.0.0'
}
```

Gradle places dependencies in `annotationProcessor` onto the source set's processor path. This is an explicit configuration for JDK 23+ to run processors. There is no need to add `-proc:full` solely to enable AP in this case.

If you want to disable annotation processing for a specific `JavaCompile` task:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.add("-proc:none")
}
```

If `-proc:only` is set, the `compileJava` task will not produce classes from sources; use it only when you intentionally separate an annotation processing task from a later compile task. Processor configuration in `annotationProcessor` should not be confused with `implementation`: the processor is a build tool, whereas the API library that sources import normally belongs in the appropriate compile/runtime dependency.

## 15. Common misconceptions

| Misconception | Reality |
| --- | --- |
| `-proc:none` means do not compile. | False. It compiles normally without running processors. |
| `-proc:only` still compiles generated sources. | False. It runs processing rounds but skips the final source compile step. |
| `-proc:full` only runs processors. | False. It runs processors and then compiles input sources and generated sources. |
| Omitting `-proc` is always equivalent to `-proc:full`. | False on JDK 23+. Without AP configuration, it compiles only by default. |
| Just adding the processor JAR to the classpath is enough on JDK 27. | False without an option/configuration requesting AP. |
| Adding `--processor-path` only restricts processors without enabling AP. | False. It requests AP; the compiler can discover processors on that path. Use `-processor` to restrict classes that run. |
| `--release 17` makes javac use the JDK 17 policy. | False. The AP policy depends on the JDK executing the compiler; `--release` selects target language/API/bytecode. |
| `-proc:full` is an option only available on JDK 23+. | Not quite. It was backported to some update releases such as 17.0.11, 11.0.23, and Oracle 8u411. |
| A processor only reads annotations and does not execute arbitrary code. | False. A processor is Java code executed inside the build process. |

## 16. Workflow for choosing a mode

1. **No processor needed:** choose `-proc:none` to express intent clearly and avoid running unintended processors.
2. **Only want to generate sources/resources:** choose `-proc:only`, configure `-s`, and prepare a separate compile step.
3. **Want to process and compile in one pass:** use `-proc:full`, or explicitly configure `-processor`/processor path on JDK 23+ so AP is enabled alongside compilation.
4. **Projects using Maven/Gradle:** declare processors using the build tool's dedicated mechanism instead of relying on implicit classpath scanning.
5. **Security check:** allow only reviewed processors, pin versions, and restrict build privileges.

## References

- [Oracle Java SE 27 – The `javac` Command, `-proc` option](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): exact definitions of `none`, `only`, `full`, processor path, and default behavior.
- [Oracle Java SE 27 – Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html#annotation-processing): discovery via service providers, processing rounds, and when generated sources are compiled.
- [Oracle JDK 23 Release Notes – Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): default change for security reasons.
- [Inside Java – JDK 23: Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/): explains `-proc:full`, the new default, and older JDK releases that received backports.
- [Apache Maven Compiler Plugin 3.13.0 – `compiler:compile`](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/compile-mojo.html): configuring Maven 3/Compiler Plugin 3.x with `annotationProcessorPaths`, `annotationProcessors`, and `proc`.
- [Apache Maven Compiler Plugin 4.x – Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): how to declare processor dependencies in Maven 4 and caveats about discovery.
- [Apache Maven Compiler Plugin 4.x – `compiler:compile`](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html): deprecated status of `annotationProcessorPaths` and processor dependency types.
- [Gradle Java Plugin – Annotation processor configurations](https://docs.gradle.org/current/userguide/java_plugin.html): `annotationProcessor`, `testAnnotationProcessor`, and source set processor paths.
