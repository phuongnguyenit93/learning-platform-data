# Checking Java 25 Support for Maven, Gradle, Plugins, and Annotation Processors

> **Chapter:** Build and Deployment  
> **Module:** `JAVA_VERSION_JAVA25` — building and deploying applications on modern Java, verifying toolchains, plugins, annotation processors, and runtimes compatible with Java 25.  
> **Goal:** Distinguish the JDK running the build from the JDK used for compilation, testing, and production execution; configure Maven/Gradle using `--release 25` and toolchains; verify that plugins/processors support JDK 25; standardize builds so CI and developer machines produce the same artifact.

> **Verification milestone:** Content reflects public documentation and releases as of 2026-11-27. Plugin versions in examples are reference baselines to pin in builds, not a guarantee that all third-party plugins are compatible. Before upgrading, check the release notes and compatibility matrix of the exact version in use.

## 1. "Java 25 support" consists of multiple layers

A build may run on JDK 25 and still fail to compile Java 25 source. A compiler may emit Java 25 class files, yet a test plugin or annotation processor may be unable to read those class files. An application that builds successfully on a developer machine may also fail when running in a production container using a different runtime.

Evaluate four environments separately:

| Environment | Role | Questions to verify |
|---|---|---|
| **Build JVM** | Runs Maven/Gradle and build tool plugins | Does the Maven/Gradle version run on the JDK provided to the build daemon? |
| **Compiler toolchain** | Runs `javac` to compile source code | Does the compiler understand source level 25 and Java 25 APIs? |
| **Test JVM** | Runs unit/integration tests, test engines, and agents | Do the test runner, framework, coverage agent, and test code run on JDK 25? |
| **Production runtime** | Runs the JAR/module on a server or container | Does the runtime have all required APIs, modules, native libraries, and architecture? |

The four environments can share the same JDK 25, though that is not mandatory. For instance, the Gradle daemon can run on JDK 27 while the project's Java toolchain uses JDK 25 for compilation and testing. What matters is explicitly declaring each version, avoiding reliance on `JAVA_HOME` or the IDE's default JDK.

### 1.1. Distinguishing build execution version from target version

Suppose the Gradle daemon runs on JDK 27, the Java toolchain selects JDK 25, and `options.release = 25`:

- JDK 27 provides the JVM to run Gradle.
- JDK 25 provides `javac` and the toolchain utilities.
- `--release 25` restricts the language, bytecode, and platform APIs that source code is allowed to use.
- Tests can run on JDK 25 if the task uses the toolchain.
- Production needs a runtime compatible with the application's bytecode/APIs, typically JDK 25 or newer.

Do not conclude that "building with JDK 27" means the artifact automatically targets Java 27. The target is determined by compiler options such as `--release`, not merely by the build daemon's `java -version`.

## 2. Maven and Gradle compatibility status with JDK 25

### 2.1. Maven

As of 2026-11-27, Apache Maven maintains two latest GA lines: Maven 3.10.2 and 3.9.16. Maven 4.0.0-rc-7 remains a release candidate, not yet GA; do not adopt an RC as the default for production builds unless the organization intentionally accepts pre-release risks.

Maven 4 requires at least JDK 17 to run. Maven 3.10.x is also a current line; when selecting a version, check the Java requirements of both the Maven distribution itself and the plugins in your project. [Apache Maven — Release History](https://maven.apache.org/docs/history.html)

Core plugins have current baseline versions:

| Component | Reference version at verification date | Role |
|---|---:|---|
| Maven | 3.10.2 (GA) | Runs lifecycle and plugins |
| Maven Compiler Plugin | 3.16.0 | Invokes compiler, sets `--release 25`, annotation processors |
| Maven Surefire | 3.6.1 | Runs unit tests |
| Maven Failsafe | 3.6.1 | Runs integration tests in the `verify` lifecycle |
| Maven Wrapper | Wrapper version pinned in repository | Fixes the Maven distribution for developers and CI |

Maven Compiler Plugin 3.16.0 is the current 3.x release; Surefire/Failsafe 3.6.1 is the current release line at the time of writing. Pin versions in the POM instead of relying on implicit default versions from the super POM or a locally installed Maven. [Maven Compiler Plugin releases](https://github.com/apache/maven-compiler-plugin/releases) · [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)

### 2.2. Gradle

Gradle 9.1.0 is the minimum version supporting JDK 25 as the JVM running Gradle and supporting Java 25 toolchains. The current documentation version is Gradle 9.9.2; the compatibility matrix states that this release runs on JVM 17–27, while JVM 28 is not yet supported. [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)

| Need | Gradle milestone |
|---|---:|
| Use JDK 25 as a Java toolchain | 9.1.0 or higher |
| Run Gradle daemon on JDK 25 | 9.1.0 or higher |
| Run Gradle daemon on JDK 27 | 9.8.0 or higher |
| Current documentation version at verification date | 9.9.2 |

Do not confuse the Gradle daemon's ability to run on a JDK with a project's ability to compile with that JDK. Toolchains declare the JDK for compile, test, and Javadoc tasks; the daemon JVM is chosen separately via the environment or Gradle Daemon JVM criteria.

### 2.3. Quick decision table

| Project | Appropriate configuration |
|---|---|
| Maven project needing Java 25 | Maintained GA Maven, Compiler Plugin 3.16.0, `maven.compiler.release=25`, pinned Surefire/Failsafe |
| Gradle project needing Java 25 | Gradle 9.1+; use 9.9.2 as current baseline, declare Java toolchain 25 |
| Build daemon running JDK 27 targeting Java 25 | Gradle 9.8+ for JDK 27 daemon, compiler toolchain 25 and release 25 |
| Project with annotation processors | Separately check processor version, processor path, and ability to run on the compiler JDK |
| Project using Java 25 preview features | Compile and test/run with exact JDK 25, enable preview in both compiler and execution JVMs |

## 3. `--release 25` and toolchains solve two different problems

In JDK 9 and newer, `javac --release N` simultaneously controls:

1. Java language rules of release N.
2. Class file version generated.
3. Platform API set permitted for use according to release N.

This is the right way to avoid accidentally calling APIs only present in a newer JDK when the project must run on an older runtime. For example, `--release 25` prevents source targeting 25 from calling APIs introduced only in JDK 26 or 27.

Do not use `-source 25` and `-target 25` alone to replace `--release`. These two legacy options control language level and bytecode target, but do not automatically restrict the platform API set like `--release`. [Maven — Setting the `--release` of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)

### 3.1. When is the JDK 25 compiler required?

If only writing finalized Java 25 language/APIs, you can use a newer JDK compiler that supports targeting `--release 25`. However, when using a Java 25 preview feature, you must compile with JDK 25 itself and enable `--enable-preview`; preview bytecode is not a backward-targetable mechanism for newer JDKs.

For projects learning and developing Java 25 features, the most reproducible configuration is:

- Use JDK 25 as the compiler toolchain.
- Set `--release 25`.
- Only enable `--enable-preview` if source genuinely uses a preview feature.
- If preview is enabled, pass the corresponding flag to both test and production JVMs.

Do not enable preview project-wide "just in case." Doing so ties the artifact to that exact preview release and adds constraints at deployment time.

### 3.2. Class file target and runtime

Java 25 emits class files with major version 69. Runtimes older than Java 25 cannot execute class files targeting 25 merely by renaming the JAR or changing Maven/Gradle configuration. If older runtimes must be supported, compile with the corresponding `--release` and avoid calling newer APIs.

When deploying, verify the actual runtime in the image/container, not just the JDK installed on the CI runner. A green build does not prove the production container has the right Java version.

## 4. Configuring Maven for Java 25

Maven needs a distribution capable of running on the build agent's JDK and an explicitly pinned compiler plugin. The following example POM sets Java release 25, compiler plugin 3.16.0, and Surefire 3.6.1:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` manages versions and default configurations. A plugin only executes when activated by the lifecycle or the `plugins` section. In a standard Maven configuration, the Compiler Plugin is already bound to the compile/test-compile phases; if you want to manage plugins directly, you can also declare them under `build/plugins`.

If the project requires integration tests, Failsafe must be activated with the `integration-test` and `verify` goals; simply declaring the version in `pluginManagement` does not cause those goals to run automatically:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.6.1</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Place this configuration in `build/plugins` or an appropriate parent POM. `mvn verify` will run integration-test and then let Failsafe aggregate results in the verify phase.

### 4.1. Using Maven Wrapper

Commit Maven Wrapper to the repository so every machine runs the same Maven distribution:

```bash
# Create or update wrapper from installed Maven
mvn wrapper:wrapper -Dmaven=3.10.2

# Linux/macOS
./mvnw -version
./mvnw clean verify

# Windows
mvnw.cmd -version
mvnw.cmd clean verify
```

Commit the wrapper files generated by the project, including `.mvn/wrapper/maven-wrapper.properties`, `mvnw`, and `mvnw.cmd` along with the wrapper JAR if required by the wrapper type used. Pin `distributionUrl` and configure SHA-256 to verify the downloaded distribution/JAR. Maven Wrapper downloads the exact declared Maven distribution rather than relying on the Maven installation on PATH. [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/)

### 4.2. Distinguishing Maven runtime from JDK compiler

Maven Compiler Plugin can use a compiler toolchain if the project configures Maven Toolchains and the JDK is declared. Otherwise, the compiler usually uses the JDK on which the Maven process is running. Therefore, when `mvn -version` reports Java 25, that does not replace checking the actual toolchain/compiler.

In CI, record:

```bash
mvnw.cmd -version
java -version
javac -version
```

On Linux/macOS, invoke `./mvnw` instead of `mvnw.cmd`. With Maven Toolchains, check build logs to identify the exact JDK chosen for compile and test.

## 5. Configuring Gradle for Java 25

Gradle has two independent selections:

- **Daemon JVM:** the JVM running Gradle and build plugins.
- **Java toolchain:** the JDK used by `JavaCompile`, test tasks, and Javadoc tasks.

For Java 25, Gradle 9.1.0 is the minimum milestone supporting JDK 25 to run Gradle and act as a toolchain. The current documentation is Gradle 9.9.2. Use Gradle Wrapper so everyone on the team and CI gets the same Gradle distribution.

### 5.1. Gradle Groovy DSL

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

`toolchain` selects JDK 25 to compile and test. `options.release = 25` restricts API/language/bytecode targets to Java 25. If the build daemon runs on JDK 27, the compiler can still use the declared JDK 25 toolchain.

### 5.2. Gradle Kotlin DSL

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Do not set `sourceCompatibility` and `targetCompatibility` as the sole mechanisms to select Java 25. Gradle currently recommends toolchains and `options.release`; the source/target properties are historical mechanisms and do not restrict platform APIs like `--release`.

### 5.3. Pinning Gradle Wrapper

Generate or update the wrapper:

```bash
gradle wrapper --gradle-version 9.9.2 --distribution-type bin

# Linux/macOS
./gradlew --version
./gradlew clean test

# Windows
gradlew.bat --version
gradlew.bat clean test
```

Commit `gradlew`, `gradlew.bat`, the `gradle/wrapper` directory, and `gradle-wrapper.properties`. Keep `distributionUrl` fixed and declare `distributionSha256Sum` to verify the downloaded Gradle distribution.

Gradle Wrapper fixes the Gradle version; it does not automatically ensure every plugin in `plugins {}` is compatible with JDK 25. Plugins must still be upgraded and tested separately.

### 5.4. Configuring toolchain downloads

If CI/developers do not have JDK 25 pre-installed, Gradle can auto-detect or download toolchains when the build is configured with a suitable repository resolver. Control the JDK download source, vendor, architecture, and checksum according to organizational policy.

Do not let one machine use JDK 25 Temurin while another silently picks a different JDK 25 vendor. Builds may differ in compiler patch level, providers, CA certificates, or native tools despite having the same major version.

## 6. Annotation processing changed in JDK 23

Starting in JDK 23, `javac` no longer automatically scans the classpath to run annotation processors simply because a processor JAR happens to be present there. Annotation processing only runs when explicitly configured, for example:

- `-processor` specifies the processor name.
- `--processor-path` specifies the classpath containing processors.
- `--processor-module-path` specifies the module path containing processors.
- `-proc:full` or `-proc:only` requests enabling annotation processing.

Consequently, an older build that has Lombok, MapStruct, or an internal processor on the classpath without declaring a processor path may stop generating code after upgrading the compiler to JDK 25. [Oracle JDK 25 — `javac` Annotation Processing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) · [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)

### 6.1. Distinguishing compile-time dependencies from processors

An annotation processor runs inside the compiler's JVM environment. It reads elements/annotations in the program being compiled, and may generate sources or resources for subsequent compilation rounds.

Distinguish:

| Component | Role | Needed at application runtime? |
|---|---|---|
| Annotation API/library | Annotations appearing in source or bytecode | Depends on annotation retention and application usage |
| Annotation processor | Runs during compilation to generate code | Usually no |
| Generated source/class | Output created by the processor | Yes, if used by the application |
| Processor dependencies | Libraries required by the processor while running | Usually no |

For example, the `mapstruct` API is used in source; `mapstruct-processor` runs during compilation to generate mapper implementations. Do not place all processors on the application's runtime classpath merely because the build needs them.

### 6.2. Specifying the processor path explicitly

With the `javac` command, a simple configuration looks like:

```bash
javac --release 25 \
      --processor-path "processor.jar:processor-dependency.jar" \
      -processor com.example.MyProcessor \
      -s target/generated-sources \
      -d target/classes \
      src/main/java/com/example/App.java
```

On Windows, the classpath separator is `;` instead of `:`. If the processor is packaged as a module, use `--processor-module-path`.

You can use `-proc:full` to request annotation processing alongside compilation, but in controlled builds prefer explicitly specifying the processor path and allowed processors. Allowlisting processors prevents accidentally executing unknown processors pulled onto the classpath via transitive dependencies.

### 6.3. Processors must be compatible with the JDK running the compiler

`--release 25` restricts the APIs that application source can use. It does not automatically make old annotation processors compatible with JDK 25.

Processors can fail due to:

- Using `com.sun.tools.javac.*`, which are internal APIs that change across JDKs.
- Failing to recognize new class files or language constructs.
- Depending on old ASM/bytecode parsers unable to read class file version 69.
- Relying on restricted module access or reflection.
- Generating invalid source or an old source level.

Therefore, verify the processor version running on the actual compiler JDK, not just the application's API dependency version.

## 7. Maven: declaring annotationProcessorPaths

With Maven Compiler Plugin 3.16.0, use `annotationProcessorPaths` to place processors on an isolated path. The example below combines MapStruct and Lombok:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <mapstruct.version>1.6.3</mapstruct.version>
    <lombok.version>1.18.48</lombok.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct</artifactId>
        <version>${mapstruct.version}</version>
    </dependency>

    <dependency>
        <groupId>org.projectlombok</groupId>
        <artifactId>lombok</artifactId>
        <version>${lombok.version}</version>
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
                <release>${maven.compiler.release}</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.mapstruct</groupId>
                        <artifactId>mapstruct-processor</artifactId>
                        <version>${mapstruct.version}</version>
                    </path>
                    <path>
                        <groupId>org.projectlombok</groupId>
                        <artifactId>lombok</artifactId>
                        <version>${lombok.version}</version>
                    </path>
                    <path>
                        <groupId>org.projectlombok</groupId>
                        <artifactId>lombok-mapstruct-binding</artifactId>
                        <version>0.2.0</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The versions in the example above are an illustrative set verified against documentation at the time of writing: Lombok 1.18.40 added JDK 25 support; Lombok 1.18.48 added JDK 27 support; MapStruct installation documentation currently uses 1.6.3. If not using Lombok or not combining Lombok with MapStruct, omit unneeded processors/dependencies.

`lombok-mapstruct-binding` enables MapStruct to work properly with models whose accessors/builders are generated by Lombok. It is a supplementary processor for that specific combination, not a mandatory dependency for every MapStruct project.

### 7.1. Why not place processors in runtime scope?

Maven separates `annotationProcessorPaths` from runtime dependencies. That way, processors only participate in compilation, avoiding packaging Lombok or processor code into the application if the application does not need them at runtime.

### 7.2. Verifying processors ran

Run the build with sufficiently detailed logging when diagnosing:

```bash
./mvnw -X clean compile
```

Inspect generated sources in `target/generated-sources/annotations` or the path configured by the compiler plugin. Do not rely solely on the build exit code if the project expects generated mappers, metamodels, or sources that are not yet referenced by any test.

## 8. Gradle: using the `annotationProcessor` configuration

Gradle separates processors from the compile classpath via a dedicated configuration:

```groovy
dependencies {
    implementation 'org.mapstruct:mapstruct:1.6.3'

    compileOnly 'org.projectlombok:lombok:1.18.48'
    annotationProcessor 'org.projectlombok:lombok:1.18.48'

    annotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'
    annotationProcessor 'org.projectlombok:lombok-mapstruct-binding:0.2.0'

    testCompileOnly 'org.projectlombok:lombok:1.18.48'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.48'
}
```

`compileOnly` provides annotations/types for source compilation without putting Lombok on the runtime classpath. `annotationProcessor` provides processors for the main source set. If test sources also use Lombok annotations, declare `testAnnotationProcessor` accordingly.

With Kotlin DSL:

```kotlin
dependencies {
    implementation("org.mapstruct:mapstruct:1.6.3")

    compileOnly("org.projectlombok:lombok:1.18.48")
    annotationProcessor("org.projectlombok:lombok:1.18.48")

    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
    annotationProcessor("org.projectlombok:lombok-mapstruct-binding:0.2.0")

    testCompileOnly("org.projectlombok:lombok:1.18.48")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.48")
}
```

Do not use `apt` configurations from legacy third-party plugins of older Gradle versions when modern Gradle provides `annotationProcessor`, `testAnnotationProcessor`, and corresponding configurations. The current declaration style is clearer, isolates dependencies, and integrates well with incremental builds.

### 8.1. Annotation processors and incremental compilation

Gradle can optimize incremental annotation processing when processors declare the appropriate incremental category (isolating or aggregating) per Gradle's mechanism. Processors that do not declare or fail to obey the contract can cause broader recompilations.

When upgrading the JDK or processor version, check:

- Are generated sources updated when inputs change?
- Does removing an annotation or changing a type remove old generated files?
- Do clean builds and incremental builds produce the same output?
- Does the processor create files outside managed output directories?

Do not manually add incremental configuration for a processor unless you have confirmed the processor supports that contract.

## 9. Plugin and annotation processor versions: checking by category

"Plugin supports Java 25" is not a single compatibility flag. Each plugin may interact with a different part of the toolchain.

| Plugin/processor category | Examples | Must verify |
|---|---|---|
| Compiler plugin | Maven Compiler, Gradle Java plugin | Passes `--release 25` properly, handles class files and generated sources |
| Test runner | Surefire/Failsafe, Gradle Test | JVM fork, JUnit/TestNG engine, module path, and preview flags |
| Bytecode/coverage | JaCoCo, ASM-based plugins, Byte Buddy | Reads class file major version 69 and new bytecode |
| Static analysis | Error Prone, Checkstyle, SpotBugs | Runs on the compiler JDK, understands new syntax/APIs |
| Annotation processor | Lombok, MapStruct, internal processors | Runs on JDK 25, supports annotations/language constructs and module path |
| Packaging/deployment plugins | Shade, JAR, Spring Boot plugin, jlink integration | Properly packages dependencies, metadata, modules, and runtime target |
| IDE build integration | IntelliJ, Eclipse, VS Code | Uses the same toolchain and processor path as CLI/CI |

A plugin may declare minimum JDK 8 yet still fail to understand all new Java 25 bytecode or source constructs. Minimum runtime requirements only state which JDK the plugin can execute on; they do not substitute for feature testing.

### 9.1. Lombok and MapStruct are different examples

Lombok hooks into the compiler model to transform annotations into constructors, getters, builders, or other constructs. Because it depends deeply on compiler implementation details, monitor its changelog by JDK; do not keep a very old Lombok version merely because the dependency resolves.

MapStruct generates mapper implementations at compile time based on the type model and annotations. Declare `mapstruct-processor` separately from the `mapstruct` API, then inspect the generated sources. [MapStruct — Installation](https://mapstruct.org/documentation/installation/) · [Lombok Changelog](https://projectlombok.org/changelog)

### 9.2. A plugin may run yet still not support Java 25 language constructs

A processor may run on JDK 25 yet fail to understand new source constructs or emit a `Supported source version` warning. Check compiler logs, release notes, and test generated sources. If a processor only supports up to an older `SourceVersion`, upgrade the processor or replace it with a maintained alternative.

Do not patch `SourceVersion.latest()` in an internal processor just to silence warnings if the processor does not genuinely understand the new syntax. Declaring a new source version without properly handling constructs can generate wrong source or silently skip annotations.

## 10. Java 25 preview features in build and test

Most finalized features in Java 25 require no preview flag. Only when source uses a JDK 25 preview feature must preview be enabled in both the compiler and the JVM running the code.

### 10.1. Maven

The compiler needs to receive `--enable-preview` alongside `--release 25` and must use the JDK 25 compiler:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
    <configuration>
        <release>25</release>
        <compilerArgs>
            <arg>--enable-preview</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

The test fork JVM also needs the preview flag:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <argLine>--enable-preview</argLine>
    </configuration>
</plugin>
```

If Failsafe runs integration tests that load classes using preview features, configure `maven-failsafe-plugin` similarly. If JaCoCo or another agent also uses `argLine`, combine JVM arguments in the manner supported by that plugin so agent arguments are not overwritten.

### 10.2. Gradle

Add the flags to the compiler and test JVM:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}
```

When running an application using preview features, the production JVM also needs:

```bash
java --enable-preview -jar app.jar
```

Preview APIs/language features are tied to a specific release. Classes compiled with JDK 25 preview features must run on the corresponding JDK 25; do not treat preview bytecode as an artifact that can be arbitrarily deployed to JDK 26/27.

### 10.3. Do not enable preview if source does not need it

Enabling preview adds constraints across compile, test, IDE, container, and runtime. If only using finalized Java 25 features, keep builds without `--enable-preview`. This keeps the artifact free from preview contract dependencies.

## 11. Verifying runtime and artifact at deployment

Compiler success only confirms that source can be compiled with the current configuration. Before deploying, verify the runtime the application actually uses.

### 11.1. Checking Java in the deployment environment

Inside the target image/container or host, run:

```bash
java -version
java -XshowSettings:properties -version
```

Confirm:

- JDK vendor and build match the operational baseline.
- The runtime supports the class file target and APIs used by the application.
- Preview flags are passed if the artifact depends on preview.
- Required modules are packaged or present in the runtime image.
- Native libraries/agents are compatible with OS and CPU architecture.
- Environment variables, timezone, CA certificates, and trust store are suitable.

Do not simply run `java -version` on the runner and conclude the production container uses the same JDK. Docker base images, Kubernetes init containers, and runtime containers may use different images.

### 11.2. Pure Java artifacts vs. artifacts with native dependencies

JARs containing only Java bytecode can generally run across multiple CPU architectures if supported by the runtime and free of native code. However, JNI/JNA libraries, native agents, compression libraries, database drivers with native components, or image builds with platform-specific binaries may require separate artifacts per OS/architecture.

In CI, if deploying to x86-64 and ARM64, build/test on both targets when dependencies have native components. Do not assume a single test run on amd64 suffices to validate arm64.

### 11.3. Pinning images and runtimes

For container deployments:

- Choose an image with a JDK 25 vendor/build supported by the organization.
- Pin the image by digest rather than relying only on mutable tags.
- Build the image from an artifact whose checksum/provenance has been verified.
- Run smoke tests using the exact runtime image to be released.
- Check user, file permissions, certificate store, and timezone.
- Scan dependencies and images per organizational supply-chain procedures.

If built with JDK 25 but executed on an older runtime, `UnsupportedClassVersionError` may occur. If the runtime has the right major version yet lacks native libraries or modules, the application can still fail at startup.

## 12. Reproducible CI pipeline for Java 25

A pipeline should verify compile, processors, tests, and runtime:

```mermaid
flowchart TD
    A["Checkout source + lock build versions"] --> B["Select build JDK / toolchain"]
    B --> C["Resolve Maven/Gradle Wrapper"]
    C --> D["Compile with --release 25"]
    D --> E["Run allowlisted annotation processors"]
    E --> F["Unit tests on target JDK"]
    F --> G["Integration tests and static analysis"]
    G --> H["Package JAR / image"]
    H --> I["Runtime smoke test on release image"]
    I --> J["Scan, sign, and publish artifact"]
```

A stable build should have:

1. Fixed wrapper version committed in the repository.
2. Explicit JDK vendor/version/build for daemon, compiler, and tests.
3. Pinned Maven/Gradle plugin versions.
4. Explicitly declared annotation processors without relying on implicit discovery.
5. Centrally managed dependency versions; use dependency locking/verification where appropriate.
6. Clean builds in CI to catch stale generated sources left over from prior builds.
7. Tests executed on the exact target runtime.
8. Artifacts smoke-tested in a production-like image/runtime.
9. Build metadata recording source revision, JDK, build tool, plugin/processor versions, and artifact digest.

### 12.1. CI command examples

Maven:

```bash
./mvnw --version
./mvnw -B -ntp clean verify
```

Gradle:

```bash
./gradlew --version
./gradlew clean check
```

After building, run the application in the target runtime environment:

```bash
java -version
java -jar target/application.jar
```

For Gradle, artifacts are usually located under `build/libs`; for Maven, by default under `target`. Use the artifact path actually configured by the project.

### 12.2. JDK test matrix

If the application only requires Java 25 or newer, at a minimum check:

| Job | JDK | Goal |
|---|---|---|
| Compile/test baseline | 25 | Confirm target and target runtime |
| Forward compatibility | Newer JDK supported by build tool/plugins | Catch compiler/runtime changes early |
| Runtime container | Release JDK 25 image | Confirm artifact runs in the real environment |
| Native architecture | amd64/arm64 if native dependencies exist | Confirm native libraries and agents |

If code uses Java 25 preview features, the preview job must use the exact release JDK 25; do not carry preview artifacts to newer JDKs and assume compatibility.

## 13. Common errors when upgrading to JDK 25

| Error/symptom | Common cause | Resolution |
|---|---|---|
| `invalid target release: 25` | Maven/Gradle is using an older compiler JDK or toolchain was not selected | Check `JAVA_HOME`, `mvn -version`, Gradle toolchain, and compiler logs |
| `release version 25 not supported` | Compiler plugin/JDK is too old or invoking a different compiler | Upgrade compiler JDK and Maven Compiler Plugin; verify compiler executable |
| Lombok fails to generate getters/builders or compiler internals error | Lombok is too old for the JDK running the compiler | Upgrade Lombok to a version supporting the target JDK; check changelog |
| MapStruct mappers not generated | Processor not in `annotationProcessorPaths`/`annotationProcessor` | Declare `mapstruct-processor` separately and check generated sources |
| Annotation processor stops running after JDK upgrade | Project relied on implicit classpath discovery | Explicitly declare processor path/module path or processing configuration |
| `NoSuchMethodError`/`IllegalAccessError` in processor | Processor or dependency uses incompatible compiler internals | Upgrade processor and dependencies; remove reliance on internal `com.sun.tools.javac.*` APIs |
| `Unsupported class file major version 69` | ASM/bytecode parser/coverage plugin cannot read Java 25 class files | Upgrade plugin and bytecode reader dependencies to versions supporting JDK 25 |
| Unit tests do not run on JDK 25 | Old Surefire/Failsafe, JUnit engine, or test agent | Pin current test plugin versions and upgrade test engine/agent |
| `Preview features are not enabled` | Compile or test runtime lacks `--enable-preview` | Enable in both compiler and execution JVM; use only the exact JDK release |
| `UnsupportedClassVersionError` on deployment | Production runtime is older than class file target | Use Java 25+ runtime or build for lower target if source/API allows |
| IDE build succeeds but CI fails | IDE and CLI use different JDK/toolchain or processor path | Synchronize wrapper, toolchain, and annotation processor configuration |
| Builds differ across developers | Floating plugin/tool versions or auto-selected JDK | Pin wrapper, plugins, toolchain, and dependency versions |

### 13.1. Quick diagnostic commands

Maven:

```bash
./mvnw -version
./mvnw help:effective-pom
./mvnw -X clean compile
```

Gradle:

```bash
./gradlew --version
./gradlew javaToolchains
./gradlew buildEnvironment
./gradlew dependencies
```

`effective-pom` shows the actual merged Maven versions/plugins/configurations. `javaToolchains` shows which JDKs Gradle detects. `-X` or `--info` logs help locate the compiler executable, processor path, and test JVM fork.

Do not fix errors by blindly adding `--add-opens` or `--add-exports` for compiler internals before identifying which processor/plugin needs access. Upgrading incompatible components is generally more sustainable than opening internal JDK access.

## 14. Checklist for upgrading a project to Java 25

### Build tool

- [ ] Maven distribution or Gradle Wrapper pinned.
- [ ] Build daemon runs on a JDK within the compatibility matrix.
- [ ] Compiler toolchain explicitly declared as JDK 25.
- [ ] `--release 25` configured for compile and test compile.
- [ ] Not relying solely on `sourceCompatibility`/`targetCompatibility`.

### Plugins and processors

- [ ] Compiler plugin, Surefire/Failsafe, or Gradle plugins version-pinned.
- [ ] Test engine, coverage agent, bytecode parser, and static analysis support JDK 25.
- [ ] Annotation processors explicitly declared.
- [ ] Processors run on the compiler JDK in use.
- [ ] Generated sources verified in both clean and incremental builds.
- [ ] Processors excluded from runtime dependencies unless needed by the application.

### Preview and runtime

- [ ] `--enable-preview` enabled only when source genuinely uses preview features.
- [ ] If using preview, compiler, test JVM, and production runtime are all configured for the exact release.
- [ ] Runtime image/container has JDK 25 or newer and all native dependencies.
- [ ] Artifact smoke-tested inside the image to be released.
- [ ] CI stores build metadata and artifact digest.

## 15. Hands-on exercises and completion criteria

### Exercise 1 — Identify the four JDKs in a pipeline

A project has Gradle daemon running on JDK 27, compiler toolchain JDK 25, tests running on JDK 25, and production running on JDK 25. Explain the role of each JDK and why this configuration is valid with Gradle 9.9.2.

### Exercise 2 — Maven `--release`

Configure Maven Compiler Plugin to compile Java 25 using `maven.compiler.release`. Explain why `source` and `target` do not completely replace `--release`.

### Exercise 3 — Gradle toolchain

Write `build.gradle.kts` using Java toolchain 25, `options.release=25`, and configure tests to run with JDK 25. Identify the minimum Gradle version required to run on JDK 25.

### Exercise 4 — Annotation processing

A project uses Lombok and MapStruct, yet after switching to JDK 25 no mappers are generated. Check `annotationProcessorPaths` or Gradle `annotationProcessor`, processor versions, and generated source output. Explain the default annotation processing change introduced in JDK 23.

### Exercise 5 — Plugin unable to read class files

The build reports `Unsupported class file major version 69` in a coverage plugin. Identify the plugin/dependency reading bytecode, upgrade to a compatible version, and re-run tests on JDK 25.

### Exercise 6 — Preview features

A module uses a JDK 25 preview feature. Write compile and test configurations for Maven or Gradle, then explain why the production runtime must enable preview with the exact JDK release.

### Exercise 7 — Reproducible build

Create a pipeline using Maven Wrapper or Gradle Wrapper, pin compiler/test plugins, declare a JDK toolchain, run a clean build, tests, and runtime smoke test in a container. List the metadata that must be stored alongside the artifact.

### Completion criteria

You have completed this lesson when you can:

1. Distinguish the build JVM, compiler toolchain, test JVM, and production runtime.
2. State the exact Java 25 support milestones for Gradle and current Maven configuration.
3. Use `--release 25` to lock language, bytecode, and API targets.
4. Fix Maven/Gradle with a Wrapper and pin plugin versions.
5. Configure annotation processors using processor paths or dedicated configurations.
6. Explain the JDK 23 annotation processing change and its impact when upgrading to JDK 25.
7. Independently verify Lombok, MapStruct, test engines, coverage agents, and bytecode tooling.
8. Enable preview flags properly at compile, test, and runtime only when genuinely needed.
9. Diagnose target release, processor discovery, class file version, and runtime mismatch errors.
10. Build CI with clean builds, tests, runtime smoke tests, and traceable artifact metadata.

### References

1. [Apache Maven — Release History](https://maven.apache.org/docs/history.html): Maven 3.10.2/3.9.16 are the maintained GA lines; Maven 4 RC is not yet GA.
2. [Apache Maven — Maven in Five Minutes](https://maven.apache.org/guides/getting-started/maven-in-five-minutes.html): configuring `maven.compiler.release` and pinning Compiler Plugin.
3. [Maven Compiler Plugin 3.16.0](https://maven.apache.org/plugins/maven-compiler-plugin/): current compiler plugin, `release`, and annotation processor paths.
4. [Maven Surefire Plugin 3.6.1](https://maven.apache.org/surefire/maven-surefire-plugin/): running unit tests and configuring test providers.
5. [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/): pinning Maven distribution and checksum.
6. [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle 9.1.0 milestone for JDK 25 and supported JVM versions for running Gradle.
7. [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting separate JDKs for compile, test, and Javadoc.
8. [Oracle JDK 25 — `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, processor path, module processor path, and requesting annotation processing.
9. [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): annotation processing no longer runs automatically solely from finding processors on the classpath.
10. [MapStruct — Installation](https://mapstruct.org/documentation/installation/): declaring API and processor separately for Maven/Gradle.
11. [Project Lombok — Changelog](https://projectlombok.org/changelog): versions adding support for JDK 25, 26, and 27.

> **Current note:** Java 25 is the target of this lesson; Gradle 9.1+ supports JDK 25 and Gradle 9.9.2 is the current documentation version at the time of writing. Maven 3.10.2/3.9.16 are the maintained GA lines; Maven 4 RC-7 is not yet GA. Annotation processing must be explicitly declared starting in JDK 23. Always verify plugins/processors against the JDK actually running the compiler, and separate preview features from finalized Java 25 features.
