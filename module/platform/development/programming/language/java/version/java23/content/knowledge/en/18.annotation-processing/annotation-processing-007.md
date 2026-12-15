# Corresponding configuration in build tools and IDEs

Annotation processing runs at compile time. The compiler locates processors, passes in matching annotations and elements, and lets processors generate source files, class files, resources, or diagnostics. Because a processor is code executed in the build environment, the configuration must explicitly indicate which processors are permitted to run and whether processors reside on the classpath or module path.

**Starting in JDK 23, javac no longer automatically scans the classpath and runs every processor found if the build does not explicitly request annotation processing.** JDK 27 retains this rule. Therefore, simply adding a processor JAR as an ordinary dependency is not enough to guarantee code is generated. Declare processors in the dedicated Maven or Gradle configuration, keep that configuration synchronized with the IDE, and run the same build wrapper on both developer machines and CI.

## 1. Distinguishing the compile classpath and the processor path

A project can use an annotation API in source code and a processor that reads those annotations. The two dependency types serve different purposes:

| Component | Purpose | Typical declaration location |
|---|---|---|
| Annotation/API | Allows source code to compile when referencing annotations or types provided by a library | Maven dependency with an appropriate scope; Gradle `compileOnly`, `implementation`, `testCompileOnly`, or `testImplementation` |
| Annotation processor | Code running inside the compiler to inspect sources and generate additional sources/resources | Maven `annotationProcessorPaths` in plugin 3.x or dependency type `processor` in plugin 4.x; Gradle `annotationProcessor` or `testAnnotationProcessor` |
| Runtime library | Types that compiled code needs at runtime | Maven runtime/compile dependency; Gradle `implementation`, `runtimeOnly`, or test variants |

A single artifact can package both the annotation API and the processor. In that case, you still need to declare the artifact in two places if source code references the annotation while the processor must run during compilation:

- Annotation/API on the compile classpath.
- Processor on the processor path.

Do not place every processor into `implementation` just so the compiler sees it. Doing so can put build tools onto the application's runtime classpath, enlarge the dependency surface, and allow unintended processor discovery.

## 2. Key change starting in JDK 23

Before JDK 23, javac searched for processors via service provider configuration on the classpath by default and executed discovered processors. Starting in JDK 23, annotation processing must be requested explicitly. JDK 27 describes the ways to request it:

- `-processor` specifies the processor class names to run.
- `--processor-path` or `-processorpath` specifies the classpath dedicated to processors.
- `--processor-module-path` specifies the module path dedicated to processors.
- `-proc:full` requests running both annotation processing and compilation.
- `-proc:only` runs only annotation processing without compiling sources into classes.
- `-proc:none` disables annotation processing.

If `-proc` is not passed, javac only runs annotation processing when at least one other option explicitly configures it. Hence, a build may still compile normally without generating code if processors are not declared properly.

Do not merely set `-proc:full` and let javac automatically scan the entire classpath. That approach can run a hidden processor inside a transitive dependency that the development team did not intend to permit. Specify the required processors and their separate path. `-proc:full` is useful when you want to explicitly enable processing mode, but it does not replace controlling the processor list.

Direct javac example:

~~~bash
javac --release 27 \
  --processor-path path/to/my-processor.jar \
  -processor com.example.codegen.MyProcessor \
  -s build/generated/sources/annotations \
  -d build/classes \
  @sources.txt
~~~

Paths in `--processor-path` use the operating system's separator. For modular processors, use `--processor-module-path`; the processor module must declare a service provider for `javax.annotation.processing.Processor`. When using Maven or Gradle, let the build tool generate the corresponding javac options rather than repeating the same paths in multiple places.

## 3. Choosing build tool versions compatible with JDK 27

The versions below reflect release status at the time this lesson was compiled (29/11/2026). Build tool version, compiler plugin version, and JDK version are three independent things; do not infer a plugin's stability status from the version number of Maven or Gradle.

| Tool | Referenced version | Status | Notes for annotation processing |
|---|---:|---|---|
| JDK | 27 | Current Java SE within the scope of this article | Annotation processing requires explicit configuration |
| Maven core 3.x | 3.10.2 and 3.9.16 | GA, maintained Maven 3 lines | Use Maven Compiler Plugin 3.x |
| Maven Compiler Plugin 3.x | 3.16.0 | Stable release | Use `annotationProcessorPaths` and specific processor configuration |
| Maven core 4.x | 4.0.0-rc-7 | Release candidate, not yet GA | Only test on a dedicated branch and pin the wrapper |
| Maven Compiler Plugin 4.x | 4.0.0-beta-5 | Beta, not yet stable; requires Maven 4.x | Use dependency type `processor`, `classpath-processor`, or `modular-processor` |
| Gradle | 9.9.3 | Current stable release | Has per-source-set configuration; JDK 27 supported since Gradle 9.8 |

**Recommendation for stable builds:** if the project is using Maven 3, keep Maven Compiler Plugin 3.x stable and declare processors using `annotationProcessorPaths`. If the project is actively evaluating Maven 4, you can evaluate plugin 4.x beta on a testing branch; do not treat beta as a production release equivalent to 3.16.0.

Maven 4 introduces new artifact types for processors. `processor` lets the plugin choose classpath or module path via a heuristic; this choice is not guaranteed to always be right. If you know which kind the processor belongs to, use `classpath-processor` or `modular-processor` to specify it explicitly. Maven Compiler Plugin 4.x beta 5 requires Maven 4.x and is not a drop-in replacement inside Maven 3.

## 4. Maven 3.x with Maven Compiler Plugin 3.x

In Maven 3, declare processors in the configuration of `maven-compiler-plugin`. The example below uses Maven Compiler Plugin 3.16.0, compiles with JDK 27, and places the processor on the processor path:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>27</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>example-processor</artifactId>
                        <version>1.2.3</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Replace the illustrative coordinates with the actual processor artifact and pin a tested version. `annotationProcessorPaths` limits where the compiler searches for processors. Required transitive dependencies of the processor are resolved together on the processor path; exclusions can be declared if a transitive dependency should not be loaded.

If a JAR contains multiple processors but you only want to run specific classes, add `annotationProcessors`:

~~~xml
<configuration>
    <annotationProcessorPaths>
        <path>
            <groupId>com.example</groupId>
            <artifactId>example-processor</artifactId>
            <version>1.2.3</version>
        </path>
    </annotationProcessorPaths>
    <annotationProcessors>
        <annotationProcessor>com.example.codegen.EntityProcessor</annotationProcessor>
        <annotationProcessor>com.example.codegen.MapperProcessor</annotationProcessor>
    </annotationProcessors>
</configuration>
~~~

When `annotationProcessors` is declared, the plugin passes the list of class names to javac's `-processor` option. Use only class names that actually exist in the processor artifact. Do not add annotation API names to this list.

### Test-only processors

Maven has two default compiler goals: `compile` for production sources and `testCompile` for test sources. Both goals support `annotationProcessorPaths`; the test goal also has its own generated source directory, `generatedTestSourcesDirectory`.

If the same processor needs to run for both main and test, a shared processor path at the plugin level can be used. If a processor is for tests only or the two source sets require different lists, configure via the `default-compile` and `default-testCompile` executions:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
    <configuration>
        <release>27</release>
    </configuration>
    <executions>
        <execution>
            <id>default-compile</id>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>main-processor</artifactId>
                        <version>1.2.3</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </execution>
        <execution>
            <id>default-testCompile</id>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>test-processor</artifactId>
                        <version>1.2.3</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

The `default-compile` and `default-testCompile` executions configure the two goals already bound to Maven's default lifecycle. Do not add a second `testCompile` execution with an arbitrary id if the goal is only to change the configuration of the default goal, as that can cause the test compiler to run twice.

If a processor generates sources for tests, check `target/generated-test-sources/test-annotations` after `mvn test-compile`. Do not move generated test sources into `src/test/java` and do not commit generated files as manual sources.

## 5. Maven 4 and Maven Compiler Plugin 4.x

Maven 4 adds artifact types to explicitly indicate whether a dependency is an application library or a processor:

| Maven dependency type | Location | When to use |
|---|---|---|
| `processor` | Processor classpath or module path inferred by the plugin | Use when accepting the plugin's heuristic |
| `classpath-processor` | Processor classpath | Use for processors running on the classpath |
| `modular-processor` | Processor module path | Use for processors packaged as a Java module |

Example with a processor running on the classpath:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>example-processor</artifactId>
        <version>1.2.3</version>
        <type>classpath-processor</type>
    </dependency>
</dependencies>
~~~

If the processor is packaged as a Java module and registers its service provider in `module-info.java`, use:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>example-processor</artifactId>
    <version>1.2.3</version>
    <type>modular-processor</type>
</dependency>
~~~

When using a processor only in test compilation, declare the dependency with `<scope>test</scope>` so it is not placed on the production compile processor path:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>test-processor</artifactId>
    <version>1.2.3</version>
    <type>classpath-processor</type>
    <scope>test</scope>
</dependency>
~~~

Maven Compiler Plugin 4.x still supports `annotationProcessors`, but `annotationProcessorPaths` and `annotationProcessorPathsUseDepMgmt` have been marked deprecated and replaced by the new dependency types. When migrating from plugin 3.x, do not just change the plugin version number; inspect Maven core, POM dependency types, processor module/classpath, test scope, and IDE import.

## 6. Gradle: annotationProcessor and testAnnotationProcessor

Gradle's Java Plugin creates a separate processor configuration for each source set. For the default source sets:

- `annotationProcessor` is the processor path for `compileJava` (production sources).
- `testAnnotationProcessor` is the processor path for `compileTestJava` (test sources).
- For a source set named `integrationTest`, the corresponding configuration is `integrationTestAnnotationProcessor`.

Processor dependencies do not automatically appear on the compile classpath or runtime classpath. If source code needs to reference the annotation API, declare the API separately with `compileOnly` or `testCompileOnly`.

Kotlin DSL example:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

dependencies {
    // Annotation API referenced by production sources.
    compileOnly("com.example:example-annotations:1.2.3")

    // Processor runs only during compileJava.
    annotationProcessor("com.example:example-processor:1.2.3")

    // Annotation API and processor dedicated to test sources.
    testCompileOnly("com.example:test-annotations:1.2.3")
    testAnnotationProcessor("com.example:test-processor:1.2.3")
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
}
~~~

Groovy DSL example:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

dependencies {
    compileOnly 'com.example:example-annotations:1.2.3'
    annotationProcessor 'com.example:example-processor:1.2.3'

    testCompileOnly 'com.example:test-annotations:1.2.3'
    testAnnotationProcessor 'com.example:test-processor:1.2.3'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
}
~~~

If a single artifact contains both the annotation API and the processor, you can declare the same coordinates in `compileOnly` and `annotationProcessor`. For tests, use `testCompileOnly` and `testAnnotationProcessor` if both parts also reside in the same artifact. The processor does not need to appear in `implementation` or `testImplementation` unless the application actually uses that library at runtime.

Each source set has `annotationProcessorPath` defaulting to the configuration named `<sourceSetName>AnnotationProcessor`. If you create a custom source set, declare the processor in that source set's configuration; do not add all processors to `annotationProcessor` and expect them to run automatically in every compile task.

## 7. Incremental annotation processing in Gradle

Gradle supports incremental annotation processing, but processors must declare and obey the incremental contract. If a processor does not opt in, Gradle may have to recompile the entire source set on changes.

Two common categories:

| Category | Characteristics | Example |
|---|---|---|
| `isolating` | Each output depends on a single annotated element and information reachable from that element | One entity generates one repository |
| `aggregating` | Output aggregates data from multiple unrelated source elements | Multiple services generate one registry |
| `dynamic` | Processor decides the incremental kind only after running | Declared dynamic in descriptor and actual kind published via a supported option per Gradle's contract |

Processors opt in via the file:

~~~text
META-INF/gradle/incremental.annotation.processors
~~~

Example contents:

~~~text
com.example.EntityProcessor,isolating
com.example.ServiceRegistryProcessor,aggregating
~~~

For Gradle to manage outputs properly, the processor must create files via the `Filer` API and provide appropriate originating elements. Processors must not write files directly to arbitrary directories or depend on compiler-specific APIs such as `com.sun.source.util.Trees` if they want to support Gradle's incremental processing mechanism. If a processor reads external resources such as configuration files, the build must declare those resources as inputs to the compile task.

Gradle writes generated sources in `build/generated/sources/annotationProcessor/java/main` and corresponding directories per source set. Do not edit files directly under `build/`, do not commit the generated directory to VCS, and do not manually add another source root if the Java Plugin already manages it.

When inspecting logs, use `./gradlew compileJava --info` to see which processor causes incremental compilation to fall back. If the build always recompiles all sources, check the processor's incremental metadata, its use of `Filer`, originating elements, and whether the compile task is using a custom `executable` or `javaHome` instead of a toolchain.

## 8. Configuring processor options

Processors can accept custom options via `-Akey=value`. Example:

~~~text
-Amapper.defaultComponentModel=spring
-Amapper.suppressGeneratorTimestamp=true
~~~

In Maven, pass options via `compilerArgs`:

~~~xml
<configuration>
    <compilerArgs>
        <arg>-Amapper.defaultComponentModel=spring</arg>
        <arg>-Amapper.suppressGeneratorTimestamp=true</arg>
    </compilerArgs>
</configuration>
~~~

In Gradle:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add(
        "-Amapper.defaultComponentModel=spring"
    )
}
~~~

Options are a processor-specific contract, not general javac options. Check valid option names and values in the processor's documentation; do not pass an option to all compiler tasks if only one source set needs it.

## 9. IDEs: keeping configuration consistent with the build

An IDE may use its own compiler to display generated code while typing, but the authoritative build should take the processor path and options from Maven or Gradle. If the IDE manually declares a processor path different from the build file, code may compile in the editor but fail on CI, or vice versa.

### IntelliJ IDEA

IntelliJ IDEA 2026.3 has its configuration page at:

`Settings > Build, Execution, Deployment > Compiler > Annotation Processors`

When importing a Maven or Gradle project that declares processors in the build script, IntelliJ IDEA automatically enables annotation processing and obtains the processor path from the build configuration. Only use manual profile configuration when a processor lies outside the project's dependency model or requires IDE-specific configuration.

For Gradle projects, select Gradle as the runner for build and run:

`Settings > Build, Execution, Deployment > Build Tools > Gradle`

Set `Build and run using` to `Gradle`. If the IntelliJ IDEA compiler is chosen, some Gradle processing steps may not execute identically to the real build, leading to inconsistent generated sources or auxiliary tasks.

After changing a POM or Gradle script, reimport/sync the project before evaluating generated code errors. The processor path shown in Annotation Processors settings should match the dependencies declared in the build.

### Eclipse IDE

For Java projects using the JDT compiler directly:

1. Open `Project > Properties > Java Compiler > Annotation Processing`.
2. Enable `Enable project specific settings` and `Enable annotation processing`.
3. Open `Factory Path`, enable project-specific settings, and add the required processor JARs.
4. Select a separate generated source directory dedicated to processor-generated files.

`Enable processing in editor` allows processors to run while editing code to show diagnostics directly in the editor. If a processor is slow, turn this option off; the processor still runs during project builds.

Whether running in the editor works depends on the processor kind and JDT support; some processors only run during builds. Do not treat the editor not generating code immediately as you type as proof that Maven's or Gradle's processor path is wrong.

For Maven projects, use the m2e-apt integration or Maven's automatic annotation processing configuration mechanism if supported by your Eclipse version. For Gradle projects using Buildship, after changing dependencies in the build script, choose `Gradle > Refresh Gradle Project`. Do not maintain a manual Factory Path that differs from the processor path in POM or Gradle without a specific reason.

### Visual Studio Code

With the Java extension, projects imported from Gradle have the setting:

~~~json
{
    "java.import.gradle.annotationProcessing.enabled": true
}
~~~

This setting enables annotation processing for Gradle projects and delegates processing to JDT APT. After changing `annotationProcessor` or `testAnnotationProcessor`, refresh/reimport the Gradle project so the extension reloads the model. For Maven, keep the POM as the source of configuration and reload the Maven project.

## 10. Keeping local and CI in sync

Builds must produce the same result when run from a developer's terminal, IDE, and CI. Standardize at least four factors:

1. **JDK used to run the build and JDK used to compile.** Choose JDK 27 for the toolchain/compiler if the project requires Java 27. Distinguish the JDK running the Maven/Gradle daemon from the JDK used by the compiler task.
2. **Build tool and compiler plugin.** Pin the Maven Wrapper or Gradle Wrapper; pin `maven-compiler-plugin` in the POM or plugin versions in build logic.
3. **Processors and transitive dependencies.** Pin versions of processors, annotation APIs, and required runtime libraries; do not use version ranges or `LATEST`.
4. **Processor options and source sets.** Keep the same processor list, module/classpath, `-A...` options, generated source behavior, and test processors between local and CI.

With Maven, commit the wrapper and run:

~~~bash
./mvnw -B -ntp clean verify
~~~

`.mvn/wrapper/maven-wrapper.properties` pins the Maven distribution version. If using Maven 3 stable, also pin compiler plugin 3.x. If evaluating Maven 4 RC and compiler plugin 4.x beta, the wrapper must pin the exact compatible Maven 4 RC; do not let developer machines use globally installed Maven 3 while CI runs Maven 4.

With Gradle, commit the wrapper and run:

~~~bash
./gradlew --no-daemon clean check
~~~

`gradle/wrapper/gradle-wrapper.properties` pins the Gradle distribution. Gradle 9.8 added JDK 27 support for both the daemon and Java toolchains; Gradle 9.9.3 is the current stable release at the time of writing. Use toolchains in the build script so compilation does not depend on the default JDK on `PATH`.

CI should select JDK 27 properly, run the wrapper from the repository, and not skip test compilation. For example, running only `compileJava` does not verify test-only processors; run `test` or `check` to execute both `compileTestJava` and test tasks. In Maven, `verify` runs through `test-compile` and `test`; in Gradle, `check` depends on `test`.

Generated sources should reside in build directories such as `target/generated-sources/annotations`, `target/generated-test-sources/test-annotations`, or `build/generated/sources/annotationProcessor/...`. These directories must be cleaned and regenerated from scratch on CI. Do not commit generated files as official sources unless the project has a specific release workflow that requires it.

## 11. Diagnosing common errors

| Symptom | Common cause | How to check |
|---|---|---|
| Annotations exist in source but no code is generated | JDK 23+ does not automatically run processors without configuration | Check `annotationProcessorPaths`, processor dependency types, or Gradle `annotationProcessor` |
| Terminal build works but IDE reports missing generated types | IDE has not synced the build model or is using a different compiler | Reimport Maven/Gradle; delegate builds to Gradle where appropriate |
| Main compiles but test compile lacks generated types | Processor is only declared for the main source set | Check `testAnnotationProcessor` or Maven `testCompile` configuration |
| IDE generates code but CI does not | IDE has a manual Factory Path/profile not present in the build file | Move the processor into POM/Gradle and remove unnecessary manual configuration |
| Build runs unwanted processors | Using `-proc:full` without restricting processors or placing processors on the application classpath | Specify the processor path and processor classes; remove processors from runtime dependencies |
| Gradle performs full recompilation after every change | Processor is not incremental or metadata/originating elements are invalid | Check `--info`, the `incremental.annotation.processors` descriptor, and `Filer` usage |
| Maven 4 does not recognize processor dependency types | Using Maven 3 or Compiler Plugin 3.x | Use Maven 4 with compatible plugin 4.x beta; if stability is needed, revert to Maven 3 and plugin 3.x |
| Stale generated sources remain after deleting annotations | Files were written outside the generated source directory or the build was not cleaned | Write only via `Filer`, check the output directory, and run a clean build |

## 12. Checklist before merging build changes

- Compiler JDK/toolchain is explicitly defined and matches `--release 27`.
- Maven/Gradle wrapper and plugin versions are pinned, not relying on global installations.
- Annotation APIs reside on the appropriate compile classpath; processors reside on a dedicated processor path.
- From JDK 23 onward, processors are declared explicitly; do not rely on classpath auto-discovery.
- Maven 3 uses Compiler Plugin 3.x stable and `annotationProcessorPaths`.
- Maven 4 uses dependency types `processor`, `classpath-processor`, `modular-processor` only when Maven 4 and a compatible pre-release Compiler Plugin 4.x are intentionally chosen.
- Gradle declares processors per source set: `annotationProcessor`, `testAnnotationProcessor`, and corresponding configurations for custom source sets.
- Test-only processors run only during test compilation.
- IDEs are reimported/synced from POM or Gradle build; no manual processor paths diverge from the build configuration.
- CI runs the wrapper with the right JDK, covering main compile, test compile, and tests.
- Generated sources reside in managed output directories and can be regenerated from a clean checkout.
- Processor versions and `-A...` options are controlled and reproducible between local and CI.

## Conclusion

With JDK 27, annotation processing must be explicitly configured and processors must reside on a dedicated processor path. Maven 3 stable uses Maven Compiler Plugin 3.x with `annotationProcessorPaths`; Maven 4 and Compiler Plugin 4.x beta move to dependency types `processor`, `classpath-processor`, or `modular-processor`, though they remain a pre-release branch at the time of writing. Gradle uses per-source-set configurations, specifically separating `annotationProcessor` and `testAnnotationProcessor`. IDEs should sync from the build files, while CI must run the wrapper with the same JDK/toolchain to ensure generated code matches the local environment.

## References

- [Java SE 27 — javac Command, Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Apache Maven — Maven Releases History](https://maven.apache.org/docs/history.html)
- [Apache Maven — Available Plugins](https://maven.apache.org/plugins/index.html)
- [Apache Maven Compiler Plugin 3.x — Download and stable release](https://maven.apache.org/plugins/maven-compiler-plugin/download.cgi)
- [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html)
- [Apache Maven Compiler Plugin 4.x — compiler:compile](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html)
- [Apache Maven Compiler Plugin 4.x — compiler:testCompile](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/testCompile-mojo.html)
- [Apache Maven — What's new in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains)
- [Gradle 9.9.3 User Manual — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html)
- [Gradle User Manual — Java Library Plugin and annotationProcessor](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle 9.8 Release Notes — Java 27 support](https://docs.gradle.org/9.8.0/release-notes.html)
- [Gradle Releases — Current and maintenance versions](https://gradle.org/releases/)
- [IntelliJ IDEA 2026.3 — Configure annotation processors](https://www.jetbrains.com/help/idea/annotation-processors-support.html)
- [IntelliJ IDEA 2026.3 — Gradle projects and delegated builds](https://www.jetbrains.com/help/idea/work-with-gradle-projects.html)
- [Eclipse JDT — Annotation Processing Preferences](https://help.eclipse.org/latest/topic/org.eclipse.jdt.doc.user/reference/ref-apt-config.htm)
- [Gradle — Troubleshooting IDE integration and Buildship refresh](https://docs.gradle.org/current/userguide/troubleshooting.html)
- [Red Hat Java Language Support for VS Code — Gradle annotation processing setting](https://github.com/redhat-developer/vscode-java)
- [Apache Maven Compiler Plugin 4.0.0-beta-5 — Release notes](https://github.com/apache/maven-compiler-plugin/releases/tag/maven-compiler-plugin-4.0.0-beta-5)
