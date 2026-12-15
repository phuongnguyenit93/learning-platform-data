# Changes starting in Java 23: annotation processing requires explicit configuration or request

Annotation processing allows a program to run at compile time to read annotations, inspect the source code model, and generate additional source files or resources. Libraries such as Lombok, MapStruct, Dagger, AutoValue, and Hibernate Processor use this mechanism to generate code or metadata.

Before Java 23, `javac` searched for annotation processors on the classpath by default and ran the discovered processors. This meant a dependency added to the classpath for another purpose could also bring along a processor registered via the Service Provider Interface (SPI). Starting in JDK 23, the default behavior changed: annotation processing only runs when explicitly configured or explicitly requested from the command line.

This change reduces hidden build code execution during compilation. With modern JDKs, a project needs to declare which processors are allowed to run and where processors are loaded from. This article focuses on `javac` behavior starting in JDK 23, how to configure it with javac, Maven, and Gradle, and the trust boundary when using processors.

## 1. At what stage does annotation processing run?

Annotation processing takes place during compilation. A processor implements `javax.annotation.processing.Processor`, typically extending `AbstractProcessor`, to receive elements of the Java language model via `javax.lang.model`.

For example, a processor can read a `@GenerateBuilder` annotation on a class and generate a corresponding builder class. The compiler can perform multiple processing rounds:

1. Read source files and identify the annotations that appear.
2. Ask the discovered processors which annotation types they support.
3. Invoke the processors matching those annotations.
4. Processors can generate source files or resources via `Filer`.
5. The compiler reads the newly generated source files and runs the next processing round.
6. When no new source files remain, the compiler finishes annotation processing and proceeds to compile the original sources together with the generated sources, unless `-proc:only` is used.

A processor runs in the compiler's runtime environment, while the classes and sources it analyzes belong to the compilation environment. This is an important point when configuring: the annotation library that source code needs to see on the compile classpath does not necessarily have to be the same place that contains the processor allowed to execute.

## 2. Default change starting in JDK 23

### Before JDK 23

In JDKs prior to 23, `javac` searched for processors on the classpath by default. If a JAR had the service provider file:

```text
META-INF/services/javax.annotation.processing.Processor
```

and this file declared the name of a processor, the compiler could automatically discover and run that processor during compilation. Therefore, a dependency added solely to use regular annotations or APIs could also pull in code that executes at build time.

### From JDK 23 onward

JDK 23 changed the default under JDK-8321314: if no option requests or configures annotation processing, `javac` only compiles the sources and does not run processors.

Ways to explicitly request annotation processing include:

- `-processor`: specifies the names of the processors to run.
- `--processor-path`: specifies the classpath used to locate processors.
- `--processor-module-path`: specifies the module path used to locate processors.
- `-proc:only`: runs only annotation processing without compiling the sources afterward.
- `-proc:full`: runs annotation processing and then compiles the sources.

Without the processing request options above, JDK 23+ does not run processors by default. Having annotations in source code or a service provider file in a dependency does not automatically trigger annotation processing.

| Scenario | JDK 22 and earlier | JDK 23 and later |
| --- | --- | --- |
| Processor registered in a JAR on the classpath, no processing option | Can be automatically discovered and run | Does not run by default |
| Only annotations in source | Does not create a processor on its own; processor must be discovered | Does not run processors unless explicitly requested |
| `--processor-path` present | Enables searching for processors on the path | Enables searching for processors on the path |
| `-processor com.example.MyProcessor` present | Runs the specified processor | Runs the specified processor |
| `-proc:none` present | Disables annotation processing | Disables annotation processing |

A key point to remember is that the change applies according to the JDK actually running the compiler. For example, if you use JDK 27 to compile with `--release 17`, the annotation processing default still follows the behavior of JDK 27 `javac`. The `--release` value controls source/API level and output format; it does not revert the compiler back to the processor policy of JDK 17.

## 3. `javac` options to distinguish

### `-processor`: specify exact processors

```shell
javac \
  --processor-path tools/my-processor.jar \
  -processor com.example.GenerateProcessor \
  --class-path libs/my-annotations.jar \
  -d build/classes \
  src/main/java/com/example/App.java
```

`-processor` accepts one or more processor class names, separated by commas. When this option is used, `javac` skips default discovery and runs the listed processors. This is the clearest configuration when the project knows exactly which processors are needed.

`--processor-path` contains the processor JAR and the processor's runtime dependencies. `--class-path` contains libraries that the source code needs in order to compile, such as annotation types used in `App.java`. The two paths serve two different purposes.

### `--processor-path`: restrict where discovery searches

```shell
javac \
  --processor-path tools/approved-processors \
  --class-path libs/application-annotations.jar \
  -d build/classes \
  src/main/java/com/example/App.java
```

When `--processor-path` is present without `-processor`, `javac` still performs service discovery on the processor path. Processors declared in `META-INF/services/javax.annotation.processing.Processor` files of the JARs on the path can be executed if they support annotations appearing in the source.

Therefore, the processor path restricts the search scope, but it is not itself an allowlist by class name. If the path contains multiple JARs with registered processors, all matching processors can be invoked. When stricter control is needed, combine a narrow processor path with `-processor`.

### `--processor-module-path`: processors packaged as modules

If a processor and its dependencies are packaged as modules, use `--processor-module-path` instead of the processor classpath:

```shell
javac \
  --processor-module-path tools/processor-modules \
  -processor com.example.GenerateProcessor \
  --class-path libs/application-annotations.jar \
  -d build/classes \
  src/main/java/com/example/App.java
```

The processor's module can declare the service using `provides`:

```java
module com.example.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
            with com.example.GenerateProcessor;
}
```

If `-processor` is not specified, the compiler can locate providers through the module service mechanism on the processor module path.

### `-proc:only`, `-proc:full`, and `-proc:none`

| Option | Behavior |
| --- | --- |
| `-proc:none` | Do not run annotation processors; only compile sources |
| `-proc:only` | Run annotation processing without performing the final source compilation step |
| `-proc:full` | Run annotation processing and then compile sources |

`-proc:full` is useful during a transition phase when you need to restore the legacy behavior of a project, but it should not be used as a long-term security configuration without restricting processors. When only `-proc:full` is enabled without listing processors, the compiler can discover and run processors found on the classpath.

If the goal is a normal build and no processors are needed, `-proc:none` can be used to express intent clearly. From JDK 23 onward, this is also the default behavior when no other annotation processing options are present.

## 4. Service discovery is not equivalent to an allowlist

A processor is typically packaged with a service provider file:

```text
META-INF/
└── services/
    └── javax.annotation.processing.Processor
```

The file contents might be:

```text
com.example.GenerateProcessor
com.example.ValidateModelProcessor
```

When the compiler is instructed to perform discovery on a path containing this JAR, the listed processors can be discovered. If another dependency also packages a similar service file, that dependency's processor can also be invoked.

Therefore, distinguish between:

- **Processor path** answers the question: where is the compiler allowed to look for processor code?
- **Service provider file** answers the question: which processors does a JAR register for discovery?
- **`-processor`** answers the question: which specific processor classes are allowed to run in this compilation?

When auditable behavior is required, declare a separate processor path containing only the necessary artifacts and list processor names using `-processor` or the equivalent configuration in the build tool. Avoid leaving processors mixed into the application's compile classpath.

## 5. Why is a processor a trust boundary?

An annotation processor is not just metadata. It is Java code executed at build time, inside the compiler process. Having the compiler invoke a processor does not restrict the processor to reading annotations or writing source files through `Filer`.

Within the permissions of the build process, a processor can perform actions that ordinary Java code can perform, for example:

- Read source files, class files, and resources that the process has permission to access.
- Read environment variables or configuration files that may contain sensitive information.
- Write files to locations where the build account is permitted to write.
- Open network connections if the build environment allows it.
- Load or initialize other classes from the processor's dependencies.
- Generate source files, class files, or resources that affect the final artifact.

`-processor`, `--processor-path`, and `-proc:full` do not create a sandbox. Explicit configuration helps the project know which code is allowed to run, but it does not automatically make that processor safe.

### Principles for protecting the build

1. **Declare only the processors needed.** Do not place all application dependencies onto the processor path.
2. **Pin versions.** Use specific versions; avoid dynamic versions or pulling processors from uncontrolled repositories.
3. **Inspect transitive dependencies.** A processor can pull in many other runtime libraries.
4. **Verify sources and artifacts.** Use trusted repositories, dependency verification, or checksums/signatures according to organizational policy.
5. **Restrict build agent privileges.** Do not grant deployment credentials or production secrets to the compilation process unless needed.
6. **Separate the compile classpath and processor path.** Only declared processors are loaded during the annotation processing phase.
7. **Inspect generated code.** Generated source files can affect the application's logic, access permissions, and runtime behavior.

JDK 23 changed the default to reduce unintended processor execution. It does not replace dependency inspection, build isolation, and software supply chain management.

## 6. Configuring with Maven

### Maven 3 and Maven Compiler Plugin 3.x

With Maven 3 and the Maven Compiler Plugin 3.x line, you can declare the processor path using `annotationProcessorPaths`, while listing specific processor classes using `annotationProcessors`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>${maven.compiler.plugin.version}</version>
    <configuration>
        <annotationProcessors>
            <annotationProcessor>com.example.GenerateProcessor</annotationProcessor>
        </annotationProcessors>
        <annotationProcessorPaths>
            <path>
                <groupId>com.example</groupId>
                <artifactId>generate-processor</artifactId>
                <version>${generate-processor.version}</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
```

In this example, Maven puts the `generate-processor` artifact along with its runtime dependencies onto the processor path. `annotationProcessors` restricts which processor classes are invoked. Annotations referenced by the source code must still be present on the compile classpath via an appropriate dependency.

If an artifact contains both the annotation API and the processor, you may need to declare that artifact with the appropriate scope for compile time and simultaneously place it in the processor path. Do not assume that declaring a regular dependency is sufficient to run a processor on JDK 23+.

### Maven 4 and Maven Compiler Plugin 4.x

With Maven 4 and Maven Compiler Plugin 4.x, the 3.x `annotationProcessorPaths` declaration style has been deprecated in the 4.x plugin documentation and is scheduled for removal in a future version. The new approach is to declare the processor as a dependency with a dedicated type:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>generate-processor</artifactId>
    <version>${generate-processor.version}</version>
    <type>classpath-processor</type>
</dependency>
```

If the processor is packaged as a module, use `modular-processor`. Maven Compiler Plugin 4.x also supports the generic `processor` type, but the plugin has to guess whether to place the dependency on the classpath or the module path; the documentation notes that this heuristic is not guaranteed to be accurate. When the processor kind is known, explicitly specify `classpath-processor` or `modular-processor`.

If you need to strictly restrict processor classes, use the compiler plugin's `annotationProcessors` configuration along with the appropriate processor dependency. Do not use `<proc>full</proc>` as a substitute for a processor list if the goal is to avoid running hidden providers.

## 7. Configuring with Gradle

Gradle provides a dedicated configuration named `annotationProcessor` for processors used in the `main` source set. For processors used in the test source set, there is the `testAnnotationProcessor` configuration.

Kotlin DSL example:

```kotlin
dependencies {
    // Annotation that source code references at compile time.
    compileOnly("org.projectlombok:lombok:1.18.34")

    // Processor loaded during compileJava.
    annotationProcessor("org.projectlombok:lombok:1.18.34")

    // Processor needed only for test sources, if any.
    testAnnotationProcessor("com.example:test-processor:1.2.3")
}
```

Groovy DSL example:

```groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.34'
    annotationProcessor 'org.projectlombok:lombok:1.18.34'
    testAnnotationProcessor 'com.example:test-processor:1.2.3'
}
```

Many libraries package both annotations and the processor in the same artifact. In that case, declaring it in both `compileOnly` and `annotationProcessor` serves two distinct purposes: the source code needs the annotation API on the compile classpath, while the compiler needs the processor on the annotation processor path.

If an artifact contains only the processor and the source code does not reference annotations from that artifact, only `annotationProcessor` is needed. For the test source set, use `testAnnotationProcessor`; do not assume that `main` processors are automatically used for tests under the same configuration.

Gradle separates the annotation processor path from the compile classpath. Placing a processor in `implementation` or `compileOnly` is not an appropriate way to configure a processor; declare it in the dedicated configuration so the build is predictable and avoids unintended processor execution.

## 8. Choosing a configuration by need

| Need | javac | Maven | Gradle |
| --- | --- | --- | --- |
| Run only known processors | `-processor` with `--processor-path` | `annotationProcessors` with `annotationProcessorPaths` (Plugin 3.x) | Declare dependency in `annotationProcessor`; control artifacts on the configuration |
| Modular processor | `--processor-module-path` | Dependency type `modular-processor` (Plugin 4.x) | Use a processor module compatible with the build's module configuration |
| Process annotations only, do not compile sources | `-proc:only` | `<proc>only</proc>` when truly needed | Configure the compiler task appropriately; normally no need to switch manually to this mode |
| Disable annotation processing | `-proc:none` | `<proc>none</proc>` | Omit processor configuration for that task and configure the task if explicit disabling is needed |
| Restore broad discovery for temporary migration | `-proc:full` | `<proc>full</proc>` | Should not put processors on the compile classpath to rely on implicit discovery |

Prefer an allowlist configuration or a dedicated processor path containing only the required processors. `-proc:full` is a broad compatibility option, not the best choice for a trust boundary.

## 9. Diagnosing when a processor does not run

When upgrading the JDK to 23 or newer, a build may suddenly stop generating source files even though annotations are still present. Check in order:

1. **Identify the JDK running the compiler.** Check the JDK of the Maven Compiler Plugin or Gradle Java toolchain, not just `sourceCompatibility` or `--release`.
2. **Check whether the processor is declared.** Look for `-processor`, `--processor-path`, `--processor-module-path`, or the equivalent build tool configuration.
3. **Check the processor path.** The processor JAR and its runtime dependencies must be present on the right path.
4. **Check service registration.** If relying on discovery, verify the JAR has `META-INF/services/javax.annotation.processing.Processor` or the module has the corresponding `provides`.
5. **Check supported annotations.** The processor may be loaded but not recognize the annotations appearing in the source.
6. **Check the source set.** Processors for test sources must be declared in the corresponding test processing configuration.
7. **Check outputs and processing rounds.** Determine whether the processor generates sources/resources or fails in a round.

`javac` has useful diagnostic options:

```shell
javac \
  --processor-path tools/my-processor.jar \
  -processor com.example.GenerateProcessor \
  -XprintProcessorInfo \
  -XprintRounds \
  -d build/classes \
  src/main/java/com/example/App.java
```

`-XprintProcessorInfo` displays information about invoked processors and the annotations they are asked to process. `-XprintRounds` displays the annotation processing rounds. These two options are helpful to distinguish a processor not being discovered from a processor that ran but did not receive matching annotations.

Do not immediately enable `-proc:full` upon seeing code generation stop without first identifying which processors need to run. Doing so can cause all processors discovered on the classpath to run again, including processors the project did not intend to use.

## 10. Checklist when upgrading to JDK 23+

- Check the JDK actually running `javac` in CI and on developer machines.
- List the annotation processors the project uses, including processors for main and test.
- Separate the annotation library from the processor artifact when possible.
- Put processors on a dedicated processor path or module path.
- List specific processor names when exact execution control is needed.
- Do not rely on processors discovered incidentally from the compile classpath.
- Only use `-proc:full` as a deliberate transition measure; avoid broad discovery in long-term configuration.
- Pin processor versions and check transitive dependencies.
- Inspect generated source files/resources in a clean build.
- Confirm that local builds and CI use the same processor configuration.

## 11. Status across Java versions

| Version | Default `javac` behavior |
| --- | --- |
| JDK 22 and earlier | Automatically discovers processors on the classpath and runs them when providers are detected, unless disabled |
| JDK 21 and 22 | May emit a note when detecting a project relying on implicit annotation processing to prepare for migration |
| JDK 23 and later | Does not run processors without explicit annotation processing configuration or request |
| JDK 27 | Continues the JDK 23 policy; use `-processor`, processor path/module path, or `-proc:only`/`-proc:full` when needed |

This change is a behavior change of the `javac` tool, not a change to annotation syntax or the `javax.annotation.processing` API. Existing processors can still be used on newer JDKs if the processor version is compatible with the JDK/compiler API and is configured properly.

If a build targets Java 17 but uses JDK 27 to compile, processors must still be declared according to the JDK 27 policy. Conversely, if the actual compiler is still JDK 17, behavior depends on that compiler version. Always verify the exact toolchain JDK when diagnosing.

## References

- [JDK 23 Release Notes: Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — describes the JDK-8321314 change and upgrade impact.
- [The `javac` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — describes `-proc`, `-processor`, `--processor-path`, `--processor-module-path`, service discovery, and the processor execution environment.
- [Quality Outreach Heads-up: JDK 23 Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/) — explains the rationale for the change, activation options, and migration path.
- [Apache Maven Compiler Plugin: Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — Maven 3 with plugin 3.x and Maven 4 with plugin 4.x configuration; distinguishes `processor`, `classpath-processor`, and `modular-processor`.
- [Gradle Java Plugin: Dependency configurations](https://docs.gradle.org/current/userguide/java_plugin.html) — configuration of `annotationProcessor`, `testAnnotationProcessor`, and the separate processor path.
- [Gradle Java Library Plugin: Declaring an annotation processor](https://docs.gradle.org/current/userguide/java_library_plugin.html) — how to separate annotation dependencies on the compile classpath and processors on the annotation processor path.
