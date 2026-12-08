# Dependencies, Plugins, and Toolchains Are Also Inputs

When talking about the inputs to a build, many people think only of source files like `.java`. In reality, source code is only part of the data that determines a build's outcome. A project also depends on external libraries, build tool plugins, the Gradle or Maven version, the selected JDK and compiler, build configuration, and information from the execution environment.

All of these components can alter how code is compiled, tested, or packaged. If a library version is upgraded, a plugin changes how JARs are built, or CI uses a different JDK than a developer's machine, the exact same commit can yield different results. Therefore, when studying build inputs and outputs, dependencies, plugins, and toolchains must be treated as critical inputs to the process.

## 1. What Inputs Does a Build Receive?

A build typically consumes several categories of inputs:

| Input category | Examples | Impact on the build |
|---|---|---|
| Source code | `.java` files, test code, generated code | Determines which classes are compiled and tested. |
| Resources | YAML, properties, templates, images, data files | Determines content placed on the classpath or inside artifacts. |
| Build configuration | `build.gradle`, `settings.gradle`, `pom.xml` | Declares plugins, dependencies, tasks, versions, and packaging rules. |
| Dependencies | External library JARs or other modules | Provides classes and APIs needed by source code at compile time or runtime. |
| Build plugins | Java plugin, Spring Boot plugin, code-quality plugins | Adds tasks, configurations, and behaviors to the build. |
| Toolchain | JDK, Java compiler, runtime used for tests | Determines the tools and platform version used to compile or execute. |
| Environment | OS, environment variables, settings, access permissions | Can affect tasks, dependency resolution, and generated outputs. |

You can visualize the general relationship as follows:

```mermaid
flowchart TD
    SRC["Source code and resources"] --> BUILD["Build tool"]
    CFG["Build scripts and settings"] --> BUILD
    DEP["Dependencies"] --> BUILD
    PLG["Build plugins"] --> BUILD
    TOOL["Toolchain: JDK and compiler"] --> BUILD
    ENV["Environment and configuration"] --> BUILD
    BUILD --> TASK["Task graph and task execution"]
    TASK --> OUT["Bytecode, test reports, JAR/WAR, and other artifacts"]
```

The diagram illustrates input categories at a conceptual level. Each individual task uses only the inputs relevant to it. For example, a Java compilation task needs source code, a classpath, and a compiler; a JAR packaging task needs compiled classes and resources; a dependency inspection task may need information about resolved artifacts.

The key takeaway is that build results depend not only on the contents of the `src` directory, but also on everything the build script instructs the build tool to use.

## 2. Dependencies Are Build Inputs

A **dependency** is a component a project needs in order to compile, test, or run. In Java, dependencies are commonly distributed as JARs and can come from a Maven repository, an internal repository, or another Gradle project.

For instance, an application might use Apache Commons Lang for string manipulation. The source code calls a class from that library, so the compiler needs the library on the classpath during compilation.

### 2.1. At Which Stages Are Dependencies Used?

Not every dependency is used at every stage. In Gradle's Java plugin ecosystem, common configurations include:

The `api` configuration is provided when applying `java-library`; the remaining configurations in the table are also widely used with the Java plugin:

| Configuration | Purpose |
|---|---|
| `implementation` | Libraries required for the project's main code. |
| `api` | Libraries exposed as part of a Java library's public API that must appear on consumers' compile classpaths. |
| `compileOnly` | Libraries needed during compilation but not placed on the runtime classpath via this configuration. |
| `runtimeOnly` | Libraries needed at runtime but not needed to compile main source code. |
| `testImplementation` | Libraries needed to compile test code. |
| `testRuntimeOnly` | Libraries needed only when running tests, such as a test engine. |

Example:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'

    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.3'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.3'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

In this example, `commons-lang3` participates in the main code's dependency graph. JUnit serves the test code. The test launcher is needed at runtime when Gradle launches tests on the configured platform. The versions above are just examples showing declaration syntax; real projects should manage versions in alignment with their platform and compatibility rules.

Gradle uses configurations such as `compileClasspath` and `runtimeClasspath` to determine which dependencies are present at each stage. A library needed only at runtime does not need to appear on the compile classpath.

### 2.2. Dependencies Can Pull In Other Dependencies

One library often relies on other libraries. When a project declares a direct dependency, the build tool can resolve additional **transitive dependencies** based on artifact metadata.

Example:

```text
Application
└── library A
    ├── library B
    │   └── library D
    └── library C
```

The application only declares A, yet the classpath may contain B, C, and D as well. As a result, changing the version of a single direct dependency can alter an entire portion of the dependency graph.

Two different versions of the same module may also be requested by multiple dependencies. The build tool must apply version selection rules, constraints, platforms, or resolution strategies to determine the effective version. Without inspecting the dependency graph, you may not notice that a library was indirectly upgraded or downgraded.

### 2.3. Repositories Are Where Dependencies Are Resolved

A dependency declaration tells the build tool the coordinates of the required artifact, for example:

```text
group:artifact:version
```

Repositories specify where to find that artifact. In Gradle:

```groovy
repositories {
    mavenCentral()
    // Additional internal organization repositories can be declared here.
}
```

Dependencies and repositories serve different roles: dependencies specify the components the project requires; repositories provide the distribution source for metadata and artifacts. A dependency may be cached locally after the first download, but builds on another machine or CI still need an artifact source when the cache does not yet have the data.

Do not add repositories arbitrarily. Untrusted repositories can serve unwanted artifacts or cause conflicts when the same coordinates exist in multiple sources. Projects should restrict repositories to trusted sources and manage access permissions appropriately.

### 2.4. When Dependencies Change, Build Results Can Change

Suppose the source code does not change, but dependency `library-x` is upgraded from version 1 to version 2. The new version may:

- Add or remove APIs that the source code uses.
- Change runtime behavior even if the code still compiles cleanly.
- Alter transitive dependencies and the classpath.
- Change packaged contents or metadata.
- Fix bugs or introduce new bugs that affect tests.

Consequently, dependencies are inputs with a direct impact on bytecode, tests, and artifacts. To keep builds stable, manage dependency versions and resolution deliberately.

## 3. Plugins Are Inputs to Build Logic

A **build tool plugin** extends the capabilities of the build tool by adding configuration, tasks, conventions, or integrations with other tools.

In Gradle, the Java plugin provides the `main` and `test` source sets, compilation, testing, JAR tasks, and related dependency configurations. The Spring Boot plugin adds tasks and conventions tailored to Spring Boot applications, such as packaging an executable archive and running the application during development.

In Maven, plugins provide goals bound to lifecycles—for example, the compiler plugin, the Surefire plugin for running tests, or packaging plugins.

Plugins change what operations the build tool knows how to perform. Therefore, plugin implementations and plugin versions are also inputs to the build process.

### 3.1. Plugins Differ from Application Dependencies

Both kinds of components may be downloaded as artifacts, yet they serve two distinct purposes:

| Component | What is it used for? | Examples |
|---|---|---|
| Project dependency | Provides classes or functionality for application code, tests, or runtime. | JSON libraries, JDBC drivers, JUnit. |
| Build plugin | Alters or extends how the build tool configures and executes the project. | Gradle Java plugin, Spring Boot Gradle plugin, Maven Compiler Plugin. |

Adding a library to `implementation` does not make it a Gradle plugin. Conversely, applying the Java plugin does not mean the project is declaring a Java library as an application dependency.

Plugins may use their own dependencies to operate. Those libraries belong to the plugin or build-logic classpath and are not necessarily placed on the application's runtime classpath.

### 3.2. Declaring Plugins in Gradle

A basic Java project can apply a core plugin:

```groovy
plugins {
    id 'java'
}
```

A Spring Boot project can additionally declare an external plugin with a specific version:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

The version `3.3.5` merely illustrates how to attach a version to a plugin declaration. When choosing an actual version, verify compatibility with the Gradle version, Spring Boot, JDK, and other plugins supported by the project.

Gradle locates plugins via repositories configured under `pluginManagement` in `settings.gradle` or `settings.gradle.kts`. For example:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

The `plugins {}` block declares which plugins to apply; `pluginManagement.repositories` controls where Gradle looks for plugins. This is plugin resolution configuration, which is scoped separately from `repositories` in `build.gradle` used for resolving project dependencies.

### 3.3. Plugins Can Alter the Task Graph and Artifacts

When a plugin is applied, the build can gain additional tasks, configurations, or default conventions. For example, the Java plugin creates tasks such as `compileJava`, `processResources`, `test`, and `jar`. Other plugins may add code checks, documentation generation, source generation, executable JAR packaging, or publishing configuration.

Thus, upgrading a plugin version can change:

- Task names, inputs, outputs, or task dependencies.
- Compiler options or how source sets are processed.
- JAR/WAR packaging rules and metadata inside artifacts.
- How tests are executed or reports collected.
- Compatibility with Gradle, the JDK, or other plugins.

The exact same build script using different plugin versions can produce different outputs. Plugins should be declared and version-managed explicitly, especially in multi-module projects.

## 4. Toolchains: Selecting Tools and Platforms for the Build

A **toolchain** is the set of tools and technical environment chosen to perform a piece of work. For Java projects, a toolchain typically refers to the JDK and associated tools such as the Java compiler or Java runtime used by tasks.

A common point of confusion is that the JVM running Gradle and the JDK used to compile the project can be different. Gradle needs a compatible JVM to run itself. A Java toolchain can select a different JDK for compilation, running tests, or other toolchain-aware tasks.

### 4.1. Configuring a Java Toolchain in Gradle

For example, if a project requires Java 21:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Gradle searches for a Java toolchain matching the requirement. If a matching JDK exists in the environment, Gradle can use it. Automatic JDK downloading also depends on toolchain resolvers and provisioning configuration set up for the build.

Toolchains let you declare JDK requirements directly in project configuration rather than relying solely on the default JDK of a developer's machine or CI runner.

### 4.2. Toolchains Differ from Source/Target Compatibility

The following concepts are related, though not identical:

| Setting | Meaning |
|---|---|
| Java toolchain | Selects the matching JDK/tools for tasks to use, such as the compiler and launcher. |
| `sourceCompatibility` | Java syntax level accepted by the compiler for source code under that configuration. |
| `targetCompatibility` | Java bytecode level generated by the compiler under that configuration. |
| `options.release` | Instructs the compiler to target a specific Java version, including allowed platform APIs and corresponding bytecode level. |

Setting only `sourceCompatibility` or `targetCompatibility` does not mean a specific JDK has been selected. If the machine is running JDK 21, configuring a lower target does not turn that compiler into JDK 17. When you need to control the actual JDK, configure a toolchain.

Example combining a toolchain and release level:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

Here, the toolchain selects JDK 21 for compilation; `options.release` sets the target Java API and bytecode level to 21. If the goal is to produce bytecode compatible with Java 17, you can set release 17 while using a newer JDK, provided the compiler and project requirements support that configuration.

### 4.3. The JDK Running Gradle Can Differ from the Toolchain JDK

Suppose a development machine has both JDK 21 and JDK 17 installed. The Gradle daemon might run on a JVM chosen by the environment or IDE settings, while the project's Java toolchain selects JDK 21 for the `compileJava` task.

This means `java -version` in the terminal does not necessarily reveal the exact compiler that a Gradle task will use. When investigating discrepancies, inspect both the JVM running Gradle and the toolchain selected for the task.

Useful commands:

```bash
./gradlew --version
./gradlew -q javaToolchains
```

The first command prints Gradle and JVM information for the current run. The `javaToolchains` task from Gradle's Java plugin lists the toolchains discovered by Gradle. Compilation task logs can also help verify which compiler was actually used.

### 4.4. Toolchains in Maven

Maven can also select a JDK different from the JVM running Maven via Maven Toolchains. JDK configurations can be stored in `~/.m2/toolchains.xml` or a Maven-supported location, and the toolchains plugin selects a matching toolchain during the build.

A condensed example declaring a JDK requirement in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>3.2.0</version>
            <executions>
                <execution>
                    <goals>
                        <goal>toolchain</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <toolchains>
                    <jdk>
                        <version>21</version>
                    </jdk>
                </toolchains>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The machine running Maven must also have a matching toolchain registered in `toolchains.xml`; merely adding the requirement to the POM does not create a JDK on the machine. The compiler plugin must also be configured properly to use the toolchain and the project's target release.

## 5. Build Tool Versions Also Affect Results

Beyond dependencies, plugins, and the JDK, Gradle or Maven itself is an input. The build tool version determines supported syntax, task behavior, plugin compatibility, and certain dependency resolution rules.

With Gradle, projects typically commit the Gradle Wrapper. The file `gradle/wrapper/gradle-wrapper.properties` specifies the distribution to use. Team members and CI should invoke `./gradlew` or `gradlew.bat` to use the declared project version.

With Maven, the Maven Wrapper (`mvnw`, `mvnw.cmd`, and the `.mvn/wrapper` directory) serves the same role: selecting the Maven version required by the repository.

A wrapper does not pin the entire environment on its own. It pins the build tool version; the project still needs to manage the JDK, plugins, dependencies, and other inputs.

## 6. Reproducibility: Keeping Inputs Stable

A reliable build pipeline should help repeated runs with the same inputs produce equivalent outputs under controlled conditions. This property is commonly called **reproducibility**.

If dependencies, plugins, or toolchains change unexpectedly, results can change even though the source commit has not changed.

### 6.1. Declare Explicit Versions

Avoid dynamic versions such as `latest.release`, wide version ranges, or snapshot dependencies whose contents change over time in builds requiring stability. Prefer explicit versions or centrally managed version catalogs/platforms.

Example:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

When an upgrade is needed, make the change intentionally, run tests, and record the new version in the repository.

### 6.2. Dependency Locking

Gradle supports dependency locking to record resolved versions for configurations with locking enabled. For example:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

After enabling locking, run the appropriate task to write the lock state:

```bash
./gradlew dependencies --write-locks
```

The lockfile records the resolved versions, ensuring subsequent builds use the same version selections within the locked scope. Locking does not replace declaring dependencies, nor does it guarantee on its own that downloaded artifacts always contain trustworthy content.

### 6.3. Dependency Verification

Gradle provides dependency verification to check checksums or signatures of resolved artifacts against verification metadata managed in the repository. This mechanism helps detect cases where artifact contents do not match trusted values.

Dependency locking answers **which version is selected**; verification checks **whether the downloaded artifact contents match the declared verification data**. The two mechanisms address different problems and can be used together.

### 6.4. Managing Plugin and Toolchain Versions

Plugins should be declared with explicit versions, avoiding implicit selection or versions that vary by environment. For Java toolchains, specify the language version and vendor when required by the project. Keep in mind that `languageVersion = 21` identifies the Java 21 line; it does not necessarily lock down to a single JDK patch update. If stricter control is needed, the runner environment or JDK provisioning mechanism must be managed separately.

At the same time, use the Gradle/Maven Wrapper to standardize the build tool version. Together, these elements form the foundation for consistent builds across machines.

## 7. Inputs That Affect Tasks and the Build Cache

Gradle organizes work into tasks. Each task can have declared inputs and outputs. When relevant inputs change, a task may need to re-run; when inputs have not changed and the task is eligible, Gradle can skip the task or reuse outputs from the build cache.

For example, a Java compilation task has inputs consisting of source code, classpath, and compiler options. If a library on the compile classpath changes, bytecode may need to be recompiled even if `.java` files have not changed.

A custom task can declare inputs and outputs via property annotations:

```groovy
abstract class GenerateIndex extends DefaultTask {
    @Input
    abstract Property<String> getIndexTitle()

    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSourceFiles()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def lines = sourceFiles.files
            .sort { it.path }
            .collect { it.name }

        outputFile.get().asFile.withWriter('UTF-8') { writer ->
            writer.println(indexTitle.get())
            lines.each { writer.println(it) }
        }
    }
}
```

This example illustrates the task declaration model, not a complete generator for every project. `@Input`, `@InputFiles`, and `@OutputFile` tell Gradle which data determines the output. If the task also reads an environment variable, configuration file, or external data without declaring it as an input, Gradle may misjudge whether the task needs to re-run.

Inputs must accurately reflect what the task actually uses. Under-declaring causes caches or incremental builds to reuse stale results that are no longer valid. Over-declaring causes unnecessary task re-runs and reduces efficiency.

Not every task is automatically cacheable. A task must satisfy determinism, input/output, and side-effect requirements of incremental execution or the build cache. A task that sends email, calls an external service, or produces output depending on the current time cannot simply be treated as a pure transformation safe for reuse.

## 8. Analyzing Dependencies and Inspecting Actual Inputs

When a build fails or produces unexpected results, inspect the resolved inputs rather than looking only at declaration files.

### 8.1. Viewing the Dependency Graph in Gradle

To view dependencies by configuration:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

The first command displays dependencies used when compiling main code; the second displays runtime classpath dependencies. For tests, inspect `testCompileClasspath` or `testRuntimeClasspath`.

When you want to know why a particular version of a module was chosen, run:

```bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

This command shows where the dependency request originated, which version was selected, and which rules influenced that selection.

### 8.2. Checking Plugins and Tasks

To view the tasks currently available in the build:

```bash
./gradlew tasks --all
```

Available tasks depend on applied plugins and project configuration. If an expected task does not exist, check whether the plugin was declared and applied to the right project.

When upgrading a plugin, read the release notes and check the tasks, extensions, or packaging rules the project uses. Do not assume that merely compiling the source code means the new plugin is completely compatible.

### 8.3. Checking Toolchains

Confirm the following points:

- The JDK version used by the Gradle daemon or Maven process.
- The version and vendor of the Java toolchain selected by tasks.
- Compiler options and target release.
- The Java runtime used to execute tests or applications within tasks.
- Whether CI has the appropriate JDK installed or provisioned.

In Gradle, you can use `./gradlew --version`, `./gradlew -q javaToolchains`, and detailed compilation task logs. In Maven, inspect Java details in `mvn -version` and check toolchain configuration.

## 9. When Local Succeeds but CI Fails

A common scenario is that a build succeeds on a developer's machine but fails in the CI pipeline. In that situation, do not compare only the source code. Compare all build inputs.

| Input | Possible discrepancy | What to check |
|---|---|---|
| Gradle/Maven version | Local machine runs a newer global installation, CI runs another version. | Use the repository Wrapper in both places. |
| JDK/toolchain | IDE uses JDK 21, runner only has JDK 17 or selects a different vendor. | Check the JVM running the build and the selected toolchain. |
| Dependencies | Local machine has cache, CI downloads artifacts; dynamic dependencies may have changed. | Inspect dependency graph, lockfile, repositories, and resolution logs. |
| Plugins | Different plugin version or repository; plugin incompatible with Gradle/JDK. | Pin versions explicitly and inspect plugin resolution. |
| Operating system | Differences in path separators, case sensitivity, or shell commands. | Verify paths and scripts on the runner's operating system. |
| Environment variables | Local machine has a property or secret not configured on CI. | List required variables and inspect secure CI configuration. |
| Cache | Local cache masks an undeclared input or stale artifact. | Try a clean build and check task inputs/outputs. |

A practical diagnostic workflow:

1. Record the commit and the exact build command executed by CI.
2. Use the Gradle/Maven Wrapper instead of a globally installed command.
3. Compare JDK versions, toolchains, plugins, and resolved dependencies.
4. Run a clean build to rule out accidentally reusing stale outputs.
5. Read the logs of the first failing task and identify which input differs or is missing.
6. If needed, add configuration or input declarations so local and CI builds follow the same rules.

For example, if CI reports that a class from a library cannot be found, check the compile classpath rather than just checking whether the JAR exists in your local machine's cache. If the code compiles but tests fail because an API does not exist, inspect the runtime classpath and selected dependency versions.

## 10. Common Misconceptions

### "Only source code is a build input"

Incorrect. Dependencies, plugins, toolchains, build configuration, and environment can all affect tasks. Two builds of the same source code using different dependencies or compilers can produce different results.

### "Library dependencies and plugins are the same thing"

They may both be downloaded as artifacts, yet they serve different roles. Dependencies provide functionality for the application or tests; plugins extend how the build tool configures and executes the project.

### "Having the JDK installed on the machine guarantees Gradle uses that JDK"

Not necessarily. The JVM running Gradle can differ from the toolchain used by compilation or test tasks. Check the actual toolchain rather than relying solely on `java -version`.

### "Setting targetCompatibility selects the JDK"

No. `targetCompatibility` relates to the output bytecode level. Toolchains are the mechanism for selecting the appropriate JDK/tools for tasks.

### "Using the Gradle Wrapper makes a build completely reproducible"

The Wrapper standardizes the Gradle version, but it does not automatically lock dependencies, plugins, the JDK, environment variables, and all external data. Those inputs must be managed separately.

### "The build cache is always safe and automatically knows everything a task reads"

A build tool can only evaluate accurately based on declared inputs and task compliance rules. If a task reads an undeclared file or environment variable, cached results may no longer be valid.

## 11. Practice: Observing Inputs of a Gradle Project

In a Java project with a Gradle Wrapper, perform the following steps in order:

1. Open `settings.gradle` and `build.gradle` to identify plugins, repositories, dependencies, and Java toolchain configuration.
2. Run `./gradlew --version` to check the Gradle version and JVM for the current run.
3. Run `./gradlew -q javaToolchains` to see which JDKs Gradle detects.
4. Run `./gradlew dependencies --configuration compileClasspath` to inspect dependencies used during compilation.
5. Run `./gradlew dependencies --configuration runtimeClasspath` to compare runtime dependencies.
6. Run `./gradlew tasks --all` to inspect tasks added by plugins.
7. Run `./gradlew clean build` and observe compilation, test, and packaging tasks.
8. If a dependency has multiple versions, use `dependencyInsight` to see why a specific version was chosen.

While practicing, answer these questions:

- If a library is missing from `compileClasspath`, what problem might the compilation task encounter?
- Can a library declared only in `runtimeOnly` be referenced directly in source code during compilation?
- Which tasks or configurations does the Java plugin add?
- Is the JDK running Gradle necessarily the same JDK used by `compileJava`?
- If only a plugin version is upgraded, which parts of the build can change even though the source code has not changed?
- Which inputs need to be locked or controlled so CI can reproduce the build consistently?

## 12. Conclusion

Dependencies, plugins, and toolchains are all build inputs because they affect the classpath, task graph, compiler, runtime, and how artifacts are produced. Dependencies supply functionality to application or test code; plugins extend the build tool's logic; toolchains determine the JDK and tools used to execute tasks.

To keep builds consistent between developer machines and CI, manage Gradle/Maven versions with a Wrapper, declare plugin and dependency versions explicitly, control the dependency graph, select an appropriate Java toolchain, and thoroughly declare inputs and outputs for custom tasks. When errors occur, inspect resolved inputs and the execution environment instead of looking only at source code. Doing so explains why the same commit can yield different results and makes the build pipeline far more reliable.
